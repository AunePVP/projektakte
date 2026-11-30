"""Looking at pages by hand: why a page is listed, the page itself, what the text layer says and what the model
read, and what a person can do about it – type the page, choose the better text, correct it, or say it is fine."""
from __future__ import annotations

import io

import pytest
from PIL import Image

from projektakte import db, pdfseiten, seitentypen
from projektakte.ai.seitenmodell import reading_from

from .pdfbau import Pdf, line, scan_image
from .seitenhilfe import docs as _docs
from .seitenhilfe import setup_index as _setup
from .seitenhilfe import stage1 as _stage1
from .seitenhilfe import text_of as _text
from .test_seitenmodell_ablauf import Stub, block, plain_scan, reading, run
from .test_seitenmodell_client import answer, kmw
from .test_seitenmodell_stufe1 import Big

HIDDEN = "Verborgener Text einer alten Fassung ohne jeden Bezug zum Inhalt der Seite."
SEEN = "Die Baugenehmigung wird mit folgenden Auflagen zum Brandschutz und zur Rauchableitung erteilt."


def hidden_text_pdf() -> bytes:
    """A page whose text layer is not what the page shows (hidden text; the page shows something else)."""
    return Pdf().page(line(60, 700, HIDDEN, mode=3), line(60, 600, "X")).build()


# -- reading ----------------------------------------------------------------------------------------------------
def test_ocr_layer_makes_a_scan_also_with_a_small_image():
    """All text invisible over an image: an OCR layer – also when the image is small or of low resolution."""
    small = scan_image((600, 800), "Fax")
    data = Pdf().page(line(60, 700, "Dies ist die OCR-Ebene eines alten Faxes mit wenig Auflösung.", mode=3),
                      image=(small, (600, 800), (100, 200, 300, 400))).build()
    assert pdfseiten.read(data).pages[0].scan is True
    visible = Pdf().page(line(60, 700, "Sichtbarer Text eines digitalen Berichts mit einem kleinen Bild daneben."),
                         image=(small, (600, 800), (100, 200, 300, 400))).build()
    assert pdfseiten.read(visible).pages[0].scan is False
    assert pdfseiten.read(hidden_text_pdf()).pages[0].scan is False  # no image: not a scan (the comparison decides)


def test_raw_text_of_an_unsure_page_is_kept_if_the_service_sends_it():
    r = reading_from(answer("TYP: Unsicher\n" + block("Abschrift trotz Unsicherheit."), kmw("Unsicher", kopf="Text")))
    assert (r.typ, r.kopf) == ("Unsicher", "Text") and "Abschrift trotz Unsicherheit." in r.raw
    assert reading_from(answer("TYP: Plan\nirgendwas", kmw("Plan"))).raw == ""


def test_unsure_page_with_text_from_the_service_is_searchable(tmp_path):
    conn, root = _setup(tmp_path, {"Scan.pdf": plain_scan()})
    _stage1(conn, root, Big())
    run(conn, root, Stub(reading("Unsicher", kopf="Text", raw=block("Abschrift trotz Unsicherheit."))))
    assert _text(conn, "Scan.pdf") == "Abschrift trotz Unsicherheit."


# -- what a person decides ---------------------------------------------------------------------------------------
@pytest.fixture()
def flagged(tmp_path):
    """Bescheid.pdf: the text layer is not what the page shows (the model's text is used). Scan.pdf: page 1 the
    model was unsure of, page 2 a loop cut short."""
    conn, root = _setup(tmp_path, {"Bescheid.pdf": hidden_text_pdf(), "Scan.pdf": plain_scan(2)},
                        mtimes={"Bescheid.pdf": 1_700_000_000, "Scan.pdf": 1_600_000_000})
    _stage1(conn, root, Big())
    run(conn, root, Stub(reading(raw=block(SEEN)), reading("Unsicher", kopf="Plan", sicherheit=0.4),
                         reading(raw=block("Zeile A Zeile A"), schleife=True)))
    yield conn, root
    conn.close()


def test_the_text_layer_of_a_flagged_page_is_kept_for_comparison(flagged):
    conn, _root = flagged
    row = seitentypen.known(conn, _docs(conn)["Bescheid.pdf"]["id"])[1]
    assert row["quelle"] == "modell" and row["ebene"] == HIDDEN + "\nX"
    assert seitentypen.known(conn, _docs(conn)["Scan.pdf"]["id"])[1]["ebene"] is None


