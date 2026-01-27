"""Print VLM inference results in detail."""
import json
from vlm.inference_pipeline import run_vlm_bounce_inference
from vlm.config import VLMConfig

cfg = VLMConfig()
cfg.ollama_model = 'llama3.1:latest'

print("Running VLM inference with llama3.1...")
print()

result = run_vlm_bounce_inference(
    'data/world_coordinate_info.json', 
    dry_run=True, 
    verbose=False, 
    config=cfg
)

print("=" * 60)
print("RESULTS SUMMARY")
print("=" * 60)
print(f"Candidates generated: {result['candidates_count']}")
print(f"Windows built: {result['windows_count']}")
print(f"Inferred bounces: {result['inferred_bounces_count']}")
print()

if result['inferred_bounces']:
    print("Inferred bounces:")
    for b in result['inferred_bounces']:
        print(f"  Time: {b['estimated_time']}s")
        print(f"  Confidence: {b['confidence']}")
        print(f"  Reasoning:")
        for r in b['reasoning']:
            print(f"    - {r}")
        print()

print("All results:")
for r in result['all_results']:
    status = "[VALID]" if r['event'] == 'bounce' and r['confidence'] >= 0.6 else "[skip]"
    print(f"  {status} {r['candidate_id']}: {r['event']} ({r['type']}) conf={r['confidence']}")
    if r.get('error'):
        print(f"         Error: {r['error']}")
