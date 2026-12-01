"""Private RI notes kept independently of generated catalogues."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import sqlite3

from src.paths import RI_DATA_DIR

NOTES_DB = RI_DATA_DIR / 'notes' / 'notes.sqlite'


def attach_keys(session):
    """Use complete, unique agenda references from the current local catalogue."""
    session['note_key'] = 'session'
    items = session['agenda_items']
    identities = [(str(item.get('number') or '').strip(), str(item.get('title') or '').strip())
                  for item in items]
    counts = Counter(identities)
    for item, identity in zip(items, identities):
        if all(identity) and counts[identity] == 1:
            item['note_key'] = sha256(json.dumps(identity).encode()).hexdigest()


def read_notes(session_id):
    """Return saved text by target within a single session."""
    if not NOTES_DB.exists():
        return {}
    with closing(sqlite3.connect(NOTES_DB)) as db:
        return dict(db.execute('SELECT target, body FROM notes WHERE session_id=?', (session_id,)))


def save_note(session_id, target, body, original):
    """Write atomically if the editor still has the current version."""
    NOTES_DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(NOTES_DB)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS notes (session_id TEXT, target TEXT, body TEXT, '
                   'PRIMARY KEY (session_id, target))')
        row = db.execute('SELECT body FROM notes WHERE session_id=? AND target=?',
                         (session_id, target)).fetchone()
        if (row[0] if row else '') != original:
            return False
        if body.strip():
            db.execute('INSERT OR REPLACE INTO notes VALUES (?, ?, ?)', (session_id, target, body))
        else:
            db.execute('DELETE FROM notes WHERE session_id=? AND target=?', (session_id, target))
    return True
