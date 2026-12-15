# Dokumentation

## Was möchtest du tun?

| Ziel | Einstieg |
| --- | --- |
| Anwendung einrichten und starten | [Einrichtung](betrieb/einrichtung.md) |
| Öffentliche Daten herunterladen | [Datenabruf](datenabruf/README.md) |
| Suche nutzen und Indizes pflegen | [Suche](suche/README.md) |
| Sitzungen ansehen und Datenjobs starten | [Weboberfläche](oberflaeche/README.md) |
| Analysen vorbereiten und Ergebnisse lesen | [Analyse](analyse/README.md) |
| Ratsbereich einrichten und Daten abrufen | [Zugangsanleitung](ri/zugang.md), [CLI-Datenablauf](ri/datenablauf.md), [Web-Datenpflege](ri/oberflaeche.md) und [Umsetzungsstand](ri/README.md) |
| Datenpfade oder Fehler untersuchen | [Datenpflege](betrieb/datenpflege.md) und [Fehlerbehebung](betrieb/fehlerbehebung.md) |
| Am Projekt entwickeln | [Repository-Regeln](entwicklung/repository_guidelines.md), [Tests](entwicklung/tests.md), [UI-Regeln](entwicklung/ui_guidelines.md) |

## Überblick und Planung

- [Ist-Stand](ist_stand.md): aktueller Funktionsumfang
- [Aktuelle RI-Aufgaben](plans/project_tasks.md): verbleibende Arbeiten des Ausbauvorhabens
- [SessionNet-Datenpilot ab November 2026](plans/sessionnet_datenpilot.md) – Ablauf für Dokumentwiederverwendung, SQLite und RI-Arbeitsdaten
- [Notizfunktion im Ratsbereich](ri/oberflaeche.md#persönliche-notizen) – Bedienung der Sitzungs- und TOP-Notizen
- [RI-Oberfläche](ri/oberflaeche.md): vorhandene Datenpflege, Sitzungsansichten und Jobabläufe
- [Navigationsentwurf](plans/navigation.md): aktuelle und geplante Navigation
- [Aufräumplanung](plans/aufraeumen.md): zurückgestellte Einordnung temporärer Prüfartefakte und Diagnoseskripte
- [Changelog](../CHANGELOG.md): ausgewählte Versionsänderungen
- [Glossar](glossar.md): zentrale Begriffe

## Dokumentation pflegen

Jede Information hat einen Hauptort im passenden Fachbereich. Andere Seiten verlinken dorthin. Die Projekt-README enthält Schnellstart und Einstieg; der Ist-Stand bleibt eine kurze Gesamtübersicht. Planungen und Versionshistorie werden getrennt geführt.

Neue Anleitungen beschreiben Zweck, Voraussetzungen, Schritte, erwartetes Ergebnis und typische Fehler, soweit diese Punkte zutreffen. Befehle gelten aus dem Repository-Stamm. Bei RI-Funktionen zwischen vorhanden, vorbereitet und geplant unterscheiden. Unterordner erhalten bei mehreren fachlichen Themen einen eigenen Einstieg; weitere Dateien entstehen bei ausreichendem Inhalt. Versionierte Formatbeispiele liegen unter `examples/`.
