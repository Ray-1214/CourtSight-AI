"""
VLM 助教教練模組 / VLM Assistant Coach Module

此模組整合 Ollama VLM 作為網球助教，可以：
1. 回答網球相關問題
2. 分析比賽數據並給出建議
3. 解釋戰術和技術

使用方法 / Usage:
    from vlm.assistant import TennisCoach
    
    coach = TennisCoach()
    response = coach.ask("這場比賽發球有什麼問題?", match_data=report)

依賴 / Dependencies:
    - Ollama 服務運行中 (ollama serve)
    - 有可用的 LLM 模型 (如 llama3.1:latest)
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

# 確保可匯入 backend 模組
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


# =============================================================================
# 設定 / Configuration
# =============================================================================

@dataclass
class CoachConfig:
    """
    助教設定
    Coach configuration
    """
    # Ollama 設定
    ollama_endpoint: str = "http://localhost:11434/api/generate"
    ollama_model: str = "llama3.1:latest"  # 或 qwen3:8b
    timeout: float = 120.0
    
    # 系統提示詞
    system_prompt: str = """你是一位專業的網球教練和分析師。
你擁有以下專業知識：
- 網球技術（發球、正手、反手、截擊）
- 比賽戰術和策略
- 球員站位和球場覆蓋
- 擊球分析（速度、深度、落點）

當用戶提供比賽數據時，分析數據並給出建設性的反饋。
你的建議要具體、可執行。
**請一律使用繁體中文回答。**

