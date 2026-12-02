"""Tests for core.llm_content.content_to_text (Gemini 3.x block normalization)."""

from core.llm_content import content_to_text


def test_string_content_returned_as_is():
    assert content_to_text("hello world") == "hello world"


def test_list_of_text_blocks_flattened():
    blocks = [
        {"type": "text", "text": "Hello ", "index": 0},
        {"type": "text", "text": "world", "extras": {"signature": "sig"}, "index": 1},
    ]
    assert content_to_text(blocks) == "Hello world"


def test_thinking_blocks_are_skipped():
    blocks = [
        {"type": "thinking", "thinking": "secret chain of thought"},
        {"type": "text", "text": "Final answer."},
    ]
    assert content_to_text(blocks) == "Final answer."


def test_empty_and_none_values():
    assert content_to_text([]) == ""
    assert content_to_text(None) == ""
    assert content_to_text([{"text": "fallback"}]) == "fallback"
