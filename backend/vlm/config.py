"""Configuration for VLM-based event inference."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class VLMConfig:
    """Central configuration for the VLM inference pipeline."""

    # ─────────────────────────────────────────────
    # Candidate Generation Thresholds
    # ─────────────────────────────────────────────

    # Minimum gap (seconds) between two contacts to consider a missing bounce
    min_contact_gap_for_candidate: float = 0.4

    # Maximum gap (seconds) - if exceeds this, definitely suspicious
    max_contact_gap_without_bounce: float = 1.5

    # If |velocity_along_court| consistently < this threshold, camera parallel risk is high
    camera_parallel_velocity_threshold: float = 2.0  # m/s

    # Number of consecutive frames with similar velocity direction to flag camera parallel
    camera_parallel_window_frames: int = 5

    # Minimum confidence of existing bounce to skip re-evaluation
    min_existing_bounce_confidence: float = 0.7

    # ─────────────────────────────────────────────
    # Temporal Window Builder
    # ─────────────────────────────────────────────

    # Window padding before/after candidate time (seconds)
    window_padding_before: float = 0.15
    window_padding_after: float = 0.15

    # Maximum number of speed/velocity samples to include in window summary
    max_series_samples: int = 10

    # ─────────────────────────────────────────────
    # No-Bounce Prior (volley guard)
    # ─────────────────────────────────────────────

    # If contact gap is shorter than this, mark as potential volley
    volley_contact_gap_threshold: float = 0.35  # seconds

    # Court Y coordinate that marks "net zone" (players close to net = possible volley)
    # Standard court: length = 23.77m, net is at 11.885m
    net_zone_y_min: float = 10.0  # meters from baseline
    net_zone_y_max: float = 14.0  # meters from baseline

    # ─────────────────────────────────────────────
    # Ollama / LLM Settings
    # ─────────────────────────────────────────────

    ollama_model: str = "llama3.1:latest"
    ollama_endpoint: str = "http://localhost:11434/api/generate"
    ollama_timeout: float = 60.0  # seconds

    # ─────────────────────────────────────────────
    # VLM Output Thresholds
    # ─────────────────────────────────────────────

    # Minimum confidence from VLM to accept an inferred bounce
    min_vlm_confidence_to_accept: float = 0.6

    # ─────────────────────────────────────────────
    # System Prompt (fixed)
    # ─────────────────────────────────────────────

    system_prompt: str = field(default="""You are a professional tennis match analyst and umpire assistant.

You do NOT detect objects or estimate physics.
Your role is to judge event plausibility based on:
1. Tennis rules
2. Typical rally timing patterns
3. Provided physics-derived summaries
4. Known sensing limitations

Key tennis rules to consider:
- In a standard baseline rally, the ball typically bounces once between contacts.
- However, volleys and special plays may legally occur without a bounce.
- A ball that bounces twice before being hit is a point loss for the receiver.

If physics data is insufficient but tennis rules STRONGLY SUGGEST a bounce occurred,
you should infer the bounce and clearly mark it as "inferred".
If the situation could reasonably be a volley, be conservative and do not infer a bounce.""")

    # ─────────────────────────────────────────────
    # User Prompt Template
    # ─────────────────────────────────────────────

    user_prompt_template: str = field(default="""Given the following temporal window summary from a tennis match analysis,
determine whether a BALL BOUNCE likely occurred in this time window.

Context:
- The system uses single-camera homography projection (no Z-axis / height data).
- When the ball travels parallel to the camera, bounce detection becomes unreliable.
- "detected_ratio" indicates what fraction of frames had confident ball detection.
- "camera_parallel_risk" indicates the ball may be moving parallel to camera view.
- "no_bounce_prior" contains hints that this might be a volley (no bounce expected).

Instructions:
1. If the gap between contacts is reasonable for a baseline rally and no bounce was detected,
   consider whether a bounce SHOULD have occurred based on tennis rules.
2. If "no_bounce_prior" flags are set (short gap, player near net), be conservative.
3. Provide clear reasoning for your decision.

Respond with ONLY a valid JSON object (no markdown, no explanation outside JSON):
{{
  "event": "bounce" or "no_bounce",
  "type": "inferred" or "confirmed_missing" or "none",
  "confidence": 0.0 to 1.0,
  "estimated_time": <float, estimated bounce time in seconds>,
  "reasoning": ["reason 1", "reason 2", ...]
}}

Window Summary:
{window_json}""")


# Default configuration instance
DEFAULT_CONFIG = VLMConfig()
