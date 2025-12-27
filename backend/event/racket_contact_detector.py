"""Heuristic racket-contact detector driven by ball velocity changes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .event_utils import (
	DetectedEvent,
	extract_axis_velocity,
	extract_speeds,
	extract_times,
	extract_world_coords,
	inject_events,
	load_json,
	save_json,
)


@dataclass
class ContactDetectionConfig:
	min_direction_flip: float = 5.0  # m/s change along court axis
	min_speed_jump: float = 4.0  # m/s magnitude delta
	min_accel_peak: float = 25.0  # m/s^2 change
	min_velocity_magnitude: float = 6.0  # |vy| must exceed before/after
	cooldown_frames: int = 12


def _detect_contacts(
	speeds: List[Optional[float]],
	axis_velocities: List[Optional[float]],
	times: List[float],
	cfg: ContactDetectionConfig,
) -> List[DetectedEvent]:
	events: List[DetectedEvent] = []
	last_idx = -10**9
	for idx in range(2, len(speeds)):
		vy_prev = axis_velocities[idx - 1]
		vy_curr = axis_velocities[idx]
		if vy_prev is None or vy_curr is None:
			continue
		if idx - last_idx <= cfg.cooldown_frames:
			continue
		if abs(vy_prev) < cfg.min_velocity_magnitude or abs(vy_curr) < cfg.min_velocity_magnitude:
			continue
		dt = times[idx] - times[idx - 1]
		if dt <= 0:
			continue
		direction_delta = vy_curr - vy_prev
		switched_direction = (vy_prev * vy_curr) < 0
		if not switched_direction and abs(direction_delta) < cfg.min_direction_flip:
			continue
		speed_prev = speeds[idx - 1]
		speed_curr = speeds[idx]
		speed_jump = 0.0
		if speed_prev is not None and speed_curr is not None:
			speed_jump = abs(speed_curr - speed_prev)
			if speed_jump < cfg.min_speed_jump and abs(direction_delta) < cfg.min_direction_flip:
				continue

		accel_peak = abs(direction_delta) / dt
		if accel_peak < cfg.min_accel_peak and not switched_direction:
			continue

		confidence = min(
			1.0,
			max(
				abs(direction_delta) / max(cfg.min_direction_flip, 1e-3),
				accel_peak / max(cfg.min_accel_peak, 1e-3),
			),
		)
		if speed_jump > 0:
			confidence = min(1.0, 0.5 * confidence + 0.5 * (speed_jump / max(cfg.min_speed_jump, 1e-3)))

		events.append(
			DetectedEvent(
				frame_index=idx,
				confidence=confidence,
				timestamp=times[idx],
				details={
					"vy_prev": round(vy_prev, 3),
					"vy_curr": round(vy_curr, 3),
					"speed_jump": round(speed_jump, 3),
				},
			)
		)
		last_idx = idx
	return events


def detect_racket_contacts(
	world_json_path: str,
	video_json_path: Optional[str] = None,
	config: Optional[ContactDetectionConfig] = None,
) -> List[DetectedEvent]:
	cfg = config or ContactDetectionConfig()
	world_payload = load_json(world_json_path)
	frames = world_payload.get("frames", [])
	metadata = world_payload.get("metadata", {})
	fps = float(metadata.get("fps", 0.0))
	if not isinstance(frames, list) or fps <= 0:
		return []

	times = extract_times(frames, fps)
	coords = extract_world_coords(frames)
	speeds = extract_speeds(frames)
	axis_velocities = extract_axis_velocity(frames, axis_index=1, coords=coords, times=times)
	events = _detect_contacts(speeds, axis_velocities, times, cfg)

	inject_events(frames, "racket_contact", events)
	save_json(world_json_path, world_payload)

	if video_json_path is not None:
		video_payload = load_json(video_json_path)
		video_frames = video_payload.get("frames", [])
		if isinstance(video_frames, list) and len(video_frames) == len(frames):
			inject_events(video_frames, "racket_contact", events)
			save_json(video_json_path, video_payload)

	return events


__all__ = ["detect_racket_contacts", "ContactDetectionConfig"]

