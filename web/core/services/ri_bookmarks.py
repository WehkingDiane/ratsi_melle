"""Local RI bookmarks kept independently of the generated catalogue."""
from contextlib import closing
import sqlite3

from src.paths import RI_DATA_DIR


BOOKMARKS_DB = RI_DATA_DIR / 'notes' / 'bookmarks.sqlite'
COLORS = {'blue': 'Blau', 'green': 'Grün', 'red': 'Rot'}


def read_bookmarks(session_id):
    """Return the saved colors by target within a session."""
    if not BOOKMARKS_DB.exists():
        return {}
    with closing(sqlite3.connect(f'{BOOKMARKS_DB.resolve().as_uri()}?mode=ro', uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='bookmarks' AND type='table'").fetchone():
            return {}
        return dict(db.execute('SELECT target, color FROM bookmarks WHERE session_id=?', (session_id,)))


def save_bookmark(session_id, target, color):
    """Set or clear a target's mark atomically."""
    if not color and not BOOKMARKS_DB.exists():
        return
    BOOKMARKS_DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(BOOKMARKS_DB)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS bookmarks (session_id TEXT, target TEXT, color TEXT NOT NULL, '
                   'PRIMARY KEY (session_id, target))')
        if color:
            db.execute('INSERT INTO bookmarks VALUES (?, ?, ?) '
                       'ON CONFLICT(session_id, target) DO UPDATE SET color=excluded.color',
                       (session_id, target, color))
        else:
            db.execute('DELETE FROM bookmarks WHERE session_id=? AND target=?', (session_id, target))
