---
name: ratsi-ui-design
description: Neue und geänderte Bedienelemente, Ansichten und Layouts der Django-Oberfläche von Ratsi Melle an vorhandenen BI-, RI- und gemeinsamen UI-Mustern ausrichten.
---

# UI-Elemente an der bestehenden Oberfläche ausrichten

Lies die [gemeinsamen Darstellungsregeln](../../../docs/entwicklung/ui_guidelines.md). Suche vor dem Entwurf die bestehende Ansicht mit der ähnlichsten Aufgabe. Vergleiche etwa ein neues RI-Statuspanel mit dem BI-Datenstatus oder eine neue Bearbeitungsaktion mit einem bestehenden Formular. Folge ausdrücklichen Gestaltungswünschen des Nutzers.

- Verfolge die Referenz vom Template bis zum verwendeten Include und CSS. Prüfe zuerst [gemeinsame Partials](../../../web/core/templates/core/partials) für Felder, Panelköpfe, Meldungen und Jobausgaben. Bei Sitzungsansichten verwenden BI und RI gemeinsame Templates unter [analysis](../../../web/analysis/templates/analysis).
- Übernimm die Klassen und Aktionsrollen der Referenz. Beispielsweise verwendet Speichern `button primary`, Abbrechen `button utility`. Ein neues Icon ohne sichtbaren Text braucht einen zugänglichen Namen, einen erkennbaren Tastaturfokus und eine ausreichend große Klickfläche.
- Nutze für Farben, Abstände und Größen die Variablen aus [base.css](../../../web/core/static/core/css/base.css). Ergänze fehlendes Verhalten am passenden Baustein. Halte bereichsspezifische Daten und Aktionen beim zuständigen Feature, auch wenn BI und RI die Darstellung teilen.
- Vergleiche das Ergebnis mit der Referenz bei breiter und schmaler Ansicht. Prüfe die für das Element relevanten Zustände, etwa Tastaturbedienung, leere Inhalte oder lange TOP-Titel. Prüfe bei Änderungen an einem gemeinsamen Baustein auch dessen Verwendung im anderen Bereich. Layout und Bedienung lassen sich mit lokalen Daten oder Fixtures ohne Live-Auftrag beurteilen.
