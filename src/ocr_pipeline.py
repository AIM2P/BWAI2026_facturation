"""OCR local OPTIONNEL (RapidOCR, Apache-2.0). Import différé : l'app fonctionne sans.

Prérequis : `pip install rapidocr-onnxruntime` (Python < 3.13 selon la synthèse Gemini ;
non installable sur 3.14 à la date de rédaction -> utiliser un venv 3.11/3.12 pour l'OCR).
"""
import io

_engine = None


class OcrUnavailable(Exception):
    pass


def ocr_available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def ocr_image_bytes(data: bytes) -> dict:
    global _engine
    try:
        from rapidocr_onnxruntime import RapidOCR
        import numpy as np
        from PIL import Image
    except Exception as exc:  # noqa: BLE001
        raise OcrUnavailable("OCR non installé (rapidocr-onnxruntime, Pillow, numpy).") from exc
    if _engine is None:
        _engine = RapidOCR()
    img = np.array(Image.open(io.BytesIO(data)).convert("RGB"))
    result, _ = _engine(img)
    lines, scores = [], []
    for item in result or []:
        if len(item) >= 3 and str(item[1]).strip():
            lines.append(str(item[1]).strip())
            scores.append(float(item[2]))
    return {"raw_text": "\n".join(lines),
            "avg_confidence": round(sum(scores) / len(scores), 4) if scores else 0.0}


def ocr_scanned_pdf(data: bytes) -> dict:
    """Rend chaque page en image (PyMuPDF) puis OCR."""
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    texts, confs = [], []
    for page in doc:
        r = ocr_image_bytes(page.get_pixmap(dpi=200).tobytes("png"))
        texts.append(r["raw_text"]); confs.append(r["avg_confidence"])
    return {"pages": texts, "avg_confidence": round(sum(confs) / len(confs), 4) if confs else 0.0}
