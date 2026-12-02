import pytest

from app.models import ResumeExtractedProfile
from app.services.resume_parser import parse_resume_pdf


def test_resume_extracted_profile_coerces_nulls():
    raw = """
    {
      "name": "Alex",
      "email": "alex@test.edu",
      "phone": null,
      "college": null,
      "grad_year": null,
      "skills": null,
      "interests": ["AI"],
      "projects": [{"name": "HackSnipe", "summary": null, "tech": null}],
      "bio": null,
      "links": null
    }
    """
    parsed = ResumeExtractedProfile.model_validate_json(raw)
    assert parsed.phone == ""
    assert parsed.college == ""
    assert parsed.skills == []
    assert parsed.projects[0].summary == ""
    assert parsed.projects[0].tech == []
    assert parsed.links.github == ""


@pytest.mark.asyncio
async def test_parse_resume_pdf_uses_multimodal_fallback_for_empty_text(monkeypatch):
    captured = {}

    async def fake_gen(model, prompt, schema_cls, system_instruction="", thinking_level="low"):
        captured["prompt"] = prompt
        return ResumeExtractedProfile(name="Scanned User", email="scan@test.edu")

    monkeypatch.setattr("app.services.resume_parser.gemini_service.generate_structured", fake_gen)

    raw_text, extracted = await parse_resume_pdf(b"%PDF-1.4 scanned-no-text")
    assert raw_text == ""
    assert extracted.name == "Scanned User"
    assert isinstance(captured["prompt"], list)
    assert captured["prompt"][1]["type"] == "document"
    assert captured["prompt"][1]["mime_type"] == "application/pdf"
