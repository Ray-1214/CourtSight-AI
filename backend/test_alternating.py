"""Re-run event detection with alternating detector and generate visualization."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from event.event_utils import load_json, save_json
from event.alternating_detector import detect_alternating_events
from vlm.config import VLMConfig


def clear_existing_events(json_path: str):
    """Clear all existing events from frames."""
    payload = load_json(json_path)
    frames = payload.get("frames", [])
    for frame in frames:
        frame["events"] = []
    save_json(json_path, payload)
    print(f"  Cleared events from {json_path}")


def main():
    data_dir = BASE_DIR / "data"
    world_json = str(data_dir / "world_coordinate_info.json")
    video_json = str(data_dir / "video_info_generated.json")
    
    print("=" * 60)
    print("Testing Alternating Event Detector")
    print("=" * 60)
    print()
    
    # Step 1: Clear existing events
    print("[Step 1] Clearing existing events...")
    clear_existing_events(world_json)
    if os.path.exists(video_json):
        clear_existing_events(video_json)
    print()
    
    # Step 2: Detect with alternating pattern
    print("[Step 2] Detecting events with alternating pattern...")
    contacts, bounces = detect_alternating_events(world_json, video_json)
    print(f"  Found {len(contacts)} contacts and {len(bounces)} bounces")
    
    print("\n  Contacts:")
    for c in contacts:
        print(f"    {c.timestamp:.3f}s - conf={c.confidence:.2f} - {c.details}")
    
    print("\n  Bounces:")
    for b in bounces:
        print(f"    {b.timestamp:.3f}s - conf={b.confidence:.2f} - {b.details}")
    print()
    
    # Step 3: Generate visualization
    print("[Step 3] Generating visualization video...")
    from vlm_test.render_visualization import render_visualization_video
    
    input_video = str(BASE_DIR / "videos" / "input_videos" / "input_video1.mp4")
    output_video = str(BASE_DIR / "vlm_test" / "vlm_visualization_v3.mp4")
    
    render_visualization_video(
        input_video_path=input_video,
        world_json_path=world_json,
        output_video_path=output_video,
        run_vlm=False,
    )
    
    print()
    print("=" * 60)
    print("DONE!")
    print(f"Output: {output_video}")
    print("=" * 60)


if __name__ == "__main__":
    main()
