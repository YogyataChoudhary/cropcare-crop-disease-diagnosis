"""Inference pipeline (TDD 6): quality gate, rembg foreground, DINOv2 features, gates, heads, kNN, severity, Grad-CAM."""
from .model import MODEL_LOCK, ArtefactError, Pipeline, PipelineResult

__all__ = ["MODEL_LOCK", "ArtefactError", "Pipeline", "PipelineResult"]
