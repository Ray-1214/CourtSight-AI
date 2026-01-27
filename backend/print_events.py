"""Print all events from JSON for analysis."""
import json

with open('data/world_coordinate_info.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

events = []
for frame in data['frames']:
    time = frame.get('time', 0)
    for evt in frame.get('events', []):
        events.append({
            'time': time,
            'type': evt.get('type', '?'),
            'conf': evt.get('confidence', 0),
            'metadata': evt.get('metadata', {})
        })

events.sort(key=lambda x: x['time'])

print("=" * 80)
print("FULL EVENT TIMELINE")
print("=" * 80)

for e in events:
    source = "VLM" if e['metadata'].get('source') == 'vlm_semantic_judge' else "physics"
    print(f"{e['time']:6.3f}s  {e['type']:20s}  conf={e['conf']:.2f}  [{source}]")
    
print()
print(f"Total events: {len(events)}")
print(f"  Contacts: {len([e for e in events if e['type'] == 'racket_contact'])}")
print(f"  Physics bounces: {len([e for e in events if e['type'] == 'bounce' and e['metadata'].get('source') != 'vlm_semantic_judge'])}")
print(f"  VLM bounces: {len([e for e in events if e['type'] == 'bounce' and e['metadata'].get('source') == 'vlm_semantic_judge'])}")
