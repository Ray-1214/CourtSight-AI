"""VLM Visual Frame Analyzer

This script uses qwen3-vl (vision-language model) to directly analyze
video frames and detect tennis events:
- Racket contacts (ball hitting racket)
- Ball bounces (ball hitting ground)

The VLM sees the actual frames and makes visual judgments.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import requests

BASE_DIR = Path(__file__).resolve().parent


@dataclass
class VLMFrameAnalyzerConfig:
    # Ollama settings
    ollama_endpoint: str = "http://localhost:11434/api/generate"
    ollama_model: str = "qwen3-vl:latest"
    ollama_timeout: float = 120.0
    
    # Frame sampling
    frame_skip: int = 3  # Analyze every Nth frame (for speed)
    window_size: int = 5  # Number of frames to analyze together
    
    # Image settings
    max_image_size: int = 512  # Resize images for faster processing


@dataclass
class DetectedFrameEvent:
    """Event detected by VLM from frames."""
    frame_index: int
    time: float
    event_type: str  # "contact" or "bounce"
    confidence: float
    reasoning: str


def _encode_frame_to_base64(frame: np.ndarray, max_size: int = 512) -> str:
    """Encode a frame to base64 string for Ollama."""
    h, w = frame.shape[:2]
    
    # Resize if needed
    if max(h, w) > max_size:
        scale = max_size / max(h, w)
        new_w = int(w * scale)
        new_h = int(h * scale)
        frame = cv2.resize(frame, (new_w, new_h))
    
    # Encode to JPEG
    _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return base64.b64encode(buffer).decode('utf-8')


def _create_frame_grid(frames: List[np.ndarray], cols: int = 3) -> np.ndarray:
    """Create a grid of frames for multi-frame analysis."""
    if not frames:
        return np.zeros((100, 100, 3), dtype=np.uint8)
    
    # Ensure all frames have the same size
    h, w = frames[0].shape[:2]
    
    # Calculate grid dimensions
    n = len(frames)
    rows = (n + cols - 1) // cols
    
    # Create grid
    grid = np.zeros((rows * h, cols * w, 3), dtype=np.uint8)
    
    for idx, frame in enumerate(frames):
        r = idx // cols
        c = idx % cols
        grid[r*h:(r+1)*h, c*w:(c+1)*w] = frame
    
    return grid


def _call_vlm_with_image(
    image_base64: str,
    prompt: str,
    cfg: VLMFrameAnalyzerConfig,
) -> Tuple[str, Optional[str]]:
    """Call Ollama VLM with an image."""
    try:
        response = requests.post(
            cfg.ollama_endpoint,
            json={
                "model": cfg.ollama_model,
                "prompt": prompt,
                "images": [image_base64],
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 512,
                },
            },
            timeout=cfg.ollama_timeout,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", ""), None
    except requests.exceptions.ConnectionError:
        return "", "Cannot connect to Ollama. Run: ollama serve"
    except requests.exceptions.Timeout:
        return "", f"Ollama timeout after {cfg.ollama_timeout}s"
    except Exception as e:
        return "", f"Error: {str(e)}"


def _parse_vlm_response(response: str) -> Dict[str, Any]:
    """Parse VLM response to extract event info."""
    result = {
        "has_contact": False,
        "has_bounce": False,
        "confidence": 0.5,
        "reasoning": response[:200] if response else "No response",
    }
    
    response_lower = response.lower()
    
    # Look for event indicators
    if any(word in response_lower for word in ["hit", "contact", "racket", "击球", "擊球"]):
        result["has_contact"] = True
        result["confidence"] = 0.7
    
    if any(word in response_lower for word in ["bounce", "ground", "floor", "land", "彈", "弹"]):
        result["has_bounce"] = True
        result["confidence"] = 0.7
    
    # Try to parse JSON if present
    try:
        import re
        json_match = re.search(r'\{[^{}]+\}', response)
        if json_match:
            parsed = json.loads(json_match.group())
            if "contact" in parsed:
                result["has_contact"] = parsed["contact"]
            if "bounce" in parsed:
                result["has_bounce"] = parsed["bounce"]
            if "confidence" in parsed:
                result["confidence"] = float(parsed["confidence"])
    except:
        pass
    
    return result


def analyze_video_with_vlm(
    video_path: str,
    config: Optional[VLMFrameAnalyzerConfig] = None,
    max_frames: Optional[int] = None,
    verbose: bool = True,
) -> List[DetectedFrameEvent]:
    """Analyze video frames with VLM to detect events.
    
    Args:
        video_path: Path to input video
        config: Optional configuration
        max_frames: Maximum number of frames to analyze (for testing)
        verbose: Print progress
    
    Returns:
        List of detected events
    """
    cfg = config or VLMFrameAnalyzerConfig()
    
    if verbose:
        print("=" * 60)
        print("VLM Visual Frame Analyzer")
        print("=" * 60)
        print(f"Video: {video_path}")
        print(f"Model: {cfg.ollama_model}")
        print(f"Frame skip: {cfg.frame_skip}")
        print()
    
    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    if verbose:
        print(f"FPS: {fps}")
        print(f"Total frames: {total_frames}")
        print()
    
    events: List[DetectedFrameEvent] = []
    
    # System prompt for VLM
    system_prompt = """You are analyzing tennis match video frames. 
