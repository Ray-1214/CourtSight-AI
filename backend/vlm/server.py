"""
Qwen3-VL Vision-Language Server (Ollama 版本)
網球 AI 教練視覺分析服務

使用 Ollama 的 qwen3-vl 模型進行影片分析
影片會自動拆成多幀送給 VLM

Usage:
    python server.py [--port 8765]
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

import cv2
import requests
from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

# 確保可匯入 backend 模組
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


# =============================================================================
# Configuration
# =============================================================================

OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3-vl:latest"
DEFAULT_PORT = 8765

# 影片採樣設定 (極簡模式 - 測試用)
VIDEO_SAMPLE_FRAMES = 1  # 只用 1 幀
VIDEO_MAX_DURATION = 10  # 只分析前 10 秒

# 系統提示詞
TENNIS_COACH_SYSTEM_PROMPT = """你是一位專業的網球教練和視覺分析師。

你收到的是從影片擷取的少量靜態畫面，不是連續影片。
只描述畫面中看得見的姿勢、站位和場地位置；不要從單張畫面斷言揮拍過程、球速、擊球結果或球員意圖。
如果問題需要連續動作或畫面外資訊，直接說明無法由這些截圖確認。

請一律使用繁體中文，以一般球友看得懂的用語回答。優先回答使用者的問題，不要羅列無關知識。
請依下列格式，總長約 150–300 字：
## 重點
一至兩句直接回答。
## 畫面依據
- 最多三點，明確指出看到了什麼；不確定時請標示「無法確認」。
## 建議
- 最多三項具體、可執行的做法。
避免過長段落、層層巢狀條列及未解釋的專業術語。"""


# =============================================================================
# FastAPI App
# =============================================================================

app = FastAPI(
    title="CourtSight VLM Server",
    description="Tennis AI Coach Vision-Language API (Ollama)",
    version="1.0.0",
)

# CORS for Electron
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Video Frame Extraction
# =============================================================================

def extract_frames_from_video(video_path: str, num_frames: int = 8) -> List[str]:
    """
    從影片中均勻採樣指定數量的幀，轉為 base64
    """
    if not os.path.exists(video_path):
        return []
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return []
    
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    duration = total_frames / fps
    
    # 限制分析時長
    max_frames = int(min(duration, VIDEO_MAX_DURATION) * fps)
    
    # 計算採樣間隔
    if max_frames <= num_frames:
        frame_indices = list(range(max_frames))
    else:
        frame_indices = [int(i * max_frames / num_frames) for i in range(num_frames)]
    
    frames_base64 = []
    for idx in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret:
            # 極簡解析度 - 測試用
            h, w = frame.shape[:2]
            max_dim = 320  # 極低解析度
            if max(h, w) > max_dim:
                scale = max_dim / max(h, w)
                frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
            
            # 轉為 base64
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            b64 = base64.b64encode(buffer).decode('utf-8')
            frames_base64.append(b64)
    
    cap.release()
    return frames_base64


# =============================================================================
# Ollama API
# =============================================================================

def check_ollama_status() -> Dict[str, Any]:
    """檢查 Ollama 是否運行"""
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if resp.status_code == 200:
            models = resp.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            has_vision_model = any("vl" in n.lower() or "vision" in n.lower() for n in model_names)
            return {
                "status": "ok",
                "models": model_names,
                "has_vision_model": has_vision_model,
            }
        return {"status": "error", "models": []}
    except Exception as e:
        return {"status": "offline", "error": str(e), "models": []}


def call_ollama(prompt: str, images_base64: List[str], model: str = OLLAMA_MODEL) -> str:
    """
    呼叫 Ollama (非串流模式)
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    
    if images_base64:
        payload["images"] = images_base64
    
    print(f"[VLM] Calling Ollama with model: {model}")
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json=payload,
        timeout=600,
    )
    resp.raise_for_status()
    result = resp.json().get("response", "")
    print(f"[VLM] Ollama response length: {len(result)}")
    return result


