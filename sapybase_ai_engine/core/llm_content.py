"""Normalize LangChain/Gemini message content to plain text."""

from __future__ import annotations


def content_to_text(content: object) -> str:
    """Flatten a LangChain message or stream chunk ``.content`` to plain text.

    Gemini 2.5 returned ``str``; Gemini 3.x returns a ``list`` of block dicts
    (e.g. ``[{"type": "text", "text": "..."}]``). Non-text blocks such as
    ``type="thinking"`` are ignored so reasoning traces never leak into output.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                block_type = block.get("type")
                if block_type is None or block_type == "text":
                    text = block.get("text")
                    if isinstance(text, str):
                        parts.append(text)
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return str(content) if content is not None else ""
