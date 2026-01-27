"""VLM-based semantic event inference for tennis analysis."""

from .config import VLMConfig, DEFAULT_CONFIG
from .candidate_generator import generate_bounce_candidates, BounceCandidate
from .window_builder import build_temporal_windows, TemporalWindow
from .semantic_judge import run_semantic_judge, InferredEvent
from .inference_pipeline import run_vlm_bounce_inference, test_ollama_connection
from .assistant import TennisCoach, create_coach, quick_ask

__all__ = [
    "VLMConfig",
    "DEFAULT_CONFIG",
    "generate_bounce_candidates",
    "BounceCandidate",
    "build_temporal_windows",
    "TemporalWindow",
    "run_semantic_judge",
    "InferredEvent",
    "run_vlm_bounce_inference",
    "test_ollama_connection",
    "TennisCoach",
    "create_coach",
    "quick_ask",
]

