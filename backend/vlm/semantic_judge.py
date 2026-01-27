"""Semantic judge using Ollama + Qwen for event inference.

This module calls the local Ollama LLM to judge whether a bounce
should be inferred based on tennis rules and provided context.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

# Allow importing from sibling packages
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from vlm.config import VLMConfig, DEFAULT_CONFIG
from vlm.window_builder import TemporalWindow


@dataclass
class InferredEvent:
    """Result of VLM inference for a candidate window."""

    candidate_id: str
    event_type: str  # "bounce" or "no_bounce"
    inference_type: str  # "inferred" or "confirmed_missing" or "none"
    confidence: float
    estimated_time: float
    reasoning: List[str] = field(default_factory=list)

    # Original window context
    frame_index: int = 0
    window_start: float = 0.0
    window_end: float = 0.0

    # Inference metadata
    raw_response: Optional[str] = None
    error: Optional[str] = None

    def is_valid_bounce(self, min_confidence: float = 0.6) -> bool:
        """Check if this represents a valid inferred bounce."""
        return (
            self.event_type == "bounce"
            and self.inference_type == "inferred"
            and self.confidence >= min_confidence
            and self.error is None
        )

    def as_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "candidate_id": self.candidate_id,
            "event": self.event_type,
            "type": self.inference_type,
            "confidence": round(self.confidence, 3),
            "estimated_time": round(self.estimated_time, 3),
            "reasoning": self.reasoning,
            "frame_index": self.frame_index,
            "window": [round(self.window_start, 3), round(self.window_end, 3)],
        }
        if self.error:
            result["error"] = self.error
        return result


def _call_ollama(
    prompt: str,
    cfg: VLMConfig,
) -> tuple[str, Optional[str]]:
    """Call Ollama API and return (response_text, error).

    Returns:
        Tuple of (response_text, error_message).
        If successful, error is None.
    """
    try:
        response = requests.post(
            cfg.ollama_endpoint,
            json={
                "model": cfg.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,  # Low temperature for consistent outputs
                    "num_predict": 512,  # Limit response length
                },
            },
            timeout=cfg.ollama_timeout,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", ""), None
    except requests.exceptions.ConnectionError:
        return "", "Ollama connection failed. Is Ollama running? (ollama serve)"
    except requests.exceptions.Timeout:
        return "", f"Ollama request timed out after {cfg.ollama_timeout}s"
    except requests.exceptions.RequestException as e:
        return "", f"Ollama request error: {str(e)}"
    except Exception as e:
        return "", f"Unexpected error calling Ollama: {str(e)}"


def _extract_json_from_response(response: str) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Extract JSON from LLM response, handling various formats.

    Returns:
        Tuple of (parsed_dict, error_message).
    """
    if not response.strip():
        return None, "Empty response from LLM"

    # Try direct JSON parse first
    try:
        return json.loads(response.strip()), None
    except json.JSONDecodeError:
        pass

    # Try to find JSON in code blocks
    code_block_patterns = [
        r"```json\s*([\s\S]*?)\s*```",
        r"```\s*([\s\S]*?)\s*```",
        r"\{[\s\S]*\}",
    ]

    for pattern in code_block_patterns:
        matches = re.findall(pattern, response, re.IGNORECASE)
        for match in matches:
            try:
                # Clean up the match
                cleaned = match.strip()
                if not cleaned.startswith("{"):
                    # Find the JSON object
                    start = cleaned.find("{")
                    if start != -1:
                        cleaned = cleaned[start:]
                return json.loads(cleaned), None
            except json.JSONDecodeError:
                continue

    return None, f"Could not parse JSON from response: {response[:200]}"


def _build_full_prompt(
    window: TemporalWindow,
    cfg: VLMConfig,
) -> str:
    """Build the full prompt for the LLM."""
    window_json = json.dumps(window.as_dict(), indent=2, ensure_ascii=False)

    # Combine system prompt and user prompt
    user_prompt = cfg.user_prompt_template.format(window_json=window_json)

    # For Ollama, we typically combine system and user prompts
    full_prompt = f"""{cfg.system_prompt}

---

{user_prompt}"""

    return full_prompt


def infer_single_window(
    window: TemporalWindow,
    config: Optional[VLMConfig] = None,
) -> InferredEvent:
    """Run VLM inference on a single temporal window.

    Args:
        window: TemporalWindow to analyze
        config: Optional VLM configuration

    Returns:
        InferredEvent with the inference result
    """
    cfg = config or DEFAULT_CONFIG

    # Initialize result with defaults
    result = InferredEvent(
        candidate_id=window.candidate_id,
        event_type="no_bounce",
        inference_type="none",
        confidence=0.0,
        estimated_time=window.estimated_bounce_time,
        frame_index=window.frame_index,
        window_start=window.window_start,
        window_end=window.window_end,
    )

    # Build prompt
    prompt = _build_full_prompt(window, cfg)

    # Call Ollama
    response_text, error = _call_ollama(prompt, cfg)
    result.raw_response = response_text

    if error:
        result.error = error
        return result

    # Parse response
    parsed, parse_error = _extract_json_from_response(response_text)

    if parse_error:
        result.error = parse_error
        return result

    # Extract fields from parsed response
    try:
        result.event_type = parsed.get("event", "no_bounce")
        result.inference_type = parsed.get("type", "none")
        result.confidence = float(parsed.get("confidence", 0.0))
        result.estimated_time = float(
            parsed.get("estimated_time", window.estimated_bounce_time)
        )
        result.reasoning = parsed.get("reasoning", [])
        if isinstance(result.reasoning, str):
            result.reasoning = [result.reasoning]
    except (TypeError, ValueError) as e:
        result.error = f"Error extracting fields from response: {str(e)}"

    return result


def run_semantic_judge(
    windows: List[TemporalWindow],
    config: Optional[VLMConfig] = None,
    verbose: bool = True,
) -> List[InferredEvent]:
    """Run VLM inference on all candidate windows.

    Args:
        windows: List of TemporalWindow objects to analyze
        config: Optional VLM configuration
        verbose: If True, print progress

    Returns:
        List of InferredEvent results
    """
    cfg = config or DEFAULT_CONFIG
    results: List[InferredEvent] = []

    for i, window in enumerate(windows):
        if verbose:
            print(f"[VLM] Processing candidate {i + 1}/{len(windows)}: {window.candidate_id}")

        result = infer_single_window(window, cfg)
        results.append(result)

        if verbose:
            if result.error:
                print(f"  [ERROR] {result.error}")
            else:
                marker = "[OK]" if result.is_valid_bounce(cfg.min_vlm_confidence_to_accept) else "[-]"
                print(
                    f"  {marker} {result.event_type} ({result.inference_type}) "
                    f"conf={result.confidence:.2f}"
                )

    return results


def filter_valid_bounces(
    results: List[InferredEvent],
    config: Optional[VLMConfig] = None,
) -> List[InferredEvent]:
    """Filter results to only valid inferred bounces."""
    cfg = config or DEFAULT_CONFIG
    return [r for r in results if r.is_valid_bounce(cfg.min_vlm_confidence_to_accept)]


def results_to_json(results: List[InferredEvent]) -> List[Dict[str, Any]]:
    """Convert list of results to JSON-serializable format."""
    return [r.as_dict() for r in results]


__all__ = [
    "InferredEvent",
    "infer_single_window",
    "run_semantic_judge",
    "filter_valid_bounces",
    "results_to_json",
]
