"""Synthetic local catalogues for the isolated SessionNet pilot."""

from contextlib import closing
import json
import sqlite3

import pytest

from scripts.prepare_sessionnet_pilot import main
from src.indexing.sessionnet_inventory import inventory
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


def manifest(folder, area, sid, day, documents):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps({
        "session": {"id": sid, "date": day, "detail_url": f"https://session.melle.info/{area}/session"},
        "documents": documents,
    }))


def test_offline_pilot_includes_raw_calendar_and_private_targets(repo):
    for area in ("bi", "ri"):
        folder = catalogue(Pilot(area))
        manifest(folder, area, "1", "2026-11-01", [{
            "path": "file.pdf", "agenda_item": "1",
            "url": f"https://session.melle.info/{area}/getfile.asp?id=42",
        }])
        (folder.parent / "2026-11_overview.html").write_text("overview")
        (folder.parent / "calendar_changes.json").write_text("{}")
        manifest(folder.parent / "2026-11-02-test-2", area, "2", "2026-11-02", [])
        manifest(folder.parent / "2026-11-03-test-3", area, "3", "2026-10-30", [])
        (folder / "orphan.pdf").write_bytes(b"test")

    notes = Pilot("ri").source / "notes"
    notes.mkdir()
    for table in ("notes", "bookmarks"):
        with closing(sqlite3.connect(notes / f"{table}.sqlite")) as db, db:
            db.execute(f"CREATE TABLE {table}(session_id, target, value)")
            db.execute(f"INSERT INTO {table} VALUES('1','session','blue'), ('old','session','red')")
    main([])
    bi, ri = [json.loads((Pilot(a).root / "baseline.json").read_bytes()) for a in ("bi", "ri")]
    assert "comparison" not in bi and "bookmarks" not in bi["counts"]
    assert ri["comparison"] == {"both": 2, "bi_only": 0, "ri_only": 0}
    assert ri["counts"]["notes"] == ri["counts"]["bookmarks"] == 1
    assert "blue" not in json.dumps(ri)
    for result in (bi, ri):
        assert result["counts"]["manifests"] == 2
        assert result["counts"]["references"] == result["counts"]["document_ids"] == 1
        assert result["counts"]["bytes"] == 4
        assert result["counts"]["unlinked_files"] == 1
        assert result["counts"]["unlinked_with_hash_match"] == 1
        assert list(result["candidate_ids_by_unlinked_path"].values()) == [["42"]]
        assert result["issue_counts"] == {"unmatched_manifest": 1}
        assert "raw/2026/11/calendar_changes.json" in result["files"]
        assert "raw/2026/11/2026-11_overview.html" in result["files"]
    with pytest.raises(SystemExit):
        main([])
    main(["--report-only"])


def test_inventory_reports_missing_ambiguous_and_conflicting_references(repo):
    area = Pilot("ri")
    folder = catalogue(area)
    (folder / "two.pdf").write_bytes(b"changed")
    with closing(sqlite3.connect(area.source / LOCAL)) as db, db:
        db.executemany("INSERT INTO documents VALUES(?,'1',?,?,NULL,NULL)", [
            (9, "two.pdf", "https://session.melle.info/ri/getfile.asp?id=42"),
            (10, "two.pdf", "https://session.melle.info/ri/getfile.asp?id=43"),
            (11, "missing.pdf", "https://session.melle.info/ri/getfile.asp?id=1&id=2"),
            (12, "../other.pdf", "https://other.invalid/ri/getfile.asp?id=42"),
        ])
    prepare_databases(area)
    pilot.copy_raw(area)
    result = inventory(area)
    assert result["counts"]["missing_files"] == 1
    assert result["counts"]["references_without_path"] == 1
    assert result["counts"]["document_ids"] == 2
    assert result["issue_counts"]["unknown_document_id"] == 2
    assert result["issue_counts"]["invalid_path"] == 1
    assert len(result["conflicting_ids"]["42"]) == 2
    assert list(result["shared_hashes"].values()) == [["42", "43"]]
    assert list(result["ambiguous_paths"].values()) == [["42", "43"]]


def test_raw_data_cannot_cross_area(repo):
    area = Pilot("bi")
    folder = catalogue(area)
    other = catalogue(Pilot("ri"))
    (folder / "link.pdf").symlink_to(other / "file.pdf")
    prepare_databases(area)
    with pytest.raises(ValueError):
        pilot.copy_raw(area)
    assert not list(area.root.rglob("link.pdf"))


def test_report_cannot_overwrite_regular_or_other_area_files(repo):
    for name in ("bi", "ri"):
        area = Pilot(name)
        catalogue(area)
        prepare_databases(area)
        pilot.copy_raw(area)
    protected = Pilot("ri").source / LOCAL
    before = protected.read_bytes()
    (Pilot("bi").root / "baseline.json").symlink_to(protected)
    with pytest.raises(ValueError):
        main(["--report-only"])
    assert protected.read_bytes() == before


def test_reject_session_folder_in_other_area(repo):
    ri = Pilot("ri")
    catalogue(ri)
    outside = catalogue(Pilot("bi"))
    with closing(sqlite3.connect(ri.source / LOCAL)) as db, db:
        db.execute("UPDATE sessions SET session_path=? WHERE session_id='1'", (str(outside),))
    with pytest.raises(ValueError):
        prepare_databases(ri)
    assert not (ri.root / "raw").exists()
