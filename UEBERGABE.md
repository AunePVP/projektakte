# Übergabe – Projektakte

Stand: 30. November 2026, Version 0.5.0 plus „Unveröffentlicht“ (siehe CHANGELOG.md).
Diese Datei fasst alles zusammen, was man zum Weiterarbeiten braucht – in einem neuen Chat, mit
einem anderen Werkzeug oder selbst. Ausführliches steht in den verlinkten Dateien.

---

## 0. Stand für den nächsten Chat (30. November 2026) – zuerst lesen

**Was der Nutzer will.** Fragen zu Projekten stellen und fundierte Antworten mit Zitaten bekommen. Dafür muss schon
die Indexierung hochwertig sein: richtig gelesener Text, sinnvolle Abschnitte, gute Embeddings. Er will ein schlankes
Projekt, keine halb fertigen Stränge und keine Fehler, die erst nach Wochen in der Oberfläche auffallen. Er hat
freigestellt, Teile neu zu bauen, und will nicht nach jedem Detail gefragt werden – Entscheidungen treffen, begründen,
in DECISIONS.md festhalten. Rückfragen nur, wo nur er entscheiden kann.

**Wie er arbeitet.** Er schreibt kurz und schnell (Tippfehler), auf Deutsch. Projektakte läuft bei ihm in Docker auf
der DGX Spark (`~/projektakte`, `deploy/`), der Seitendienst ebenfalls dort (Port 8767). Aus einer Cloud-Sitzung ist
nichts davon erreichbar: Er führt Befehle aus und schickt Ausgaben oder Bildschirmfotos. Echte Projektdaten gehören
nicht ins Repository. Update bei ihm: `cd ~/projektakte && git pull`, dann `cd deploy && docker compose up -d --build`.

**Was in dieser Sitzung (24.–30.11.) gebaut wurde** – alles auf `claude/lucid-cerf-h2058c`, Suite grün (2.391 Tests):
1. **Eigenes Seitenmodell angebunden** (`VISION_URL`; Nemotron Parse mit Typ-Kopf, Dienst im Repository
   `nemotron-tune`, auf GitHub liegt davon nur eine README – der Dienst-Code ist von hier nicht einsehbar). Je Seite
   ein Typ: Text, Plan, Foto, Leer, Unsicher. Der Test gegen den echten Dienst lief beim Nutzer durch (5 bestanden).
2. **PDF-Lesen neu und schlank** (`pdfseiten.py`): nur noch PDFium für Text, Zeilenlage, Scan-Erkennung und Seitenbild.
   Anlass: pypdf zerriss Wörter im Blocksatz („Dachflächenwass er“) – nachgestellt und mit PDFium behoben.
3. **Text je Seite** (`seitentypen.compose`, `seitentext.compose_layer`): Seiten mit echter Textebene behalten die
   exakten Wörter des PDFs, die Gliederung (Absätze, Überschriften, Spalten, Kopf-/Fußzeilen) kommt aus den Blöcken des
   Modells. Deckung zwischen Textebene und Modell je Seite gespeichert; unter 50 % gilt der Text des Modells.
4. **Alles nach der Antwort des Modells ist wiederholbar**: Typ und Rohtext bleiben je Datei-Inhalt in `page_types`.
   Ändert sich Leser oder Regel (Profilmarke, zurzeit `:seitenmodell3:`), werden die PDFs neu gelesen und
   zusammengesetzt, ohne das Modell zu fragen.
5. **Seiten von Hand prüfen** (`/seiten`, `/seiten/pruefen`): Seitenbild, Grund, beide Texte, Entscheidung, nächste
   Seite. Entscheidungen haben Vorrang vor jeder Regel und werden als **Trainingsdaten** nach `DATA_DIR/training`
   geschrieben (Bild höchstens 1664 × 2048 + JSON mit `erkannt`/`richtig`).
6. **Bericht in Zahlen**: `docker compose exec app python -m projektakte.bericht` – nur Zählungen, darf in einen Chat.
7. Anzeige: Lesestand je Dokument, Seitentyp je Abschnitt, Ordnerhinweise (wartet / nur angezeigt / ohne Text / nicht
   gelesen), Bauvorhaben mit genau einem Unterprojekt öffnet das Unterprojekt, Suchfilter „Seitentyp“.

**Zahlen vom Server des Nutzers (30.11., aus einem Bildschirmfoto, Lauf noch nicht fertig):** Seiten zum Ansehen –
Modell unsicher 16.441, Textebene passt nicht zur Seite 6.018, Schleife gekürzt 152. Den Bericht
(`python -m projektakte.bericht`) hat der Nutzer noch nicht geschickt; ohne ihn sind Ursachen nur Vermutung.

**Was als Nächstes ansteht (in dieser Reihenfolge):**
1. **Bericht vom Nutzer holen** und auswerten: Anteil „Unsicher“ an allen Seiten, was das Modell dabei vermutet und
   wie sicher, Verteilung der Deckung (Schwelle 50 % ist gesetzt, nicht gemessen), häufigste Fehlermeldungen.
2. **16.441 unsichere Seiten sind die größte Lücke im Index**: Der Dienst schreibt „Unsicher“ nicht ab, ohne Tesseract
   haben diese Seiten keinen Suchtext. Lösung liegt im Dienst (bei „Unsicher“ mit Vermutung Text trotzdem abschreiben,
   oder die Schwelle des Typ-Kopfs senken). Projektakte ist vorbereitet: Schickt der Dienst bei „Unsicher“ Text mit,
   wird er verwendet. Von Hand zuzuordnen ist bei dieser Menge keine Lösung – mit dem Nutzer klären.
3. **Fotos, die das Modell für Text hält** (Handyfoto einer Pinnwand wurde abgeschrieben, mit Schleife): Der Nutzer
   will Fotos nicht abgeschrieben haben. Heute: auf der Prüfseite „Foto“ wählen (nimmt den Text aus dem Index, wird
   Trainingsbeispiel). Offene Frage an ihn: feste Regel für Kamerafotos (JPG mit Kameradaten nie abschreiben)?
   Achtung: Mit dem Handy fotografierte Schriftstücke gingen dann verloren.
4. **Alten Lese-Weg entfernen** (ROADMAP 19): pypdf-Auslese, Tesseract (auch aus dem Docker-Image), Zusammensetzen
   eingebetteter Bilder, Bildlesen über das große Modell mit Schleifenerkennung, CAD-Aufräumen, Nachprüfung älterer
   PDFs, `LLM_VISION` – rund 2.500 Zeilen in `extract.py`, `vision.py`, `ai/llm.py`, `ai/repetition.py` und etwa 17
   Testdateien. Mit `VISION_URL` wird davon für PDFs nichts mehr ausgeführt. Folgen bedenken: Demo und Fake-KI lesen
   dann keine Bilder mehr (Evaluationssatz und Tests zum Demo-Fluchtwegplan anpassen); ohne `VISION_URL` bleiben Scans
   ungelesen. Der Nutzer will das ausdrücklich (schlanker).
5. **Antwortqualität messen** (Schritt 17, Abschnitt 7) – mit den echten Modellen noch nie gemessen. Erst danach
   Abschnittsgröße (900 Zeichen) und Überlappung ändern; beides ist mit der Fake-KI eingestellt.
6. Tabellen im Rohtext des Modells (LaTeX `\begin{tabular}`) werden unverändert indexiert – umformen, sobald der
   Nutzer entschieden hat, wie (ROADMAP 18).
