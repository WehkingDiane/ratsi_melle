"""Erstelle den lokalen SessionNet-Pilot ab November 2026 ohne Portalzugriff."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.indexing.sessionnet_inventory import inventory
from src.indexing.sessionnet_pilot import Pilot, checked, copy_raw, prepare_databases


def write_reports() -> None:
    """Refresh reports from pilot copies only. Cross-area facts stay inside RI."""
    bi_ids = set()
    for area in ("bi", "ri"):
        pilot = Pilot(area)
        report = inventory(pilot)
        ids = {s["session_id"] for s in report["sessions"]}
        if area == "bi":
            bi_ids = ids
        else:
            report["comparison"] = {
                "both": len(bi_ids & ids), "bi_only": len(bi_ids - ids), "ri_only": len(ids - bi_ids)
            }
        dest = checked(pilot.root / "baseline.json")
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=pilot.root, delete=False) as out:
            json.dump(report, out, ensure_ascii=False, indent=2)
            out.write("\n")
        Path(out.name).replace(dest)
        print(dest)


def main(argv=None) -> None:
    """Prepare both areas from fixed sources or repeat the offline measurement."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-only", action="store_true",
                        help="Nur baseline.json aus vorhandenen Pilotkopien neu erzeugen.")
    args = parser.parse_args(argv)
    pilots = (Pilot("bi"), Pilot("ri"))
    if not args.report_only:
        if any(pilot.root.exists() for pilot in pilots):
            parser.error("Pilotordner bereits vorhanden. Bestand vor einem Neuaufbau separat sichern.")
        for pilot in pilots:
            prepare_databases(pilot)
            copy_raw(pilot)
    write_reports()


if __name__ == "__main__":
    main()
