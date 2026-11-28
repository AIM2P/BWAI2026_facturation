"""Extraction de texte PDF (PyMuPDF) + validation de fichier."""
import hashlib

MAX_BYTES = 10 * 1024 * 1024


class PdfError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_pdf_bytes(data: bytes) -> None:
    if not data:
        raise PdfError("Fichier vide.")
    if len(data) > MAX_BYTES:
        raise PdfError("Fichier trop volumineux (max 10 Mo).")
    if not data.startswith(b"%PDF"):
        raise PdfError("Ce fichier n'est pas un PDF valide.")


def extract_pages(data: bytes) -> list[str]:
    """Retourne le texte de chaque page. Lève PdfError si aucun texte (PDF scanné)."""
    import pymupdf  # PyMuPDF
    validate_pdf_bytes(data)
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise PdfError(f"PDF illisible : {exc}") from exc
    pages = [p.get_text() for p in doc]
    if not any(t.strip() for t in pages):
        raise PdfError("PDF scanné non pris en charge dans le MVP (aucun texte extractible).")
    return pages
