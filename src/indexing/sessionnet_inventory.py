"""Measure the pilot copies without conflating local, calendar and manifest records."""

from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from src.fetching.sessionnet_client import SessionNetClient
from src.indexing.sessionnet_pilot import (
    ONLINE, START, Pilot, checked, digest, portal_url, relative_document,
)
from web.core.services.ri_notes import attach_keys


def _files(root):
    result = {}
    for path in sorted(checked(root / "raw").rglob("*")):
        if checked(path).is_file():
            sha256, sha1 = hashlib.sha256(), hashlib.sha1()
            with path.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    sha256.update(chunk)
                    sha1.update(chunk)
            result[path.relative_to(root).as_posix()] = {
                "bytes": path.stat().st_size,
                "sha256": sha256.hexdigest(),
                "sha1": sha1.hexdigest(),
            }
    return result


def _personal_and_calendar(pilot, agenda, counts, issues):
    names = [ONLINE]
    if pilot.area == "ri":
        names.extend(["notes/notes.sqlite", "notes/bookmarks.sqlite"])
    for name in names:
        path = checked(pilot.root / name)
        table = "sessions" if name == ONLINE else path.stem
        key = "online_sessions" if name == ONLINE else table
        counts[key] = 0
        if not path.exists():
            continue
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            counts[key] = db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            if name == ONLINE:
                continue
            for sid, target in db.execute(f"SELECT session_id, target FROM {table}"):
                items = agenda[sid]
                attach_keys({"agenda_items": items})
                if target != "session" and target not in {a.get("note_key") for a in items}:
                    issues.append({"reason": "unknown_target", "table": table,
                                   "session_id": sid, "target": target})


def _reference(pilot, row, folder, files, issues):
    url = row.get("url") or ""
    doc_id = SessionNetClient._extract_document_id(url) if portal_url(url, pilot.area) else None
    ref = {"session_id": row["session_id"], "row_id": row.get("id"), "document_id": doc_id,
           "agenda_item": row.get("agenda_item"), "path": None}
    local = row.get("local_path")
    if folder and local:
        try:
            ref["path"] = (folder / relative_document(local)).as_posix()
        except ValueError:
            issues.append({**ref, "reason": "invalid_path", "value": local})
    if not doc_id:
        issues.append({**ref, "reason": "unknown_document_id", "url": url})
    if row.get("document_id") and row["document_id"] != doc_id:
        issues.append({**ref, "reason": "different_stored_id", "stored": row["document_id"]})
    file = files.get(ref["path"])
    if not file or not file["bytes"]:
        issues.append({**ref, "reason": "missing_file"})
    elif row.get("sha1") and file["sha1"] != row["sha1"]:
        issues.append({**ref, "reason": "different_sha1", "expected": row["sha1"]})
    return ref


def _key(ref):
    return ref["session_id"], ref["path"], ref["document_id"], ref["agenda_item"]


def _versions(refs, files):
    versions = defaultdict(lambda: defaultdict(set))
    paths = defaultdict(set)
    by_hash = defaultdict(set)
    for ref in refs:
        path, doc_id = ref["path"], ref["document_id"]
        if doc_id and path:
            paths[path].add(doc_id)
            if path in files and files[path]["bytes"]:
                checksum = files[path]["sha256"]
                versions[doc_id][checksum].add(path)
                by_hash[checksum].add(doc_id)
    conflicts = {
        doc_id: {sha: sorted(paths) for sha, paths in hashes.items()}
        for doc_id, hashes in versions.items() if len(hashes) > 1
    }
    ambiguous = {p: sorted(ids) for p, ids in paths.items() if len(ids) > 1}
    return conflicts, ambiguous, by_hash


def _measure(refs, files):
    paths = {r["path"] for r in refs if r["path"]}
    present = {p for p in paths if files.get(p, {}).get("bytes")}
    return {
        "references": len(refs),
        "document_ids": len({r["document_id"] for r in refs if r["document_id"]}),
        "paths": len(paths),
        "distinct_sha256": len({files[p]["sha256"] for p in present}),
        "missing_files": len(paths - present),
        "references_without_path": sum(not r["path"] for r in refs),
        "bytes": sum(files[p]["bytes"] for p in present),
    }


