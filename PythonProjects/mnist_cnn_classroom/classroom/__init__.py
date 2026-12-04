"""classroom — shared utilities for the MNIST CNN teaching notebooks.

Mirrors the Medium article "How I Hit 99.26% Accuracy on MNIST with a CNN
in PyTorch" (Amit Subhash Chejara, Apr 2025) while letting students swap
individual approaches and compare them.
"""
from .config import APPROACHES, DEVICE, RESULTS, record_result
from . import data, model, train, viz

__all__ = ["APPROACHES", "DEVICE", "RESULTS", "record_result", "data", "model", "train", "viz"]
