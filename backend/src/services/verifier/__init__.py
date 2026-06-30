"""Lightweight rule-based verifiers (no LLM judge)."""

from src.services.verifier.slide_verifier import SlideVerifyResult, verify_slide

__all__ = ["SlideVerifyResult", "verify_slide"]
