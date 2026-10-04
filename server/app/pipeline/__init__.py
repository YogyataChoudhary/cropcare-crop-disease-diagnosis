"""Inference pipeline (TDD 6): quality gate, rembg foreground, DINOv2 features, gates, heads, energy unknown score, severity, Grad-CAM."""
from .model import MODEL_LOCK, ArtefactError, Pipeline, PipelineResult, decide_status, energy_score

__all__ = ["MODEL_LOCK", "ArtefactError", "Pipeline", "PipelineResult", "decide_status", "energy_score"]
