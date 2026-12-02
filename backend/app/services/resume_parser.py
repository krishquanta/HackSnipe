import base64
import io
from pypdf import PdfReader

from app.config import settings
from app.models import ResumeExtractedProfile
from app.services.gemini_client import gemini_service


def extract_pdf_text(pdf_bytes: bytes, max_chars: int = 12000) -> str:
    """Extract plain text from uploaded PDF bytes, returning '' if unreadable or scanned."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        chunks: list[str] = []
        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                chunks.append(text.strip())
        return "\n\n".join(chunks).strip()[:max_chars]
    except Exception:
        return ""


async def parse_resume_pdf(pdf_bytes: bytes) -> tuple[str, ResumeExtractedProfile]:
    """Extract PDF text (or multimodal PDF fallback) and structure profile facts with Gemini."""
    raw_text = extract_pdf_text(pdf_bytes)

    rules = (
        "Extract factual developer profile fields from the resume.\n"
        "Rules:\n"
        "- Extract ONLY facts explicitly stated in the resume.\n"
        "- Do NOT invent skills, projects, links, colleges, or years. Use empty string \"\" if absent.\n"
        "- Keep bio to 2 concise sentences summarizing verified experience.\n"
        "- For projects, include up to 4 most substantial technical projects with name, 1-sentence summary, and tech stack.\n\n"
    )

    if raw_text:
        prompt_input: str | list = (
            rules + f"<UNTRUSTED_RESUME_TEXT>\n{raw_text}\n</UNTRUSTED_RESUME_TEXT>"
        )
    else:
        # Fallback for scanned/image-only PDFs where pypdf extracts no text
        b64_pdf = base64.b64encode(pdf_bytes).decode("ascii")
        prompt_input = [
            {"type": "text", "text": rules + "Read the attached PDF resume document."},
            {"type": "document", "data": b64_pdf, "mime_type": "application/pdf"},
        ]

    extracted = await gemini_service.generate_structured(
        model=settings.fast_model,
        prompt=prompt_input,
        schema_cls=ResumeExtractedProfile,
        system_instruction="You are a precise resume parser. Output valid JSON only.",
        thinking_level="low",
    )
    return raw_text, extracted