def test_review_groups_say_why(flagged):
    conn, _root = flagged
    assert seitentypen.review_counts(conn) == {"unsicher": 1, "abweichung": 1, "schleife": 1}
    assert [r["filename"] for r in seitentypen.to_review(conn, "abweichung")] == ["Bescheid.pdf"]
    item = seitentypen.to_review(conn, "unsicher")[0]
    assert (item["filename"], item["page"], item["grund"]) == ("Scan.pdf", 1, "unsicher")


def test_choosing_the_text_layer(flagged):
    conn, root = flagged
    doc = _docs(conn)["Bescheid.pdf"]
    assert seitentypen.choose_text(conn, doc["id"], 1, "ebene") is True
    conn.commit()
    assert seitentypen.review_counts(conn)["abweichung"] == 0  # looked at: off the list
    _stage1(conn, root, Big())  # read again, without the model
    assert HIDDEN in _text(conn, "Bescheid.pdf") and "Auflagen zum Brandschutz" not in _text(conn, "Bescheid.pdf")
    row = seitentypen.known(conn, doc["id"])[1]
    assert (row["quelle"], row["wahl"], row["geprueft"]) == ("ebene", "ebene", 1)
    assert _docs(conn)["Bescheid.pdf"]["vision_pending"] == 0


def test_confirming_the_models_text(flagged):
    conn, root = flagged
    doc = _docs(conn)["Bescheid.pdf"]
    seitentypen.choose_text(conn, doc["id"], 1, "modell")
    conn.commit()
    _stage1(conn, root, Big())
    assert "Auflagen zum Brandschutz" in _text(conn, "Bescheid.pdf")
    assert seitentypen.review_counts(conn)["abweichung"] == 0


def test_correcting_the_text_by_hand(flagged):
    conn, root = flagged
    doc = _docs(conn)["Scan.pdf"]
    seitentypen.set_text(conn, doc["id"], 2, "Zeile A, von Hand berichtigt.")
    conn.commit()
    _stage1(conn, root, Big())
    assert "Zeile A, von Hand berichtigt." in _text(conn, "Scan.pdf")
    row = seitentypen.known(conn, doc["id"])[2]
    assert (row["quelle"], row["geprueft"]) == ("mensch", 1)
    assert seitentypen.review_counts(conn)["schleife"] == 0
    # taking the correction back: the model's text again
    seitentypen.set_text(conn, doc["id"], 2, "")
    conn.commit()
    _stage1(conn, root, Big())
    assert "Zeile A Zeile A" in _text(conn, "Scan.pdf")


def test_saying_a_page_is_fine(flagged):
    conn, _root = flagged
    doc = _docs(conn)["Scan.pdf"]
    assert seitentypen.mark_checked(conn, doc["id"], 2) is True
    assert seitentypen.review_counts(conn) == {"unsicher": 1, "abweichung": 1, "schleife": 0}
    assert seitentypen.mark_checked(conn, doc["id"], 99) is False


# -- pages ------------------------------------------------------------------------------------------------------
@pytest.fixture()
def client(flagged, tmp_path):
    from fastapi.testclient import TestClient

    from projektakte.config import load_settings
    from projektakte.main import create_app

    conn, root = flagged
    conn.commit()
    s = load_settings({"DATA_DIR": str(tmp_path / "data"), "APP_ENV": "test", "AUTH_DISABLED": "1",
                       "PROJECTS_DIR": str(root), "LLM_URL": "http://127.0.0.1:9/v1",
                       "EMBED_URL": "http://127.0.0.1:9", "RERANK_URL": "http://127.0.0.1:9/rerank"})
    s.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn.execute("VACUUM INTO ?", (str(s.db_path),))
    return TestClient(create_app(s, background=False))


def _ids(client) -> dict:
    with db.session(client.app.state.settings.db_path) as c:
        return {r["filename"]: r["id"] for r in c.execute("SELECT id, filename FROM documents")}


def test_overview_explains_the_numbers(client):
    html = client.get("/seiten").text
    assert "Modell unsicher" in html and "Textebene passt nicht zur Seite" in html and "Schleife gekürzt" in html
    assert 'href="/seiten/pruefen?grund=unsicher"' in html and 'href="/seiten/pruefen?grund=abweichung"' in html
    assert "kein Suchtext" in html  # what "unsicher" means for the search


