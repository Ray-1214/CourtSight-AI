"""Quick test for Ollama API with Qwen3 - handling thinking mode."""
import requests
import json

model = "qwen3-vl:latest"

# Simpler prompt to test
prompt = '''You are a tennis analyst. 
A ball was hit at time 1.8s, and the next hit was at time 2.6s.
There was no bounce detected between these hits.
Should there have been a bounce? Reply with JSON only:
{"event": "bounce" or "no_bounce", "confidence": 0.0-1.0, "reasoning": ["reason"]}

Important: Reply with ONLY the JSON, no thinking, no explanation.'''

print(f"Testing model: {model}")
print()

try:
    r = requests.post(
        'http://localhost:11434/api/generate',
        json={
            'model': model,
            'prompt': prompt,
            'stream': False,
            'options': {
                'temperature': 0.1,
                'num_predict': 512,
            }
        },
        timeout=180
    )
    print(f"Status: {r.status_code}")
    
    data = r.json()
    
    # Check all fields
    print(f"\nAll response keys: {list(data.keys())}")
    
    response = data.get('response', '')
    thinking = data.get('thinking', '')
    
    print(f"\n--- response field (len={len(response)}) ---")
    print(response[:1500] if response else "(empty)")
    
    print(f"\n--- thinking field (len={len(thinking)}) ---")
    print(thinking[:1500] if thinking else "(not present)")
    
    # Try to find JSON in either field
    import re
    combined = response + "\n" + thinking
    json_match = re.search(r'\{[^{}]*\}', combined)
    if json_match:
        print(f"\n--- Found JSON ---")
        print(json_match.group())
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
