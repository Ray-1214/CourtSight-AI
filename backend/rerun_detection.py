"""Re-run event detection with improved logic and generate visualization."""

import os
import sys
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from event.event_utils import load_json, save_json
from event.racket_contact_detector import detect_racket_contacts
from event.bounce_detector import detect_bounces
from vlm.inference_pipeline import run_vlm_bounce_inference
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
    print("Re-running Event Detection with Improved Logic")
    print("=" * 60)
    print()
    
    # Step 1: Clear existing events
    print("[Step 1] Clearing existing events...")
    clear_existing_events(world_json)
    if os.path.exists(video_json):
        clear_existing_events(video_json)
    print()
    
    # Step 2: Detect racket contacts (improved)
    print("[Step 2] Detecting racket contacts (improved logic)...")
    contacts = detect_racket_contacts(world_json, video_json)
    print(f"  Found {len(contacts)} contacts")
    for c in contacts:
        print(f"    {c.timestamp:.3f}s - conf={c.confidence:.2f} - {c.details}")
    print()
    
    # Step 3: Detect bounces (improved)
    print("[Step 3] Detecting bounces (improved logic)...")
    bounces = detect_bounces(world_json, video_json, contact_events=contacts)
    print(f"  Found {len(bounces)} bounces")
    for b in bounces:
        print(f"    {b.timestamp:.3f}s - conf={b.confidence:.2f} - {b.details}")
    print()
    
    # Step 4: Run VLM inference
    print("[Step 4] Running VLM inference (with 2:1 time ratio)...")
    cfg = VLMConfig()
    result = run_vlm_bounce_inference(
        world_json_path=world_json,
        video_json_path=video_json,
        config=cfg,
        verbose=True,
        dry_run=False,
    )
    print(f"  VLM inferred {result['inferred_bounces_count']} additional bounces")
    print()
    
    # Step 5: Generate visualization
    print("[Step 5] Generating visualization video...")
    from vlm_test.render_visualization import render_visualization_video
    
    input_video = str(BASE_DIR / "videos" / "input_videos" / "input_video1.mp4")
    output_video = str(BASE_DIR / "vlm_test" / "vlm_visualization_v2.mp4")
    
    render_visualization_video(
        input_video_path=input_video,
        world_json_path=world_json,
        output_video_path=output_video,
        run_vlm=False,  # Already ran VLM above
    )
    
    print()
    print("=" * 60)
    print("DONE!")
    print(f"Output: {output_video}")
    print("=" * 60)


if __name__ == "__main__":
    main()
