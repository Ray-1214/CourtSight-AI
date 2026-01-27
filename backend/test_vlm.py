#!/usr/bin/env python
"""Test script for VLM bounce inference pipeline.

Usage:
    python test_vlm.py                    # Run with default paths
    python test_vlm.py --dry-run          # Don't modify JSON files
    python test_vlm.py --test-connection  # Only test Ollama connection
    python test_vlm.py --candidates-only  # Only generate candidates
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Setup paths
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from vlm.config import VLMConfig, DEFAULT_CONFIG
from vlm.candidate_generator import generate_bounce_candidates, candidates_to_json
from vlm.window_builder import build_temporal_windows, windows_to_json
from vlm.inference_pipeline import run_vlm_bounce_inference, test_ollama_connection


def get_default_paths():
    """Get default paths for test data."""
    data_dir = BASE_DIR / "data"
    return {
        "world_json": str(data_dir / "world_coordinate_info.json"),
        "video_json": str(data_dir / "video_info_generated.json"),
    }


def test_candidate_generation(world_json_path: str):
    """Test only the candidate generation step."""
    print("=" * 60)
    print("Testing Candidate Generation")
    print("=" * 60)
    print(f"Input: {world_json_path}")
    print()

    candidates = generate_bounce_candidates(world_json_path)

    print(f"Found {len(candidates)} candidate(s):")
    print()

    for c in candidates:
        print(f"  {c.candidate_id}:")
        print(f"    Estimated time: {c.estimated_time:.3f}s")
        print(f"    Window: [{c.window_start:.3f}, {c.window_end:.3f}]")
        print(f"    Frame index: {c.frame_index}")
        print(f"    Prev contact: {c.prev_contact_player} @ {c.prev_contact_time}")
        print(f"    Next contact: {c.next_contact_player} @ {c.next_contact_time}")
        print(f"    Reasons: {c.reasons}")
        print(f"    Camera parallel risk: {c.camera_parallel_risk}")
        print(f"    Low detection confidence: {c.low_detection_confidence}")
        print()

    # Output as JSON
    print("JSON output:")
    print(json.dumps(candidates_to_json(candidates), indent=2, ensure_ascii=False))

    return candidates


def test_window_building(world_json_path: str, candidates):
    """Test the window building step."""
    print()
    print("=" * 60)
    print("Testing Window Building")
    print("=" * 60)

    windows = build_temporal_windows(world_json_path, candidates)

    print(f"Built {len(windows)} window(s):")
    print()

    for w in windows:
        print(f"  {w.candidate_id}:")
        print(f"    Window: [{w.window_start:.3f}, {w.window_end:.3f}]")
        print(f"    Speed series: {w.speed_series[:5]}...")
        print(f"    Detected ratio: {w.detected_ratio:.2%}")
        print(f"    Contact gap: {w.contact_gap:.3f}s" if w.contact_gap else "    Contact gap: N/A")
        print(f"    No-bounce prior: {w.no_bounce_prior}")
        print()

    return windows


def main():
    parser = argparse.ArgumentParser(description="Test VLM bounce inference pipeline")
    parser.add_argument(
        "--world-json",
        type=str,
        default=None,
        help="Path to world_coordinate_info.json",
    )
    parser.add_argument(
        "--video-json",
        type=str,
        default=None,
        help="Path to video_info_generated.json",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Don't modify JSON files",
    )
    parser.add_argument(
        "--test-connection",
        action="store_true",
        help="Only test Ollama connection",
    )
    parser.add_argument(
        "--candidates-only",
        action="store_true",
        help="Only generate and show candidates",
    )
    parser.add_argument(
        "--windows-only",
        action="store_true",
        help="Generate candidates and windows, but skip VLM inference",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override Ollama model name",
    )

    args = parser.parse_args()

    # Get paths
    paths = get_default_paths()
    world_json = args.world_json or paths["world_json"]
    video_json = args.video_json or paths["video_json"]

    # Check files exist
    if not os.path.exists(world_json):
        print(f"❌ World JSON not found: {world_json}")
        print("Please run the analysis pipeline first to generate this file.")
        sys.exit(1)

    # Build config
    config = VLMConfig()
    if args.model:
        config.ollama_model = args.model

    # Test connection only
    if args.test_connection:
        success = test_ollama_connection(config)
        sys.exit(0 if success else 1)

    # Candidates only
    if args.candidates_only:
        test_candidate_generation(world_json)
        sys.exit(0)

    # Windows only
    if args.windows_only:
        candidates = test_candidate_generation(world_json)
        if candidates:
            test_window_building(world_json, candidates)
        sys.exit(0)

    # Full pipeline
    print("Running full VLM inference pipeline...")
    print()

    # Test connection first
    if not test_ollama_connection(config):
        print()
        print("⚠️ Proceeding anyway (will fail if Ollama not available)")
        print()

    result = run_vlm_bounce_inference(
        world_json_path=world_json,
        video_json_path=video_json if os.path.exists(video_json) else None,
        config=config,
        verbose=True,
        dry_run=args.dry_run,
    )

    # Print summary
    print()
    print("=" * 60)
    print("Summary")
    print("=" * 60)
    print(f"Candidates generated: {result['candidates_count']}")
    print(f"Windows built: {result['windows_count']}")
    print(f"Inferred bounces: {result['inferred_bounces_count']}")

    if result["inferred_bounces"]:
        print()
        print("Inferred bounces:")
        for b in result["inferred_bounces"]:
            print(f"  - t={b['estimated_time']:.3f}s, conf={b['confidence']:.2f}")
            print(f"    Reasoning: {b['reasoning']}")


if __name__ == "__main__":
    main()
