"""Test shot-based detector on video2."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from utils.video_utils import read_video, get_video_fps
from trackers.ball_tracker import BallTracker
from event_test.shot_based_detector import detect_events_shot_based, ShotDetectorConfig
from event.event_utils import load_json, save_json

def main():
    video_path = str(BASE_DIR / "videos" / "input_videos" / "input_video2.mp4")
    video_json_path = str(BASE_DIR / "data" / "video_info_video2.json")
    
    print("=" * 60)
    print("Testing Shot-Based Detector on Video2")
    print("=" * 60)
    
    # Read video
    print(f"Reading video: {video_path}")
    frames = read_video(video_path)
    fps = get_video_fps(video_path)
    print(f"Frames: {len(frames)}, FPS: {fps}")
    print()
    
    # Ball detection
    print("Detecting ball positions...")
    ball_model = str(BASE_DIR / "models" / "best_ball_detect_model.pt")
    tracker = BallTracker(model_path=ball_model, conf=0.15)
    
    raw_detections, mask = tracker.detect_frames(frames, read_from_stub=False)
    smooth_positions = tracker.interpolate_ball_positions(raw_detections)
    
    # Build minimal video JSON
    video_frames = []
    for i, ball in enumerate(smooth_positions):
        bbox = ball.get(1, [])
        video_frames.append({
            "frame_index": i,
            "time": i / fps,
            "ball": {"bbox": bbox if bbox else None}
        })
    
    video_payload = {
        "metadata": {"fps": fps, "frame_count": len(frames)},
        "frames": video_frames
    }
    
    # Save temp JSON
    with open(video_json_path, "w") as f:
        import json
        json.dump(video_payload, f)
    print(f"Saved ball data to: {video_json_path}")
    print()
    
    # Run shot detection
    print("Running shot-based detection...")
    cfg = ShotDetectorConfig()
    cfg.fps = fps
    
    contacts, bounces = detect_events_shot_based(
        video_json_path=video_json_path,
        config=cfg,
        verbose=True,
    )
    
    print()
    print("=" * 60)
    print(f"Results: {len(contacts)} contacts, {len(bounces)} bounces")
    print("=" * 60)

if __name__ == "__main__":
    main()
