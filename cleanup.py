"""Pulizia giornaliera di Edvige Sort: sposta nel Cestino di Gmail le mail vecchie di certe categorie.

Uso:  python cleanup.py          esegue la pulizia (è quello che lancia l'attività pianificata di Windows)
      python cleanup.py --prova  dice solo quante mail sposterebbe, senza toccare niente

Regole (Impostazioni → Pulizia automatica, salvate in settings.json → cleanup_days):
mail con l'etichetta Edvige della categoria, ricevute da più di N giorni, senza stella.
Finiscono nel Cestino: Gmail le elimina da solo dopo 30 giorni, fino ad allora si possono recuperare.
"""
import json
import sys
import traceback
from datetime import datetime

from config import CATEGORIES, DATA_DIR, all_labels, label_of, load_settings

LOG_PATH = DATA_DIR / "cleanup_log.json"


def search_label(label: str) -> str:
    """Come Gmail scrive un'etichetta nella ricerca: "Edvige/Da leggere" -> "edvige-da-leggere"."""
    return label.lower().replace("/", "-").replace(" ", "-")


def protect_query(settings) -> str:
    """Protezione: le mail che sembrano documenti non vanno mai nel Cestino da sole,
    a meno che non sia stato tu a scartarle a mano in Edvige (parole in Impostazioni → Pulizia)."""
    words = [w.strip() for w in settings.get("protect_words") or [] if w.strip()]
    return "subject:(" + " OR ".join(f'"{w}"' if " " in w else w for w in words) + ")" if words else ""


def _manual_ids() -> set[str]:
    import sqlite3
    with sqlite3.connect(DATA_DIR / "mail.db") as c:
        return {r[0] for r in c.execute("SELECT id FROM emails WHERE source = 'manuale'")}


def plan(gmail, settings) -> dict:
    """Per ogni categoria con una regola: quante mail andrebbero nel Cestino e i loro id."""
    out, manual = {}, None
    for cat, days in (settings.get("cleanup_days") or {}).items():
        if cat not in CATEGORIES or not days:
            continue
        query = f"label:{search_label(label_of(settings, cat))} older_than:{int(days)}d -is:starred -in:trash"
        ids = gmail.list_ids(query, 100000)
        protect = protect_query(settings)
        protected = set(gmail.list_ids(f"{query} {protect}", 100000)) if ids and protect else set()
        if protected:
            manual = _manual_ids() if manual is None else manual
            protected -= manual
        out[cat] = {"days": int(days), "query": query, "ids": [i for i in ids if i not in protected],
                    "protected": len(protected)}
    return out


def expire_logins(gmail, settings, dry_run: bool = False) -> dict:
    """Mail scadute (accessi e codici vecchi, tue regole a scadenza) ancora fuori da Scartate: ci passano.
    Quelle non ancora applicate cambiano solo in Edvige; quelle già in Gmail cambiano etichetta là."""
    import db
    from classifier import event_rule, offer_rule, expiry_rule, login_rule
    pending, applied = [], []
    for m in db.list_emails():
        if m["source"] == "manuale" or m["category"] == "spazzatura":  # le tue scelte non si toccano
            continue
        hit = (expiry_rule(m, settings) or event_rule(m, settings) or offer_rule(m, settings)
               or (login_rule(m, settings) if m["category"] == "importante" else None))
        if hit and hit[0] == "spazzatura":
            (applied if m["status"] == "applicata" else pending).append((m["id"], hit[1]))
    if not dry_run:
        for mail_id, reason in pending + applied:
            db.save_classification(mail_id, "spazzatura", reason, "regola")
        if applied:
            ids = [i for i, _ in applied]
            gmail.apply_batch(ids, label_of(settings, "spazzatura"),
                              archive="spazzatura" in settings["archive_categories"],
                              mark_read="spazzatura" in settings["read_categories"], others=all_labels(settings))
            db.mark_applied_many(ids, read="spazzatura" in settings["read_categories"])
    return {"found": len(pending) + len(applied), "in_gmail": len(applied)}


def run(gmail, settings, dry_run: bool = False) -> dict:
    result = {"when": datetime.now().isoformat(timespec="seconds"), "dry_run": dry_run, "categories": {}}
    try:
        result["expired_logins"] = expire_logins(gmail, settings, dry_run)
        for cat, p in plan(gmail, settings).items():
            moved = 0 if dry_run or not p["ids"] else gmail.trash_many(p["ids"])
            result["categories"][cat] = {"days": p["days"], "found": len(p["ids"]), "trashed": moved,
                                         "protected": p["protected"]}
    except Exception as e:
        traceback.print_exc()
        result["error"] = f"{type(e).__name__}: {e}"
    if not dry_run:
        log = load_log()
        log.insert(0, result)
        LOG_PATH.write_text(json.dumps(log[:60], indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def load_log() -> list:
    try:
        return json.loads(LOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


if __name__ == "__main__":
    from gmail_client import GmailClient
    try:
        client = GmailClient(interactive=False)
    except Exception as e:  # es. login scaduto: lo segna nel registro, così Edvige lo mostra
        res = {"when": datetime.now().isoformat(timespec="seconds"), "dry_run": False, "categories": {}, "error": str(e)}
        LOG_PATH.write_text(json.dumps([res] + load_log()[:59], indent=2, ensure_ascii=False), encoding="utf-8")
        print("Errore:", e); sys.exit(1)
    settings = load_settings()
    res = run(client, settings, dry_run="--prova" in sys.argv)
    for cat, r in res["categories"].items():
        verb = "andrebbero" if res["dry_run"] else "spostate"
        print(f"{label_of(settings, cat)} (più vecchie di {r['days']} giorni): {r['found']} trovate, "
              f"{r['found'] if res['dry_run'] else r['trashed']} {verb} nel Cestino")
    if "expired_logins" in res:
        e = res["expired_logins"]
        print(f"Mail scadute passate in Scartate: {e['found']} (di cui {e['in_gmail']} già in Gmail)")
    if res.get("error"):
        print("Errore:", res["error"]); sys.exit(1)
