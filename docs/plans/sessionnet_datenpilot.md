# SessionNet-Datenpilot ab November 2026

**Ausgangsstand 1.0.0.** Der Pilot erprobt, wie BI und RI Dokumentdateien anhand der SessionNet-ID wiederverwenden und Sitzungs- sowie TOP-Verweise unabhängig von der Datei speichern. Er arbeitet mit Kopien der bestehenden SQLite-Bestände unter `tmp/sessionnet-pilot/`. Die regulären Daten und Datenbanken dienen als Lesequelle. Der Pilot umfasst die Sitzungstermine ab **01.11.2026** für `session.melle.info`. BI und RI behalten getrennte Datenbanken, Dokumentwurzeln und Zugriffswege. [Repository-Regeln](../entwicklung/repository_guidelines.md#laufzeitgrenzen)

## Ausgangswerte vom 15.12.2026

Der Pilotlauf bestätigt die Zahlen der Vorprüfung. Maßgeblich ist je Bereich der lokale Dokumentindex mit `sessions.date >= '2026-11-01'`. Jede Zeile in `documents` zählt als Verweis. Die Portal-ID stammt aus dem SessionNet-Link. Pfade zählen einschließlich Sitzungsordner, das Volumen je vorhandenem Pfad einmal.

| Bereich | Sitzungen | TOPs | Verweise | Portal-IDs | Pfade | Fehlende Dateien | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BI | 18 | 255 | 276 | 197 | 276 | 0 | 296.546.333 |
| RI | 28 | 387 | 535 | 321 | 535 | 0 | 687.186.918 |

Alle 18 BI-Sitzungen kommen auch im RI-Bestand vor. Zehn Sitzungen sind nur in RI vorhanden. Fünf RI-Termine sind abgesagt oder verschoben und haben keinen Sitzungsordner. Die 13 RI-Notizen ließen sich zuordnen. Der Bestand enthielt keine Lesezeichen. Der Übernahmetest verwendet synthetische Lesezeichen.

Alle indexierten Verweise passen zu den Manifesten. Pro Bereich gibt es keine Portal-ID mit mehreren SHA-256-Werten. Unterschiedliche IDs können denselben Dateiinhalt haben. Die 276 BI-Pfade enthalten 191 verschiedene Dateiinhalte, die 535 RI-Pfade enthalten 309.

- Drei zusätzliche BI-Sitzungsordner enthalten 64 TOPs und 95 Manifestverweise. Diese Rohdaten sind mitkopiert und im Bericht gesondert erfasst. Sie fehlen im lokalen BI-Index und zählen daher in der Tabelle nicht mit.
- 78 BI- und 69 RI-Dateien in Sitzungsordnern haben weder Index- noch Manifestverweis. Für 41 bzw. 46 davon gibt es anhand der Prüfsumme mögliche Zuordnungen. Alle Dateien bleiben erhalten. Die Einzelprüfung steht aus.

In der Vorprüfung vor dem Pilotlauf löste eine zweite Sitzung für eine bereits vorhandene Dokument-ID erneut einen GET aus. Der Client sucht bisher primär im Manifest und Dateiverzeichnis der aktuellen Sitzung. [Downloadlogik](../../src/fetching/sessionnet_client.py)

## Konkrete Aufgaben

### 1. Pilotbestand isolieren und Ausgangswerte erfassen

**Modell** GPT‑6.3 Astra · High

- [x] Einen Implementierungsbranch vom Stand mit diesem Plan anlegen. Ein- und Ausgabepfade so konfigurieren, dass der Pilot ausschließlich in `tmp/sessionnet-pilot/bi/` und `tmp/sessionnet-pilot/ri/` schreibt. Den RI-Pfadschutz für Datenbank und Dateiauslieferung auch im Pilot durchsetzen. Der reguläre RI-Builder prüft seine Pfade gegen die RI-Wurzel. [RI-Pfadprüfung](../../scripts/build_ri_local_index.py)
- [x] Die bestehenden SQLite-Dateien konsistent sichern und als Ausgangspunkt für die Pilotkopien verwenden. Sitzungen nach Sitzungsdatum auswählen. Lokale Rohdaten, Manifeste und vorhandene Kalenderinformationen übernehmen, die für diesen Ausschnitt gebraucht werden. Für diesen Schritt ausschließlich lokale Quellen verwenden.
- [x] Pro Bereich Sitzungen, TOPs, Dokumentverweise, eindeutige Dokument-IDs, Dateipfade, fehlende Dateien und RI-Notizen/Lesezeichen zählen. Dateigrößen und Prüfsummen erfassen. Gleiche IDs mit verschiedenen Dateiinhalten sowie unklare Zuordnungen einzeln ausweisen. Berichte mit RI-Daten in der geschützten Pilotablage halten.

**Abnahme.** Der Ausgangsbestand ist aus den dokumentierten Quellen erneut herstellbar. BI und RI lassen sich im Pilot getrennt öffnen. Ein Test prüft die Grenzen der Schreibwurzeln.

Am 15.12.2026 bestanden alle zehn gezielten Tests. Die Arbeitskopien der lokalen und der Onlineindizes stimmten nach Datumsauswahl und Pfadanpassung mit den Sicherungen überein. Alle zwölf SQLite-Dateien bestanden die Integritätsprüfung.

#### Pilotbestand erneut herstellen

Aus dem Repository-Stamm mit eingerichteter [Python-Umgebung](../betrieb/einrichtung.md) ausführen. Während der Übernahme die Webanwendung und schreibende Jobs beenden. Die regulären Quellen müssen lokal verfügbar sein. Der Lauf benötigt weder Anmeldung noch Netzwerk.

```bash
python scripts/prepare_sessionnet_pilot.py
```

Der [Pilotaufbau](../../scripts/prepare_sessionnet_pilot.py) liest für BI aus `data/`, für RI aus `data/ri/`. Pro Bereich dienen `db/local_index.sqlite`, der vorhandene Kalenderindex `db/online_session_index.sqlite` und `raw/YYYY/MM/` als Quellen. In RI kommen `notes/notes.sqlite` und `notes/bookmarks.sqlite` hinzu, sofern vorhanden. Der Kalenderindex wird separat nach Datum abgegrenzt. Er kann weitere Termine enthalten.

Die Ablagen `tmp/sessionnet-pilot/bi/` und `tmp/sessionnet-pilot/ri/` haben denselben Aufbau.

- `backup/` enthält vollständige SQLite-Sicherungen vor der Auswahl. Das Skript übernimmt auch ausstehende WAL-Änderungen auf einer privaten Kopie und prüft die Integrität. Die Sicherungen enthalten auch Daten außerhalb des Zeitraums.
- `db/` enthält die gefilterten Arbeitskopien. Die Sitzungspfade zeigen auf den jeweiligen Pilotordner `raw/` mit Sitzungsdaten, Manifesten und Monatskalendern. Die persönlichen RI-Daten liegen weiterhin separat in `ri/notes/`.
- `baseline.json` enthält Zählwerte, Verweise, Größen und Prüfsummen. `issues` nennt Abweichungen je Zuordnung, `conflicting_ids` verschiedene Dateistände je ID und `candidate_ids_by_unlinked_path` mögliche Treffer für Dateien ohne Verweis. Nur der RI-Bericht enthält den Bereichsvergleich und Angaben zu persönlichen Einträgen. Der Pfadschutz im Skript ergänzt die Zugriffsrechte des Dateisystems. Unter WSL auf einem Windows-Laufwerk gelten die dort eingerichteten Rechte auch für die RI-Sicherungen und Berichte.

Die [Klasse Pilot](../../src/indexing/sessionnet_pilot.py) öffnet mit `Pilot("bi").open_index()` oder `Pilot("ri").open_index()` den jeweiligen lokalen Index lesend. `document(session_id, row_id)` prüft Sitzung und lokale Dokumentzeile vor der Pfadauflösung. Die reguläre Weboberfläche und die Builder behalten ihre bisherigen Wurzeln.

Bei vorhandenen Pilotordnern bricht der Aufbau ab. Vor einem Neuaufbau auch unvollständige Ordner getrennt und geschützt beiseitelegen. Bei einer geänderten SQLite-Quelle zunächst die laufenden Schreibvorgänge beenden. Eine erneute Übernahme bildet den dann verfügbaren Quellstand ab.

Die folgende Messung ersetzt beide Berichte aus den vorhandenen Pilotkopien. Den Ausgangsbericht vor späteren Umbauten im jeweiligen Bereich sichern. Der gezielte Test verwendet ausschließlich temporäre Testdaten.

```bash
python scripts/prepare_sessionnet_pilot.py --report-only
python -m pytest -q tests/test_sessionnet_pilot.py
```

### 2. Bestehende SQLite-Struktur erweitern und Dateien zuordnen

**Modell** GPT‑6.3 Astra · Extra High (`xhigh`)

- [ ] In jeder Pilotkopie einen Dokumentdatensatz pro eindeutiger SessionNet-ID vorsehen. Dokumentverweise auf Sitzungen und TOPs separat erfassen. Linktitel und Kategorie am jeweiligen Verweis erhalten, soweit sie je Zuordnung abweichen. Bestehende Schlüssel weiterhin auflösbar halten, soweit UI, PDF-Links, BI-Suche, Analyse und Exporte sie verwenden.
- [ ] Dateistände mit SHA-256 unterscheiden. Pro Bereich und Dokumentversion eine kanonische Datei mit relativem Pfad verwenden. Gleiche ID und gleiche Bytes auf denselben Dateistand verweisen lassen. Verschiedene Bytes derselben ID als getrennte Dateistände erhalten. Manifeste und Sitzungsordner als Herkunftsnachweis mitführen.
- [ ] Fehlende Portal-IDs, fehlende Dateien und mehrdeutige Zuordnungen im Importbericht erfassen. Altverweise so lange auflösbar halten, bis eine eindeutige Zuordnung vorliegt. Vorhandene RI-Kennzeichnungen samt Nachweis übernehmen und alte Dateipfade nur innerhalb der jeweiligen Datenwurzel auflösen. [RI-Dokument-ID und Öffentlichkeitskennzeichnung](../ri/datenablauf.md#dokument-id-und-öffentlichkeitskennzeichnung)
- [ ] Den Import wiederholbar machen. Prüfsumme vor der Übernahme einer Datei prüfen und Datei und Datenbankverweis so veröffentlichen, dass ein Abbruch einen konsistenten, erneut verarbeitbaren Stand hinterlässt. Einen zweiten Lauf und einen unterbrochenen Lauf gezielt testen.

**Abnahme.** Alle Verweise sind erhalten oder mit konkretem Grund im Bericht ausgewiesen. Für nachweislich bytegleiche Kopien existiert im Pilot nur ein kanonischer Dateistand pro Bereich und Dokument-ID. Wiederholte Läufe erzeugen keine zusätzlichen Dateistände oder Verweise.

### 3. Wiederverwendung beim Download erproben

**Modell** GPT‑6.3 Astra · High

- [ ] Vor dem Abruf im Dokumentregister des jeweiligen Bereichs anhand der SessionNet-ID suchen. Eine gefundene Datei bei unverändertem Dateistand auch für eine zweite Sitzung oder einen geänderten TOP-Verweis verwenden. Die Aktualitätsprüfung mit ETag oder Änderungsdatum sowie die etablierte Behandlung abgeschlossener Sitzungen berücksichtigen.
- [ ] Neue oder geänderte Dateistände übernehmen, fehlende Dateien nachladen und den expliziten Neuabruf erhalten. Die RI-Öffentlichkeitsprüfung pro Sitzung auch bei Wiederverwendung ausführen. Den Download im Pilot mit simulierten Portalantworten prüfen.
- [ ] In gezielten Tests die Zahl der GETs mitzählen. Gleiches Dokument in zwei Sitzungen, geänderter Titel, fehlende Datei, geänderter Dateistand, nicht bestätigte Aktualität und expliziter Neuabruf als Fälle abdecken.

**Abnahme.** Eine zweite Sitzung erhält ihren eigenen Verweis auf den vorhandenen Dateistand. Der Test für einen bestätigten unveränderten Dateistand zeigt insgesamt einen Datei-GET. Eine aktualisierte Fassung lässt sich weiterhin abrufen.

### 4. RI-Notizen und Lesezeichen in die Pilotdatenbank übernehmen

**Modell** GPT‑6.3 Astra · High

- [ ] Eigene Tabellen für Notizen und Lesezeichen in der bestehenden RI-Pilotdatenbank anlegen und vorhandene Einträge mit ihren Sitzungs- und TOP-Schlüsseln übernehmen. Die bisherigen Schlüssel soweit möglich beibehalten, mehrdeutige oder fehlende Ziele im Importbericht aufführen. TOP-Zuordnungen an stabilen Schlüsseln festmachen, weil der Indexaufbau SQLite-Zeilennummern neu vergibt. [Heutige TOP-Schlüssel](../../web/core/services/ri_notes.py)
- [ ] Lesen, Bearbeiten und Löschen einschließlich Schutz vor konkurrierenden Notizänderungen in der Pilotoberfläche prüfen. An einer Testsitzung verschiedenfarbige Lesezeichen auf Sitzungs- und TOP-Ebene setzen und erneut laden.
- [ ] Zwei Indexaufbauten und eine Sicherung mit Wiederherstellung erproben. Die Indexaktualisierung muss die persönlichen Tabellen samt Zuordnungen erhalten. Die RI-Datenbank in der Sicherung als Träger persönlicher Arbeitsdaten behandeln. [Heutige RI-Sicherung](../ri/datenablauf.md#persönliche-notizen-und-lesezeichen-sichern)

**Abnahme.** Vorhandene Notizen sind abgeglichen. Die Testmarkierungen und Notizen bleiben nach Indexaufbau und Wiederherstellung am richtigen Ziel.

### 5. Durchgängige Abnahme dokumentieren

**Modell** GPT‑6.2 Sol · High für Regressionstests und Dokumentation. GPT‑6.3 Astra · Extra High (`xhigh`) für die Prüfung von Datenübernahme, Schutzgrenzen und Rückweg.

- [ ] Sitzungslisten, TOP-Ansichten, direkte PDF-Links und bestehende Analyse- und Exportpfade an Beispielen prüfen. Für die BI-Suche mit Fixtures prüfen, dass sich bestehende Dokumentverweise weiterhin auflösen lassen. Eine Sitzung aus beiden Bereichen, eine reine RI-Sitzung, einen gemeinsam verlinkten Dateistand und ein RI-internes Dokument einbeziehen. Die Prüfung umfasst auch die öffentliche Auslieferung beim Zugriff mit RI-Schlüsseln. Landkreis und Qdrant liegen außerhalb des fachlichen Pilotumfangs.
- [ ] Ausgangs- und Zielwerte gegenüberstellen. Sitzungen, TOPs, Dokument-IDs und Zuordnungen, Notizen und Lesezeichen, Dateivolumen, erwartete GETs sowie ungeklärte Fälle dokumentieren. Gezielte Tests ausführen. Den vollständigen PR-Testlauf führt der Nutzer gemäß Repository-Regeln aus. [Testregeln](../../AGENTS.md#test-richtlinien)
- [ ] Rückweg zum regulären 1.0.0-Arbeitsbestand erproben. Erst aus dem abgenommenen Pilotbefund einen separaten Plan für eine spätere Übernahme ableiten. Dort die Migration des gesamten Bestands, Sicherung und Wiederherstellung, Kompatibilität der bestehenden Pfade und die Versionsentscheidung behandeln. Eine inkompatible Übernahme kann 2.0.0 rechtfertigen.

**Abnahme.** Ein Prüfbericht im Pilotverzeichnis enthält den Vorher-/Nachher-Vergleich, die Ergebnisse der gezielten Tests und die offenen Entscheidungen für eine Übernahme.

## Umsetzung mit Codex fortsetzen

Für Arbeitspaket 2 die geprüften Pilotkopien und die beiden Ausgangsberichte sichern. Für Schemaänderungen und den abschließenden Umgang mit inkompatiblen Datenformaten ist Extra High sinnvoll. [OpenAI-Modellauswahl](https://developers.openai.com/api/docs/guides/model-selection?site_locale=en)