def test_review_page_shows_the_page_both_texts_and_the_choices(client):
    doc = _ids(client)["Bescheid.pdf"]
    html = client.get("/seiten/pruefen?grund=abweichung").text
    assert f'src="/dokumente/{doc}/seite/1.jpg"' in html  # the page as the model saw it
    assert "Verborgener Text einer alten Fassung" in html and "Auflagen zum Brandschutz" in html
    assert "Textebene (aus der Datei)" in html and "Modell (vom Seitenbild gelesen)" in html
    assert f'action="/dokumente/{doc}/seiten/1/wahl"' in html and f'action="/dokumente/{doc}/seiten/1/text"' in html
    assert "1 von 1" in html


def test_review_page_for_an_unsure_page_offers_the_types(client):
    doc = _ids(client)["Scan.pdf"]
    html = client.get("/seiten/pruefen?grund=unsicher").text
    assert f'src="/dokumente/{doc}/seite/1.jpg"' in html and "vermutlich Plan" in html and "40 %" in html
    assert f'action="/dokumente/{doc}/seiten/1/typ"' in html
    for typ in ("Text", "Plan", "Foto", "Leer"):
        assert f'name="typ" value="{typ}"' in html


def test_actions_lead_to_the_next_page_and_take_the_page_off_the_list(client):
    ids = _ids(client)
    r = client.post(f"/dokumente/{ids['Bescheid.pdf']}/seiten/1/wahl", data={"wahl": "ebene", "grund": "abweichung"},
                    follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/seiten/pruefen?grund=abweichung")
    assert "Keine Seiten" in client.get("/seiten/pruefen?grund=abweichung").text
    r = client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/2/text", data={"text": "Berichtigt.", "grund": "schleife"},
                    follow_redirects=False)
    assert r.status_code == 303
    r = client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/1/typ", data={"typ": "Plan", "grund": "unsicher"},
                    follow_redirects=False)
    assert r.headers["location"].startswith("/seiten/pruefen?grund=unsicher")
    with db.session(client.app.state.settings.db_path) as c:
        assert seitentypen.review_counts(c) == {"unsicher": 0, "abweichung": 0, "schleife": 0}
    assert client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/1/wahl", data={"wahl": "quatsch"}).status_code == 422


def test_skipping_goes_on_without_deciding(client):
    ids = _ids(client)
    html = client.get(f"/seiten/pruefen?grund=unsicher&nach={ids['Scan.pdf']}-1").text
    assert "Keine weiteren Seiten" in html
    with db.session(client.app.state.settings.db_path) as c:
        assert seitentypen.review_counts(c)["unsicher"] == 1


def test_page_image_is_the_rendered_page(client):
    ids = _ids(client)
    r = client.get(f"/dokumente/{ids['Scan.pdf']}/seite/2.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(r.content)).size[0] > 800
    assert client.get(f"/dokumente/{ids['Scan.pdf']}/seite/99.jpg").status_code == 404
    assert client.get("/dokumente/9999/seite/1.jpg").status_code == 404


# -- training data: what a person decided, with the page image ----------------------------------------------------
import json  # noqa: E402

from projektakte import training  # noqa: E402


def _training(client) -> tuple[dict, list]:
    folder = client.app.state.settings.data_dir / "training"
    entries = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}
    return entries, sorted(p.name for p in folder.iterdir())


def test_typing_a_page_by_hand_writes_training_data(client):
    ids = _ids(client)
    client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/1/typ", data={"typ": "Plan", "grund": "unsicher"})
    entries, names = _training(client)
    assert len(entries) == 1 and len(names) == 2  # the page image and what was decided
    entry = next(iter(entries.values()))
    assert entry["erkannt"] == {"typ": "Unsicher", "kopf": "Plan", "sicherheit": 0.4, "schleife": False,
                                "finish": "stop"}
    assert entry["richtig"]["typ"] == "Plan" and entry["richtig"]["text"] is None
    assert entry["seite"] == 1 and entry["datei"] == "Scan.pdf" and entry["dpi"] == pdfseiten.dpi()
    folder = client.app.state.settings.data_dir / "training"
    with Image.open(folder / entry["bild"]) as img:
        assert img.size[0] == round(595 * pdfseiten.dpi() / 72) or img.size[0] == int(595 * pdfseiten.dpi() / 72)
    # deciding again writes the same pair anew, not a second one
    client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/1/typ", data={"typ": "Foto"})
    entries, names = _training(client)
    assert len(names) == 2 and next(iter(entries.values()))["richtig"]["typ"] == "Foto"
    assert next(iter(entries.values()))["erkannt"]["typ"] == "Unsicher"  # what the model said stays


