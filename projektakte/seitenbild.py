"""The image of one page of a document as the page model gets it: a PDF page rendered by PDFium at VISION_DPI
(pdfseiten.render, in an extraction worker where the settings ask for one – the files are untrusted), an image
file scaled into the model's bound (:func:`fit`) – both at most 1664 × 2048. For looking at pages by hand (web: /dokumente/{id}/seite/{n}.jpg) and for the training data
(training.py)."""
from __future__ import annotations

import threading
from pathlib import Path

from . import extract, extract_worker, pdfseiten

_lock = threading.Lock()  # PDFium is not thread-safe: one render at a time in this process


MAX_DECODE_PIXELS = 200_000_000  # an image file with more pixels is not decoded here (it goes on as it is)
_FORMATS = {"image/jpeg": ("JPEG", {"quality": 90}), "image/tiff": ("TIFF", {"compression": "tiff_lzw"}),
            "image/webp": ("WEBP", {"quality": 90})}


def fit(mime: str, data: bytes, bound: tuple[int, int] = pdfseiten.MODEL_MAX_SIZE) -> tuple[str, bytes]:
    """An image file as the model gets it: scaled down into ``bound`` (pdfseiten.MODEL_MAX_SIZE: at most 1664 wide
    and 2048 high), its aspect ratio kept – never distorted, never turned (also not by an EXIF orientation: the
    pixels as they are stored), never enlarged. An image that fits is returned byte for byte; a scaled one keeps
    its format (JPEG, TIFF, WebP; anything else becomes PNG). An image that cannot be read, or is too large to
    decode here, is returned as it is."""
    import io

    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            size = pdfseiten.fitted_size(width, height, bound)
            if size == (width, height) or width * height > MAX_DECODE_PIXELS:
                return mime, data
            if img.format == "JPEG":
                img.draft("RGB" if img.mode != "L" else "L", size)  # decoded at a reduced scale right away
            small = pdfseiten.scaled(img, bound) if img.size != size else img.copy()
            if small.size != size:  # (draft gave another intermediate size)
                small = small.resize(size, Image.Resampling.LANCZOS)
            if small.mode not in ("RGB", "L"):
                small = small.convert("RGB")
        out = io.BytesIO()
        fmt, options = _FORMATS.get(mime, ("PNG", {"optimize": True}))
        small.save(out, fmt, **options)
        return (mime if mime in _FORMATS else "image/png"), out.getvalue()
    except Exception:  # noqa: BLE001 – not an image Pillow reads: as it is (the service answers 400)
        return mime, data


class NoPageImage(LookupError):
    """There is no image of this page (no such page, file gone, not renderable, a blank page)."""


def page_image(path: Path, filename: str, page: int, *, worker=None) -> tuple[str, bytes]:
    """(mime type, bytes) of page ``page`` of the file at ``path``. ``worker``: an extract_worker.ExtractWorker to
    render in (None: in this process). Raises NoPageImage."""
    ext = Path(filename).suffix.lower()
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise NoPageImage(f"Datei nicht lesbar ({exc})") from None
    if ext in extract.IMAGE_EXT:
        if page != 1:
            raise NoPageImage("Eine Bilddatei hat nur eine Seite")
        return fit(extract.IMAGE_EXT[ext], data)
    if ext != ".pdf":
        raise NoPageImage("Kein Seitenbild für dieses Format")
    with _lock:
        pages = extract_worker.page_images(filename, data, [page], extract.page_images, worker=worker, skip_cad=False)
    if not pages or not pages[0].images:
        raise NoPageImage((pages[0].problem if pages else None) or "Seite nicht darstellbar")
    mime, image = pages[0].images[0]
    return mime, image