def inventory(pilot: Pilot) -> dict:
    """Compare every local reference with the pilot's raw files and manifests."""
    root = pilot.root
    files = _files(root)
    issues = []
    refs, entries, extra = [], [], []
    agenda = defaultdict(list)
    folders = {}
    with closing(pilot.open_index()) as db:
        db.row_factory = sqlite3.Row
        sessions = list(db.execute("SELECT session_id, date, session_path FROM sessions ORDER BY date, session_id"))
        for sid, _, folder in sessions:
            if folder:
                folders[sid] = Path(folder).relative_to(pilot.relative_root)
        for sid, number, title in db.execute("SELECT session_id,number,title FROM agenda_items"):
            agenda[sid].append({"number": number, "title": title})
        for row in db.execute("SELECT * FROM documents ORDER BY id"):
            sid = row["session_id"]
            ref = _reference(pilot, dict(row), folders.get(sid), files, issues)
            top = ref["agenda_item"]
            if top and sum(a["number"] == top for a in agenda[sid]) != 1:
                issues.append({**ref, "reason": "ambiguous_agenda_item"})
            refs.append(ref)

    for sid, folder in folders.items():
        if (folder / "manifest.json").as_posix() not in files:
            issues.append({"session_id": sid, "reason": "missing_manifest", "folder": folder.as_posix()})
    for name in files:
        if not name.endswith("/manifest.json"):
            continue
        manifest = json.loads((root / name).read_bytes())
        sid = str(manifest["session"]["id"])
        folder = Path(name).parent
        indexed = folders.get(sid) == folder
        if not indexed:
            summary = folder / "agenda_summary.json"
            items = None
            if summary.as_posix() in files:
                items = len(json.loads((root / summary).read_bytes())["agenda_items"])
            issues.append({
                "session_id": sid, "reason": "unmatched_manifest", "folder": folder.as_posix(),
                "date": manifest["session"]["date"], "agenda_items": items,
                "references": len(manifest["documents"]),
            })
        for doc in manifest["documents"]:
            row = {**doc, "local_path": doc.get("path"), "session_id": sid}
            ref = _reference(pilot, row, folder, files, issues)
            (entries if indexed else extra).append(ref)

    for left, right, reason in [(refs, entries, "manifest_match"), (entries, refs, "index_match")]:
        matches = Counter(map(_key, right))
        for ref in left:
            n = matches[_key(ref)]
            if n != 1:
                issues.append({**ref, "reason": reason, "matches": n})

    all_refs = refs + entries + extra
    conflicts, ambiguous, by_hash = _versions(all_refs, files)
    linked = {r["path"] for r in all_refs}
    unlinked = [
        name for name in files if name not in linked and len(Path(name).parts) >= 5
        and Path(name).name not in {"manifest.json", "agenda_summary.json", "session_detail.html"}
    ]
    candidates = {p: sorted(by_hash.get(files[p]["sha256"], ())) for p in unlinked}
    counts = {
        "sessions": len(sessions),
        "without_folder": len(sessions) - len(folders),
        "agenda_items": sum(map(len, agenda.values())),
        **_measure(refs, files),
        "manifests": sum(p.endswith("/manifest.json") for p in files),
        "raw_files": len(files),
        "raw_bytes": sum(f["bytes"] for f in files.values()),
        "unlinked_files": len(unlinked),
        "unlinked_with_hash_match": sum(bool(ids) for ids in candidates.values()),
        "conflicting_ids": len(conflicts),
        "ambiguous_paths": len(ambiguous),
    }
    _personal_and_calendar(pilot, agenda, counts, issues)
    return {
        "area": pilot.area, "start": START.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "counts": counts, "issue_counts": dict(Counter(x["reason"] for x in issues)),
        "sessions": [dict(row) for row in sessions], "references": refs,
        "unmatched_manifest_counts": _measure(extra, files),
        "unmatched_manifest_references": extra,
        "conflicting_ids": conflicts, "ambiguous_paths": ambiguous,
        "issues": issues, "unlinked_files": unlinked, "files": files,
        "candidate_ids_by_unlinked_path": candidates,
        "shared_hashes": {key: sorted(ids) for key, ids in by_hash.items() if len(ids) > 1},
        "databases": {
            path.relative_to(root).as_posix(): {"bytes": path.stat().st_size, "sha256": digest(checked(path))}
            for path in sorted(root.rglob("*.sqlite"))
        },
    }
