"""The page type of a page (table ``page_types``): what the page model said a page of a PDF or image file is –
Text, Plan, Foto, Leer or Unsicher – kept for good, with the model's raw text for text pages. Pages without a row
were not seen by the model (Word, ODF, mails, folders left out, pages still waiting): "nicht eingeordnet".
"""
from __future__ import annotations

import sqlite3

TYPES = ("Text", "Plan", "Foto", "Leer", "Unsicher")  # ai.seitenmodell.TYPES
WRITTEN = ("Text", "Unsicher")  # types whose raw text, if the model gave one, is the page's text
LOOP = "Schleife"
NONE = "ohne"  # the search filter's value for pages without a type
# how a page got its type (page_types.source)
MODEL, CAD, RENDER, BY_HAND = "modell", "cad", "render", "mensch"


def store(conn: sqlite3.Connection, doc_id: int, page: int, *, typ: str, kopf: str | None = None,
          sicherheit: float | None = None, schleife: bool = False, finish: str | None = None,
          source: str = MODEL, layer: bool = False, raw: str | None = None) -> None:
    """Record the type of one page (replaces what was known of it). No commit."""
    if typ not in TYPES:
        raise ValueError(f"unbekannter Seitentyp: {typ!r}")
    conn.execute(
        "INSERT OR REPLACE INTO page_types(doc_id, page, typ, kopf, sicherheit, schleife, finish, source, layer, raw) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (doc_id, page, typ, kopf, sicherheit, int(bool(schleife)), finish, source, int(bool(layer)), raw))


def clear(conn: sqlite3.Connection, doc_id: int) -> None:
    conn.execute("DELETE FROM page_types WHERE doc_id = ?", (doc_id,))


def known(conn: sqlite3.Connection, doc_id: int) -> dict[int, sqlite3.Row]:
    """Page number → row for the pages of a document that have a type."""
    return {r["page"]: r for r in conn.execute("SELECT * FROM page_types WHERE doc_id = ?", (doc_id,))}


# where the text of a page is from (page_types.quelle)
LAYER, FROM_MODEL, STAGE1, HUMAN = "ebene", "modell", "stufe1", "mensch"


def compose(stage1: dict[int, str], rows: dict, segments: dict | None = None) -> tuple[dict[int, str], dict]:
    """The text of every page of a document, from its text of the first stage (``stage1``: text layer, or the OCR
    layer of a scan), what the page model said (``rows``: page → row of page_types) and, for pages with a real
    text layer, their lines with their place (``segments``: page → [[x0, y0, x1, y1, text], …]).

    - A page with a real text layer keeps the layer's words whatever its type; on a text page they are put into
      the model's blocks (paragraphs, headings, columns, headers and footers: seitentext.compose_layer) – unless
      the layer is not what the page shows (it has less than half of the words the model read): then the model's
      text.
    - A scan page: Text → the model's text; Leer, said by the model → no text; Plan, Foto, Unsicher and pages
      without a type → the text of the first stage. A page the app found blank when it rendered it (``source``
      render) keeps what the first stage read: only the model's word empties a page.
    - Headers and footers that come back on the pages of the document stay once (seitentext.texts_of_blocks).

    Returns the texts and, per typed page, (where its text is from, coverage of the model's words by the layer)."""
    from .seitentext import MIN_COVERAGE, compose_layer, parse_blocks, texts_of_blocks

    out = dict(stage1)
    blocks: dict[int, list] = {}
    info: dict[int, tuple] = {}  # page → (where the text is from, coverage, the layer's text if it gave way)
    for n, r in rows.items():
        raw = (r["raw"] or "").strip()
        has_text = bool((stage1.get(n) or "").strip())
        if (r["text_hand"] or "").strip():  # corrected by a person: that is the page's text
            out[n] = r["text_hand"].strip()
            info[n] = (HUMAN, None, None)
        elif r["typ"] == "Leer" and r["source"] == BY_HAND:  # a person looked at the page: it has no text
            out[n] = ""
            info[n] = (HUMAN, None, None)
        elif r["layer"]:
            lines = (segments or {}).get(n)
            if r["typ"] in WRITTEN and lines:
                blocks[n], share, origin = compose_layer(lines, raw, schleife=bool(r["schleife"]), finish=r["finish"],
                                                         force=r["wahl"])
                # the layer's text beside the model's, for a person to compare (also after they chose)
                apart = share is not None and share < MIN_COVERAGE
                info[n] = (origin, share, stage1.get(n) if origin == FROM_MODEL or apart else None)
            else:
                info[n] = (LAYER if has_text else None, None, None)
        elif r["typ"] in WRITTEN and raw:
            blocks[n] = parse_blocks(raw)
            info[n] = (FROM_MODEL, None, None)
        elif r["typ"] == "Leer" and r["source"] == MODEL:
            out[n] = ""
            info[n] = (FROM_MODEL, None, None)
        else:
            info[n] = (STAGE1 if has_text else None, None, None)
    for n, text in texts_of_blocks(blocks).items():
        if text.strip():
            out[n] = text
        elif not rows[n]["layer"]:  # the model wrote nothing usable: the text of the first stage stands
            info[n] = (STAGE1 if (stage1.get(n) or "").strip() else None, None, None)
    return out, info


def final_texts(stage1: dict[int, str], rows: dict, segments: dict | None = None) -> dict[int, str]:
    """The texts of :func:`compose` alone."""
    return compose(stage1, rows, segments)[0]


def note_sources(conn: sqlite3.Connection, doc_id: int, info: dict) -> None:
    """Record where each page's text is from, how well the text layer agrees with the model, and the layer's
    text where it is not what the page shows (no commit)."""
    conn.executemany("UPDATE page_types SET quelle = ?, deckung = ?, ebene = ? WHERE doc_id = ? AND page = ?",
                     [(origin, share, layer_text, doc_id, n) for n, (origin, share, layer_text) in info.items()])


def counts(conn: sqlite3.Connection, doc_id: int) -> dict[str, int]:
    """Pages of a document per type, and under "Schleife" those the service cut a loop short on."""
    out = {typ: n for typ, n in conn.execute(
        "SELECT typ, COUNT(*) FROM page_types WHERE doc_id = ? GROUP BY typ", (doc_id,))}
    loops = conn.execute("SELECT COUNT(*) FROM page_types WHERE doc_id = ? AND schleife = 1", (doc_id,)).fetchone()[0]
    if loops:
        out[LOOP] = loops
    return out


_WORDS = {"Text": "Text", "Plan": "Plan", "Foto": "Foto", "Leer": "leer", "Unsicher": "unsicher", LOOP: LOOP}


def summary(counts: dict[str, int]) -> str:
    """"12 Text, 3 Plan, 1 Foto, 2 leer, 1 unsicher, 1 Schleife" – what is not there is left out."""
    return ", ".join(f"{counts[key]} {word}" for key, word in _WORDS.items() if counts.get(key))


def label(typ: str | None, *, kopf: str | None = None, schleife: bool = False) -> str | None:
    """What is shown beside a page number; None for a plain text page and for a page without a type."""
    if typ is None:
        return None
    if typ == "Unsicher":
        return f"Typ unsicher (vermutlich {kopf})" if kopf and kopf != "Unsicher" else "Typ unsicher"
    if schleife:
        return LOOP
    if typ == "Text":
        return None
    return _WORDS.get(typ, typ)


def _again(conn: sqlite3.Connection, doc_id: int) -> None:
    """The document is read again at the next pass: its pages' texts are made anew from what is stored (the model
    is not asked)."""
    conn.execute("UPDATE documents SET incomplete = 1, extract_profile = '', retry_after = NULL WHERE id = ?", (doc_id,))


def set_by_hand(conn: sqlite3.Connection, doc_id: int, page: int, typ: str) -> bool:
    """A person types a page the model saw (``source`` mensch; what the model said stays in ``typ_modell``, its
    guess and raw text stay too). False if the page has no type yet. No commit."""
    if typ not in TYPES:
        raise ValueError(f"unbekannter Seitentyp: {typ!r}")
    done = conn.execute(
        "UPDATE page_types SET typ_modell = CASE WHEN source = ? THEN typ_modell ELSE typ END, typ = ?, source = ?, "
        "geprueft = 1 WHERE doc_id = ? AND page = ?", (BY_HAND, typ, BY_HAND, doc_id, page)).rowcount
    if done:
        _again(conn, doc_id)
    return bool(done)


def choose_text(conn: sqlite3.Connection, doc_id: int, page: int, wahl: str) -> bool:
    """A person chose which text is the page's: the text layer's ("ebene") or the model's ("modell")."""
    if wahl not in (LAYER, FROM_MODEL):
        raise ValueError(f"unbekannte Wahl: {wahl!r}")
    done = conn.execute("UPDATE page_types SET wahl = ?, geprueft = 1 WHERE doc_id = ? AND page = ?",
                        (wahl, doc_id, page)).rowcount
    if done:
        _again(conn, doc_id)
    return bool(done)


def set_text(conn: sqlite3.Connection, doc_id: int, page: int, text: str) -> bool:
    """A person corrected the page's text (empty: the correction is taken back)."""
    done = conn.execute("UPDATE page_types SET text_hand = ?, geprueft = 1 WHERE doc_id = ? AND page = ?",
                        ((text or "").strip() or None, doc_id, page)).rowcount
    if done:
        _again(conn, doc_id)
    return bool(done)


def mark_checked(conn: sqlite3.Connection, doc_id: int, page: int) -> bool:
    """A person looked at the page and it is fine as it is."""
    return bool(conn.execute("UPDATE page_types SET geprueft = 1 WHERE doc_id = ? AND page = ?",
                             (doc_id, page)).rowcount)


# Pages a person may want to look at, by reason. Only "unsicher" needs a decision: such a page was not written
# out, it has no text of the model. The other two were handled (the model's text is used; the loop was cut short)
# and are listed for a check.
UNSURE, APART, LOOPED = "unsicher", "abweichung", "schleife"
REASONS = {
    UNSURE: "t.typ = 'Unsicher' AND t.source != 'mensch'",
    APART: "t.layer = 1 AND t.quelle = 'modell'",
    LOOPED: "t.schleife = 1",
}
REASON_TITLES = {UNSURE: "Modell unsicher", APART: "Textebene passt nicht zur Seite", LOOPED: "Schleife gekürzt"}
REVIEW_WHERE = "(t.geprueft = 0 AND (" + " OR ".join(f"({cond})" for cond in REASONS.values()) + "))"


def reason(row) -> str | None:
    """Why a page is listed (the first reason that holds)."""
    if row["typ"] == "Unsicher" and row["source"] != BY_HAND:
        return UNSURE
    if row["layer"] and row["quelle"] == FROM_MODEL:
        return APART
    return LOOPED if row["schleife"] else None


def hint(row) -> str | None:
    """Why a page is listed for a look, as shown beside it."""
    why = reason(row)
    if why == UNSURE:
        guess = f"vermutlich {row['kopf']}" if row["kopf"] and row["kopf"] != "Unsicher" else "ohne Vermutung"
        sure = f", Sicherheit {round(row['sicherheit'] * 100)} %" if row["sicherheit"] is not None else ""
        return f"Modell unsicher ({guess}{sure}) – nicht abgeschrieben, die Seite hat kein Suchtext vom Modell"
    if why == APART:
        share = row["deckung"]
        return ("Textebene passt nicht zur Seite"
                + (f" (nur {round(share * 100)} % der gelesenen Wörter stehen in ihr)" if share is not None else "")
                + " – der Text des Modells wird verwendet")
    if why == LOOPED:
        return "Schleife des Modells – der Text wurde an der Wiederholung gekürzt"
    return None


def review_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Pages to look at per reason (a page with two reasons counts under the first)."""
    done: list[str] = []
    out = {}
    for key, cond in REASONS.items():
        before = "".join(f" AND NOT ({c})" for c in done)
        out[key] = conn.execute(f"SELECT COUNT(*) FROM page_types t WHERE t.geprueft = 0 AND ({cond}){before}").fetchone()[0]
        done.append(cond)
    return out


def _review_where(grund: str | None) -> str:
    if grund is None:
        return REVIEW_WHERE
    keys = list(REASONS)
    before = "".join(f" AND NOT ({REASONS[k]})" for k in keys[:keys.index(grund)])
    return f"(t.geprueft = 0 AND ({REASONS[grund]}){before})"


def to_review(conn: sqlite3.Connection, grund: str | None = None, limit: int = 100, offset: int = 0, *,
              doc_id: int | None = None, after: tuple[int, int] | None = None) -> list[dict]:
    """Pages to look at, with their document, in the order of documents and pages: of one reason or all, of one
    document or all, ``after`` (document id, page): only those behind that page."""
    where, args = _review_where(grund), []
    if doc_id is not None:
        where += " AND t.doc_id = ?"
        args.append(doc_id)
    if after is not None:
        where += " AND (t.doc_id, t.page) > (?, ?)"
        args += list(after)
    rows = conn.execute(
        "SELECT t.*, d.filename, d.rel_path, d.project, d.ext, d.pages FROM page_types t "
        f"JOIN documents d ON d.id = t.doc_id WHERE {where} ORDER BY t.doc_id, t.page LIMIT ? OFFSET ?",
        (*args, limit, offset)).fetchall()
    return [dict(r) | {"label": label(r["typ"], kopf=r["kopf"], schleife=bool(r["schleife"])) or r["typ"],
                       "hint": hint(r), "grund": reason(r)} for r in rows]


def position(conn: sqlite3.Connection, grund: str, doc_id: int, page: int) -> tuple[int, int]:
    """(which one of how many) a page is among those to look at for a reason."""
    where = _review_where(grund)
    total = conn.execute(f"SELECT COUNT(*) FROM page_types t WHERE {where}").fetchone()[0]
    before = conn.execute(f"SELECT COUNT(*) FROM page_types t WHERE {where} AND (t.doc_id, t.page) < (?, ?)",
                          (doc_id, page)).fetchone()[0]
    return before + 1, total


def totals(conn: sqlite3.Connection) -> dict[str, int]:
    """Pages of the whole index per type; "Schleife", "Abweichung" (text layer not what the page shows), "Mensch"
    (typed by hand) and "Ansehen" (pages to look at) beside them."""
    out = {typ: n for typ, n in conn.execute("SELECT typ, COUNT(*) FROM page_types GROUP BY typ")}
    one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    out[LOOP] = one("SELECT COUNT(*) FROM page_types WHERE schleife = 1")
    out["Abweichung"] = one("SELECT COUNT(*) FROM page_types WHERE layer = 1 AND quelle = 'modell'")
    out["Mensch"] = one("SELECT COUNT(*) FROM page_types WHERE source = 'mensch'")
    out["Ansehen"] = one(f"SELECT COUNT(*) FROM page_types t WHERE {REVIEW_WHERE}")
    return out
