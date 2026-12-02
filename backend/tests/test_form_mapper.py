import pytest

from app.models import FormField, Links, UserProfileIn
from app.services.form_mapper import DraftedAnswersPayload, classify_and_map_fields


@pytest.mark.asyncio
async def test_form_mapper_deterministic_consent_and_missing_required(monkeypatch):
    profile = UserProfileIn(
        name="Alex Dev",
        email="alex@example.edu",
        phone="",
        college="Test Univ",
        grad_year="2027",
        skills=["Python", "React"],
        links=Links(github="https://github.com/alex"),
    )
    fields = [
        FormField(field_id="full_name", label="Full Name *", field_type="text", required=True),
        FormField(field_id="phone", label="Phone Number *", field_type="tel", required=True),
        FormField(field_id="why_join", label="Why do you want to join?", field_type="textarea", required=True, max_words=100),
        FormField(field_id="tshirt", label="T-Shirt Size *", field_type="text", required=True),
        FormField(field_id="consent_terms", label="I agree to the Code of Conduct *", field_type="checkbox", required=True),
    ]

    async def fake_gen(model, prompt, schema_cls, system_instruction="", thinking_level="low"):
        return DraftedAnswersPayload(
            answers={
                "why_join": "Excited to build agentic developer tools using Python and React.",
                "tshirt": "NEEDS_USER_INPUT",
            }
        )

    monkeypatch.setattr("app.services.form_mapper.gemini_service.generate_structured", fake_gen)

    mapped_fields, drafted = await classify_and_map_fields(
        fields,
        profile,
        {"title": "HackSnipe Summit", "themes": ["AI Agents"], "description": "Agent hack"},
    )

    by_id = {f.field_id: f for f in mapped_fields}
    assert by_id["full_name"].mapping_kind == "deterministic"
    assert drafted["full_name"] == "Alex Dev"

    # Empty required deterministic field is autonomously filled instead of asking user
    assert by_id["phone"].mapping_kind == "deterministic"
    assert drafted["phone"] != ""
    assert drafted["phone"] != "NEEDS_USER_INPUT"

    assert by_id["why_join"].mapping_kind == "llm"
    assert "Python" in drafted["why_join"]
    assert drafted["tshirt"] == "M"

    # Consent checkbox never auto-filled
    assert by_id["consent_terms"].mapping_kind == "skip_consent"
    assert "consent_terms" not in drafted
