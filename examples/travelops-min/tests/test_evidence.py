from app.intake.contract import Extraction, Slot
from app.intake.extractor import apply_defaults, enforce_evidence


def test_invented_slot_is_dropped():
    extraction = Extraction(slots=[
        Slot(field="destination", value="Paris", confidence=0.9, evidence="Paris"),
        Slot(field="budget_ceiling", value="9999", confidence=0.9, evidence="unlimited budget"),
    ])
    out = enforce_evidence(extraction, "I want to go to Paris", [])
    assert [s.field for s in out.slots] == ["destination"]
    assert "budget_ceiling" in out.missing_required


def test_quoted_span_survives_and_is_rescored():
    extraction = Extraction(slots=[Slot(field="destination", value="Paris", confidence=1.0,
                                        evidence="Paris 10-12 Feb")])
    out = enforce_evidence(extraction, "Paris 10-12 Feb 2026, STEG meeting", [])
    assert out.slots and out.slots[0].confidence == 1.0


def test_defaults_are_disclosed():
    slots, disclosed = apply_defaults(Extraction(slots=[
        Slot(field="destination", value="Paris", confidence=0.9, evidence="Paris")]))
    assert "cabin_class" in disclosed and slots["cabin_class"].value == "economy"
    assert slots["cabin_class"].source == "default"
