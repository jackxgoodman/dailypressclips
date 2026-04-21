import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'pressclips.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS buckets (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            description TEXT    NOT NULL DEFAULT '',
            keywords    TEXT    NOT NULL DEFAULT '[]',
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stories (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            bucket_id  INTEGER NOT NULL REFERENCES buckets(id) ON DELETE CASCADE,
            summary    TEXT    NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS story_links (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL REFERENCES stories(id) ON DELETE CASCADE,
            title    TEXT    NOT NULL,
            url      TEXT    NOT NULL,
            source   TEXT    NOT NULL DEFAULT ''
        );
    """)
    conn.commit()
    conn.close()


def _row_to_dict(row):
    return dict(row) if row else None


# ── Buckets ──────────────────────────────────────────────────────────────────

def get_all_buckets():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM buckets ORDER BY created_at ASC"
    ).fetchall()
    buckets = []
    for row in rows:
        b = _row_to_dict(row)
        b['keywords'] = json.loads(b['keywords'])
        b['stories'] = _get_stories(b['id'], conn)
        buckets.append(b)
    conn.close()
    return buckets


def get_bucket(bucket_id):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM buckets WHERE id = ?", (bucket_id,)
    ).fetchone()
    if not row:
        conn.close()
        return None
    b = _row_to_dict(row)
    b['keywords'] = json.loads(b['keywords'])
    b['stories'] = _get_stories(b['id'], conn)
    conn.close()
    return b


def create_bucket(name, description, keywords):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO buckets (name, description, keywords) VALUES (?, ?, ?)",
        (name, description, json.dumps(keywords))
    )
    bucket_id = cur.lastrowid
    conn.commit()
    conn.close()
    return bucket_id


def update_bucket(bucket_id, name, description, keywords):
    conn = get_db()
    conn.execute(
        "UPDATE buckets SET name = ?, description = ?, keywords = ? WHERE id = ?",
        (name, description, json.dumps(keywords), bucket_id)
    )
    conn.commit()
    conn.close()


def delete_bucket(bucket_id):
    conn = get_db()
    conn.execute("DELETE FROM buckets WHERE id = ?", (bucket_id,))
    conn.commit()
    conn.close()


# ── Stories ───────────────────────────────────────────────────────────────────

def _get_stories(bucket_id, conn):
    rows = conn.execute(
        "SELECT * FROM stories WHERE bucket_id = ? ORDER BY created_at DESC",
        (bucket_id,)
    ).fetchall()
    stories = []
    for row in rows:
        s = _row_to_dict(row)
        links = conn.execute(
            "SELECT * FROM story_links WHERE story_id = ? ORDER BY id ASC",
            (s['id'],)
        ).fetchall()
        s['links'] = [_row_to_dict(l) for l in links]
        stories.append(s)
    return stories


def create_story(bucket_id, summary, links):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO stories (bucket_id, summary) VALUES (?, ?)",
        (bucket_id, summary)
    )
    story_id = cur.lastrowid
    for link in links:
        conn.execute(
            "INSERT INTO story_links (story_id, title, url, source) VALUES (?, ?, ?, ?)",
            (story_id, link['title'], link['url'], link.get('source', ''))
        )
    conn.commit()
    conn.close()
    return story_id


def delete_story(story_id):
    conn = get_db()
    conn.execute("DELETE FROM stories WHERE id = ?", (story_id,))
    conn.commit()
    conn.close()
