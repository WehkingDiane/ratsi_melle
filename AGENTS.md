# Repository Guidelines

## Projektstruktur & Modulorganisation

- `src/` enthaelt die Python-Pakete fuer Fetching, Parsing, Analyse und Interfaces.
- `scripts/` enthaelt CLI-Einstiegspunkte fuer Datenaufbau, Exporte und Hilfsjobs.
- `web/` enthaelt die aktive Django-Oberflaeche.
- `tests/` enthaelt pytest-Tests und Fixtures.
- `data/` enthaelt Laufzeitdaten und lokale Datenbanken.
- `docs/` enthaelt die nach Funktionen gegliederte Projektdokumentation. Einstieg ist [docs/README.md](docs/README.md); Detailregeln zur Ablage stehen in `docs/entwicklung/repository_guidelines.md`.

## Build-, Test- und Entwicklungsbefehle

- `pip install -r requirements.txt` installiert die Abhaengigkeiten.
- `python scripts/build_bi_local_index.py` baut eine SQLite-DB unter `data/db/local_index.sqlite` aus `data/raw/`.
- `python -m pytest` fuehrt die regulaere Testsuite in `tests/` aus; `live` bleibt standardmaessig ausgeschlossen.
- Weitere workflow-spezifische Kommandos stehen in `README.md` und den passenden Dateien unter `docs/`.

## Coding-Style & Namenskonventionen

- Python-Code nutzt 4 Leerzeichen Einrueckung und `snake_case.py` fuer Module.
- Klassennamen folgen `UpperCamelCase`; oeffentliche Funktionen sollen kurze Docstrings haben.
- Verzeichnisse nutzen `snake_case`.
- Oeffentliche SessionNet-Rohdaten liegen unter `data/raw/YYYY/MM/`, Landkreis-Rohdaten unter `data/raw/landkreis/`. Bestehende Sitzungs-, TOP- und Manifeststrukturen beim Abruf beibehalten.
- Bevorzuge strukturiertes Logging und halte Laufzeitlogs unter `logs/`.

## Test-Richtlinien

- Fuer die normale Entwicklung `python -m pytest -m "not integration and not live"` nutzen; bei betroffenen Workflows zusaetzlich `python -m pytest -m "integration and not live"` ausfuehren.
- Marker nach dem tatsaechlichen Testverhalten vergeben, in gemischten Modulen pro Test. Neue Marker zentral in `pyproject.toml` registrieren und die Struktur klein halten.
- Marker-Bedeutung, Voraussetzungen und Live-Aufrufe stehen in [Testdokumentation](docs/entwicklung/tests.md).

- Tests liegen in `tests/` und heissen `test_*.py`.
- Nutze Fixtures aus `tests/fixtures/` beim Parsen von HTML.
- Fuege Tests fuer neue Parsing- oder Download-Edge-Cases hinzu. Der Agent startet keine vollständige Testsuite (`python -m pytest`) und keinen anderen vollständigen Testsatz; den vollständigen PR-Testlauf führt der Nutzer selbst aus. Für konkrete Änderungen darf der Agent gezielte, schnelle Tests ausführen, sofern der Nutzer nicht darum bittet, Tests ganz zu unterlassen.

## Commit- & Pull-Request-Richtlinien

- Commit-Messages sind kurz, im Imperativ und in Satzform; Englisch und Deutsch kommen vor.
- Agenten sollen regelmaessig kleine, zusammenhaengende Zwischen-Commits erstellen statt grosse Sammel-Commits am Ende.
- Spaetestens vor riskanteren Refactorings, groesseren Dateiedits oder laengeren Arbeitspaketen ist ein sauberer Zwischen-Commit anzulegen.
- PRs sollten die Aenderung, die Testschritte und Auswirkungen auf Daten/Schemata beschreiben.
- Verlinke zugehoerige Issues/Tasks, wenn verfuegbar, und nenne neue Skripte oder Konfigurationsupdates.

## Daten, Sicherheit & Konfiguration

- Keine Secrets, API-Keys oder grosse Download-Daten einchecken; stattdessen `*.template`-Beispiele.
- Rohdaten bleiben unveraendert unter `data/raw/`, abgeleitete Daten unter `data/processed/`.
- Zeilenenden werden ueber `.gitattributes` und `.editorconfig` vereinheitlicht:
  - Quell- und Konfigurationsdateien (u. a. `*.py`, `*.json`, `*.yml`) werden im Repository mit `LF` gefuehrt.
  - Windows-Skripte (`*.bat`, `*.cmd`, `*.ps1`) werden mit `CRLF` gefuehrt.
  - Keine manuellen Massenumstellungen von Zeilenenden ohne expliziten Anlass.