Look at these sequential frames and identify:
1. CONTACT: When the ball hits a player's racket
2. BOUNCE: When the ball bounces on the ground

Respond with a JSON object:
{
  "contact": true/false,
  "bounce": true/false,
  "confidence": 0.0-1.0,
  "description": "brief description"
}

Only respond with the JSON, no other text."""

    # Process frames
    frame_idx = 0
    analyzed_count = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        # Skip frames for speed
        if frame_idx % cfg.frame_skip != 0:
            frame_idx += 1
            continue
        
        # Stop if max_frames reached
        if max_frames and analyzed_count >= max_frames:
            break
        
        time = frame_idx / fps
        
        if verbose:
            print(f"[Frame {frame_idx}] t={time:.2f}s - Analyzing...", end=" ")
        
        # Encode frame
        frame_b64 = _encode_frame_to_base64(frame, cfg.max_image_size)
        
        # Call VLM
        response, error = _call_vlm_with_image(frame_b64, system_prompt, cfg)
        
        if error:
            if verbose:
                print(f"Error: {error}")
            frame_idx += 1
            analyzed_count += 1
            continue
        
        # Parse response
        result = _parse_vlm_response(response)
        
        if verbose:
            status = []
            if result["has_contact"]:
                status.append("CONTACT")
            if result["has_bounce"]:
                status.append("BOUNCE")
            if status:
                print(f"[{', '.join(status)}] conf={result['confidence']:.2f}")
            else:
                print("No event")
        
        # Record events
        if result["has_contact"]:
            events.append(DetectedFrameEvent(
                frame_index=frame_idx,
                time=time,
                event_type="contact",
                confidence=result["confidence"],
                reasoning=result["reasoning"],
            ))
        
        if result["has_bounce"]:
            events.append(DetectedFrameEvent(
                frame_index=frame_idx,
                time=time,
                event_type="bounce",
                confidence=result["confidence"],
                reasoning=result["reasoning"],
            ))
        
        frame_idx += 1
        analyzed_count += 1
    
    cap.release()
    
    if verbose:
        print()
        print("=" * 60)
        print("RESULTS")
        print("=" * 60)
        print(f"Analyzed {analyzed_count} frames")
        print(f"Found {len([e for e in events if e.event_type == 'contact'])} contacts")
        print(f"Found {len([e for e in events if e.event_type == 'bounce'])} bounces")
        print()
        
        if events:
            print("Events:")
            for e in sorted(events, key=lambda x: x.time):
                print(f"  {e.time:6.2f}s [{e.event_type:8s}] conf={e.confidence:.2f}")
    
    return events


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Analyze video with VLM")
    parser.add_argument("--video", type=str, default=None, help="Video path")
    parser.add_argument("--max-frames", type=int, default=20, help="Max frames to analyze")
    parser.add_argument("--skip", type=int, default=5, help="Frame skip")
    
    args = parser.parse_args()
    
    video_path = args.video or str(BASE_DIR / "videos" / "input_videos" / "input_video1.mp4")
    
    if not os.path.exists(video_path):
        print(f"Video not found: {video_path}")
        sys.exit(1)
    
    cfg = VLMFrameAnalyzerConfig()
    cfg.frame_skip = args.skip
    
    analyze_video_with_vlm(
        video_path=video_path,
        config=cfg,
        max_frames=args.max_frames,
        verbose=True,
    )


if __name__ == "__main__":
    main()
