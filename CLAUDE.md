# Projektakte – Hinweise für KI-Sitzungen

Lies zuerst **UEBERGABE.md** – Abschnitt 0 nennt den aktuellen Stand, was ansteht und die Fallen der letzten
Sitzung –, dann README.md und in DECISIONS.md mindestens die letzten drei Abschnitte (Seitenmodell, PDFs lesen,
Seiten von Hand prüfen).

Ziel des Nutzers: Fragen zu Projekten mit fundierten, zitierten Antworten. Die Indexierung muss dafür selbst hochwertig
sein. Er will ein schlankes Projekt ohne halb fertige Stränge; Entscheidungen treffen und in DECISIONS.md begründen,
nur fragen, wo nur er entscheiden kann.

Arbeitsregeln (Details in UEBERGABE.md, Abschnitt 10):
- Nach jeder Änderung `sh scripts/test.sh` – die Suite muss grün sein; bei Image-Änderungen auch
  `sh scripts/docker-smoke.sh`.
- Ein Commit je Thema, deutsche Commit-Titel; README.md, CHANGELOG.md, DECISIONS.md mitpflegen.
- Code-Kommentare auf Englisch, alles für Nutzer Sichtbare auf Deutsch.
- Keine Cloud-Dienste, keine Telemetrie, Geheimnisse nur aus Umgebungsvariablen, keine echten
  Firmendaten im Repository; Quellordner und Postfächer nur lesen, nie Mails senden.
- `tests/eval_holdout.json` nie öffnen oder zum Abstimmen benutzen – nur
  `python -m projektakte.evaluate --set holdout --summary-only`.
- Fake-KI: lieber ablehnen als falsch antworten.
- Die echten KI-Dienste und der Server des Nutzers sind nur im Büronetz erreichbar; Messungen liefert der Nutzer
  (UEBERGABE.md, Abschnitt 7). Zahlen zum Bestand: `python -m projektakte.bericht` (nur Zählungen).
- Für das Seitenmodell (`VISION_URL`) gibt es bewusst keinen Fake-Dienst: reine Logik mit einem kleinen
  Stellvertreter-Objekt testen, den Dienst selbst nur mit `tests/test_seitenmodell_real.py` beim Nutzer.
- Keine unsichtbaren Zeichen im Quelltext (keine Backslash-u-Escapes in Werkzeug-Eingaben; `chr()` oder Konstanten).
- Änderungen, die schon gelesene PDFs betreffen, brauchen eine neue Profilmarke (`extract.PAGE_MODEL_MARK`) und lesen
  alles neu – bündeln.