## UI-Gestaltung

Bei neuen oder gestalterisch geänderten Elementen der Django-Oberfläche den Projektskill [ratsi-ui-design](.agents/skills/ratsi-ui-design/SKILL.md) anwenden.

## Dokumentation pflegen

- Nach Aenderungen an GUI, Workflows, Exporten, Datenformaten oder Crawl-Verhalten die betroffenen Fachseiten pruefen und bei Bedarf aktualisieren.
- Fachliche Anleitungen liegen unter `docs/datenabruf/`, `docs/suche/`, `docs/oberflaeche/`, `docs/analyse/` und `docs/ri/`; Betrieb unter `docs/betrieb/`, Entwicklungsregeln unter `docs/entwicklung/`.
- Jede Information hat einen verbindlichen Hauptort. Andere Seiten verlinken dorthin, statt Befehle oder Erklaerungen mehrfach zu pflegen.
- `README.md` bleibt Projektueberblick und Schnellstart. `docs/README.md` dient als zentraler Wegweiser und wird bei neuen oder verschobenen Fachseiten aktualisiert.
- `docs/ist_stand.md` beschreibt den aktuellen Funktionsumfang kompakt und verlinkt auf die Fachseiten. Versionsbezogene Aenderungen gehoeren in `CHANGELOG.md`, geplante Arbeiten unter `docs/plans/`.
- Changelog-Eintraege mit den neuesten Aenderungen oben und kurzen Stichpunkten pro Version pflegen. Historische Angaben anhand von Git oder vorhandener Dokumentation belegen; Aenderungen ohne eigene Version getrennt kennzeichnen.
- Neue Anleitungen beschreiben, soweit zutreffend, Zweck, Voraussetzungen, Schritte, erwartetes Ergebnis und typische Fehler. Befehle gelten aus dem Repository-Stamm. Vorhandene, vorbereitete und geplante Funktionen klar unterscheiden, besonders beim RI-Zugang.
- Unterordner bei mehreren fachlichen Themen mit einem eigenen Einstieg versehen. Weitere Dateien nur bei ausreichendem Inhalt anlegen; Formatbeispiele gehoeren unter `docs/examples/`, zentrale Begriffe nach `docs/glossar.md`.
- Bei geaenderten Aufgaben `docs/plans/project_tasks.md` aktualisieren. Konkrete Aufgaben stehen unter `#### Konkrete Aufgaben`; allgemeine Beschreibungen in einem getrennten Kontextabschnitt. Die Aufgabenliste enthaelt nur das aktuelle RI-Vorhaben; abgeschlossene Arbeiten und andere Zukunftsideen gehoeren nicht hinein.
- Nach Verschieben oder Umbenennen von Dokumenten interne Links und ausgeschriebene Pfadverweise aktualisieren und pruefen. Die Archivierungsregeln gelten auch fuer Dokumentationsdateien.

## Voraussetzungen

- Python 3.14 wird fuer die vollstaendige Umgebung unter Windows und WSL empfohlen; pip ist fuer die Paketinstallation erforderlich.
- Git ist fuer Versionskontrolle und Zusammenarbeit erforderlich.
- Die aktive Weboberflaeche benoetigt kein Tkinter. Einrichtung und Start stehen unter [Einrichtung](docs/betrieb/einrichtung.md).

## Versionspflege

- Das Projekt verwendet `Major.Minor.Patch`; die einzige kanonische Versionsnummer liegt in `VERSION`.
- Solange das Projekt vor `1.0.0` liegt, gelten pragmatisch:
  - Patch erhoehen fuer Fehlerbehebungen, kleinere Erweiterungen und sonstige sichtbare Verhaltensaenderungen, z. B. `0.5.76` auf `0.5.77`.
  - Minor erhoehen und Patch auf null setzen fuer groessere zusammenhaengende Funktionsausbauten oder inkompatible Datenformat-/Konfigurationsaenderungen, z. B. `0.5.76` auf `0.6.0`. Auch ein abgeschlossenes, eigenstaendig nutzbares Teilpaket kann einen Minor-Schritt rechtfertigen; das Gesamtvorhaben muss dafuer nicht fertig sein.
  - Reine Dokumentations- und Testaenderungen sowie interne Refactorings ohne Verhaltensaenderung erhalten keine neue Anwendungsversion.