7. Dokumentart (Baugenehmigung …): Code unverändert, das große Modell wird für unklare Dokumente einzeln gefragt. Der
   Nutzer meint, es laufe nicht mehr – nicht untersucht. Seine Idee für später: eigener Kopf im Seitenmodell.

**Bekannte Grenzen des jetzigen Stands:**
- Der neue PDF-Leser ist an selbst gebauten PDFs getestet (auch gedreht und beschnitten) und liest die Demo-PDFs
  wortgleich zum alten. An der echten Ablage läuft er seit dem 27.11.; eine Rückmeldung zur Baugenehmigung mit den
  zerrissenen Wörtern (Seite 13) steht aus.
- Ordnet ein Mensch eine unsichere Seite als „Text“ zu, stimmt der Typ, aber Suchtext entsteht nur, wenn er ihn auf
  der Prüfseite einträgt (der Dienst liefert keinen).
- Bei Zuordnungen von Hand vor dem 29.11. fehlt im Trainingsbeispiel der ursprüngliche Typ des Modells
  (`erkannt.typ` leer, die Vermutung `kopf` ist da). Nachschreiben aller Paare: `python -m projektakte.training`.
- „fertig, 1 übersprungen“ in der Projektliste zählt Dateien/Ordner, die ein Lauf nicht lesen konnte – unverändert.
- Zwei zeitabhängige Tests (Abschnitt 2) schlagen unter Last gelegentlich fehl und laufen einzeln durch.

**Fallen beim Arbeiten (aus dieser Sitzung):**
- Unicode-Escapes (Backslash-u…) in Werkzeug-Eingaben landeten als unsichtbare Zeichen in Quelldateien. Im Quelltext
  keine unsichtbaren Zeichen; Sonderzeichen über benannte Konstanten oder `chr()`.
- Ein Test, der die App mit `VISION_URL` baut, setzt `VISION_DPI=175` in der Umgebung; `tests/conftest.py` räumt das
  nach jedem Test auf – neue Fixtures nicht daran vorbei bauen.
- SQLite vergibt gelöschte Zeilennummern neu: „Abschnitte wurden nicht neu geschrieben“ nie über die id prüfen.
- Die Suche zeigt höchstens drei Abschnitte je Dokument (Tests mit mehr Seiten je Datei daran anpassen).
- Statische Dateien: Adresse über `static_url()` (Inhalts-Hash), sonst zeigt ein Browser neue Seiten mit altem Layout.
- Jede Änderung an Leser oder Zusammensetzen, die schon gelesene Dateien betreffen soll, braucht eine neue
  Profilmarke (`extract.PAGE_MODEL_MARK`) – das liest alle PDFs neu (Stunden über SMB): Änderungen bündeln.

---

## 1. Worum es geht

Projektakte ist ein internes Werkzeug für ein Brandschutz-Ingenieurbüro. Es liest die Projektordner
(Dateiserver) und die Mails (plMail oder `.eml`-Ordner) nur lesend, ordnet alles der Projektnummer zu
und beantwortet Fragen mit nummerierten Quellen („Welche Auflagen gelten für den Rettungsweg?“ →
Antwort mit [1], [2] und Ausschnitt). Grundsätze: keine Cloud, keine Telemetrie, nie Mails senden,
Quellordner nie verändern, lieber „nichts gefunden“ als eine erfundene Antwort.

Vision und Spezifikation: `VISION.md`, `ROADMAP.md`, `docs/ki-dienste.md`, `docs/plmail-jmap.md`.

## 2. Wo der Code liegt

- Repository `aunepvp/projektakte`, Branch **`claude/lucid-cerf-h2058c`** (alles gepusht, kein Pull
  Request angelegt).
- Python 3.12, FastAPI, SQLite mit FTS5, Jinja2/HTMX, ein Docker-Container. Abhängigkeiten nur
  gepinnt in `requirements.txt` (+ `constraints.txt` für das Image).
- Testsuite: `sh scripts/test.sh` (pytest-xdist, rund 2.390 Tests, etwa 3 min). Zwei zeitabhängige Tests schlagen
  unter voller Last gelegentlich fehl und laufen einzeln durch (`test_background.py::test_startup_is_fast_…`,
  `test_extract_r6.py::test_stopping_the_app_while_a_file_is_read_…`) – offener Punkt. Docker-Probelauf:
  `sh scripts/docker-smoke.sh`.

## 3. Stand in Zahlen

| Was | Ergebnis |
|---|---|
| Phase A (14 Roadmap-Schritte), Zuordnung in plMail, Nachbesserungen | fertig (ROADMAP 1–16a) |
| Testsuite | grün (zuletzt 2391 bestanden, 10 Integrationstests übersprungen, 1 bewusst „xfail“) |
| Seitenmodell (echter Dienst auf der Spark) | Test beim Nutzer bestanden (5/5); erster Lauf über die Ablage läuft seit dem 26.11. |
| Docker-Probelauf | grün |
| Eigener Evaluationssatz mit Fake-KI | 103/103 |
| Zurückgehaltener Prüfsatz (unabhängiger Autor) mit Fake-KI | 19/28 beantwortbare richtig (0,68), 12/12 Absagen, 0 erfundene Antworten |
| Mit den **echten** lokalen KI-Diensten | **noch nicht gemessen** – Schritt 17, Anleitung unten in Abschnitt 7 |

Die Fake-KI ist nur für Demo und Tests. Sie versteht frei formulierte Fragen etwa in 7 von 10 Fällen
und lehnt im Zweifel ab. Über die Antwortqualität des echten Modells sagt sie nichts.

## 4. Aufbau in Kürze

```
Projektordner ─┐
Mails/plMail ──┼─► Indexer ─► Leseprozess ─► Abschnitte ─► SQLite
               │   (Hintergrund)  (mit Grenzen)              (Volltext + Vektoren)
               └────────── Zuordnung Mail → Projekt ◄──────────────┤
                                                                   ▼
            Weboberfläche / API ◄── Fragen mit Quellen ◄── Suche (Volltext + Vektor + Reranker)
```

| Bereich | Module (`projektakte/`) |
|---|---|
| Start, Einstellungen | `main.py`, `config.py` (alles aus Umgebungsvariablen), `startup.py`, `db.py` |
| Einlesen | `registry.py` (Projektordner), `structure.py` (Nummernschema erkennen), `documents.py`, `extract.py` + `extract_worker.py` (eigener Leseprozess), `chunking.py`, `vectors.py`, `indexer.py`, `background.py`, `vision.py` + `embed_worker.py` (Bildauswertung und Embeddings nebenher), `reihenfolge.py`, `zeiten.py` |
| Mails | `mails/` (`eml_source`, `jmap_source`, `store`, `model`) |
| Zuordnung | `assign.py`, `inbox.py`, `integration.py` (API für plMail) |
| Suche und Antworten | `search.py`, `ask.py`, `textutil.py`, `dokumentarten.py`, `tippfehler.py` |
| KI-Anbindung | `ai/` (`llm`, `embeddings`, `rerank`, `http`) |
| Oberfläche | `web.py`, `webtext.py`, `templates/`, `api.py` |
| Sicherheit | `auth.py`, `websecurity.py`, `logsetup.py` |
| Betrieb | `backup.py`, `healthcheck.py`, `demo_cleanup.py` |
| Demo und Messung | `demo/` (8 erfundene Projekte), `fake_ai/`, `evaluate.py` |

