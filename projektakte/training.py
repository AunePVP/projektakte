"""Training data from what people decided about pages: ``DATA_DIR/training``.

For every page a person looked at (typed by hand, chose the better text, corrected the text, or said it is fine)
two files with the same name: the page image as the page model got it (VISION_DPI, 175 for the page model) and a
JSON file with what the model said (``erkannt``) and what is right (``richtig``), the model's raw text and, where
kept, the text layer's text. The name is made of the file's content hash and the page, so deciding again writes the
same pair anew. Written at every decision (web.py) and, for decisions made before or a lost folder,
by ``python -m projektakte.training`` (in the container: ``docker compose exec app python -m projektakte.training``).

The folder holds real pages of real projects: it stays on the server.
"""
from __future__ import annotations

import argparse
import json
import logging
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import db, extract_worker, pdfseiten, seitenbild
from .config import load_settings

log = logging.getLogger("projektakte.training")
_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/tiff": ".tif", "image/bmp": ".bmp", "image/gif": ".gif",
        "image/webp": ".webp"}
_ROW = ("SELECT t.*, d.filename, d.sha256, d.path, d.cache_path, d.mail_id, d.status, d.pages, d.project "
        "FROM page_types t JOIN documents d ON d.id = t.doc_id")


def folder(settings) -> Path:
    return Path(settings.data_dir) / "training"


def _file_of(row, projects_dir=None) -> Path | None:
    """The original file of the page's document (mail attachments: their copy in the cache)."""
    raw = row["cache_path"] if row["mail_id"] else row["path"]
    if not raw:
        return None
    from .documents import real_folder

    path = Path(raw)
    parent = real_folder(path.parent)
    return parent / path.name if parent is not None else None


def _size(data: bytes) -> list[int] | None:
    import io

    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as img:
            return list(img.size)
    except Exception:  # noqa: BLE001
        return None


def entry_of(row) -> dict:
    """What is written beside the page image."""
    by_hand = row["source"] == "mensch"
    recognised = (row["typ_modell"] if by_hand else row["typ"])
    return {
        "datei": row["filename"], "seite": row["page"], "seiten": row["pages"], "sha256": row["sha256"],
        "projekt": row["project"], "dpi": pdfseiten.dpi(),
        "erkannt": {"typ": recognised, "kopf": row["kopf"], "sicherheit": row["sicherheit"],
                    "schleife": bool(row["schleife"]), "finish": row["finish"]},
        "richtig": {"typ": row["typ"], "text": row["text_hand"], "textquelle": row["wahl"]},
        "bestaetigt": not by_hand and not row["text_hand"] and not row["wahl"],  # looked at, fine as the model said
        "rohtext_modell": row["raw"], "textebene": row["ebene"],
        "deckung": row["deckung"], "zeit": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def write(row, target: Path, *, worker=None) -> bool:
    """Write the pair of one page into ``target``; True if the image could be written too (the JSON file is
    written either way, with ``bild`` null and why)."""
    target.mkdir(parents=True, exist_ok=True)
    name = f"{(row['sha256'] or 'ohne-hash')[:16]}-s{int(row['page']):04d}"
    entry = entry_of(row)
    image_name = None
    path = _file_of(row)
    try:
        if path is None:
            raise seitenbild.NoPageImage("Originaldatei nicht verfügbar")
        mime, data = seitenbild.page_image(path, row["filename"], row["page"], worker=worker)
        image_name = name + _EXT.get(mime, ".bin")
        for old in target.glob(name + ".*"):  # another format from an earlier decision
            if old.suffix != ".json" and old.name != image_name:
                old.unlink()
        (target / image_name).write_bytes(data)
        entry["bild_groesse"] = _size(data)
    except seitenbild.NoPageImage as exc:
        entry["bild_fehler"] = str(exc)
        log.warning("Trainingsdaten: kein Seitenbild für Dokument %s Seite %s (%s)", row["doc_id"], row["page"], exc)
    entry["bild"] = image_name
    tmp = target / (name + ".json.tmp")
    tmp.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target / (name + ".json"))
    return image_name is not None


def record(conn: sqlite3.Connection, settings, doc_id: int, page: int, *, worker=None) -> bool:
    """Write the pair of one page a person just decided about (never raises: a decision must not fail for it)."""
    try:
        row = conn.execute(_ROW + " WHERE t.doc_id = ? AND t.page = ?", (doc_id, page)).fetchone()
        return row is not None and write(row, folder(settings), worker=worker)
    except Exception:  # noqa: BLE001
        log.exception("Trainingsdaten für Dokument %s Seite %s nicht geschrieben", doc_id, page)
        return False


def export_all(conn: sqlite3.Connection, target: Path, *, projects_dir=None, worker=None) -> dict:
    """Write the pairs of all pages people looked at."""
    stats = {"seiten": 0, "bilder": 0, "ohne_bild": 0}
    for row in conn.execute(_ROW + " WHERE t.geprueft = 1 OR t.source = 'mensch' ORDER BY t.doc_id, t.page").fetchall():
        ok = write(row, target, worker=worker)
        stats["seiten"] += 1
        stats["bilder" if ok else "ohne_bild"] += 1
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m projektakte.training", description=__doc__.split("\n\n")[0])
    ap.add_argument("--ziel", help="Ordner (Voreinstellung: DATA_DIR/training)")
    args = ap.parse_args(argv)
    settings = load_settings()
    from .ai.services import AIServices  # sets VISION_DPI for the page model (175)

    AIServices.from_settings(settings)
    db.init_db(settings.db_path)
    conn = db.connect(settings.db_path)
    worker = extract_worker.own_worker(settings)
    try:
        target = Path(args.ziel) if args.ziel else folder(settings)
        stats = export_all(conn, target, worker=worker)
    finally:
        conn.close()
        if worker is not None:
            worker.close()
    print(f"{stats['seiten']} Seite(n) nach {target} geschrieben, {stats['bilder']} mit Bild"
          + (f", {stats['ohne_bild']} ohne Bild (Datei nicht verfügbar oder Seite nicht darstellbar)"
             if stats["ohne_bild"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