- Eine Version pro zusammenhaengendem Aenderungspaket vergeben, nicht pro Zwischen-Commit. Die Einordnung bei funktionalen Aenderungen bewusst pruefen.
- Vor dem Zusammenfuehren paralleler Branches die Versionsnummer mit dem Zielbranch abgleichen; bereits vergebene Nummern nicht fuer ein weiteres Aenderungspaket wiederverwenden.
- Versionsaenderung und zugehoerige Changelog-Stichpunkte gemeinsam committen. Noch nicht zugeordnete Aenderungen oben unter `Unveröffentlicht` sammeln.
- Historische Versionsnummern bleiben unveraendert. Die praezisierten Regeln gelten fuer kuenftige Aenderungspakete.
- Eine Versionsnummer allein bedeutet kein veroeffentlichtes Release. `1.0.0` bezeichnet die erste bewusst als stabil freigegebene Fassung.

## Agent-spezifische Anweisungen (verpflichtend)

### Branch-Sicherheit

- NIEMALS auf Branch `main` arbeiten.
- Wenn der aktuelle Branch `main` ist, STOPPEN und zuerst einen neuen Branch erstellen.
- Das Branch-Praefix haengt vom ausfuehrenden Agent ab:
  - **Codex** (OpenAI Codex): Branch MUSS mit `codex/` beginnen.
  - **Claude** (Anthropic Claude Code): Branch MUSS mit `claude/` beginnen.
- Bevorzugte Muster fuer Codex:
  - codex/feature/*kurze-beschreibung*
  - codex/fix/*kurze-beschreibung*
  - codex/security/*kurze-beschreibung*
  - codex/refactor/*kurze-beschreibung*
  - codex/chore/*kurze-beschreibung*
- Bevorzugte Muster fuer Claude:
  - claude/feature/*kurze-beschreibung*
  - claude/fix/*kurze-beschreibung*
  - claude/security/*kurze-beschreibung*
  - claude/refactor/*kurze-beschreibung*
  - claude/chore/*kurze-beschreibung*
- Andere Coding-Agenten verwenden analog ihr eigenes Praefix (z. B. `gemini/`, `gpt/`), sodass immer erkennbar ist, welches System die Aenderungen vorgenommen hat.

### Aenderungsdisziplin

- Vermeide "nur-Format"-Commits (z. B. Zeilenenden/Whitespace), ausser auf Anfrage.

## Regeln zu Entfernen & Refactoring (verpflichtend)

- Dateien bei Refactorings oder Ablösung nicht ersatzlos entfernen. Sicherungen liegen unter `archive/` im Repository-Stamm; `old/` wird nicht mehr als Sicherungsziel verwendet.
- Eine obsolete oder ersetzte Datei vor dem Entfernen aus dem versionierten Pfad mit ihrer relativen Pfadstruktur nach `archive/` kopieren, z. B. `src/modul.py` nach `archive/src/modul.py`. Originaldateiname und Inhalt bleiben erhalten.
- Vor dem Commit die Archivkopie Byte für Byte beziehungsweise per SHA-256 mit dem Stand vor der Änderung vergleichen. Archivkopien nicht nachträglich ändern, außer auf ausdrücklichen Wunsch.
- Python-Dateien (`*.py`) nur mit einer nachweislich bytegleichen Archivkopie aus dem versionierten Pfad entfernen. Ein ersatzloses Löschen ist nur erlaubt, wenn der User es ausdrücklich verlangt.
- `archive/` ist von Git ignoriert. Die lokale Archivkopie separat sichern, wenn sie über den eigenen Rechner hinaus erhalten bleiben soll; Git enthält weiterhin die frühere Version.
- Implementierungsdetails des Refactorings können nach fachlichem Bedarf gewählt werden, solange diese Sicherungsregeln eingehalten werden.

- Typische Fälle:
  - Aufteilen einer großen Datei in mehrere kleinere Module
  - Ersetzen einer Implementierung durch eine neue Architektur
  - Ablösen von Legacy-Logik

## WSL-spezifische Python-Umgebung (optional)

- Wenn `python` fehlt, `python3` und `pip3` verwenden.
- Empfohlenes Setup:
  - Unter WSL die virtuelle Umgebung `.venv-wsl` verwenden.
  - Unter Windows die virtuelle Umgebung `.venv` verwenden.
  - WSL-Setup: `python3.14 -m venv .venv-wsl`
  - Aktivieren unter WSL: `source .venv-wsl/bin/activate`
  - `python -m pip install -r requirements.txt`
- Bei Paketinstallationen oder Testlaeufen unter WSL ggf. mit laengerem Timeout arbeiten.