**Ablauf einer Frage:** Die Frage wird eingebettet (1 Embedding-Aufruf). Volltext- und Vektorsuche
laufen im Projekt (oder über alle Projekte) mit je bis zu 50 Kandidaten. Beide Listen werden
zusammengeführt, der Reranker bewertet die besten 30. Die besten 6 Abschnitte (zusammen höchstens
etwa 8.000 Zeichen, rund 2.300 Token) gehen nummeriert an das Sprachmodell. Bei Bedarf kommen eine
Überblickssuche (Zusammenfassungen) oder die genannten Beteiligten dazu. Das Modell darf nur
daraus antworten und muss zitieren. Projektakte prüft Zitate und Absagen. `ASK_DEADLINE`
(180 s) begrenzt die ganze Frage. Es wird nie ein ganzes Projekt in den Kontext geladen (warum:
Abschnitt 9).

## 5. Wichtige Eigenschaften (Kurzfassung von DECISIONS.md)

- **Eigener Leseprozess:** PDF, Word, OpenDocument und Mails (auch Anhänge) werden in einem eigenen Prozess mit
  Speicher- (2 GB) und Rechenzeitgrenze (120 s CPU je Datei) gelesen. Eine kaputte oder aufgeblähte
  Datei wird vermerkt, die Anwendung bleibt stabil.
- **Zeitbudget je Frage** (`ASK_DEADLINE`), jeder KI-Aufruf nach Gesamtdauer begrenzt. Ungültige
  Zeitlimits fallen mit Warnung auf den Standard zurück.
- **Absagen echter Modelle** werden erkannt (auch „weder [1] noch [2] nennen ihn“), belegte Fakten
  bleiben Antworten.
- **Mail-Zuordnung:** Mit plMail ordnet der Mensch beim Lesen zu (`ASSIGN_MODE=manual`). Ohne plMail
  gibt es Vorschläge und einen Eingang zum Entscheiden. Die plMail-Seite beschreibt
  `docs/plmail-prompt.md` (Prompt für die KI im plMail-Projekt) und `docs/plmail-integration.md`.
- **Projektordner vom Dateiserver per SMB:** nur lesend eingebunden, Anleitung in
  `deploy/README.md`, Abschnitt „Projektordner vom Dateiserver (SMB)“.
- **Projektnummern und Ordnerstruktur:** `PROJECT_NUMBER_PATTERN` und `PROJECT_FOLDER_DEPTH` von Hand,
  mit Hilfe von `python -m projektakte.structure`. Oder `PROJECT_NUMBER_PATTERN=auto`: Projektakte
  schlägt vor, eine Person bestätigt auf der Statusseite („Projektordner“ → „Übernehmen“). Vorher
  wird nichts als Projekt gelesen.
- **Sicherheit:** eigene Konten je Person (`python -m projektakte.passwd`), Anmeldebremse, CSP,
  CSRF-Schutz, Log ohne Suchbegriffe und Dateinamen, `APP_ENV=production` mit strengen Startprüfungen.

## 6. Lokal ausprobieren (ohne echte KI)

```bash
docker build -t projektakte .
docker run --rm -p 127.0.0.1:8000:8000 -e APP_ENV=dev -e DEMO_MODE=1 -e AI_MODE=fake -e AUTH_DISABLED=1 projektakte
```

Dann `http://localhost:8000/` öffnen. Ohne Docker: `python3 -m venv .venv &&
.venv/bin/pip install -r requirements.txt`, dann `APP_ENV=dev DEMO_MODE=1 AI_MODE=fake
AUTH_DISABLED=1 .venv/bin/python -m projektakte`.

## 7. Test mit der lokalen KI (Schritt 17) – Anleitung

Das geht nur auf einem Rechner im Büronetz, der den KI-Server erreicht. Aus der Cloud (auch aus
einem Chat mit einer KI) ist der KI-Server nicht erreichbar. Deshalb: Befehle hier ausführen und die
Ausgaben in den neuen Chat kopieren (was genau, steht in 7.6).

### 7.1 Dienste von Hand prüfen

```bash
curl -s http://192.168.178.62:8000/v1/models
curl -s http://192.168.178.62:8000/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.8-flash-next","messages":[{"role":"user","content":"Sag OK."}],"max_tokens":8}'
curl -s http://192.168.178.62:8001/v1/embeddings -H 'Content-Type: application/json' \
  -d '{"model":"qwen3-embedding-4b","input":["Rauchableitung im Treppenraum"]}'
curl -s http://192.168.178.62:4343/rerank -H 'Content-Type: application/json' \
  -d '{"query":"Rauchableitung","texts":["Kantine","Rauchableitung im Treppenraum"]}'
```

Adressen und Modellnamen anpassen, falls sie anders sind. Antwortet einer der Dienste nicht, zuerst
das klären.

### 7.2 Demo-Daten mit den echten Diensten starten

Die Demo-Daten sind frei erfunden. Ihre Ergebnisse darf man also bedenkenlos in einen Chat kopieren.

```bash
docker build -t projektakte .
docker run --rm -p 127.0.0.1:8000:8000 -v projektakte-test:/data --name projektakte-test \
  -v "$PWD/tests/eval_holdout.json:/app/tests/eval_holdout.json:ro" \
  -e APP_ENV=dev -e AUTH_DISABLED=1 -e DEMO_MODE=1 \
  -e LLM_URL=http://192.168.178.62:8000/v1 -e LLM_MODEL=qwen3.8-flash-next \
  -e EMBED_URL=http://192.168.178.62:8001 -e EMBED_MODEL=qwen3-embedding-4b \
  -e RERANK_URL=http://192.168.178.62:4343/rerank \
  -e 'LLM_EXTRA_BODY={"chat_template_kwargs":{"enable_thinking":false}}' \
  projektakte
```

- Ohne `AI_MODE` nutzt Projektakte die echten Dienste.
- `LLM_EXTRA_BODY` schaltet das Denken von Qwen3 ab. Das macht es schneller und verhindert
  abgebrochene Antworten.
- Kann das Modell Bilder lesen, zusätzlich `-e LLM_VISION=1` setzen (Scans, Pläne).
- Die Zeile mit `eval_holdout.json` braucht man nur für Schritt 7.4. Der Prüfsatz ist nicht im
  Image enthalten.

Dann im Browser:
- `http://localhost:8000/status`: Dienste `ok`, erkannte Formate, Indexierung abgeschlossen.
- `http://localhost:8000/health/deps`: dasselbe als JSON.
- Ein paar Fragen stellen, z. B. im Projekt „Grundschule Am Lindenhof“: „Welche Auflagen gelten
  für die Rettungswege?“, „Was ist der aktuelle Stand?“, „Fasse das Projekt zusammen.“

### 7.3 Antwortqualität messen

In einem zweiten Terminal, während der Container läuft:

```bash
docker exec projektakte-test python -m projektakte.evaluate --real --json /data/eval-ergebnis.json > ki-test-eval.txt
```

Das indexiert die Demo-Daten mit den echten Diensten in einen eigenen Index und stellt die 103
Fragen des eigenen Satzes. Die Ausgabe enthält:
- je Frage, ob die erwartete Quelle unter den ersten 5 Treffern ist, ob Fakt und Quelle in der
  Antwort stehen, den Status und die Reranker-Werte;
