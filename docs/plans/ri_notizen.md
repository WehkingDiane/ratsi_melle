# Persönliche Notizen im Ratsbereich

Stand 01.12.2026 · Für den lokalen Einzelplatzbetrieb umgesetzt. Die Schaltflächen verwenden ein Notizblock-Symbol ohne sichtbaren Text mit zugänglichem Namen für Screenreader und wechseln den Inhalt des gemeinsamen Notizbereichs.

Der lokale Katalog und die gespeicherten TOP-Zusammenfassungen führen keine beständige TOP-ID. Die Zuordnung verwendet daher Sitzungsnummer, vollständige TOP-Nummer einschließlich Ö/N und Titel. Nach einer Umnummerierung oder Titeländerung bleibt der alte Text gespeichert und wird nicht automatisch übertragen. Bei fehlenden oder doppelt vorkommenden Schlüsseln erscheint kein TOP-Editor.

Die Browserprüfung am 01.12.2026 verwendete den lokalen Verwaltungsausschuss 8178 und einen temporären Notizspeicher. Sitzungs- und TOP-Editor wurden per Tastatur geöffnet, mit synthetischem Text gespeichert und nach erneutem Laden geprüft. Der gezielte Django-Test deckt zusätzlich geänderte Index-Zeilen-IDs, Bearbeitungskonflikte, Leeren einer Notiz und die Ablehnung eines überholten TOP-Schlüssels ab.

#### Konkrete Aufgaben

Die Pakete der Reihe nach bearbeiten und jeweils nach Prüfung des beschriebenen Ergebnisses abhaken.

- [x] **1. Zuordnung festlegen.** An lokalen RI-Daten prüfen, welche Quellkennung einen TOP innerhalb seiner Sitzung dauerhaft identifiziert. Öffentliche und nicht öffentliche Punkte mit gleicher laufender Nummer sowie nachträgliche Umnummerierung berücksichtigen. Schlüsselwahl und Verhalten bei uneindeutiger Zuordnung hier festhalten. Eine neue Sitzungsnummer bezeichnet eine eigenständige Sitzung.
- [ ] **2. Persistenz im realen Abruf abnehmen.** Notizen im lokalen RI-Bestand unabhängig von den neu erzeugbaren Sitzungsindizes speichern. Mit einer Sitzungsnotiz und zwei verschiedenen TOP-Notizen prüfen, dass Texte und Zuordnung einen erneuten Download und Indexaufbau überstehen. Entfällt ein TOP, darf seine Notiz keinem anderen Punkt zufallen.
- [x] **3. Sitzungsnotiz anbinden.** Im Sitzungskopf den Editor mit Speichern und Abbrechen ergänzen. Über eine CSRF-geschützte RI-Route die Sitzung prüfen und die Notiz speichern. Nach erneutem Öffnen erscheint der gespeicherte Text. Abbrechen erhält den alten Stand. Bei einem Speicherfehler bleibt die Eingabe sichtbar.
- [x] **4. TOP-Notizen anbinden.** Den Editor je TOP wiederverwenden, Nummer und Titel anzeigen und nach dem Speichern zum bearbeiteten Punkt zurückkehren. Die Zugehörigkeit zur Sitzung serverseitig prüfen. Änderungen an einem TOP lassen die Sitzungsnotiz und die übrigen TOP-Notizen unberührt.
- [ ] **5. Öffentliche Ansichten und Exporte abnehmen.** Mit synthetischem Text prüfen, dass die gemeinsame Detailansicht im BI keine Notizbedienung oder Inhalte ausgibt und öffentliche Suche und Exporte den Text nicht enthalten.
- [x] **6. Bedienung und Sicherung dokumentieren.** Die abgenommene Bedienung in der [RI-Oberflächenanleitung](../ri/oberflaeche.md) beschreiben. Im [RI-Datenablauf](../ri/datenablauf.md) Speicherort, Sicherung und Wiederherstellung festhalten. Anschließend den Fortschritt in den [Projektaufgaben](project_tasks.md) nachführen.