如果有比賽數據，請引用具體數字來支持你的分析。"""


# =============================================================================
# 主要類別 / Main Class
# =============================================================================

class TennisCoach:
    """
    網球助教教練
    Tennis Assistant Coach
    
    整合 Ollama LLM 提供網球指導和分析
    """
    
    def __init__(self, config: Optional[CoachConfig] = None):
        """
        初始化助教
        
        Args:
            config: 設定物件，預設使用 CoachConfig()
        """
        self.config = config or CoachConfig()
        self._conversation_history: List[Dict[str, str]] = []
    
    def _format_match_data(self, data: Dict[str, Any]) -> str:
        """
        將比賽數據格式化為可讀文字
        Format match data into readable text
        """
        if not data:
            return ""
        
        lines = ["=== Match Analysis Data ==="]
        
        if "serve_analysis" in data:
            serve = data["serve_analysis"]
            lines.append("\n[Serve Statistics]")
            lines.append(f"- Total serves: {serve.get('total_serves', 0)}")
            lines.append(f"- Serves in box: {serve.get('serves_in_box', 0)} ({serve.get('serve_in_rate', 0)}%)")
            lines.append(f"- Average serve speed: {serve.get('avg_serve_speed_kmh', 0)} km/h")
        
        if "depth_analysis" in data:
            depth = data["depth_analysis"]
            dist = depth.get("depth_distribution_percent", {})
            lines.append("\n[Shot Depth Distribution]")
            lines.append(f"- Total bounces: {depth.get('total_bounces', 0)}")
            lines.append(f"- Front court: {dist.get('front', 0)}%")
            lines.append(f"- Mid court: {dist.get('mid', 0)}%")
            lines.append(f"- Back court: {dist.get('back', 0)}%")
            lines.append(f"- Average depth from net: {depth.get('avg_depth_from_net_m', 0)} m")
        
        if "speed_analysis" in data:
            speeds = data["speed_analysis"]
            contact = speeds.get("contact_speeds", {})
            lines.append("\n[Ball Speed]")
            lines.append(f"- Contact speed avg: {contact.get('avg', 0)} m/s ({round(contact.get('avg', 0) * 3.6, 1)} km/h)")
            lines.append(f"- Contact speed max: {contact.get('max', 0)} m/s ({round(contact.get('max', 0) * 3.6, 1)} km/h)")
        
        return "\n".join(lines)
    
    def ask(
        self,
        question: str,
        match_data: Optional[Dict[str, Any]] = None,
        use_history: bool = True,
    ) -> str:
        """
        向助教提問
        Ask the coach a question
        
        Args:
            question: 問題內容
            match_data: 可選的比賽數據 (從 generate_analysis_report 取得)
            use_history: 是否使用對話歷史
            
        Returns:
            助教回答
        """
        # 建構提示詞
        prompt_parts = [self.config.system_prompt]
        
        # 加入比賽數據
        if match_data:
            data_text = self._format_match_data(match_data)
            prompt_parts.append(f"\n{data_text}\n")
        
        # 加入對話歷史
        if use_history and self._conversation_history:
            history_text = "\n".join([
                f"User: {h['user']}\nCoach: {h['coach']}"
                for h in self._conversation_history[-5:]  # 最近 5 輪
            ])
            prompt_parts.append(f"\n[Previous conversation]\n{history_text}\n")
        
        # 加入當前問題
        prompt_parts.append(f"\nUser question: {question}\n\nCoach response:")
        
        full_prompt = "\n".join(prompt_parts)
        
        # 呼叫 Ollama
        try:
            response = requests.post(
                self.config.ollama_endpoint,
                json={
                    "model": self.config.ollama_model,
                    "prompt": full_prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "num_predict": 1024,
                    },
                },
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            result = response.json()
            answer = result.get("response", "").strip()
            
            # 儲存對話歷史
            if use_history:
                self._conversation_history.append({
                    "user": question,
                    "coach": answer,
                })
            
            return answer
            
        except requests.exceptions.ConnectionError:
            return "[Error] Cannot connect to Ollama. Please run: ollama serve"
        except requests.exceptions.Timeout:
            return f"[Error] Request timeout after {self.config.timeout}s"
        except Exception as e:
            return f"[Error] {str(e)}"
    
    def clear_history(self):
        """清除對話歷史 / Clear conversation history"""
        self._conversation_history = []
    
    def get_history(self) -> List[Dict[str, str]]:
        """取得對話歷史 / Get conversation history"""
        return self._conversation_history.copy()


# =============================================================================
# 快捷函數 / Convenience Functions
# =============================================================================

def create_coach(model: str = "llama3.1:latest") -> TennisCoach:
    """
    建立助教實例
    Create a coach instance
    
    Args:
        model: Ollama 模型名稱
        
    Returns:
        TennisCoach 實例
    """
    config = CoachConfig()
    config.ollama_model = model
    return TennisCoach(config)


def quick_ask(question: str, json_path: Optional[str] = None) -> str:
    """
    快速提問 (一次性)
    Quick question (one-shot)
    
    Args:
        question: 問題
        json_path: 可選的 world_coordinate_info.json 路徑
        
    Returns:
        回答
    """
    coach = TennisCoach()
    
    match_data = None
    if json_path:
        from analysis.serve_analysis import generate_analysis_report
        match_data = generate_analysis_report(json_path)
    
    return coach.ask(question, match_data=match_data, use_history=False)


# =============================================================================
# 命令列介面 / CLI
# =============================================================================

def main():
    """命令列介面 - 支援互動模式和單次問答模式"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Tennis Coach VLM Assistant")
    parser.add_argument("--question", "-q", type=str, help="Single question (non-interactive mode)")
    parser.add_argument("--json", "-j", type=str, help="Path to world_coordinate_info.json")
    parser.add_argument("--model", "-m", type=str, default="llama3.1:latest", help="Ollama model name")
    
    args = parser.parse_args()
    
    # 非互動模式：直接回答單一問題
    if args.question:
        config = CoachConfig()
        config.ollama_model = args.model
        coach = TennisCoach(config)
        
        match_data = None
        if args.json:
            try:
                from analysis.serve_analysis import generate_analysis_report
                match_data = generate_analysis_report(args.json)
            except Exception as e:
                print(f"[Warning] Could not load match data: {e}", file=sys.stderr)
        
        response = coach.ask(args.question, match_data=match_data, use_history=False)
        print(response)
        return
    
    # 互動模式
    print("=" * 60)
    print("Tennis Coach Assistant (VLM)")
    print("Type 'quit' to exit, 'load' to load match data")
    print("=" * 60)
    
    coach = TennisCoach()
    match_data = None
    
    # 嘗試載入預設數據
    default_json = _BACKEND_ROOT / "data" / "world_coordinate_info.json"
    if default_json.exists():
        try:
            from analysis.serve_analysis import generate_analysis_report
            match_data = generate_analysis_report(str(default_json))
            print(f"[Loaded match data from {default_json}]")
        except Exception as e:
            print(f"[Warning] Could not load match data: {e}")
    
    print()
    
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        
        if not user_input:
            continue
        
        if user_input.lower() == "quit":
            break
        
        if user_input.lower() == "load":
            path = input("JSON path: ").strip()
            try:
                from analysis.serve_analysis import generate_analysis_report
                match_data = generate_analysis_report(path)
                print("[Match data loaded successfully]")
            except Exception as e:
                print(f"[Error loading data: {e}]")
            continue
        
        if user_input.lower() == "clear":
            coach.clear_history()
            print("[Conversation history cleared]")
            continue
        
        print("Coach: ", end="", flush=True)
        response = coach.ask(user_input, match_data=match_data)
        print(response)
        print()
    
    print("\nGoodbye!")


if __name__ == "__main__":
    main()