- am Ende Summen, die Laufzeit je Frage und eine **Schwellwerttabelle**.

Ziele: mindestens 80 % der beantwortbaren Fragen richtig, mindestens 90 % der unbeantwortbaren
abgelehnt. Exit-Code 0 heißt erreicht, 1 verfehlt, 2 Dienst nicht erreichbar.

### 7.4 Zurückgehaltener Prüfsatz (nur Summen)

```bash
docker exec projektakte-test python -m projektakte.evaluate --real --set holdout --summary-only > ki-test-holdout.txt
```

Wichtig: Die Fragen dieses Satzes **nie öffnen oder in einen Chat kopieren**, nur die Summen. Sonst
taugt er nicht mehr als unabhängige Messung.

### 7.5 Schwellwerte einstellen

Aus der Schwellwerttabelle in `ki-test-eval.txt` die Werte wählen. Gesucht ist die Stelle, an der
kaum erwartete Quellen unter der Schwelle liegen, aber möglichst wenige Fragen ohne Antwort sie
erreichen.
- `ASK_MIN_RERANK`: Standard 0,01. Ab hier geht eine Fundstelle an das Modell.
- `SEARCH_MIN_RERANK`: Standard 0,05. Ab hier zeigt die Suche einen Treffer.
- `ASSIGN_MIN_SIMILARITY` (Mail-Vorschläge): aus.

Außerdem die Vektorsuche vergleichen: einmal wie oben (`VECTOR_SEARCH=kompakt`, Standard), einmal mit
`-e VECTOR_SEARCH=matrix` im `docker run` (Container neu starten, gleicher Index). Sind die Ergebnisse
gleich gut, bleibt `kompakt` – es braucht bei großen Ablagen nur einen Bruchteil des Arbeitsspeichers.

Die Standardwerte stammen aus der Entwicklung mit der Fake-KI. Echte Reranker haben andere
Wertebereiche.

Danach die erkannten Formate (aus `/health/deps`) in `docs/ki-dienste.md`, Abschnitt „Stand der
Formatprüfung“ eintragen.

### 7.6 Was in den neuen Chat kopieren

- `ki-test-eval.txt` (ganz oder ab „Zusammenfassung“ plus die nicht bestandenen Fragen)
- `ki-test-holdout.txt` (nur Summen)
- der Inhalt von `http://localhost:8000/health/deps`
- die Startzeile aus `docker logs projektakte-test 2>&1 | grep Konfiguration` und die Warnungen,
  die mit „Konfiguration:“ beginnen
- auffällige Antworten aus der Oberfläche (Frage, Antwort, Quellen)

Keine echten Projektinhalte, Namen oder Mails in einen Cloud-Chat kopieren. Für echte Daten nur
zusammenfassen: „Frage zu X wurde mit der richtigen Quelle beantwortet / nicht gefunden“.

### 7.7 Danach mit echten Projektdaten

1. Freigabe nur lesend einbinden (`deploy/README.md`, „Projektordner vom Dateiserver (SMB)“). Zum
   ersten Ausprobieren reicht auch eine **Kopie** einiger Projektordner.
2. Schema prüfen: `python -m projektakte.structure /pfad/zu/den/projekten`. Die ausgegebenen Zeilen in
   die Einstellungen übernehmen, oder `PROJECT_NUMBER_PATTERN=auto` setzen und auf der Statusseite
   bestätigen.
3. Starten wie in 7.2, aber ohne `DEMO_MODE`, mit
   `-v /srv/projekte:/quellen/projekte:ro -e PROJECTS_DIR=/quellen/projekte`. Für den Dauerbetrieb das
   Beispiel unter `deploy/` mit Anmeldung und HTTPS verwenden.
4. Der erste Lauf liest jede Datei einmal über das Netz. Bei großen Ablagen dauert das Stunden,
   also nachts starten.
5. Nach dem ersten Einlesen zeigt `python -m projektakte.structure --data-dir /data` je Projekt die
   Textmenge in Token und ob das Projekt ganz in 32k/128k/1M passen würde.
6. Fragen stellen, die ihr aus eurer Arbeit kennt, und prüfen: Stimmt die Quelle? Stimmt der Fakt?

### 7.8 Typische Probleme

| Zeichen | Ursache / Abhilfe |
|---|---|
| „Antwort abgebrochen“ (Status `truncated`) | Qwen3 denkt zu lange → `LLM_EXTRA_BODY` wie oben oder `LLM_MAX_TOKENS` erhöhen |
| Dienst „nicht erreichbar“ in `/health/deps` | Adresse/Port, Firewall; in Docker ist `localhost` der Container selbst |
| falsches Format erkannt | `EMBED_FORMAT=openai|tei`, `RERANK_FORMAT=tei|cohere` festlegen |
| „Zeitbudget der Frage … erreicht“ | Dienste zu langsam → Denken abschalten, `ASK_DEADLINE`/Timeouts prüfen (Startwarnungen) |
| Scans/Pläne „übersprungen“ | `LLM_VISION=1` nur, wenn das Modell Bilder lesen kann |
| nach Modellwechsel Suche schlecht | Projektakte rechnet Vektoren bei geändertem Embedding-Dienst automatisch neu; Indexierung abwarten |
| Projekte werden nicht gefunden | `python -m projektakte.structure`, Statusseite „Projektordner“ |

## 7a. Eure Ablage (so weit bekannt)

Aufbau laut Beispiel aus dem Büro (Namen hier bewusst weggelassen):

```
/mnt/projekt/2/28/2842_<Bauvorhaben>/284201_<Auftrag>/284201-Ausgang
                                                     /284201-Bilder, -CAD, -LV, -Mail, -Sonstiges, -Tab, -Text
```

- Erste Ziffer, dann die ersten zwei Ziffern als Sammelordner, darunter das Bauvorhaben (4-stellig),
  darunter die Aufträge (6-stellig = Bauvorhaben + 2 Ziffern) mit festen Kategorie-Ordnern.
- Mit einem Nachbau dieser Struktur erkennt `python -m projektakte.structure`: `PROJECT_NUMBER_PATTERN=\d{6}`,
  `PROJECT_FOLDER_DEPTH=4`, alle Aufträge gefunden, Kategorie-Ordner gehören zum Auftrag. Das muss noch
  auf der echten Freigabe bestätigt werden (Befehl in Abschnitt 7.7).
- **Regel laut Büro:** Ordner ohne Zahl vorne sind egal (werden nicht gebraucht). Im Auftragsordner
  muss jeder Unterordner mit der Auftragsnummer beginnen (`245700-Bilder`, `245700_Abgabe_FW`); ein
  Unterordner ohne Nummer ist ein Fehler. Die Namen der Unterordner sind frei.
- **Ablage-Prüfung:** `scripts/ablage_pruefen.py` prüft die ganze Freigabe gegen diese Regel und
  zeigt, was Projektakte davon liest (Aufträge nicht gefunden, Nummer passt nicht zum Bauvorhaben,
  Dateien außerhalb eines Auftrags = werden nicht gelesen, nicht gelesene Dateitypen) und jede
  Abweichung von der Ablage-Regel als Hinweis. Nur Namen, nichts wird verändert. Aufruf im Repository:
  `.venv/bin/python scripts/ablage_pruefen.py /mnt/projekt --tiefe 6 --csv abweichungen.csv`
  (`--tiefe` = `PROJECT_FOLDER_DEPTH`, Standard 4). Exit-Code 0 = keine Fehler, 1 = Fehler gefunden.
  Die Regel steht im Block `REGELN` am Anfang des Skripts.
