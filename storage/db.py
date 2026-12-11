import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from config import ROOT

DB_PATH = ROOT / os.getenv("JOB_DB", "private/jobs.db")


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS offers (
            id TEXT PRIMARY KEY, title TEXT, company TEXT, description TEXT, url TEXT,
            location TEXT, source TEXT, posted_date TEXT, scraped_at TEXT, score REAL,
            feedback TEXT, notified INTEGER DEFAULT 0)""")
        conn.execute("CREATE INDEX IF NOT EXISTS last_seen ON offers(scraped_at)")


def save_offers(offers):
    now = datetime.now(timezone.utc).isoformat()
    added = 0
    with get_connection() as conn:
        for o in offers:
            if not o.id or not o.title:
                continue
            values = (
                o.title,
                o.company,
                o.description or "",
                o.url,
                o.location,
                o.source,
                o.posted_date,
                now,
                o.id,
            )
            updated = conn.execute(
                """UPDATE offers SET title=?, company=?, description=?,
                url=?, location=?, source=?, posted_date=?, scraped_at=?, score=NULL WHERE id=?""",
                values,
            )
            if not updated.rowcount:
                conn.execute(
                    """INSERT INTO offers(title,company,description,url,location,
                    source,posted_date,scraped_at,id) VALUES (?,?,?,?,?,?,?,?,?)""",
                    values,
                )
                added += 1
    return added


def get_all_offers():
    with get_connection() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM offers ORDER BY id")]


def set_status(offer_id, status):
    if status not in ("À lire", "Favori", "Candidature envoyée", "Écartée"):
        raise ValueError("Statut inconnu")
    with get_connection() as conn:
        conn.execute("UPDATE offers SET feedback=? WHERE id=?", (status, offer_id))


def delete_old_offers(source, max_hours=48):
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=max_hours)).isoformat()
    with get_connection() as conn:
        return conn.execute(
            """DELETE FROM offers WHERE scraped_at < ? AND source=?
            AND COALESCE(feedback,'À lire')='À lire'""",
            (cutoff, source),
        ).rowcount
