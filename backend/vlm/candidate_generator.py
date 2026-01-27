"""Generate bounce candidate events from existing analysis data.

This module identifies time windows where a bounce MIGHT have been missed
by the physics-based detection. The principle is: better to have false
positives than miss real bounces.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Allow importing from sibling packages
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from event.event_utils import extract_times, extract_axis_velocity, load_json
from vlm.config import VLMConfig, DEFAULT_CONFIG


@dataclass
class BounceCandidate:
    """A candidate time window where a bounce may have been missed."""

    candidate_id: str
    estimated_time: float  # Best guess of when bounce occurred
    window_start: float  # Start of analysis window
    window_end: float  # End of analysis window
    frame_index: int  # Closest frame index to estimated_time

    # Context from surrounding events
    prev_contact_time: Optional[float] = None
    prev_contact_player: Optional[str] = None
    next_contact_time: Optional[float] = None
    next_contact_player: Optional[str] = None

    # Reasons why this was flagged as a candidate
    reasons: List[str] = field(default_factory=list)

    # Risk flags
    camera_parallel_risk: bool = False
    low_detection_confidence: bool = False

    def as_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "candidate_id": self.candidate_id,
            "estimated_time": round(self.estimated_time, 3),
            "window": [round(self.window_start, 3), round(self.window_end, 3)],
            "frame_index": self.frame_index,
            "prev_contact": {
                "time": round(self.prev_contact_time, 3) if self.prev_contact_time else None,
                "player": self.prev_contact_player,
            },
            "next_contact": {
                "time": round(self.next_contact_time, 3) if self.next_contact_time else None,
                "player": self.next_contact_player,
            },
            "reasons": self.reasons,
            "camera_parallel_risk": self.camera_parallel_risk,
            "low_detection_confidence": self.low_detection_confidence,
        }


def _extract_events_by_type(
    frames: Sequence[Dict[str, Any]],
    event_type: str,
) -> List[Tuple[int, float, Dict[str, Any]]]:
    """Extract events of a specific type from frames.
    
    Returns list of (frame_index, time, event_dict).
    """
    events = []
    for idx, frame in enumerate(frames):
        if not isinstance(frame, dict):
            continue
        frame_time = frame.get("time", idx * 0.033)  # fallback to 30fps
        events_list = frame.get("events", [])
        if not isinstance(events_list, list):
            continue
        for evt in events_list:
            if isinstance(evt, dict) and evt.get("type") == event_type:
                events.append((idx, float(frame_time), evt))
    return events


def _get_player_from_contact(
    frames: Sequence[Dict[str, Any]],
    frame_idx: int,
) -> Optional[str]:
    """Determine which player made contact at this frame based on ball position."""
    if frame_idx < 0 or frame_idx >= len(frames):
        return None
    
    frame = frames[frame_idx]
    ball = frame.get("ball", {})
    ball_world = ball.get("world")
    
    if not ball_world or len(ball_world) < 2:
        return None
    
    # Court Y: 0 = near baseline (PLAYER_BOTTOM), 23.77 = far baseline (PLAYER_TOP)
    ball_y = float(ball_world[1])
    court_mid = 11.885  # Half of 23.77m
    
    return "PLAYER_TOP" if ball_y > court_mid else "PLAYER_BOTTOM"


def _check_camera_parallel_risk(
    axis_velocities: Sequence[Optional[float]],
    start_idx: int,
    end_idx: int,
    cfg: VLMConfig,
) -> bool:
    """Check if ball velocity suggests camera-parallel motion.
    
    If velocity_along_court is consistently low, the ball may be moving
    perpendicular to the court (parallel to camera), making bounce detection unreliable.
    """
    if end_idx <= start_idx:
        return False
    
    low_velocity_count = 0
    total_valid = 0
    
    for idx in range(start_idx, min(end_idx + 1, len(axis_velocities))):
        vel = axis_velocities[idx]
        if vel is not None:
            total_valid += 1
            if abs(vel) < cfg.camera_parallel_velocity_threshold:
                low_velocity_count += 1
    
    if total_valid < cfg.camera_parallel_window_frames:
        return False
    
    # If majority of frames have low Y-velocity, flag as camera parallel risk
    return low_velocity_count / total_valid > 0.6


def _check_detection_confidence(
    frames: Sequence[Dict[str, Any]],
    start_idx: int,
    end_idx: int,
) -> Tuple[float, bool]:
    """Check ball detection confidence in the window.
    
    Returns (detected_ratio, is_low_confidence).
    """
    if end_idx <= start_idx:
        return 0.0, True
    
    detected_count = 0
    total = 0
    
    for idx in range(start_idx, min(end_idx + 1, len(frames))):
        frame = frames[idx]
        ball = frame.get("ball", {})
        total += 1
        if ball.get("status") == "detected" or frame.get("ball_conf", False):
            detected_count += 1
    
    ratio = detected_count / total if total > 0 else 0.0
    return ratio, ratio < 0.5


def _find_frame_index_for_time(
    times: Sequence[float],
    target_time: float,
) -> int:
    """Find the frame index closest to the target time."""
    if not times:
        return 0
    
    best_idx = 0
    best_diff = abs(times[0] - target_time)
    
    for idx, t in enumerate(times):
        diff = abs(t - target_time)
        if diff < best_diff:
            best_diff = diff
            best_idx = idx
    
    return best_idx


def generate_bounce_candidates(
    world_json_path: str,
    config: Optional[VLMConfig] = None,
) -> List[BounceCandidate]:
    """Generate bounce candidate events from world coordinate JSON.
    
    This function identifies time windows where a bounce might have been
    missed by physics-based detection. The principle is to over-generate
    candidates (better false positives than missed bounces).
    
    Args:
        world_json_path: Path to world_coordinate_info.json
        config: Optional VLM configuration, uses DEFAULT_CONFIG if not provided
    
    Returns:
        List of BounceCandidate objects
    """
    cfg = config or DEFAULT_CONFIG
    
    # Load data
    payload = load_json(world_json_path)
    frames = payload.get("frames", [])
    metadata = payload.get("metadata", {})
    fps = float(metadata.get("fps", 30.0))
    
    if not frames:
        return []
    
    # Extract timing and velocity data
    times = extract_times(frames, fps)
    axis_velocities = extract_axis_velocity(frames, axis_index=1)
    
    # Extract existing events
    contacts = _extract_events_by_type(frames, "racket_contact")
    existing_bounces = _extract_events_by_type(frames, "bounce")
    
    # Build set of time ranges that already have bounces
    existing_bounce_times = {t for _, t, _ in existing_bounces}
    
    candidates: List[BounceCandidate] = []
    candidate_counter = 0
    
    # ─────────────────────────────────────────────
    # Rule 1: Contact pairs without bounce in between
    # ─────────────────────────────────────────────
    
    for i in range(len(contacts) - 1):
        prev_idx, prev_time, _ = contacts[i]
        next_idx, next_time, _ = contacts[i + 1]
        
        gap = next_time - prev_time
        
        # Skip if gap is too short (likely volley) or too long (probably different point)
        if gap < cfg.min_contact_gap_for_candidate:
            continue
        if gap > cfg.max_contact_gap_without_bounce:
            # Still flag it, but with a note
            pass
        
        # Check if there's already a bounce in this window
        has_bounce = False
        for bounce_time in existing_bounce_times:
            if prev_time < bounce_time < next_time:
                has_bounce = True
                break
        
        if has_bounce:
            continue  # Bounce already detected, skip
        
        # Estimate bounce time using 2:1 ratio (flight : bounce)
        # Ball flies from player A -> bounces -> player B hits
        # Flight time (before bounce) is typically 2x the bounce-to-hit time
        # So bounce happens at 2/3 of the way from prev contact to next contact
        flight_ratio = 2.0 / 3.0  # 2:1 means bounce is at 2/(2+1) = 2/3
        estimated_time = prev_time + gap * flight_ratio
        
        # Build candidate
        candidate_counter += 1
        candidate = BounceCandidate(
            candidate_id=f"c_{candidate_counter:03d}",
            estimated_time=estimated_time,
            window_start=prev_time + cfg.window_padding_before,
            window_end=next_time - cfg.window_padding_after,
            frame_index=_find_frame_index_for_time(times, estimated_time),
            prev_contact_time=prev_time,
            prev_contact_player=_get_player_from_contact(frames, prev_idx),
            next_contact_time=next_time,
            next_contact_player=_get_player_from_contact(frames, next_idx),
            reasons=["no_bounce_between_contacts"],
        )
        
        # Check risk flags
        candidate.camera_parallel_risk = _check_camera_parallel_risk(
            axis_velocities, prev_idx, next_idx, cfg
        )
        
        detected_ratio, is_low = _check_detection_confidence(frames, prev_idx, next_idx)
        candidate.low_detection_confidence = is_low
        
        if candidate.camera_parallel_risk:
            candidate.reasons.append("camera_parallel_velocity")
        if candidate.low_detection_confidence:
            candidate.reasons.append(f"low_detection_ratio_{detected_ratio:.2f}")
        if gap > cfg.max_contact_gap_without_bounce:
            candidate.reasons.append("unusually_long_gap")
        
        candidates.append(candidate)
    
    # ─────────────────────────────────────────────
    # Rule 2: Velocity direction NOT flipping between contacts
    # (When ball bounces, Y-velocity should flip sign)
    # ─────────────────────────────────────────────
    
    # This is already partially covered by camera_parallel_risk,
    # but we can add more sophisticated checks here if needed.
    
    # ─────────────────────────────────────────────
    # Rule 3: Long periods with no events at all
    # ─────────────────────────────────────────────
    
    if contacts:
        # Check before first contact
        first_contact_time = contacts[0][1]
        if first_contact_time > cfg.max_contact_gap_without_bounce:
            # There's a long gap at the start - might be a serve bounce
            candidate_counter += 1
            estimated = first_contact_time / 2
            candidates.append(BounceCandidate(
                candidate_id=f"c_{candidate_counter:03d}",
                estimated_time=estimated,
                window_start=0.0,
                window_end=first_contact_time - cfg.window_padding_after,
                frame_index=_find_frame_index_for_time(times, estimated),
                next_contact_time=first_contact_time,
                next_contact_player=_get_player_from_contact(frames, contacts[0][0]),
                reasons=["long_gap_before_first_contact", "possible_serve_bounce"],
            ))
        
        # Check after last contact
        last_contact_time = contacts[-1][1]
        video_duration = times[-1] if times else 0.0
        if video_duration - last_contact_time > cfg.max_contact_gap_without_bounce:
            candidate_counter += 1
            estimated = (last_contact_time + video_duration) / 2
            candidates.append(BounceCandidate(
                candidate_id=f"c_{candidate_counter:03d}",
                estimated_time=estimated,
                window_start=last_contact_time + cfg.window_padding_before,
                window_end=video_duration,
                frame_index=_find_frame_index_for_time(times, estimated),
                prev_contact_time=last_contact_time,
                prev_contact_player=_get_player_from_contact(frames, contacts[-1][0]),
                reasons=["long_gap_after_last_contact"],
            ))
    
    return candidates


def candidates_to_json(candidates: List[BounceCandidate]) -> List[Dict[str, Any]]:
    """Convert list of candidates to JSON-serializable format."""
    return [c.as_dict() for c in candidates]


__all__ = [
    "BounceCandidate",
    "generate_bounce_candidates",
    "candidates_to_json",
]