- **Erster Lauf auf der echten Freigabe** (`ablage_pruefen.py`, Stand 9.11.2026, nur Zahlen):
  3.353 Aufträge gefunden; 274.622 Dateien in Aufträgen, davon 213.972 lesbar; 34.540 Dateien
  außerhalb von Aufträgen. Größte nicht gelesene Typen: `.dwg` 21.700, **`.odt` 14.150**, `.bak`
  7.284, `.zip` 3.357, `.dxf` 956, `.xlsx` 702 (kaum `.msg`). Fehler: 362 Meldungen „Auftrag nicht
  gefunden“ (darin noch Unterordner verlorener Aufträge mitgezählt – seit dem nächsten Commit nur der
  äußerste), 98 doppelte Auftragsnummern, 7 Kategorie-Ordner ohne Auftragsordner. Typische Ursachen:
  Aufträge in einem Zwischenordner im Bauvorhaben (`…/1015_PDF_…/101500_…`), doppelt verschachtelte
  Kopien (`1071_…/1071_…/107100_…`), mehrere Ordner mit derselben Auftragsnummer, Kategorie-Ordner
  direkt im Bauvorhaben. „Ausgang“ fehlt in fast allen älteren Aufträgen (kein Standard).
- **Gebaut seit dem ersten Lauf:** `.odt`/`.ods`/`.odp` (auch alte `.sxw`) werden gelesen – die 14.150
  `.odt`-Dateien zählen jetzt als lesbar. Mehrere Ordner mit derselben Auftragsnummer sind ein Projekt
  (README, „Mehrere Ordner mit derselben Nummer“) – die 98 doppelten Nummern und die Kategorie-Ordner
  ohne Auftragsordner werden mitgelesen; die Ablage-Prüfung meldet sie nur noch als Hinweis. Ein Ordner
  mit der Nummer eines Auftrags in einem fremden Bauvorhaben (ein Datum) wird nicht dazugelegt. Auf einem
  Nachbau der Freigabe (erfundene Namen, gleiche Muster) findet `--tiefe 6` alle Aufträge; übrig bleiben
  nur die Datumsordner („Nummer passt nicht zum Bauvorhaben“). Mit `--tiefe 4`: 14 Aufträge nicht
  gefunden, `--tiefe 5`: 3.
- **Vom Büro von Hand zu erledigen:** 6 Ordner, deren Name mit einem Datum oder einer vertippten Nummer
  beginnt (Liste aus dem Prüflauf, Fehler „Nummer passt nicht zum Bauvorhaben“) – umbenennen, z. B.
  Datum hinter den Namen oder Nummer korrigieren.
- **Vorgeschlagene nächste Schritte:**
  1. `ablage_pruefen.py … --tiefe 6` auf der echten Freigabe laufen lassen, die Liste „Nummer passt
     nicht zum Bauvorhaben“ ansehen, dann in `projektakte.env` fest `PROJECT_NUMBER_PATTERN=\d{6}` und
     `PROJECT_FOLDER_DEPTH=6` setzen (mit `auto` gilt die Ebene des bestätigten Vorschlags, nicht 6).
  2. **Erledigt:** Bauvorhaben-Ebene – in `projektakte.env` `PROJECT_PARENT_DIGITS=4` setzen. Dann sind die
     Aufträge Unterprojekte ihres Bauvorhabens (`1015_…/101500_…` … `101504_…`, auch im Zwischenordner
     `1015_PDF_…`), Fragen zum Bauvorhaben umfassen alle Aufträge, die Dateien im Bauvorhaben-Ordner
     außerhalb der Aufträge gehören dem Bauvorhaben (README, „Bauvorhaben und Unterprojekte“). Vorher
     zählen: `ablage_pruefen.py /mnt/projekt --tiefe 6 --bauvorhaben 4` (die 34.540 Dateien außerhalb von
     Aufträgen werden dann großteils gelesen; Datumsordner mit fremder Nummer im Bauvorhaben erscheinen
     dann als Hinweis `fremde_nummer_bauvorhaben`, ihre Dateien liest das Bauvorhaben).
  3. Später: Normen-/Regelwerksordner auf oberster Ebene (`@-Normen`, `ASR`, `AHO …`) als eigene
     durchsuchbare Bibliothek.
- **Entschieden: beides.** Projekt = Auftrag (6-stellig, Mails werden weiter über die Nummer zugeordnet),
  darüber das Bauvorhaben (4-stellig) mit den Aufträgen als Unterprojekten (`PROJECT_PARENT_DIGITS=4`). Der
  Auftrag `101500` bleibt ein Auftrag, er stößt nicht mit dem Bauvorhaben `1015` zusammen. Mails werden nie
  automatisch einem Bauvorhaben zugeordnet, von Hand schon.
- **Dateitypen:** Nach `.odt` sind die größten nicht gelesenen Typen `.dwg` (Pläne), `.bak`, `.zip`,
  `.dxf` und `.xlsx` (siehe Abschnitt 8, Punkt 3) – genaue Zahlen nennt die Ablage-Prüfung.

## 7b. Scans: zwei Stufen (Bildauswertung)

Beim Einlesen bekommen Scans sofort Text (OCR-Ebene oder Tesseract) und sind durchsuchbar; das Bildmodell
liest die Seiten (Bild + Text, Handschrift als „[handschriftlich: …]“) **in der Anwendung nebenher**, ab dem Start und
während der Lauf noch liest (`vision.VisionWorker`, eigener Thread, eigener zweiter Leseprozess für die Seitenbilder),
vorgezogene Projekte und Ordnerreihenfolge zuerst, darin neueste zuerst, `VISION_CONCURRENCY=3` gleichzeitig,
Runden zu `VISION_PASS_SECONDS=1800`. Ebenso nebenher die Embeddings (`embed_worker.py`, `EMBED_CONCURRENCY=2`
Stapel). Ohne Anwendung (`python -m projektakte.index`) bleiben beide Phasen am Ende des Laufs. Statusseite, Karte
„Wird gerade gelesen“: Seiten beim Modell, ausstehende Seiten, Ø je Seite, Seiten/Std., Restzeit; Abschnitte ohne
Vektor mit Rate und Restzeit. Grob gerechnet: 290.000 Scan-Seiten × 50 s ÷ 3 ≈ 56 Tage Dauerbetrieb für den
Altbestand – jetzt ab dem ersten Tag statt nach dem ersten Lauf; neue Dateien gehen vor. Container-Speicher
mindestens App + 2 × `EXTRACT_MEMORY_MB` (zwei Leseprozesse). Tesseract ohne Docker:
`sudo apt install tesseract-ocr tesseract-ocr-deu`. Zu messen mit der echten KI: Qualität der Handschrift-Vermerke
an einigen Prüfprotokollen, Dauer je Seite (steht jetzt auf der Statusseite), ob Fragen während Bildauswertung und
Einlesen schnell genug bleiben (sonst `VISION_CONCURRENCY=2`, `EMBED_CONCURRENCY=1`), ob der Embedding-Dienst
`EMBED_CONCURRENCY=2` gut verträgt. Einzelheiten: README „Scans in zwei Stufen“ und „Nebeneinander“, DECISIONS
„Scans in zwei Stufen“ und „Einlesen, Bildauswertung und Embeddings nebeneinander“.

