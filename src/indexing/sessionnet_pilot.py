"""Isolated local SessionNet snapshots. Never open a regular database for writing."""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path, PureWindowsPath
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from src.paths import REPO_ROOT

START = date(2026, 11, 1)
LOCAL = "db/local_index.sqlite"
ONLINE = "db/online_session_index.sqlite"


def checked(path: Path) -> Path:
    """Reject traversal and redirected components, including the pilot root itself."""
    if ".." in path.parts or path.resolve() != path:
        raise ValueError("Pfad außerhalb der vorgesehenen Pilot- oder Quellablage.")
    return path


def digest(path: Path, algorithm: str = "sha256") -> str:
    """Hash a file without loading the complete document into memory."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def portal_url(url: str, area: str) -> bool:
    """Accept only the requested area of the Melle installation."""
    try:
        parts = urlsplit(url)
        return parts.hostname == "session.melle.info" and parts.path.lower().startswith(f"/{area}/")
    except ValueError:
        return False


@dataclass(frozen=True)
class Pilot:
    """Bind all input and output to one fixed area, independent of the working directory."""

    area: str

    def __post_init__(self):
        if self.area not in ("bi", "ri"):
            raise ValueError("Unbekannter Pilotbereich.")

    @property
    def source(self) -> Path:
        return checked(REPO_ROOT / ("data/ri" if self.area == "ri" else "data"))

    @property
    def relative_root(self) -> Path:
        return Path("tmp/sessionnet-pilot") / self.area

    @property
    def root(self) -> Path:
        return checked(REPO_ROOT / self.relative_root)

    def create(self) -> None:
        """Only write into a newly created tree. Never reuse a previous pilot."""
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)

    def open_index(self) -> sqlite3.Connection:
        """Open this area's prepared local catalogue read-only."""
        path = checked(self.root / LOCAL)
        return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)

    def document(self, session_id: str, row_id: int) -> Path | None:
        """Resolve a file only through its session and local catalogue row."""
        with closing(self.open_index()) as db:
            row = db.execute(
                "SELECT session_path, local_path FROM sessions JOIN documents USING(session_id) "
                "WHERE session_id=? AND documents.id=?", (session_id, row_id)
            ).fetchone()
        if not row or not all(row):
            return None
        try:
            session = checked(REPO_ROOT / row[0].replace("\\", "/"))
            session.relative_to(self.root / "raw")
            path = checked(session / relative_document(row[1]))
            if session != self.root / "raw" and path.is_file() and path.stat().st_size:
                return path
        except (OSError, ValueError, RuntimeError):
            pass
        return None


def relative_document(value: str) -> Path:
    """Allow only portable file names relative to a session directory."""
    path = Path(value.replace("\\", "/"))
    if not path.parts or PureWindowsPath(value).anchor or ".." in path.parts or ":" in value:
        raise ValueError("Ungültiger Dokumentpfad.")
    return path


def _snapshot(source: Path, backup: Path) -> None:
    # Even mode=ro can create or change SQLite's shared-memory file. Replay the
    # WAL only on a private copy and reject a changing source or hot journal.
    wal = source.with_name(source.name + "-wal")
    journal = source.with_name(source.name + "-journal")

    def fingerprints():
        if checked(journal).exists():
            raise ValueError("Aktives SQLite-Journal. Schreibvorgänge zuerst beenden.")
        return {p: digest(checked(p)) for p in (source, wal) if p == source or checked(p).exists()}

    backup.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=backup.parent) as temp:
        before = fingerprints()
        for path, checksum in before.items():
            copy = Path(temp) / path.name
            shutil.copyfile(path, copy)
            if digest(copy) != checksum:
                raise ValueError("SQLite-Quelle während der Sicherung geändert.")
        if before != fingerprints():
            raise ValueError("SQLite-Quelle während der Sicherung geändert.")
        with closing(sqlite3.connect(Path(temp) / source.name)) as original, \
                closing(sqlite3.connect(backup)) as saved:
            original.backup(saved)
            saved.execute("PRAGMA journal_mode=DELETE")
            _check_integrity(saved)


