import io
import re
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


class ExtractionError(RuntimeError):
    pass


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def is_supported(filename: str) -> bool:
    return Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(
            f"Unsupported file type '{suffix or 'unknown'}'. Supported: PDF, DOCX, TXT, MD."
        )

    try:
        if suffix == ".pdf":
            text = _extract_pdf(data)
        elif suffix == ".docx":
            text = _extract_docx(data)
        else:
            text = _decode_text(data)
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface a clean message to the API
        raise ExtractionError(f"Could not read '{filename}': {exc}") from exc

    normalized = _normalize(text)
    if len(normalized) < 20:
        raise ExtractionError(
            "No extractable text was found. Scanned PDFs must be OCR-processed before upload."
        )
    return normalized


def _extract_pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages)


def _extract_docx(data: bytes) -> str:
    document = DocxDocument(io.BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()