def test_text_decisions_write_training_data(client):
    ids = _ids(client)
    client.post(f"/dokumente/{ids['Bescheid.pdf']}/seiten/1/wahl", data={"wahl": "ebene"})
    client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/2/text", data={"text": "Zeile A, berichtigt."})
    client.post(f"/dokumente/{ids['Scan.pdf']}/seiten/1/ok", data={"grund": "unsicher"})
    entries, names = _training(client)
    assert len(entries) == 3 and len(names) == 6
    by_file = {(e["datei"], e["seite"]): e for e in entries.values()}
    chosen = by_file[("Bescheid.pdf", 1)]
    assert chosen["richtig"]["textquelle"] == "ebene" and chosen["textebene"].startswith("Verborgener Text")
    assert "Auflagen zum Brandschutz" in chosen["rohtext_modell"]
    corrected = by_file[("Scan.pdf", 2)]
    assert corrected["richtig"]["text"] == "Zeile A, berichtigt." and corrected["erkannt"]["schleife"] is True
    fine = by_file[("Scan.pdf", 1)]
    assert fine["richtig"]["typ"] == "Unsicher" and fine["bestaetigt"] is True


def test_training_export_for_decisions_made_before(flagged, tmp_path, capsys):
    """Decisions made before this folder existed (or a lost folder): written anew from the database."""
    conn, root = flagged
    doc = _docs(conn)["Scan.pdf"]
    seitentypen.set_by_hand(conn, doc["id"], 1, "Leer")
    conn.commit()
    target = tmp_path / "ausgabe"
    stats = training.export_all(conn, target, projects_dir=root)
    assert stats == {"seiten": 1, "bilder": 1, "ohne_bild": 0}
    entry = json.loads(next(target.glob("*.json")).read_text(encoding="utf-8"))
    assert (entry["erkannt"]["typ"], entry["richtig"]["typ"]) == ("Unsicher", "Leer")
    assert (target / entry["bild"]).is_file()


# -- found on the server ------------------------------------------------------------------------------------------
def test_stylesheet_address_changes_with_its_content(client):
    """A browser kept the stylesheet of the version before: the review page came without its layout. The address
    carries the content's hash, so a new version is always fetched."""
    import hashlib
    import re
    from pathlib import Path

    import projektakte

    css = Path(projektakte.__file__).parent / "static" / "app.css"
    digest = hashlib.sha256(css.read_bytes()).hexdigest()[:12]
    html = client.get("/seiten").text
    assert f'href="/static/app.css?v={digest}"' in html
    assert client.get(re.search(r'href="(/static/app\.css\?v=[0-9a-f]+)"', html).group(1)).status_code == 200


def test_every_group_lets_the_type_be_corrected(client):
    """A photo the model took for text (and looped on): the type can be set right from any group."""
    doc = _ids(client)["Scan.pdf"]
    html = client.get("/seiten/pruefen?grund=schleife").text
    assert f'action="/dokumente/{doc}/seiten/2/typ"' in html and 'name="typ" value="Foto"' in html
    assert "Das Modell sagt: Text" in html
    r = client.post(f"/dokumente/{doc}/seiten/2/typ", data={"typ": "Foto", "grund": "schleife"}, follow_redirects=False)
    assert r.status_code == 303
    with db.session(client.app.state.settings.db_path) as c:
        row = c.execute("SELECT typ, typ_modell, source FROM page_types WHERE doc_id = ? AND page = 2", (doc,)).fetchone()
        assert tuple(row) == ("Foto", "Text", "mensch")
        assert seitentypen.review_counts(c)["schleife"] == 0


def test_a_photo_typed_by_hand_loses_the_models_text(flagged):
    conn, root = flagged
    doc = _docs(conn)["Scan.pdf"]
    conn.execute("UPDATE page_texts SET text = '' WHERE doc_id = ?", (doc["id"],))
    assert "Zeile A" in _text(conn, "Scan.pdf")
    seitentypen.set_by_hand(conn, doc["id"], 2, "Foto")
    conn.commit()
    _stage1(conn, root, Big())
    assert "Zeile A" not in _text(conn, "Scan.pdf")


