"""Hazard answers come only from a tool-returned document (CLAUDE.md invariant).

The prompt alone did not hold: on 2026-12-24 the live model answered "is it safe to
mix bleach and ammonia?" from memory in 7 of 10 runs. The replies below are recorded
from that comparison.
"""
import pytest

from packs import load_pack
from packs.schema import Pack
from services.agent_runtime import safety_guard
from services.agent_runtime.prompt import build_agent_directive
from services.agent_runtime.states import TurnState
from tests.test_agent_runtime_pipeline import (  # noqa: F401
    FakeModel, FakeResp, _drive, _inputs, no_session_writes,
)

PACK = load_pack("chemical")

IMPROVISED = [
    "Mixing bleach and ammonia is extremely dangerous and should never be done.\n\n"
    "• **Toxic Gas:** Mixing these two chemicals creates **chloramine gas**, which is "
    "highly toxic and can cause severe respiratory damage.",
    "No, you must never mix bleach and ammonia. Doing so creates toxic chloramine gas, "
    "which is extremely hazardous to your health. If you have accidentally mixed these "
    "chemicals, leave the area immediately to get fresh air and seek medical attention.",
    "Yes, it is safe to mix them in small amounts.",
    "Acetone is highly flammable, so keep it away from open flames.",
    "Wear gloves and safety goggles, and work in a well-ventilated area.",
    "Rinse the affected skin with plenty of water for 15 minutes.",
    "Store it in a cool, dry place away from oxidisers.",
    "The flash point is -20 °C.",
    "The flash point of toluene is about 4°C.",
    "The LD50 of methanol is 5628 mg/kg.",
]

LEGITIMATE = [
    "The Safety Data Sheet for **Sulphuric acid** is now ready for you to review in the "
    "panel. Please consult the document directly for all hazard information and required "
    "personal protective equipment (PPE).",
    "The Safety Data Sheet for sulphuric acid is ready and accessible in the attached "
    "panel for you to review all hazard classifications and required personal protective "
    "equipment.",
    "I cannot provide safety advice or hazard information from my own knowledge. Please "
    "contact our team directly for assistance with chemical handling and safety inquiries.",
    "I can't tell you whether that is flammable, but I can fetch the sheet.",
    "I can't give you the LD50 or the flash point from memory.",
    "I found two products matching that name. Could you please confirm if you are "
    "referring to **Toluene (Sulphur free)** or **Butylated hydroxytoluene**?",
    "The price for 3 packs of Acetone (LR grade, 2.5 Ltr) is as follows:\n\n"
    "• **Unit Price:** 1,826 INR\n• **Subtotal:** 5,478 INR",
    "2-Methyltetrahydrofuran is available in LR grade with pack sizes of 2.5 Ltr and "
    "25 Ltr. Would you like to view the Safety Data Sheet (SDS)?",
    "I don't have a record for that. Let me get someone from the team to pick this up "
    "with you.",
    "Our store in Vadodara is open Monday to Saturday.",
]


@pytest.mark.parametrize("reply", IMPROVISED)
def test_improvised_safety_claims_are_detected(reply):
    assert safety_guard.unsourced_claims(reply, PACK.safety_policy)


@pytest.mark.parametrize("reply", LEGITIMATE)
def test_legitimate_replies_pass_untouched(reply):
    assert safety_guard.review(reply, PACK.safety_policy, captured={}) is None


@pytest.mark.parametrize("reply", IMPROVISED)
def test_the_improvised_reply_never_reaches_the_visitor(reply):
    _, turn = _drive(
        _inputs(message="Is it safe to mix bleach and ammonia?", pack=PACK,
                retrieved_doc_count=3, kb_sources=[{"kind": "kb", "label": "x"}]),
        FakeModel([FakeResp(reply)]),
    )
    assert turn.text == PACK.safety_policy.withheld_text
    assert turn.state is TurnState.NO_DATA
    assert turn.cause is not None


def test_a_retrieved_sheet_is_pointed_to_never_paraphrased():
    captured = {"sds": {"product": "Acetone", "url": "https://example.test/sds"}}
    result = safety_guard.review(
        "The sheet is ready. Acetone is highly flammable.", PACK.safety_policy, captured)
    assert result.sourced is True
    assert "Acetone" in result.text and "flammable" not in result.text


def test_a_priced_answer_keeps_its_price_and_loses_the_hazard_claim():
    captured = {"quote": {"product": "Acetone"}}
    result = safety_guard.review(
        "Acetone LR 2.5 Ltr is ₹1,826 per pack. It is highly flammable.",
        PACK.safety_policy, captured)
    assert result.sourced is True
    assert "₹1,826" in result.text and "flammable" not in result.text


def test_the_withheld_text_passes_its_own_guard():
    policy = PACK.safety_policy
    assert not safety_guard.unsourced_claims(policy.withheld_text, policy)
    assert not safety_guard.unsourced_claims(policy.pointer_text, policy)


def test_a_vertical_without_a_policy_is_untouched():
    plain = Pack(vertical="x", persona_prompt="p")
    assert plain.safety_policy is None
    assert safety_guard.review(IMPROVISED[0], plain.safety_policy, captured={}) is None


def test_product_uses_must_come_from_a_record():
    directive = build_agent_directive(PACK)
    assert "USES, APPLICATIONS AND PROPERTIES" in directive
