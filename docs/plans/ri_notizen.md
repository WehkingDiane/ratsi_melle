# Persönliche Notizen im Ratsbereich

Stand 01.12.2026 · Geplant für den lokalen Einzelplatzbetrieb.

Im Kopf der RI-Sitzungsansicht öffnet **Sitzungsnotiz** ein Textfeld. Bei jedem Tagesordnungspunkt öffnet **TOP-Notiz** das zugehörige Textfeld. Beide Schaltflächen sollen ein Notizblock-Symbol und eine sichtbare Beschriftung erhalten. Für die erste Fassung ist je Sitzung und je TOP ein persönlicher, bearbeitbarer Freitext vorgesehen.

#### Konkrete Aufgaben

Die Pakete der Reihe nach bearbeiten und jeweils nach Prüfung des beschriebenen Ergebnisses abhaken.

- [ ] **1. Zuordnung festlegen.** An lokalen RI-Daten prüfen, welche Quellkennung einen TOP innerhalb seiner Sitzung dauerhaft identifiziert. Öffentliche und nicht öffentliche Punkte mit gleicher laufender Nummer sowie nachträgliche Umnummerierung berücksichtigen. Schlüsselwahl und Verhalten bei uneindeutiger Zuordnung hier festhalten. Eine neue Sitzungsnummer bezeichnet eine eigenständige Sitzung.
- [ ] **2. Speicher einrichten.** Notizen im lokalen RI-Bestand unabhängig von den neu erzeugbaren Sitzungsindizes speichern. Mit einer Sitzungsnotiz und zwei verschiedenen TOP-Notizen prüfen, dass Texte und Zuordnung einen erneuten Download und Indexaufbau überstehen. Entfällt ein TOP, darf seine Notiz keinem anderen Punkt zufallen.
- [ ] **3. Sitzungsnotiz anbinden.** Im Sitzungskopf den Editor mit Speichern und Abbrechen ergänzen. Über eine CSRF-geschützte RI-Route die Sitzung prüfen und die Notiz speichern. Nach erneutem Öffnen erscheint der gespeicherte Text. Abbrechen erhält den alten Stand. Bei einem Speicherfehler bleibt die Eingabe sichtbar.
- [ ] **4. TOP-Notizen anbinden.** Den Editor je TOP wiederverwenden, Nummer und Titel anzeigen und nach dem Speichern zum bearbeiteten Punkt zurückkehren. Die Zugehörigkeit zur Sitzung serverseitig prüfen. Änderungen an einem TOP lassen die Sitzungsnotiz und die übrigen TOP-Notizen unberührt.
- [ ] **5. Bedienung und Bereichstrennung abnehmen.** In einer lokalen Sitzung, etwa dem Verwaltungsausschuss 8178, beide Notizarten per Tastatur anlegen, bearbeiten und erneut öffnen. Vorhandene Notizen müssen bereits am Button erkennbar sein. Mit synthetischem Text prüfen, dass die gemeinsame Detailansicht im BI keine Notizbedienung oder Inhalte ausgibt und öffentliche Suche und Exporte den Text nicht enthalten.
- [ ] **6. Bedienung und Sicherung dokumentieren.** Die abgenommene Bedienung in der [RI-Oberflächenanleitung](../ri/oberflaeche.md) beschreiben. Im [RI-Datenablauf](../ri/datenablauf.md) Speicherort, Sicherung und Wiederherstellung festhalten. Anschließend den Fortschritt in den [Projektaufgaben](project_tasks.md) nachführen.
