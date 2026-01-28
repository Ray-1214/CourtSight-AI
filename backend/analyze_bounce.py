"""分析最後擊球後的速度變化來偵測彈地"""
import json

# 載入 video2 資料
with open('data/world_info_input_video2.json', 'r') as f:
    d = json.load(f)

frames = d['frames']
print(f"總幀數: {len(frames)}")

# 找所有 racket_contact 事件
contacts = []
for i, f in enumerate(frames):
    events = f.get('events', [])
    for e in events:
        if isinstance(e, dict) and e.get('type') == 'racket_contact':
            contacts.append(i)

print(f"擊球幀: {contacts}")
last_contact_frame = contacts[-1] if contacts else None
print(f"最後擊球: Frame {last_contact_frame}")

if last_contact_frame:
    print(f"\n最後擊球後 20 幀速度變化 (尋找彈地):")
    prev_y = None
    for i in range(last_contact_frame, min(last_contact_frame + 20, len(frames))):
        f = frames[i]
        b = f.get('ball', {})
        world = b.get('world', [0, 0])
        speed = b.get('speed') or 0
        y = world[1] if world else 0
        dy = y - prev_y if prev_y is not None else 0
        marker = " <-- 可能彈地" if prev_y and dy * (y - prev_y) < 0 else ""
        print(f"  F{i}: y={y:.2f}, dy={dy:+.2f}, speed={speed:.1f}{marker}")
        prev_y = y
