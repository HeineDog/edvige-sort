"""Database locale SQLite: tiene le mail già viste e come sono state classificate."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from config import DATA_DIR

DB_PATH = DATA_DIR / "mail.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS emails (
    id            TEXT PRIMARY KEY,      -- id del messaggio Gmail
    thread_id     TEXT,
    sender        TEXT,
    subject       TEXT,
    snippet       TEXT,
    received_at   TEXT,
    category      TEXT,                  -- importante | da_leggere | newsletter | spazzatura | da_rivedere
    reason        TEXT,                  -- spiegazione breve del modello
    source        TEXT,                  -- ai | regola | manuale
    status        TEXT DEFAULT 'proposta', -- proposta | applicata
    classified_at TEXT,
    applied_at    TEXT
);
"""


@contextmanager
def connect():
    DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        # Colonne aggiunte dopo la prima versione: le crea se mancano
        cols = {r[1] for r in conn.execute("PRAGMA table_info(emails)")}
        if "unread" not in cols:
            conn.execute("ALTER TABLE emails ADD COLUMN unread INTEGER")  # 1 non letta, 0 letta
        yield conn
        conn.commit()
    finally:
        conn.close()


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def known_ids() -> set[str]:
    with connect() as c:
        return {r["id"] for r in c.execute("SELECT id FROM emails")}


def save_email(mail: dict, category: str, reason: str, source: str):
    with connect() as c:
        c.execute(
            """INSERT OR REPLACE INTO emails
               (id, thread_id, sender, subject, snippet, received_at, category, reason, source, status, classified_at, unread)
               VALUES (?,?,?,?,?,?,?,?,?, 'proposta', ?, ?)""",
            (mail["id"], mail.get("thread_id"), mail["sender"], mail["subject"], mail["snippet"],
             mail["received_at"], category, reason, source, now(), int("UNREAD" in mail.get("gmail_labels", []))),
        )


def _where(category=None, status=None, since=None, until=None, unread=None, q=None, exclude=None, state=None) -> tuple[str, list]:
    """Filtri comuni. since/until sono date AAAA-MM-GG (incluse); unread è 1, 0 o None (tutte)."""
    sql, args = " WHERE 1=1", []
    if category:
        sql += " AND category = ?"; args.append(category)
    if status:
        sql += " AND status = ?"; args.append(status)
    if state:  # filtro dell'utente: "proposta" (da etichettare) o "applicata" (già etichettata)
        sql += " AND status = ?"; args.append(state)
    if since:
        sql += " AND substr(received_at, 1, 10) >= ?"; args.append(since)
    if until:
        sql += " AND substr(received_at, 1, 10) <= ?"; args.append(until)
    if unread is not None:
        sql += " AND unread = ?"; args.append(unread)
    if exclude:  # tutte le categorie TRANNE queste
        sql += f" AND category NOT IN ({','.join('?' * len(exclude))})"; args += list(exclude)
    # Ricerca: ogni parola deve comparire in mittente, oggetto o anteprima (maiuscole indifferenti)
    for word in (q or "").split():
        like = f"%{word}%"
        sql += " AND (sender LIKE ? OR subject LIKE ? OR snippet LIKE ?)"; args += [like, like, like]
    return sql, args


def list_emails(category: str | None = None, status: str | None = None, **filters) -> list[dict]:
    where, args = _where(category, status, **filters)
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM emails" + where + " ORDER BY received_at DESC", args)]


def set_unread_from(unread_ids: set[str]):
    """Allinea lo stato letta/non letta con Gmail: non lette sono solo quelle nell'elenco."""
    with connect() as c:
        c.execute("UPDATE emails SET unread = 0")
        c.executemany("UPDATE emails SET unread = 1 WHERE id = ?", [(i,) for i in unread_ids])


def mark_read(mail_id: str):
    with connect() as c:
        c.execute("UPDATE emails SET unread = 0 WHERE id = ?", (mail_id,))


def get_email(mail_id: str) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM emails WHERE id = ?", (mail_id,)).fetchone()
        return dict(r) if r else None


def set_category(mail_id: str, category: str):
    with connect() as c:
        c.execute("UPDATE emails SET category = ?, source = 'manuale', status = 'proposta' WHERE id = ?",
                  (category, mail_id))


def save_classification(mail_id: str, category: str, reason: str, source: str):
    with connect() as c:
        c.execute("UPDATE emails SET category = ?, reason = ?, source = ?, classified_at = ? WHERE id = ?",
                  (category, reason, source, now(), mail_id))


def mark_applied_many(mail_ids: list[str], read: bool = False):
    with connect() as c:
        c.executemany("UPDATE emails SET status = 'applicata', applied_at = ? WHERE id = ?",
                      [(now(), i) for i in mail_ids])
        if read:
            c.executemany("UPDATE emails SET unread = 0 WHERE id = ?", [(i,) for i in mail_ids])


def mark_applied(mail_id: str):
    with connect() as c:
        c.execute("UPDATE emails SET status = 'applicata', applied_at = ? WHERE id = ?", (now(), mail_id))


def counts(**filters) -> dict:
    where, args = _where(**filters)
    with connect() as c:
        rows = c.execute("SELECT category, status, COUNT(*) n FROM emails" + where + " GROUP BY category, status", args)
        out: dict = {}
        for r in rows:
            out.setdefault(r["category"], {})[r["status"]] = r["n"]
        return out