**Betrieb mit dem echten Bildmodell (13.–15. November 2026).** Seit dem 13.11. liest `qwen35-4b` (vLLM 0.27 auf dem
Spark, Port 8003) die Scans. Gemessen (vom Nutzer, an echten Projekt-PDFs) und daraus gebaut:

| Thema | Messung / Beobachtung | Stand im Code |
|---|---|---|
| Auflösung | 150 dpi liest so viel wie 300 dpi (94 % Text, 99 % im Scan) mit rund 2.600 statt 9.900 Bild-Tokens je A4-Seite; 100 dpi schlechter | `VISION_DPI=150` (Voreinstellung): nur die Bilder ans Modell, Tesseract bekommt weiter das volle Bild; CAD-Seiten werden gleich mit `VISION_DPI` gezeichnet |
| Gleichzeitige Aufrufe | 24 Streams am schnellsten, 4–6 deutlich langsamer | `VISION_CONCURRENCY=22` beim Nutzer |
| Endlosschleifen | fast nur bei Plänen; `presence_penalty` kostet Text (1,5: −14 Prozentpunkte) und hilft nicht zuverlässig; vLLM `repetition_detection` brachte 0 Schleifen und fast doppelten Durchsatz | Antworten werden gestreamt und auf Schleifen geprüft (`ai/repetition.py`), Abbruch, ein zweiter Versuch mit `VISION_RETRY_BODY` (ohne Penalty), sonst bleibt der Tesseract-Text; gespeicherte Schleifen repariert (Migration 16) |
| KV-Cache | vor `VISION_DPI` 97–98 %, 293 Preemptions; danach rund 40 % | nichts mehr nötig |
| Nachschub | 91–95 % der Plätze belegt; Stockungen fast nur beim Zeichnen von CAD-Seiten (12–30 s), Rundenende 36–106 s Leerlauf | Messung im Log („Nachschub stockte“, „im Schnitt … Plätzen belegt“); Rundenwechsel ohne Leerlauf; `VISION_SKIP_CAD=1` beim Nutzer |
| CAD-Pläne | bringen über das Modell wenig | `VISION_SKIP_CAD=1`: Seiten ohne Bild gehen nicht ans Modell, behalten den Tesseract-Text; einmaliges Aufräumen der schon vorgemerkten (`vision.CadSweep`, Migration 17) |
| SMB | 0,55 s je Seite, kein Engpass | – |
| Statusseite | Dienste wurden unter Last als „nicht erreichbar“ angezeigt | „ausgelastet“, wenn der Dienst in den letzten 2 Min. echte Anfragen beantwortet hat; Zahl der vom Modell gelesenen Seiten; „Embeddings pausieren“ (`EMBED_PAUSED`) |

Empfohlene Einstellungen beim Nutzer (`deploy/projektakte.env`):
`LLM_EXTRA_BODY={"chat_template_kwargs":{"enable_thinking":false},"presence_penalty":0,"repetition_detection":{"min_pattern_size":8,"max_pattern_size":300,"min_count":4}}`,
`VISION_CONCURRENCY=22`, `LLM_TIMEOUT=170` (unter `ASK_DEADLINE`; die Seiten haben `VISION_TIMEOUT=600`), `VISION_SKIP_CAD=1`, `SKIP_READ_FOLDERS=CAD`
(Dateien in den CAD-Ordnern nur anzeigen, nicht lesen); `VISION_DPI` und
`VISION_RETRY_BODY` auf der Voreinstellung. Auswerten: `docker compose logs --since 1h app | grep -E "Plätzen
belegt|Nachschub stockte|neue Runde|CAD-Aufräumen"`. Begründungen: DECISIONS „Wiederholungsschleifen der
Bildauswertung“, „Auflösung der Seitenbilder für das Bildmodell“, „Erst messen, wo die Bildauswertung stockt“,
„CAD-Pläne ohne Bildmodell“, „Nur die Embeddings pausieren“, „Ausgelastet statt nicht erreichbar“.

**Eigenes Seitenmodell und neuer PDF-Leser (26.–30. November 2026) – im Betrieb beim Nutzer, erster Lauf läuft.**
Mit `VISION_URL` liest der Dienst auf der Spark (Nemotron Parse mit Typ-Kopf, Repository `nemotron-tune`, Port 8767,
Modell `nemotron-kmw`) die Seiten statt Qwen; die Messungen oben gelten für das alte Modell. Der Test gegen den echten
Dienst (`tests/test_seitenmodell_real.py`) lief beim Nutzer durch (5 bestanden). Kurz:
- **Lesen**: PDFs nur mit PDFium (`pdfseiten.py`: Text, Zeilen mit Lage, Scan-Erkennung, Seitenbild) – kein Tesseract,
  kein pypdf in diesem Weg. Alle Seiten aller PDF- und Bilddateien gehen ans Modell und bekommen einen Typ (Text,
  Plan, Foto, Leer, Unsicher; Tabelle `page_types` mit Rohtext, Migrationen 20/21).
- **Text je Seite** (`seitentypen.compose`): Textebene vorhanden → exakte Wörter des PDFs in den Blöcken des Modells
  (`seitentext.compose_layer`), bei Deckung unter 50 % der Text des Modells. Scan → Text des Modells nur bei Typ Text.
  Kopf-/Fußzeilen je Dokument einmal. Alles nach der Antwort des Modells ist ohne Modell wiederholbar.
- **Code**: `ai/seitenmodell.py` (Client), `pdfseiten.py`, `seitentext.py`, `seitentypen.py`, `extract._pdf_lean`
  (Stufe 1), `vision.VisionPass._store_reading`/`_write_document`, `bericht.py`, `web.py` (`doc_state`, `/seiten`).
- **Einstellungen beim Nutzer**: `VISION_URL=http://<spark-ip>:8767/v1`, `VISION_CONCURRENCY=8`, `VISION_DPI` nicht
  setzen (175), `VISION_TIMEOUT=600`, `TESSERACT=0` (bewusst aus).
- **Nach einem Update** werden die PDFs einmal neu gelesen und zusammengesetzt (Profilmarke `:seitenmodell3:`); schon
  gelesene Seiten fragt das Modell nicht noch einmal.
- **Bildgröße**: Alles, was ans Modell geht, ist höchstens 1664 × 2048 (`pdfseiten.MODEL_MAX_SIZE`: PDF-Seiten im
  Leseprozess, Bilddateien über `seitenbild.fit`); dasselbe Bild zeigt die Prüfseite und liegt im Trainingsordner.
- **Seiten von Hand prüfen**: `/seiten` (Gruppen mit Zahlen), `/seiten/pruefen?grund=unsicher|abweichung|schleife`
  (eine Seite nach der anderen mit Seitenbild, beiden Texten, Entscheidungen; der Typ ist in jeder Gruppe berichtigbar). Entscheidungen → `page_types`
  (`typ_modell`, `wahl`, `text_hand`, `geprueft`; Migration 22) und als Trainingsdaten nach `DATA_DIR/training`
  (`training.py`, `seitenbild.py`).
- **Prüfen ohne Durchklicken**: `docker compose exec app python -m projektakte.bericht` (nur Zahlen, darf in einen Chat)
  – Meldungen fehlgeschlagener Dokumente/Seiten, Typen, Textquellen, Deckung. Seiten zum Ansehen: `/seiten`.
