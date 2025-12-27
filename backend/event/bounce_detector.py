"""Bounce detector using speed dips between racket contacts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

from .event_utils import (
	DetectedEvent,
	extract_axis_velocity,
	extract_speeds,
	extract_times,
	inject_events,
	load_json,
	save_json,
)


@dataclass
class BounceDetectionConfig:
	min_drop: float = 1.0
	min_recovery: float = 0.8
	max_speed_at_bounce: float = 40.0
	cooldown_frames: int = 5
	max_bounces_per_segment: int = 2
	min_distance_from_edges: int = 3


def _segment_indices(
	total_frames: int,
	contacts: Sequence[DetectedEvent],
) -> List[tuple]:
	if not contacts:
		return [(0, total_frames - 1)] if total_frames else []
	idxs = sorted(evt.frame_index for evt in contacts)
	segments: List[tuple] = []
	start = 0
	for contact_idx in idxs:
		if contact_idx > start:
			segments.append((start, contact_idx))
		start = contact_idx
	if start < total_frames - 1:
		segments.append((start, total_frames - 1))
	return segments


def _detect_bounces_in_segment(
	speeds: Sequence[Optional[float]],
	axis_velocities: Sequence[Optional[float]],
	times: Sequence[float],
	seg_start: int,
	seg_end: int,
	cfg: BounceDetectionConfig,
) -> List[DetectedEvent]:
	events: List[DetectedEvent] = []
	last_idx = -10**9
	for idx in range(max(seg_start + 1, 1), min(seg_end, len(speeds) - 2)):
		if idx - seg_start < cfg.min_distance_from_edges:
			continue
		if seg_end - idx < cfg.min_distance_from_edges:
			continue
		s_prev, s_curr, s_next = speeds[idx - 1], speeds[idx], speeds[idx + 1]
		if s_prev is None or s_curr is None or s_next is None:
			continue
		if idx - last_idx <= cfg.cooldown_frames:
			continue
		drop = s_prev - s_curr
		recovery = s_next - s_curr
		if drop < cfg.min_drop or recovery < cfg.min_recovery:
			continue
		if s_curr > cfg.max_speed_at_bounce:
			continue
		axis_prev = axis_velocities[idx - 1] if idx - 1 < len(axis_velocities) else None
		axis_next = axis_velocities[idx + 1] if idx + 1 < len(axis_velocities) else None
		if axis_prev is not None and axis_next is not None:
			if axis_prev * axis_next < 0:
				continue  # likely racket contact instead of bounce
		events.append(
			DetectedEvent(
				frame_index=idx,
				confidence=min(1.0, (drop + recovery) / (cfg.min_drop + cfg.min_recovery)),
				timestamp=times[idx],
				details={"speed": round(s_curr, 3)},
			)
		)
		last_idx = idx
		if len(events) >= cfg.max_bounces_per_segment:
			break
	return events


def detect_bounces(
	world_json_path: str,
	video_json_path: Optional[str] = None,
	contact_events: Optional[Iterable[DetectedEvent]] = None,
	config: Optional[BounceDetectionConfig] = None,
) -> List[DetectedEvent]:
	cfg = config or BounceDetectionConfig()
	world_payload = load_json(world_json_path)
	frames = world_payload.get("frames", [])
	metadata = world_payload.get("metadata", {})
	fps = float(metadata.get("fps", 0.0))
	if not isinstance(frames, list) or fps <= 0:
		return []

	times = extract_times(frames, fps)
	speeds = extract_speeds(frames)
	axis_velocities = extract_axis_velocity(frames, axis_index=1)
	contacts = list(contact_events or [])
	segments = _segment_indices(len(frames), contacts)
	events: List[DetectedEvent] = []
	for seg_start, seg_end in segments:
		events.extend(
			_detect_bounces_in_segment(
				speeds,
				axis_velocities,
				times,
				seg_start,
				seg_end,
				cfg,
			)
		)

	inject_events(frames, "bounce", events)
	save_json(world_json_path, world_payload)

	if video_json_path is not None:
		video_payload = load_json(video_json_path)
		video_frames = video_payload.get("frames", [])
		if isinstance(video_frames, list) and len(video_frames) == len(frames):
			inject_events(video_frames, "bounce", events)
			save_json(video_json_path, video_payload)

	return events


__all__ = ["detect_bounces", "BounceDetectionConfig"]