def call_ollama_stream(prompt: str, images_base64: List[str], model: str = OLLAMA_MODEL):
    """
    呼叫 Ollama (串流模式) - Generator
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True,
    }
    
    if images_base64:
        payload["images"] = images_base64
    
    resp = requests.post(
        f"{OLLAMA_URL}/api/generate",
        json=payload,
        stream=True,
        timeout=600,
    )
    resp.raise_for_status()
    
    for line in resp.iter_lines():
        if line:
            try:
                data = json.loads(line)
                if "response" in data:
                    yield data["response"]
            except json.JSONDecodeError:
                continue



# =============================================================================
# API Endpoints
# =============================================================================

@app.get("/health")
def health_check():
    """Health check endpoint."""
    ollama_status = check_ollama_status()
    return {
        "status": "ok" if ollama_status["status"] == "ok" else "degraded",
        "ollama": ollama_status,
        "model": OLLAMA_MODEL,
    }


@app.post("/analyze")
async def analyze_video(
    video_path: Optional[str] = Form(None),
    question: str = Form(...),
    match_data: Optional[str] = Form(None),
    max_new_tokens: int = Form(512),
    stream: bool = Form(False),
):
    """
    分析影片並回答問題
    
    - video_path: 影片本地路徑
    - question: 用戶問題
    - match_data: 可選的比賽數據 JSON
    - stream: 是否串流回應
    """
    images_base64 = []
    
    # 從影片提取幀
    if video_path and os.path.exists(video_path):
        print(f"[VLM] Extracting frames from: {video_path}")
        images_base64 = extract_frames_from_video(video_path, VIDEO_SAMPLE_FRAMES)
        print(f"[VLM] Extracted {len(images_base64)} frames")
    
    if not images_base64:
        # 沒有影片，純文字問答
        print("[VLM] No video, using text-only mode")
    
    # 構建 prompt
    prompt_parts = [TENNIS_COACH_SYSTEM_PROMPT]
    
    # 添加比賽數據
    if match_data:
        try:
            data = json.loads(match_data)
            prompt_parts.append(f"\n[比賽數據]\n{format_match_data(data)}")
        except:
            pass
    
    # 添加圖片說明
    if images_base64:
        prompt_parts.append(f"\n[影片截圖]\n我提供了 {len(images_base64)} 張從影片擷取的靜態截圖。請勿宣稱看過完整連續動作。")
    
    prompt_parts.append(f"\n[用戶問題]\n{question}")
    
    full_prompt = "\n".join(prompt_parts)
    
    try:
        if stream:
            async def stream_response():
                try:
                    for chunk in call_ollama_stream(full_prompt, images_base64):
                        yield chunk
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    yield f"[錯誤: {str(e)}]"
            
            return StreamingResponse(stream_response(), media_type="text/plain")
        else:
            result = call_ollama(full_prompt, images_base64)
            return {"text": result}
    
    except requests.exceptions.ConnectionError as e:
        print(f"[VLM ERROR] ConnectionError: {e}")
        raise HTTPException(503, "Ollama 服務未啟動，請執行 'ollama serve'")
    except Exception as e:
        import traceback
        print(f"[VLM ERROR] Exception in /analyze: {e}")
        traceback.print_exc()
        raise HTTPException(500, f"VLM Error: {str(e)}")


def format_match_data(data: Dict[str, Any]) -> str:
    """格式化比賽數據"""
    lines = []
    
    if isinstance(data, dict):
        if "total_rallies" in data:
            lines.append(f"總回合數: {data.get('total_rallies', 0)}")
        if "total_contacts" in data:
            lines.append(f"總接觸次數: {data.get('total_contacts', 0)}")
        if "total_serves" in data:
            lines.append(f"發球數: {data.get('total_serves', 0)}")
    
    return "\n".join(lines) if lines else "無詳細數據"


# =============================================================================
# CLI Entry Point
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="CourtSight VLM Server (Ollama)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Server port")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind")
    
    args = parser.parse_args()
    
    # 檢查 Ollama 狀態
    print(f"[VLM Server] Checking Ollama status...")
    status = check_ollama_status()
    if status["status"] == "ok":
        print(f"[VLM Server] Ollama OK, models: {status['models']}")
    else:
        print(f"[VLM Server] Warning: Ollama not available - {status.get('error', 'unknown')}")
        print("[VLM Server] Please run 'ollama serve' in another terminal")
    
    import uvicorn
    print(f"[VLM Server] Starting on http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
