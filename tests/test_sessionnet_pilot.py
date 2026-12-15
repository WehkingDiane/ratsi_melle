"""Synthetic local catalogues for the isolated SessionNet pilot."""

from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

from src.indexing import sessionnet_pilot as pilot
from src.indexing.sessionnet_pilot import LOCAL, Pilot, prepare_databases

pytestmark = pytest.mark.integration


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(pilot, "REPO_ROOT", tmp_path)
    return tmp_path


def catalogue(area):
    path = area.source / LOCAL
    path.parent.mkdir(parents=True)
    session = area.source / "raw/2026/11/2026-11-01-test-1"
    session.mkdir(parents=True)
    (session / "file.pdf").write_bytes(b"test")
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE sessions(session_id TEXT PRIMARY KEY, date, detail_url, session_path);
            CREATE TABLE documents(id INTEGER PRIMARY KEY, session_id, local_path, url, agenda_item, sha1);
            CREATE TABLE agenda_items(session_id, number, title);
            INSERT INTO sessions VALUES('old','2026-10-31','','');
            INSERT INTO sessions VALUES('foreign','2026-12-01','https://other.invalid/ri/','');
            INSERT INTO sessions VALUES('calendar','2026-12-10','',NULL);
            INSERT INTO agenda_items VALUES('old','1','Old'),('1','1','Test');
            INSERT INTO documents VALUES(7,'old','old.pdf','',NULL,NULL);
        """)
        db.execute("INSERT INTO sessions VALUES('1','2026-11-01',?,?)", (
            f"https://session.melle.info/{area.area}/session",
            str(session.relative_to(pilot.REPO_ROOT)).replace("/", "\\"),
        ))
        db.execute("INSERT INTO documents VALUES(8,'1','file.pdf',?,'1',NULL)",
                   (f"https://session.melle.info/{area.area}/getfile.asp?id=42",))
    return session


def test_private_backups_include_wal_and_limit_by_date(repo):
    area = Pilot("ri")
    catalogue(area)
    with closing(sqlite3.connect(area.source / LOCAL)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("INSERT INTO sessions VALUES('wal','2027-01-01','',NULL)")
        db.commit()

        def regular_files():
            return {f: f.read_bytes() for f in area.source.rglob("*") if f.is_file()}

        before = regular_files()
        assert prepare_databases(area) == {"1", "calendar", "wal"}
        assert regular_files() == before
    with closing(sqlite3.connect(area.root / "backup" / LOCAL)) as saved:
        assert saved.execute("SELECT COUNT(*) FROM sessions").fetchone() == (5,)
    with closing(area.open_index()) as copy:
        assert copy.execute("SELECT session_id FROM agenda_items").fetchall() == [("1",)]
        assert copy.execute("SELECT id FROM documents").fetchall() == [(8,)]
        with pytest.raises(sqlite3.OperationalError):
            copy.execute("DELETE FROM sessions")
    with pytest.raises(FileExistsError):
        prepare_databases(area)


@pytest.mark.parametrize("redirect", ["tmp", "tmp/sessionnet-pilot", "tmp/sessionnet-pilot/ri"])
def test_writes_cannot_escape_through_parent_or_area(repo, redirect):
    outside = repo / "data"
    outside.mkdir()
    link = repo / redirect
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        prepare_databases(Pilot("ri"))
    assert not list(outside.iterdir())
    with pytest.raises(ValueError):
        Pilot("../ri")


def test_catalogue_and_delivery_are_bound_to_area_and_session(repo):
    bi, ri = Pilot("bi"), Pilot("ri")
    for area in (bi, ri):
        folder = catalogue(area)
        prepare_databases(area)
        target = area.root / folder.relative_to(area.source)
        target.mkdir(parents=True)
        (target / "file.pdf").write_text(area.area)
        assert area.document("1", 8).read_text() == area.area
        assert area.document("calendar", 8) is None
    other = bi.document("1", 8)
    with closing(sqlite3.connect(ri.root / LOCAL)) as db:
        for folder, path in [(other.parent, other.name), (target, "../file.pdf"),
                             (target, str(other)), (target, "link.pdf")]:
            db.execute("UPDATE sessions SET session_path=?", (str(folder),))
            db.execute("UPDATE documents SET local_path=?", (path,))
            db.commit()
            if path == "link.pdf":
                (target / path).symlink_to(other)
            assert ri.document("1", 8) is None
    (ri.root / "db").rename(ri.root / "original")
    (ri.root / "db").symlink_to(bi.root / "db", target_is_directory=True)
    with pytest.raises(ValueError):
        ri.open_index()
