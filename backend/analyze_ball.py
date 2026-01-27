"""Analyze ball data to understand why events are being missed."""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

with open(BASE_DIR / "data" / "world_coordinate_info.json", "r", encoding="utf-8") as f:
    data = json.load(f)

frames = data["frames"]
fps = data["metadata"]["fps"]

print("=" * 80)
print("Ball Velocity Analysis")
print("=" * 80)
print()

# Calculate velocities
prev_x, prev_y, prev_t = None, None, None

velocity_data = []
for i, frame in enumerate(frames):
    t = frame.get("time", i / fps)
    ball = frame.get("ball", {})
    world = ball.get("world")
    speed = ball.get("speed")
    
    vx, vy = None, None
    if world and len(world) >= 2 and prev_x is not None:
        dt = t - prev_t if prev_t else 0.033
        if dt > 0:
            vx = (world[0] - prev_x) / dt
            vy = (world[1] - prev_y) / dt
    
    velocity_data.append({
        "frame": i,
        "time": t,
        "x": world[0] if world else None,
        "y": world[1] if world else None,
        "speed": speed,
        "vx": vx,
        "vy": vy,
    })
    
    if world:
        prev_x, prev_y, prev_t = world[0], world[1], t

# Find potential events by looking at velocity changes
print("Significant velocity changes (sorted by time):")
print("-" * 80)
print(f"{'Time':>7s} | {'Speed':>7s} | {'VX':>8s} | {'VY':>8s} | {'dVX':>8s} | {'dVY':>8s} | Analysis")
print("-" * 80)

for i in range(2, len(velocity_data) - 1):
    prev = velocity_data[i - 1]
    curr = velocity_data[i]
    next_ = velocity_data[i + 1]
    
    if curr["vx"] is None or prev["vx"] is None:
        continue
    
    dvx = curr["vx"] - prev["vx"]
    dvy = curr["vy"] - prev["vy"] if curr["vy"] and prev["vy"] else 0
    
    # Check for significant changes
    speed_drop = (prev["speed"] or 0) - (curr["speed"] or 0)
    speed_recovery = (next_["speed"] or 0) - (curr["speed"] or 0)
    
    # Is this a candidate event?
    is_contact = abs(dvx) > 1.0 and curr["vy"] and prev["vy"] and (curr["vy"] * prev["vy"]) < 0
    is_bounce = speed_drop > 0.5 and speed_recovery > 0.5 and abs(dvx) < 2.0
    
    if abs(dvy) > 3 or abs(dvx) > 1.5 or speed_drop > 1:
        analysis = ""
        if is_contact:
            analysis = "⚡ CONTACT?"
        elif is_bounce:
            analysis = "🏀 BOUNCE?"
        elif abs(dvy) > 5:
            analysis = "Y change"
        
        print(f"{curr['time']:7.3f}s | {curr['speed'] or 0:7.2f} | {curr['vx']:8.2f} | {curr['vy'] or 0:8.2f} | {dvx:8.2f} | {dvy:8.2f} | {analysis}")

print()
print("=" * 80)
print("Summary: Look for clusters of velocity changes to identify events")
print("=" * 80)