- **Offen** (ROADMAP 19): alten Lese-Weg entfernen (Tesseract, pypdf-Auslese, Bildlesen über das große Modell – wird
  mit `VISION_URL` nicht mehr ausgeführt), Dienst um „Abschrift erzwingen“ ergänzen, Antwortqualität messen
  (Schritt 17), Schwelle der Deckung am Bericht prüfen.
- Entscheidungen: DECISIONS „Eigenes Seitenmodell für die Bildauswertung“ und „PDFs lesen: neu aufgebaut, schlank“.

## 7c. Reihenfolge beim Einlesen

Statusseite, Bereich unter „KI-Dienste“: Ordner-Reihenfolge (▲/▼, „aus“ = **wird nicht gelesen**, schon Gelesenes
bleibt durchsuchbar), „Wird gerade gelesen“ (aktualisiert sich selbst, echte Dateizahl, Laufzeit, Ø je gelesene
Datei, Restzeit des Projekts und grob der Warteschlange, dazu Bildauswertung und Embeddings), Projektliste mit Warteschlange / Fertig / Alle, Suche nach Nummer, „Vorziehen“.
Für den Wunsch „erst Ordner 3, dann 2“: Ordner 3 nach oben, 2 darunter – oder vorab in `projektakte.env`
`INDEX_FOLDER_ORDER=3,2` (gilt, bis jemand die Reihenfolge auf der Seite ändert). Jeder Lauf: vorgezogene →
nicht fertige Ordner für Ordner (neueste Nummer zuerst) → fertige auf neue Dateien prüfen; die Bildauswertung
folgt derselben Reihenfolge. Ein Neustart mitten im ersten Lauf macht bei den nicht fertigen Projekten weiter.
Migration 11 (Spalten `done_at`, `done_profile`, `done_skipped`, `pinned` in `projects`, Tabelle
`index_folders`): Nach dem Update stehen alle Projekte einmal in der Warteschlange; der nächste Lauf geht sie
in der neuen Reihenfolge durch (unveränderte Dateien kosten nur ein `stat`) und markiert sie als fertig.
Einzelheiten: README „Reihenfolge der Projekte“, DECISIONS „Reihenfolge beim Einlesen“. Zu prüfen auf der echten
Freigabe: ob die obersten Ordner die erwarteten sind (`1` … `9`) und wie lange der Prüfdurchgang über fertige
Projekte übers Netz dauert.

## 7d. Dokument-Betrachter

Ein Klick auf ein Dokument (Ordneransicht, Anhänge, Zeitleisten-Karte, Quellen, Suchtreffer, Mail-Anhänge) öffnet
es rechts im Fenster (Handy: ganzer Bildschirm): PDF im PDF-Betrachter des Browsers (Quelle → richtige Seite),
Bilder direkt, TIFF/BMP als Vorschau vom Server, Mails/Word/ODT/Text als gelesener Text. Code: `betrachter.py`,
`static/betrachter.js`, `templates/_betrachter*.html`, Routen `/dokumente/{id}/ansicht` und `/vorschau` in `web.py`.
Grenzen der Vorschau oben in `betrachter.py` (`MAX_PIXELS`, `MAX_DECODED_BYTES`, `PREVIEW_EDGE`). Zu prüfen im Büro:
große Plan-TIFFs von der Freigabe (Dauer der Umwandlung, Lesbarkeit beim Zoomen) und der PDF-Betrachter des im
Büro benutzten Browsers im Rahmen. Einzelheiten: README „Dokument-Betrachter“, DECISIONS „Dokument-Betrachter“.

## 7e. Dokumentarten und Tippfehler in der Suche

Jedes Dokument hat eine Dokumentart (`dokumentarten.py`): aus dem Titelbereich der ersten Seite, Dateiname nur als
schwacher Hinweis, unbekannte Arten mit bekanntem Kopf („Löschwasserberechnung“) als freier Text; unklare fragt der
Thread `DokumentartWorker` das Sprachmodell (`DOKUMENTART_KI=auto`: nur echte Dienste, einzeln, nie neben einer Frage).
Migration 14 (Spalten `doc_type*` in `documents`); ältere Dokumente trägt derselbe Thread nach (Statusseite,
„Dokumentarten“; ohne Anwendung `python -m projektakte.index`). Suche (`search.py`, `doc_types=TYPES_TOP` auf Suchseite
und API, `TYPES_CANDIDATES` bei Fragen): genannte Art zuerst, neueste zuerst, dann verwandte Arten, dann alles andere –
nichts wird gefiltert. Tippfehler (`tippfehler.py`): Wörter ohne Treffer werden gegen den Wortschatz des Index
korrigiert („meinten Sie …?“). Zu prüfen im Büro: Trefferquote der Regeln auf echten Titelseiten (Dokumentseite zeigt
„aus dem Inhalt: „…““), welche Arten das Modell vorschlägt (`SELECT doc_type, doc_type_method, COUNT(*) FROM documents
GROUP BY 1, 2`), wie lange das Nachtragen und die Modellfragen bei der echten Ablage dauern, ob die Korrekturen passen.
Einzelheiten: README „Suche“, DECISIONS „Dokumentarten und Tippfehler in der Suche“. Letzte DB-Migration: 22.

## 8. Offene Punkte, nach Wichtigkeit

0. **Zuerst Abschnitt 0 lesen** – dort steht die aktuelle Reihenfolge (Bericht auswerten, unsichere Seiten,
   Fotos, alten Lese-Weg entfernen, Antwortqualität messen). Die Punkte hier sind älter.
1. **Schritt 17: mit der lokalen KI messen und Schwellwerte einstellen** (Abschnitt 7). Erst danach
   ist die Antwortqualität im Echtbetrieb belegt. Danach Version 1.0.
2. **Projektstruktur:** fertig und viermal gegengeprüft (Vorschlag mit Bestätigung, Zeichenkodierung,
   Ebene aus dem Vorschlag, „Bitte prüfen“-Hinweise). Bekannte Grenze: Aus Ordnernamen allein ist nicht
   jede Ablage eindeutig – in Prüfungen mit über 150 nachgebauten Ablagen war der Vorschlag meist
   richtig, sonst kein Vorschlag mit Begründung oder ein falscher, der an den Beispielen auffällt.
   Deshalb immer die Beispiele ansehen, bevor man „Übernehmen“ drückt. Mehrere Ordner mit derselben
   Nummer werden zusammen gelesen (Abschnitt 7a); die Bauvorhaben-Ebene ist gebaut
   (`PROJECT_PARENT_DIGITS=4`, Abschnitt 7a) und muss auf der echten Freigabe angesehen werden.
3. **Nicht gelesene Dateitypen:** `.doc`, `.xls`/`.xlsx`, `.msg` (Outlook), `.pptx`, `.dwg`/`.dxf`
   (`.odt`/`.ods`/`.odp` werden seit diesem Stand gelesen). Ablage-Prüfung und Strukturbefehl zeigen, wie
   viele davon in euren Projekten liegen; nach dem ersten Lauf ist `.xlsx` (702) der nächste Kandidat,
   `.msg` kommt kaum vor.
4. **plMail-Seite:** Die Änderungen an plMail beschreibt `docs/plmail-prompt.md`. Das ist der Prompt
   für die KI im plMail-Projekt.
