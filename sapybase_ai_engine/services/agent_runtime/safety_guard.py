"""Withholds safety claims the model wrote itself.

Safety answers come only from a tool-returned document, and no tool returns the
document's text - only a link to it. So any safety claim in the prose is the model's
own, including one it lifted from the knowledge base, and none of them may ship.

The vocabulary is the pack's (``SafetyPolicy``); this module names no vertical.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

#: Keeps the line structure of a bulleted reply while splitting prose sentences.
_SEGMENT_RE = re.compile(r"[^\n]+?(?:[.!?]+(?=\s|$)|(?=\n)|$)")

#: "I can't tell you whether that is flammable" declines a claim, it doesn't make one.
_DECLINE_RE = re.compile(
    r"\b(?:i|we)(?:\s+(?:cannot|can\s?not|do\s+not|am\s+not|are\s+not)|\s+can['’]t"
    r"|\s+don['’]t|['’]m\s+not|['’]re\s+not)\s+(?:able\s+to\s+)?"
    r"(?:provide|give|share|confirm|tell|advise|say|have|offer|answer|state)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GuardResult:
    text: str
    #: False when nothing sourced is left, so the turn is a refusal, not an answer.
    sourced: bool
    claims: tuple = ()


def _segments(text: str) -> List[str]:
    return [s for s in _SEGMENT_RE.findall(text or "") if s.strip()]


def _is_claim(segment: str, policy) -> bool:
    if _DECLINE_RE.search(segment):
        return False
    return any(re.search(p, segment, re.IGNORECASE) for p in policy.claim_patterns)


def unsourced_claims(text: str, policy) -> List[str]:
    """The sentences of ``text`` that state a safety fact."""
    if policy is None:
        return []
    return [s.strip() for s in _segments(text) if _is_claim(s, policy)]


def review(text: str, policy, captured: Optional[Dict[str, Any]]) -> Optional[GuardResult]:
    """What the visitor should read instead, or None when the reply is clean."""
    claims = unsourced_claims(text, policy)
    if not claims:
        return None

    captured = captured or {}
    document = captured.get(policy.document_key)
    if document:
        subject = str(document.get("product") or "").strip() if isinstance(document, dict) else ""
        return GuardResult(
            text=policy.pointer_text.format(product=subject or "this product"),
            sourced=True, claims=tuple(claims))

    if any(captured.get(k) for k in captured if k != "handoff"):
        kept = _without_claims(text, policy)
        if kept:
            return GuardResult(text=f"{kept}\n\n{policy.follow_up_text}",
                               sourced=True, claims=tuple(claims))

    return GuardResult(text=policy.withheld_text, sourced=False, claims=tuple(claims))


def _without_claims(text: str, policy) -> str:
    out = []
    for line in text.splitlines(keepends=True):
        segments = _segments(line)
        kept = [s for s in segments if not _is_claim(s, policy)]
        if kept or not segments:
            out.append("".join(kept).rstrip("\n") + "\n")
    return "".join(out).strip()