def _check_integrity(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite-Integritätsprüfung fehlgeschlagen.")


def _session_folder(pilot: Pilot, stored: str) -> Path:
    path = checked(REPO_ROOT / stored.replace("\\", "/"))
    relative = path.relative_to(pilot.source / "raw")
    if len(relative.parts) != 3 or not all(p.isdigit() for p in relative.parts[:2]):
        raise ValueError("Kein SessionNet-Sitzungsordner.")
    return relative


def _limit_index(db: sqlite3.Connection, pilot: Pilot, *, online: bool) -> set[str]:
    keep = set()
    for sid, day, url, folder in db.execute("SELECT session_id,date,detail_url,session_path FROM sessions"):
        if not day or date.fromisoformat(day) < START or (url and not portal_url(url, pilot.area)):
            continue
        keep.add(sid)
        new_path = None
        if folder and not online:
            relative = _session_folder(pilot, folder)
            new_path = (pilot.relative_root / "raw" / relative).as_posix()
        db.execute("UPDATE sessions SET session_path=? WHERE session_id=?", (new_path, sid))

    # Analysis content and prompt paths do not belong to the pilot.
    for table in ("analysis_outputs", "analysis_jobs"):
        if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (table,)).fetchone():
            db.execute(f"DELETE FROM {table}")
    for table in ("documents", "agenda_items", "sessions"):
        _retain(db, table, keep)
    if online:
        db.execute("UPDATE documents SET local_path=NULL")
    return keep


def _retain(db: sqlite3.Connection, table: str, ids: set[str]) -> None:
    db.executemany(
        f"DELETE FROM {table} WHERE session_id IS ?",
        [(sid,) for sid, in db.execute(f"SELECT DISTINCT session_id FROM {table}") if sid not in ids],
    )


def prepare_databases(pilot: Pilot) -> set[str]:
    """Back up catalogues and RI side databases, then scope independent working copies."""
    pilot.create()
    files = [LOCAL, ONLINE]
    if pilot.area == "ri":
        files.extend(["notes/notes.sqlite", "notes/bookmarks.sqlite"])
    ids = set()
    for name in files:
        source = checked(pilot.source / name)
        if name != LOCAL and not source.exists():
            continue
        backup = checked(pilot.root / "backup" / name)
        dest = checked(pilot.root / name)
        _snapshot(source, backup)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(backup, dest)
        with closing(sqlite3.connect(dest)) as db:
            db.execute("PRAGMA temp_store=MEMORY")
            with db:
                if name in (LOCAL, ONLINE):
                    selected = _limit_index(db, pilot, online=name == ONLINE)
                    if name == LOCAL:
                        ids = selected
                else:
                    _retain(db, dest.stem, ids)
            db.execute("VACUUM")
            _check_integrity(db)
    return ids


def _copy_file(source: Path, dest: Path) -> None:
    checked(source)
    checked(dest).parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, dest.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
    shutil.copystat(source, dest)
    if digest(source) != digest(dest):
        raise ValueError("Rohdaten während der Übernahme geändert.")


def copy_raw(pilot: Pilot) -> None:
    """Copy selected local folders and independently dated manifests plus monthly calendars."""
    source = checked(pilot.source / "raw")
    dest = checked(pilot.root / "raw")
    dest.mkdir()
    with closing(pilot.open_index()) as db:
        rows = db.execute("SELECT session_id, date, session_path FROM sessions").fetchall()
    folders = {
        Path(folder).relative_to(pilot.relative_root / "raw")
        for _, _, folder in rows if folder
    }
    months = {Path(day[:4], day[5:7]) for _, day, _ in rows}
    # A download may already exist even when the local index has not been refreshed.
    for year in source.glob("[0-9][0-9][0-9][0-9]"):
        if int(year.name) < START.year:
            continue
        for month in checked(year).glob("[0-9][0-9]"):
            for folder in checked(month).glob("????-??-??*"):
                relative = folder.relative_to(source)
                if relative in folders or not checked(folder).is_dir():
                    continue
                manifest = checked(folder / "manifest.json")
                if not manifest.is_file():
                    continue
                session = json.loads(manifest.read_bytes())["session"]
                if date.fromisoformat(session["date"]) < START:
                    continue
                if portal_url(session.get("detail_url") or "", pilot.area):
                    folders.add(relative)

    for relative in sorted(folders):
        months.add(relative.parent)
        folder = checked(source / relative)
        if folder.is_dir():
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    _copy_file(path, dest / path.relative_to(source))
    for relative in sorted(months):
        month = checked(source / relative)
        for path in [*month.glob("*_overview.html"), month / "calendar_changes.json"]:
            if checked(path).is_file():
                _copy_file(path, dest / path.relative_to(source))
