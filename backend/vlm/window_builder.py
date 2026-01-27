"""Build temporal window summaries for VLM inference.

This module takes bounce candidates and builds rich JSON summaries
containing all context the VLM needs to make a judgment.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# Allow importing from sibling packages
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from event.event_utils import extract_times, extract_speeds, extract_axis_velocity, load_json
from vlm.config import VLMConfig, DEFAULT_CONFIG
from vlm.candidate_generator import BounceCandidate


@dataclass
class TemporalWindow:
    """A temporal window summary prepared for VLM inference."""

    candidate_id: str
    window_start: float
    window_end: float
    estimated_bounce_time: float
    frame_index: int

    # Ball metrics within the window
    speed_series: List[Optional[float]] = field(default_factory=list)
    velocity_along_court_series: List[Optional[float]] = field(default_factory=list)
    detected_ratio: float = 0.0

    # Contact context
    prev_contact: Optional[Dict[str, Any]] = None
    next_contact: Optional[Dict[str, Any]] = None
    contact_gap: Optional[float] = None

    # Existing events in window
    existing_bounce_in_window: Optional[Dict[str, Any]] = None

    # Limitation flags
    camera_parallel_risk: bool = False
    low_detection_confidence: bool = False

    # No-bounce prior (volley guard)
    no_bounce_prior: Optional[Dict[str, Any]] = None

    def as_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization and VLM input."""
        return {
            "candidate_id": self.candidate_id,
            "window": [round(self.window_start, 3), round(self.window_end, 3)],
            "estimated_bounce_time": round(self.estimated_bounce_time, 3),
            "ball": {
                "speed_series": [round(s, 2) if s is not None else None for s in self.speed_series],
                "velocity_along_court_series": [
                    round(v, 2) if v is not None else None for v in self.velocity_along_court_series
                ],
                "detected_ratio": round(self.detected_ratio, 3),
            },
            "prev_contact": self.prev_contact,
            "next_contact": self.next_contact,
            "contact_gap_seconds": round(self.contact_gap, 3) if self.contact_gap else None,
            "existing_bounce_in_window": self.existing_bounce_in_window,
            "limitations": {
                "camera_parallel_risk": self.camera_parallel_risk,
                "low_detection_confidence": self.low_detection_confidence,
                "z_axis_missing": True,  # Always true for single-camera setup
            },
            "no_bounce_prior": self.no_bounce_prior,
        }


def _find_frame_range(
    times: Sequence[float],
    start_time: float,
    end_time: float,
) -> tuple[int, int]:
    """Find frame indices for a time range."""
    start_idx = 0
    end_idx = len(times) - 1

    for idx, t in enumerate(times):
        if t >= start_time:
            start_idx = idx
            break

    for idx in range(len(times) - 1, -1, -1):
        if times[idx] <= end_time:
            end_idx = idx
            break

    return start_idx, end_idx


def _sample_series(
    values: Sequence[Optional[float]],
    start_idx: int,
    end_idx: int,
    max_samples: int,
) -> List[Optional[float]]:
    """Sample values from a range, limiting to max_samples."""
    if end_idx <= start_idx:
        return []

    segment = values[start_idx : end_idx + 1]
    if len(segment) <= max_samples:
        return list(segment)

    # Sample evenly
    step = len(segment) / max_samples
    return [segment[int(i * step)] for i in range(max_samples)]


def _compute_detected_ratio(
    frames: Sequence[Dict[str, Any]],
    start_idx: int,
    end_idx: int,
) -> float:
    """Compute ratio of frames with confident ball detection."""
    if end_idx <= start_idx:
        return 0.0

    detected_count = 0
    total = 0

    for idx in range(start_idx, min(end_idx + 1, len(frames))):
        frame = frames[idx]
        ball = frame.get("ball", {})
        total += 1
        if ball.get("status") == "detected" or frame.get("ball_conf", False):
            detected_count += 1

    return detected_count / total if total > 0 else 0.0