5. **Bildauswertung – offen nach den Messungen vom November** (Abschnitt 7b):
   - Belegung nach `VISION_SKIP_CAD` und dem Rundenwechsel ohne Leerlauf nachmessen; liegt sie weiter deutlich unter
     95 %, Seiten im Voraus in einem eigenen Thread vorbereiten (heute bereitet der Ablauf, der die Seiten losschickt,
     die nächste selbst vor).
   - `VISION_MAX_PIXELS` für große gescannte Pläne (A1/A0 stoßen auch mit 150 dpi an 16 MP, rund 15.000 Bild-Tokens,
     und lassen den Decode kurz einbrechen) – erst nach einer Messung, ob die Beschriftung bei 8 MP lesbar bleibt.
   - (Erledigt am 30.11.: Bilddateien gehen mit höchstens 1664 × 2048 an das Seitenmodell.)
   - Prüfen, welchen `finish_reason` vLLM nach `repetition_detection` meldet (häufige „Antwort abgeschnitten – neuer
     Versuch“ im Log hieße: unnötige zweite Versuche).
   - Ob der OCR-Text dem kleinen Modell hilft oder schadet (Vergleich Bild+Text / nur Bild) – nicht gemessen.
   - **Eigenes Seitenmodell eingebaut** (`VISION_URL`, Abschnitt 7b): noch mit dem echten Dienst zu prüfen und zu
     messen; die Punkte oben (Belegung, `VISION_MAX_PIXELS`, `finish_reason`, OCR-Text als Hilfe) betreffen nur noch
     den Betrieb ohne `VISION_URL`. Offen dazu: ROADMAP 18.
   - Die zwei zeitabhängigen Tests (Abschnitt 2) robust machen.
   - Wenn alles stabil läuft: Pull Request nach `main`.
6. **Ideen, besprochen, nicht gebaut:**
   - **Gründliche Suche:** Für Vollständigkeitsfragen wie „alle Mängel seit 2022“ wird das Projekt in
     Portionen durchgelesen, dann zusammengeführt. Etwa 40 Modellaufrufe je Projekt, einige Minuten.
   - **Projektüberblick:** einmal je Dokument eine kurze Zusammenfassung beim Einlesen, als
     Orientierung für Überblicksfragen.
   - **Vektoren beim Start schneller laden:** Die kompakte Vektorsuche liest beim Start (und nach jedem
     Lauf mit neuen Vektoren) alle Vektoren einmal aus SQLite, um die Bits zu bilden – bei Millionen
     Abschnitten einige Minuten Plattenlesen. Die Bits ließen sich mitspeichern oder nur neue nachladen.
   - **Prefix-Caching auf dem KI-Server** (vLLM `--enable-prefix-caching`).
   - **Verworfen:** pxpipe (Text als Bilder) und Vektoren statt Text an das Sprachmodell. Bringt bei
     deutschem Text nichts und gefährdet exakte Zitate (Abschnitt 9).

## 9. Bekannte Grenzen und Antworten auf häufige Fragen

- **Wird das ganze Projekt in den Kontext geladen?** Nein, das Verfahren heißt RAG: Projektakte sucht
  die passenden Stellen und gibt nur die an das Modell. Ein durchschnittliches Brandschutzprojekt
  sind grob 250.000 Token, ein lokales Modell hat oft 32.000. Selbst wenn es passt, wird es
  langsamer (das Modell liest alles bei jeder Frage neu) und ungenauer. Projektgröße begrenzt die
  Antworten daher nicht. Vollständige Listen liefert die Suchseite (oder später die gründliche
  Suche).
- **Laufen Embedding und Reranker auch in einem Projekt?** Ja, immer. Das Projekt schränkt nur den
  Suchraum ein.
- **Was wird gespeichert?** Text, Abschnitte und Vektoren in SQLite (`DATA_DIR`), Kopien von
  Mail-Anhängen und Sicherungen. Antworten werden nicht gespeichert. Originale bleiben auf dem
  Dateiserver.
- Die Fake-KI beantwortet frei formulierte Fragen nur zu etwa 70 %. Für Vorführungen mit Fragen aus
  dem Publikum die echten Dienste anbinden.
- Markierungen in langen Komposita sind bewusst vorsichtig: lieber keine Markierung als eine falsche.
- Mehrere Geschosse in einer Frage („im 3. und 4. OG“) prüft die Fake-KI nicht einzeln.

## 10. Arbeitsregeln für die Weiterarbeit

- Nach jeder Änderung `sh scripts/test.sh`. Die Suite muss grün sein. Bei Änderungen am Image
  zusätzlich `sh scripts/docker-smoke.sh`.
- Ein Commit je zusammenhängendem Thema, aussagekräftige deutsche Commit-Titel.
- README.md, CHANGELOG.md und DECISIONS.md mitpflegen (DECISIONS: *warum* etwas so gelöst ist).
- Code-Kommentare und Docstrings auf Englisch, alles für Nutzer Sichtbare auf Deutsch.
- Keine Cloud-Dienste, keine Telemetrie, Geheimnisse nur aus Umgebungsvariablen. Keine echten
  Firmendaten ins Repository.
- **`tests/eval_holdout.json` nie öffnen oder zum Abstimmen benutzen**, nur
  `--set holdout --summary-only`.
- Fake-KI: lieber ablehnen als falsch antworten (keine falschen grünen Antworten). Neue Lockerungen
  nur mit Test, dass sie keine falschen Antworten erzeugen.
- Quellordner und Postfächer nur lesen. Nie Mails senden.

## 11. Wo was steht

| Datei | Inhalt |
|---|---|
| `README.md` | Bedienung, alle Einstellungen, Betrieb, Aufbau |
| `deploy/README.md` | Server: Docker Compose, Caddy, SMB, Konten, Zeitlimits, Sicherung |
| `deploy/projektakte.env.example` | Vorlage der Einstellungen |
| `DECISIONS.md` | Entscheidungen mit Begründung |
| `CHANGELOG.md` | Änderungen je Version |
| `ROADMAP.md` | Schritte, offen: 17, Punkte unter 18 (Seitenmodell) und 19 (schlank machen, messen) |
| `docs/ki-dienste.md` | Anbindung und Formate der KI-Dienste |
| `docs/plmail-*.md` | plMail-Anbindung und Prompt für die plMail-Seite |
| `docs/letzter-testlauf.txt` | Ausgabe eines Testlaufs |

## 12. Einstieg für einen neuen Chat

In Claude Code liest die Sitzung `CLAUDE.md` automatisch, die auf diese Datei verweist. Für einen
anderen Chat diesen Text vorweg schicken:

> Wir arbeiten am Repository aunepvp/projektakte, Branch claude/lucid-cerf-h2058c. Lies zuerst
> UEBERGABE.md (Abschnitt 0: aktueller Stand und was ansteht), dann README.md und in DECISIONS.md die letzten drei
> Abschnitte (Seitenmodell, PDFs lesen, Seiten von Hand prüfen). Halte dich an die Arbeitsregeln in UEBERGABE.md,
> Abschnitt 10. Als Nächstes möchte ich: …

Beim Test mit der lokalen KI die Ausgaben aus Abschnitt 7.6 anhängen. Für alles rund um das Seitenmodell die Ausgabe
von `docker compose exec app python -m projektakte.bericht` anhängen (nur Zahlen).