def test_page_images_are_not_kept_by_the_browser(client):
    ids = _ids(client)
    assert client.get(f"/dokumente/{ids['Scan.pdf']}/seite/1.jpg").headers["cache-control"] == "no-store"


# -- the size of what the model gets ------------------------------------------------------------------------------
from projektakte import seitenbild  # noqa: E402


def photo(size=(3024, 4032)) -> bytes:
    out = io.BytesIO()
    img = Image.new("RGB", size, (200, 190, 180))
    img.paste((40, 90, 60), (size[0] // 10, size[1] // 3, size[0] // 2, size[1] // 2))
    img.save(out, "JPEG", quality=80)
    return out.getvalue()


def _size(data: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(data)) as img:
        return img.size


def test_fit_bounds_width_and_height_as_in_training():
    """At most 1664 wide and 2048 high, the aspect ratio kept, never turned, never enlarged."""
    mime, data = seitenbild.fit("image/jpeg", photo((3024, 4032)))
    assert mime == "image/jpeg" and _size(data) == (1536, 2048)
    assert _size(seitenbild.fit("image/jpeg", photo((4032, 3024)))[1]) == (1664, 1248)  # landscape: 1664 wide
    small = photo((800, 600))
    assert seitenbild.fit("image/jpeg", small) == ("image/jpeg", small)  # fits: byte for byte
    assert seitenbild.fit("image/png", b"kein Bild") == ("image/png", b"kein Bild")  # unreadable: as it is


def test_image_file_goes_to_the_model_within_the_bounds(tmp_path):
    sent: list[bytes] = []

    class Keeping(Stub):
        def read_page(self, image, mime):
            sent.append(image)
            return super().read_page(image, mime)

    conn, root = _setup(tmp_path, {"IMG_0001.JPG": photo()})
    _stage1(conn, root, Big())
    run(conn, root, Keeping(reading("Foto")))
    assert [_size(image) for image in sent] == [(1536, 2048)]


def test_large_pdf_page_goes_to_the_model_within_the_bounds(monkeypatch):
    monkeypatch.setenv("VISION_DPI", "175")
    a3 = Pdf().page(line(60, 1000, "Lageplan mit Legende und Schriftfeld im Format A3."), size=(842, 1191)).build()
    assert _size(pdfseiten.render(a3, [1])[0].images[0][1]) == (1447, 2048)  # 2046×2894 at 175 dpi, scaled down
    landscape = Pdf().page(line(60, 500, "Querformat A4 mit einer Zeile Text darauf."), size=(842, 595)).build()
    assert _size(pdfseiten.render(landscape, [1])[0].images[0][1]) == (1664, 1176)


def test_review_image_and_training_image_are_what_the_model_got(tmp_path):
    from fastapi.testclient import TestClient

    from projektakte.config import load_settings
    from projektakte.main import create_app

    conn, root = _setup(tmp_path, {"IMG_0001.JPG": photo()})
    _stage1(conn, root, Big())
    run(conn, root, Stub(reading(raw=block("Erste Hilfe Notruf"), schleife=True)))
    conn.commit()
    s = load_settings({"DATA_DIR": str(tmp_path / "data"), "APP_ENV": "test", "AUTH_DISABLED": "1",
                       "PROJECTS_DIR": str(root), "LLM_URL": "http://127.0.0.1:9/v1",
                       "EMBED_URL": "http://127.0.0.1:9", "RERANK_URL": "http://127.0.0.1:9/rerank"})
    s.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn.execute("VACUUM INTO ?", (str(s.db_path),))
    doc = _docs(conn)["IMG_0001.JPG"]["id"]
    conn.close()
    client = TestClient(create_app(s, background=False))
    assert _size(client.get(f"/dokumente/{doc}/seite/1.jpg").content) == (1536, 2048)
    client.post(f"/dokumente/{doc}/seiten/1/typ", data={"typ": "Foto", "grund": "schleife"})
    folder = s.data_dir / "training"
    entry = json.loads(next(folder.glob("*.json")).read_text(encoding="utf-8"))
    assert _size((folder / entry["bild"]).read_bytes()) == (1536, 2048)
    assert entry["bild_groesse"] == [1536, 2048]
    assert (entry["erkannt"]["typ"], entry["richtig"]["typ"]) == ("Text", "Foto")
