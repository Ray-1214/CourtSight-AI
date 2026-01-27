"""Main integration module for VLM-based bounce inference.

This module provides the high-level API for running the full
VLM inference pipeline on tennis analysis data.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Allow importing from sibling packages
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from event.event_utils import DetectedEvent, inject_events, load_json, save_json
from vlm.config import VLMConfig, DEFAULT_CONFIG
from vlm.candidate_generator import generate_bounce_candidates, BounceCandidate
from vlm.window_builder import build_temporal_windows, TemporalWindow
from vlm.semantic_judge import (
    run_semantic_judge,
    filter_valid_bounces,
    InferredEvent,
)


def run_vlm_bounce_inference(
    world_json_path: str,
    video_json_path: Optional[str] = None,
    config: Optional[VLMConfig] = None,
    verbose: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Run the full VLM bounce inference pipeline.

    This function:
    1. Generates bounce candidates from existing analysis
    2. Builds temporal window summaries
    3. Runs VLM inference on each candidate
    4. Injects valid inferred bounces into the JSON files

    Args:
        world_json_path: Path to world_coordinate_info.json
        video_json_path: Optional path to video_info_generated.json
        config: Optional VLM configuration
        verbose: If True, print progress
        dry_run: If True, don't modify JSON files

    Returns:
        Dictionary with statistics and results
    """
    cfg = config or DEFAULT_CONFIG

    if verbose:
        print("=" * 60)
        print("VLM Bounce Inference Pipeline")
        print("=" * 60)
        print(f"Model: {cfg.ollama_model}")
        print(f"World JSON: {world_json_path}")
        if video_json_path:
            print(f"Video JSON: {video_json_path}")
        print()

    # Step 1: Generate candidates
    if verbose:
        print("[Step 1/4] Generating bounce candidates...")
    candidates = generate_bounce_candidates(world_json_path, cfg)
    if verbose:
        print(f"  Found {len(candidates)} candidate(s)")
        for c in candidates:
            print(f"    - {c.candidate_id}: t={c.estimated_time:.3f}s, reasons={c.reasons}")
        print()

    if not candidates:
        if verbose:
            print("No candidates found. Pipeline complete.")
        return {
            "candidates_count": 0,
            "windows_count": 0,
            "inferred_bounces_count": 0,
            "candidates": [],
            "inferred_bounces": [],
        }

    # Step 2: Build temporal windows
    if verbose:
        print("[Step 2/4] Building temporal windows...")
    windows = build_temporal_windows(world_json_path, candidates, cfg)
    if verbose:
        print(f"  Built {len(windows)} window(s)")
        print()

    # Step 3: Run VLM inference
    if verbose:
        print("[Step 3/4] Running VLM inference...")
    results = run_semantic_judge(windows, cfg, verbose=verbose)
    valid_bounces = filter_valid_bounces(results, cfg)
    if verbose:
        print()
        print(f"  Total results: {len(results)}")
        print(f"  Valid inferred bounces: {len(valid_bounces)}")
        print()

    # Step 4: Inject into JSON
    if verbose:
        print("[Step 4/4] Injecting inferred bounces into JSON...")

    if not dry_run and valid_bounces:
        # Convert InferredEvent to DetectedEvent
        detected_events: List[DetectedEvent] = []
        for inferred in valid_bounces:
            detected_events.append(
                DetectedEvent(
                    frame_index=inferred.frame_index,
                    confidence=inferred.confidence,
                    timestamp=inferred.estimated_time,
                    details={
                        "source": "vlm_semantic_judge",
                        "type": "inferred",
                        "model": cfg.ollama_model,
                        "reasoning": inferred.reasoning,
                    },
                )
            )

        # Inject into world JSON
        world_payload = load_json(world_json_path)
        world_frames = world_payload.get("frames", [])
        inject_events(world_frames, "bounce", detected_events)
        save_json(world_json_path, world_payload)
        if verbose:
            print(f"  [OK] Updated {world_json_path}")

        # Inject into video JSON if provided
        if video_json_path:
            video_payload = load_json(video_json_path)
            video_frames = video_payload.get("frames", [])
            if len(video_frames) == len(world_frames):
                inject_events(video_frames, "bounce", detected_events)
                save_json(video_json_path, video_payload)
                if verbose:
                    print(f"  [OK] Updated {video_json_path}")
            else:
                if verbose:
                    print(f"  [WARN] Frame count mismatch, skipping video JSON update")

    elif dry_run:
        if verbose:
            print("  (dry run - no files modified)")
    else:
        if verbose:
            print("  No valid bounces to inject")

    if verbose:
        print()
        print("=" * 60)
        print("Pipeline complete!")
        print("=" * 60)

    return {
        "candidates_count": len(candidates),
        "windows_count": len(windows),
        "inferred_bounces_count": len(valid_bounces),
        "candidates": [c.as_dict() for c in candidates],
        "inferred_bounces": [b.as_dict() for b in valid_bounces],
        "all_results": [r.as_dict() for r in results],
    }


def test_ollama_connection(config: Optional[VLMConfig] = None) -> bool:
    """Test if Ollama is running and the model is available.

    Returns:
        True if connection is successful
    """
    import requests

    cfg = config or DEFAULT_CONFIG

    try:
        # Test connection
        response = requests.get(
            cfg.ollama_endpoint.replace("/api/generate", "/api/tags"),
            timeout=5,
        )
        response.raise_for_status()

        # Check if model exists
        models = response.json().get("models", [])
        model_names = [m.get("name", "") for m in models]

        # Check for exact match or without tag
        model_base = cfg.ollama_model.split(":")[0]
        found = any(
            cfg.ollama_model in name or model_base in name for name in model_names
        )

        if not found:
            print(f"[WARN] Model '{cfg.ollama_model}' not found in Ollama.")
            print(f"Available models: {model_names}")
            print(f"Run: ollama pull {cfg.ollama_model}")
            return False

        print(f"[OK] Ollama connection OK, model '{cfg.ollama_model}' available")
        return True

    except requests.exceptions.ConnectionError:
        print("[ERROR] Cannot connect to Ollama. Is it running?")
        print("Run: ollama serve")
        return False
    except Exception as e:
        print(f"[ERROR] Error testing Ollama: {e}")
        return False


__all__ = [
    "run_vlm_bounce_inference",
    "test_ollama_connection",
]
