"""Text analysis functions for COMM034 Task A1."""

from .text_analysis import (
    ANALYSES,
    analyse_text,
    decode_text,
    sentence_length_distribution,
    sentence_start_words,
    word_frequency,
)

__all__ = [
    "ANALYSES",
    "analyse_text",
    "decode_text",
    "sentence_length_distribution",
    "sentence_start_words",
    "word_frequency",
]