def _check_no_bounce_prior(
    frames: Sequence[Dict[str, Any]],
    candidate: BounceCandidate,
    cfg: VLMConfig,
) -> Dict[str, Any]:
    """Build no-bounce prior (volley guard) based on context.

    Returns a dictionary with flags indicating why this might NOT need a bounce.
    """
    prior: Dict[str, Any] = {
        "short_contact_gap": False,
        "player_near_net": False,
        "possible_volley": False,
    }

    # Check contact gap
    if candidate.prev_contact_time and candidate.next_contact_time:
        gap = candidate.next_contact_time - candidate.prev_contact_time
        if gap < cfg.volley_contact_gap_threshold:
            prior["short_contact_gap"] = True

    # Check if any player is near the net
    if candidate.frame_index < len(frames):
        frame = frames[candidate.frame_index]
        players = frame.get("players", [])
        for player in players:
            if isinstance(player, dict):
                world = player.get("world")
                if world and len(world) >= 2:
                    y_pos = float(world[1])
                    if cfg.net_zone_y_min <= y_pos <= cfg.net_zone_y_max:
                        prior["player_near_net"] = True
                        break

    # Mark as possible volley if any flag is set
    prior["possible_volley"] = prior["short_contact_gap"] or prior["player_near_net"]

    return prior


def _find_existing_bounce(
    frames: Sequence[Dict[str, Any]],
    start_idx: int,
    end_idx: int,
) -> Optional[Dict[str, Any]]:
    """Check if there's an existing bounce event in the window."""
    for idx in range(start_idx, min(end_idx + 1, len(frames))):
        frame = frames[idx]
        events = frame.get("events", [])
        if not isinstance(events, list):
            continue
        for evt in events:
            if isinstance(evt, dict) and evt.get("type") == "bounce":
                return {
                    "frame_index": idx,
                    "time": frame.get("time"),
                    "confidence": evt.get("confidence"),
                }
    return None


def build_temporal_windows(
    world_json_path: str,
    candidates: List[BounceCandidate],
    config: Optional[VLMConfig] = None,
) -> List[TemporalWindow]:
    """Build temporal window summaries for VLM inference.

    Args:
        world_json_path: Path to world_coordinate_info.json
        candidates: List of bounce candidates from candidate_generator
        config: Optional VLM configuration

    Returns:
        List of TemporalWindow objects ready for VLM inference
    """
    cfg = config or DEFAULT_CONFIG

    # Load data
    payload = load_json(world_json_path)
    frames = payload.get("frames", [])
    metadata = payload.get("metadata", {})
    fps = float(metadata.get("fps", 30.0))

    if not frames:
        return []

    # Extract metrics
    times = extract_times(frames, fps)
    speeds = extract_speeds(frames)
    axis_velocities = extract_axis_velocity(frames, axis_index=1)

    windows: List[TemporalWindow] = []

    for candidate in candidates:
        # Find frame range for this window
        start_idx, end_idx = _find_frame_range(
            times, candidate.window_start, candidate.window_end
        )

        # Build window
        window = TemporalWindow(
            candidate_id=candidate.candidate_id,
            window_start=candidate.window_start,
            window_end=candidate.window_end,
            estimated_bounce_time=candidate.estimated_time,
            frame_index=candidate.frame_index,
        )

        # Sample ball metrics
        window.speed_series = _sample_series(
            speeds, start_idx, end_idx, cfg.max_series_samples
        )
        window.velocity_along_court_series = _sample_series(
            axis_velocities, start_idx, end_idx, cfg.max_series_samples
        )
        window.detected_ratio = _compute_detected_ratio(frames, start_idx, end_idx)

        # Contact context
        if candidate.prev_contact_time is not None:
            window.prev_contact = {
                "time": round(candidate.prev_contact_time, 3),
                "player": candidate.prev_contact_player,
            }
        if candidate.next_contact_time is not None:
            window.next_contact = {
                "time": round(candidate.next_contact_time, 3),
                "player": candidate.next_contact_player,
            }
        if candidate.prev_contact_time and candidate.next_contact_time:
            window.contact_gap = candidate.next_contact_time - candidate.prev_contact_time

        # Copy risk flags from candidate
        window.camera_parallel_risk = candidate.camera_parallel_risk
        window.low_detection_confidence = candidate.low_detection_confidence

        # Check for existing bounce
        window.existing_bounce_in_window = _find_existing_bounce(
            frames, start_idx, end_idx
        )

        # Build no-bounce prior
        window.no_bounce_prior = _check_no_bounce_prior(frames, candidate, cfg)

        windows.append(window)

    return windows


def windows_to_json(windows: List[TemporalWindow]) -> List[Dict[str, Any]]:
    """Convert list of windows to JSON-serializable format."""
    return [w.as_dict() for w in windows]


__all__ = [
    "TemporalWindow",
    "build_temporal_windows",
    "windows_to_json",
]
