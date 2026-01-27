"""Debug bounce detection."""
import json
import pandas as pd
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from event_test.shot_based_detector import (
    _extract_ball_mid_y_from_frames,
    _detect_shot_frames,
    ShotDetectorConfig,
)

# Load data
with open(BASE_DIR / "data" / "video_info_generated.json") as f:
    data = json.load(f)

frames = data["frames"]
cfg = ShotDetectorConfig()

# Extract mid_y
df = _extract_ball_mid_y_from_frames(frames)

# Calculate rolling mean and delta
df["mid_y_rolling_mean"] = df["mid_y"].rolling(
    window=cfg.rolling_window, 
    min_periods=1, 
    center=False
).mean()
df["delta_y"] = df["mid_y_rolling_mean"].diff()

# Detect shots
shot_frames = _detect_shot_frames(df, cfg)

print(f"Total frames: {len(frames)}")
print(f"Shot frames: {shot_frames}")
print()

# Analyze each segment for delta_y sign changes
for i in range(len(shot_frames) - 1):
    start = shot_frames[i]
    end = shot_frames[i + 1]
    
    print(f"Segment {i+1}: frames {start} to {end}")
    
    # Find all positive-to-negative transitions
    transitions = []
    for j in range(start + 2, end - 2):
        delta_curr = df["delta_y"].iloc[j]
        delta_next = df["delta_y"].iloc[j + 1]
        
        if pd.notna(delta_curr) and pd.notna(delta_next):
            if delta_curr > 0 and delta_next < 0:
                mid_y = df["mid_y_rolling_mean"].iloc[j]
                transitions.append((j, delta_curr, delta_next, mid_y))
    
    if transitions:
        print(f"  Found {len(transitions)} positive-to-negative transitions:")
        for j, dc, dn, my in transitions:
            print(f"    Frame {j}: delta {dc:.1f} -> {dn:.1f}, mid_y={my:.1f}")
    else:
        print(f"  No positive-to-negative transitions found")
        # Show some sample delta_y values
        sample_frames = list(range(start + 5, min(start + 15, end)))
        print(f"  Sample delta_y values:")
        for j in sample_frames:
            delta = df["delta_y"].iloc[j]
            print(f"    Frame {j}: delta_y = {delta:.1f}")
    print()
