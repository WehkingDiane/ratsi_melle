# SessionNet-Datenpilot ab November 2026

**Ausgangsstand 1.0.0.** Der Pilot erprobt, wie BI und RI Dokumentdateien anhand der SessionNet-ID wiederverwenden und Sitzungs- sowie TOP-Verweise unabhängig von der Datei speichern. Er arbeitet mit Kopien der bestehenden SQLite-Bestände unter `tmp/sessionnet-pilot/`. Die regulären Daten und Datenbanken dienen als Lesequelle. Der Pilot umfasst die Sitzungstermine ab **01.11.2026** für `session.melle.info`. BI und RI behalten getrennte Datenbanken, Dokumentwurzeln und Zugriffswege. [Repository-Regeln](../entwicklung/repository_guidelines.md#laufzeitgrenzen)

| Lokaler Bestand am 15.12.2026 | Sitzungen | Dokumentverweise | Eindeutige Dokument-IDs |
| --- | ---: | ---: | ---: |
| BI | 18 | 276 | 197 |
| RI | 28 | 535 | 321 |

Alle 18 BI-Sitzungen kommen auch im RI-Bestand vor. Zehn Sitzungen sind nur in RI vorhanden. Im Zeitraum lagen 13 RI-Notizen und keine gespeicherten Lesezeichen vor. Beim Pilotstart die Zahlen erneut ermitteln und Lesezeichen mit synthetischen Testdaten prüfen. In der Bestandsprüfung löste eine zweite Sitzung für eine bereits vorhandene Dokument-ID erneut einen GET aus. Der Client sucht bisher primär im Manifest und Dateiverzeichnis der aktuellen Sitzung. [Downloadlogik](../../src/fetching/sessionnet_client.py)

## Konkrete Aufgaben

### 1. Pilotbestand isolieren und Ausgangswerte erfassen

**Modell** GPT‑6.3 Astra · High

- [ ] Einen Implementierungsbranch vom Stand mit diesem Plan anlegen. Ein- und Ausgabepfade so konfigurieren, dass der Pilot ausschließlich in `tmp/sessionnet-pilot/bi/` und `tmp/sessionnet-pilot/ri/` schreibt. Den RI-Pfadschutz für Datenbank und Dateiauslieferung auch im Pilot durchsetzen. Der reguläre RI-Builder prüft seine Pfade gegen die RI-Wurzel. [RI-Pfadprüfung](../../scripts/build_ri_local_index.py)
- [ ] Die bestehenden SQLite-Dateien konsistent sichern und als Ausgangspunkt für die Pilotkopien verwenden. Sitzungen nach Sitzungsdatum auswählen. Lokale Rohdaten, Manifeste und vorhandene Kalenderinformationen übernehmen, die für diesen Ausschnitt gebraucht werden. Für diesen Schritt ausschließlich lokale Quellen verwenden.
- [ ] Pro Bereich Sitzungen, TOPs, Dokumentverweise, eindeutige Dokument-IDs, Dateipfade, fehlende Dateien und RI-Notizen/Lesezeichen zählen. Dateigrößen und Prüfsummen erfassen. Gleiche IDs mit verschiedenen Dateiinhalten sowie unklare Zuordnungen einzeln ausweisen. Berichte mit RI-Daten in der geschützten Pilotablage halten.

**Abnahme.** Der Ausgangsbestand ist aus den dokumentierten Quellen erneut herstellbar. BI und RI lassen sich im Pilot getrennt öffnen. Ein Test prüft die Grenzen der Schreibwurzeln.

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

## Umsetzung mit Codex starten

Für den Einstieg **GPT‑6.3 Astra mit High** wählen. Falls dieses Modell im Modellwähler fehlt, eignet sich **GPT‑6.2 Sol mit High** für Bestandsaufnahme und gezielte Prüfungen. Für Schemaänderungen und den abschließenden Umgang mit inkompatiblen Datenformaten ist Extra High sinnvoll. [OpenAI-Modellauswahl](https://developers.openai.com/api/docs/guides/model-selection?site_locale=en)

> Lies `AGENTS.md` und `docs/plans/sessionnet_datenpilot.md`. Lege einen Codex-Implementierungsbranch an und setze Arbeitspaket 1 um. Verwende die regulären Daten als Lesequelle und schreibe Pilotdaten und Berichte unter `tmp/sessionnet-pilot/`. Prüfe den abgegrenzten BI- und RI-Bestand ab dem 01.11.2026, dokumentiere die Ausgangswerte und committe den geprüften Zwischenstand.
