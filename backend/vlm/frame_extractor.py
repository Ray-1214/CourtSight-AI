"""
Frame Extractor for VLM Analysis
擷取影片關鍵幀供 VLM 分析

用法 / Usage:
    python frame_extractor.py --video input.mp4 --json data.json --output frames/
    
    或作為模組使用:
    from frame_extractor import extract_key_frames
    frames = extract_key_frames(video_path, json_path)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

# 確保可匯入 backend 模組
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from analysis.rally_analysis import analyze_rallies


@dataclass
class ExtractedFrame:
    """擷取的幀資料"""
    frame_index: int
    timestamp: float
    event_type: str  # 'serve', 'winner', 'contact', 'current'
    rally_id: Optional[int] = None
    image_base64: Optional[str] = None
    image_path: Optional[str] = None


def frame_to_base64(frame: np.ndarray, quality: int = 85) -> str:
    """
    將 OpenCV 幀轉為 base64 字串
    
    Args:
        frame: BGR numpy array
        quality: JPEG 品質 (0-100)
    
    Returns:
        base64 編碼的 JPEG 圖片
    """
    encode_params = [cv2.IMWRITE_JPEG_QUALITY, quality]
    _, buffer = cv2.imencode('.jpg', frame, encode_params)
    return base64.b64encode(buffer).decode('utf-8')


def extract_frame_at_index(video_path: str, frame_index: int) -> Optional[np.ndarray]:
    """
    從影片擷取指定幀
    
    Args:
        video_path: 影片路徑
        frame_index: 幀索引
    
    Returns:
        BGR numpy array 或 None
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return None
    
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ret, frame = cap.read()
    cap.release()
    
    return frame if ret else None


def extract_key_frames(
    video_path: str,
    json_path: str,
    include_serves: bool = True,
    include_winners: bool = True,
    include_contacts: bool = False,
    max_contacts: int = 5,
) -> List[ExtractedFrame]:
    """
    從影片擷取關鍵事件幀
    
    Args:
        video_path: 影片檔案路徑
        json_path: 分析 JSON 路徑
        include_serves: 是否包含發球幀
        include_winners: 是否包含勝利球幀
        include_contacts: 是否包含接觸點幀
        max_contacts: 最多擷取幾個接觸點
    
    Returns:
        ExtractedFrame 列表
    """
    # 載入 JSON 並分析回合
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    fps = data.get('metadata', {}).get('fps', 30)
    frames_data = data.get('frames', [])
    
    # 執行回合分析
    analysis = analyze_rallies(frames_data, fps=fps)
    rallies = analysis.get('rallies', [])
    
    extracted = []
    
    # 擷取發球幀
    if include_serves:
        for rally in rallies:
            serve = rally.get('serve')
            if serve and 'frame' in serve:
                frame_idx = serve['frame']
                frame = extract_frame_at_index(video_path, frame_idx)
                if frame is not None:
                    extracted.append(ExtractedFrame(
                        frame_index=frame_idx,
                        timestamp=serve.get('time', frame_idx / fps),
                        event_type='serve',
                        rally_id=rally.get('id'),
                        image_base64=frame_to_base64(frame),
                    ))
    
    # 擷取勝利球幀
    if include_winners:
        for rally in rallies:
            winner = rally.get('winner')
            if winner and 'frame' in winner:
                frame_idx = winner['frame']
                frame = extract_frame_at_index(video_path, frame_idx)
                if frame is not None:
                    extracted.append(ExtractedFrame(
                        frame_index=frame_idx,
                        timestamp=winner.get('time', frame_idx / fps),
                        event_type='winner',
                        rally_id=rally.get('id'),
                        image_base64=frame_to_base64(frame),
                    ))
    
    # 擷取接觸點幀 (均勻分布)
    if include_contacts and max_contacts > 0:
        contacts = analysis.get('contacts', [])
        if contacts:
            step = max(1, len(contacts) // max_contacts)
            selected = contacts[::step][:max_contacts]
            
            for contact in selected:
                frame_idx = contact.get('frameIndex', 0)
                frame = extract_frame_at_index(video_path, frame_idx)
                if frame is not None:
                    extracted.append(ExtractedFrame(
                        frame_index=frame_idx,
                        timestamp=contact.get('time', frame_idx / fps),
                        event_type='contact',
                        image_base64=frame_to_base64(frame),
                    ))
    
    # 依時間排序
    extracted.sort(key=lambda x: x.frame_index)
    
    return extracted


def extract_current_frame(video_path: str, frame_index: int, fps: float = 30) -> ExtractedFrame:
    """
    擷取指定的當前幀 (用於用戶手動選擇)
    
    Args:
        video_path: 影片路徑
        frame_index: 幀索引
        fps: 幀率
    
    Returns:
        ExtractedFrame
    """
    frame = extract_frame_at_index(video_path, frame_index)
    return ExtractedFrame(
        frame_index=frame_index,
        timestamp=frame_index / fps,
        event_type='current',
        image_base64=frame_to_base64(frame) if frame is not None else None,
    )


def save_frames_to_disk(
    frames: List[ExtractedFrame],
    output_dir: str,
) -> List[ExtractedFrame]:
    """
    將幀儲存到磁碟並更新路徑
    
    Args:
        frames: ExtractedFrame 列表
        output_dir: 輸出目錄
    
    Returns:
        更新後的 ExtractedFrame 列表
    """
    os.makedirs(output_dir, exist_ok=True)
    
    for i, ef in enumerate(frames):
        if ef.image_base64:
            filename = f"{ef.event_type}_{ef.frame_index:06d}.jpg"
            filepath = os.path.join(output_dir, filename)
            
            # 解碼並儲存
            img_data = base64.b64decode(ef.image_base64)
            with open(filepath, 'wb') as f:
                f.write(img_data)
            
            ef.image_path = filepath
    
    return frames


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description='Extract key frames from tennis video')
    parser.add_argument('--video', required=True, help='Video file path')
    parser.add_argument('--json', required=True, help='Analysis JSON path')
    parser.add_argument('--output', help='Output directory for frames')
    parser.add_argument('--serves', action='store_true', default=True, help='Include serve frames')
    parser.add_argument('--winners', action='store_true', default=True, help='Include winner frames')
    parser.add_argument('--contacts', action='store_true', help='Include contact frames')
    parser.add_argument('--max-contacts', type=int, default=5, help='Max contact frames')
    parser.add_argument('--base64', action='store_true', help='Output base64 to stdout')
    
    args = parser.parse_args()
    
    frames = extract_key_frames(
        video_path=args.video,
        json_path=args.json,
        include_serves=args.serves,
        include_winners=args.winners,
        include_contacts=args.contacts,
        max_contacts=args.max_contacts,
    )
    
    print(f"Extracted {len(frames)} frames")
    
    if args.output:
        save_frames_to_disk(frames, args.output)
        print(f"Saved to {args.output}")
    
    if args.base64:
        result = []
        for ef in frames:
            result.append({
                'frame_index': ef.frame_index,
                'timestamp': ef.timestamp,
                'event_type': ef.event_type,
                'rally_id': ef.rally_id,
                'image_base64': ef.image_base64[:50] + '...' if ef.image_base64 else None,
            })
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
