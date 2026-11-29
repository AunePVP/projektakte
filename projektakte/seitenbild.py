"""The image of one page of a document as the page model gets it: a PDF page rendered by PDFium at VISION_DPI
(pdfseiten.render, in an extraction worker where the settings ask for one – the files are untrusted), an image
file as it is. For looking at pages by hand (web: /dokumente/{id}/seite/{n}.jpg) and for the training data
(training.py)."""
from __future__ import annotations

import threading
from pathlib import Path

from . import extract, extract_worker

_lock = threading.Lock()  # PDFium is not thread-safe: one render at a time in this process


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
        return extract.IMAGE_EXT[ext], data
    if ext != ".pdf":
        raise NoPageImage("Kein Seitenbild für dieses Format")
    with _lock:
        pages = extract_worker.page_images(filename, data, [page], extract.page_images, worker=worker, skip_cad=False)
    if not pages or not pages[0].images:
        raise NoPageImage((pages[0].problem if pages else None) or "Seite nicht darstellbar")
    mime, image = pages[0].images[0]
    return mime, image
