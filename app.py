"""Edvige Sort - server locale con interfaccia web.

Avvio:            python app.py
Prova senza Gmail: python app.py --demo   (mail finte al posto di Gmail; la classificazione è quella vera)
"""
import json
import os
import re
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

from flask import Flask, jsonify, request, send_from_directory

import config
import db
from lingua import tx
from classifier import Classifier, final_rules, plus_rule, event_rule, offer_rule, expiry_rule, login_rule, sender_rule, job_rule, photo_rule, old_ai_rule
from config import BASE_DIR, CATEGORIES, all_labels, categories, label_of, load_settings, name_of, save_settings

DEMO = "--demo" in sys.argv
if DEMO:
    import demo
    # La demo usa database e impostazioni separati, così non sporca quelli veri
    db.DB_PATH = db.DATA_DIR / "demo.db"
    config.SETTINGS_PATH = config.DATA_DIR / "demo_settings.json"

app = Flask(__name__, static_folder=str(BASE_DIR / "static"))
app.json.sort_keys = False  # le categorie restano nel loro ordine

_gmail = None
# runs: quante volte un controllo ha portato qualcosa (la pagina aperta così sa quando ridisegnarsi)
sync_state = {"running": False, "done": 0, "total": 0, "error": None, "message": "", "eta": "", "auto": False, "runs": 0}
_lock = threading.Lock()
stop_requested = threading.Event()


def gmail():
    global _gmail
    if _gmail is None:
        if DEMO:
            _gmail = demo.FakeGmail()
        else:
            from gmail_client import GmailClient
            _gmail = GmailClient()
    return _gmail


def make_classifier(settings):
    return Classifier(settings)


def apply_one(mail_id: str):
    mail = db.get_email(mail_id)
    if not mail or mail["category"] not in CATEGORIES:
        return False
    settings = load_settings()
    label = label_of(settings, mail["category"])
    read = mail["category"] in settings["read_categories"]
    gmail().apply(mail_id, label, archive=mail["category"] in settings["archive_categories"], mark_read=read,
                  others=all_labels(settings))
    db.mark_applied_many([mail_id], read=read)
    return True


# ---------------- sincronizzazione ----------------

BATCH = 50  # mail chieste a Gmail in una sola richiesta
BACKLOG_QUERY = "in:inbox is:unread"
BACKLOG_LIMIT = 6000


AI_PARALLEL = 3  # mail classificate insieme dall'AI (la scheda video ne regge 2-3 senza rallentare le singole)


def run_sync(mode: str = "nuove", opts: dict | None = None):
    """mode:
    - "nuove":        le mail nuove secondo le Impostazioni (query e massimo per controllo)
    - "riclassifica": rifà le proposte non ancora applicate (tranne le tue correzioni manuali)
    - "arretrato":    TUTTE le non lette della Posta in arrivo, solo con le regole (veloce)
    - "ai":           come "riclassifica", ma solo sulle mail che corrispondono ai filtri (opts)
    """
    opts = opts or {}
    try:
        settings = load_settings()
        g = gmail()
        if mode == "arretrato":
            classifier = make_classifier({**settings, "provider": "regole"})
        else:
            classifier = make_classifier(settings)
        if mode in ("riclassifica", "ai"):
            pending = [m for m in db.list_emails(opts.get("category") if mode == "ai" else None, "proposta",
                                                 **(filters_from(opts) if mode == "ai" else {}))
                       if (m["source"] != "manuale" or (mode == "ai" and opts.get("include_manual")))
                       and (mode != "ai" or not opts.get("sender") or _address(m["sender"]) == opts["sender"].lower())]
            # Chi è già in una lista di mittenti non serve rileggerlo da Gmail né chiederlo all'AI
            for m in pending:
                if hit := sender_rule(m["sender"], settings):
                    db.save_classification(m["id"], *final_rules(m, *hit, settings), "regola")
            new_ids = [m["id"] for m in pending if not sender_rule(m["sender"], settings)]
        else:
            sync_state["message"] = tx("cerco_mail")
            if mode == "arretrato":
                seen = db.known_ids()
                new_ids = [i for i in g.list_ids(BACKLOG_QUERY, BACKLOG_LIMIT) if i not in seen]
            else:
                new_ids = unseen_ids(settings, opts)
                if not (opts.get("since") or opts.get("until")):  # senza periodo: solo le più recenti
                    new_ids = new_ids[: settings["max_per_sync"]]
        if opts.get("auto") and not new_ids:  # controllo automatico a vuoto: in pagina resta tutto com'era
            sync_state.update(message=opts.get("_prev_message", ""), error=opts.get("_prev_error"))
            return
        sync_state.update(total=len(new_ids), done=0)
        errors = 0
        workers = AI_PARALLEL if settings["provider"] in ("ollama", "claude") and mode != "arretrato" else 1
        pool = ThreadPoolExecutor(max_workers=workers)
        started = time.monotonic()

        def classify(mail):
            try:  # una mail problematica non deve fermare tutto il resto
                return mail, classifier.classify(mail)
            except Exception:
                traceback.print_exc()
                return mail, None
        # Le sole regole non leggono il testo: basta scaricare intestazioni e anteprima (molto più veloce)
        light = mode == "arretrato" or settings["provider"] == "regole"
        for start in range(0, len(new_ids), BATCH):
            if stop_requested.is_set():  # "Interrompi": quello già fatto resta salvato
                break
            chunk = new_ids[start:start + BATCH]
            t0 = time.monotonic()
            try:
                mails = g.get_many(chunk, light=light)
            except Exception:
                traceback.print_exc()
                errors += len(chunk)
                sync_state["done"] += len(chunk)
                continue
            errors += len(chunk) - len(mails)
            futures = [pool.submit(classify, m) for m in mails]
            for fut in as_completed(futures):  # in parallelo se c'è l'AI; conta ogni mail appena è pronta
                if stop_requested.is_set():  # "Interrompi" non aspetta la fine del gruppo
                    for f in futures:
                        f.cancel()
                    break
                mail, result = fut.result()
                try:
                    if result is None:
                        raise RuntimeError(tx("classificazione_non_riuscita"))
                    db.save_email(mail, *result)
                    if settings["auto_apply"]:
                        apply_one(mail["id"])
                except Exception:
                    traceback.print_exc()
                    errors += 1
                sync_state["done"] += 1
                left = sync_state["total"] - sync_state["done"]
                rate = sync_state["done"] / max(time.monotonic() - started, 1)
                # Il tempo che manca va a parte: in pagina si mostra prima dell'oggetto, così non viene tagliato
                if left and sync_state["done"] >= 5:
                    mins = left / rate / 60
                    sync_state["eta"] = tx("mancano_min", round(mins)) if mins >= 1.5 else tx("manca_meno_di_1_min") if mins < 1 else tx("manca_1_min")
                sync_state["message"] = mail["subject"][:60]
            sync_state["done"] = start + len(chunk)
            # Gmail concede circa 3000 letture al minuto: almeno ~1,1 s per pacchetto da 50
            time.sleep(max(0.0, 1.1 - (time.monotonic() - t0)))
        pool.shutdown()
        sync_state["eta"] = ""
        sync_state["message"] = tx("controllo_non_lette")
        refresh_unread()
        what = {"riclassifica": tx("fatto_riclassificate"), "ai": tx("fatto_ripassate_ai") if settings["provider"] != "regole" else tx("fatto_ripassate_regole"),
                "arretrato": tx("fatto_arretrato")}.get(mode, tx("fatto_nuove"))
        sync_state["message"] = (tx("interrotto", sync_state['done'], len(new_ids)) if stop_requested.is_set()
                                 else tx("fatto", len(new_ids), what)) + (tx("saltate_per_errore", errors) if errors else "")
    except Exception as e:  # mostrato nell'interfaccia
        traceback.print_exc()
        sync_state["error"] = f"{type(e).__name__}: {e}"
    finally:
        if sync_state["total"] or sync_state["error"] not in (None, opts.get("_prev_error")):
            sync_state["runs"] += 1
        sync_state["running"] = False


_last_start = time.monotonic()


def begin_sync(mode: str, body: dict, auto: bool = False) -> bool:
    """Avvia un controllo in sottofondo; False se ce n'è già uno in corso."""
    global _last_start
    with _lock:
        if sync_state["running"]:
            return False
        body = {**body, "auto": auto, "_prev_message": sync_state["message"], "_prev_error": sync_state["error"]}
        sync_state.update(running=True, done=0, total=0, error=None, eta="", auto=auto,
                          message=tx("controllo_automatico") if auto else "Avvio...")
        stop_requested.clear()
        _last_start = time.monotonic()
    threading.Thread(target=run_sync, args=(mode, body), daemon=True).start()
    return True


@app.post("/api/sync")
def start_sync():
    body = request.get_json(silent=True) or {}
    mode = body.get("mode") or ("riclassifica" if body.get("reclassify") else "nuove")
    if not begin_sync(mode, body):
        return jsonify(sync_state), 409
    return jsonify(sync_state)


def gmail_ready() -> bool:
    if DEMO:
        return True
    from gmail_client import CREDENTIALS_PATH, TOKEN_PATH
    return CREDENTIALS_PATH.exists() and TOKEN_PATH.exists()


def auto_check_loop():
    """Controlla da solo le mail nuove ogni tot minuti (Impostazioni). Il primo giro un minuto dopo l'avvio."""
    global _last_start
    minutes = load_settings().get("auto_check_minutes") or 0
    _last_start = time.monotonic() - max(0, minutes * 60 - 60)
    while True:
        time.sleep(20)
        try:
            minutes = load_settings().get("auto_check_minutes") or 0
            if minutes > 0 and time.monotonic() - _last_start >= minutes * 60 and gmail_ready():
                begin_sync("nuove", {}, auto=True)
        except Exception:
            traceback.print_exc()


def new_mail_query(settings: dict, opts: dict) -> str:
    """La ricerca di "Controlla nuove mail": quella delle Impostazioni, senza le mail già etichettate
    da Edvige, ristretta al periodo scelto nei filtri."""
    from datetime import date, timedelta
    from cleanup import search_label
    q = settings["query"] + " " + " ".join(f"-label:{search_label(l)}" for l in all_labels(settings))
    if opts.get("since"):
        q += " after:" + opts["since"].replace("-", "/")
    if opts.get("until"):  # "before" in Gmail esclude il giorno: si aggiunge un giorno
        q += " before:" + (date.fromisoformat(opts["until"]) + timedelta(days=1)).strftime("%Y/%m/%d")
    return q


def unseen_ids(settings: dict, opts: dict) -> list[str]:
    """Le mail della ricerca che Edvige non ha mai visto, dalla più recente."""
    seen = db.known_ids()
    return [i for i in gmail().list_ids(new_mail_query(settings, opts), 100000) if i not in seen]


@app.get("/api/new-count")
def new_count():
    settings = load_settings()
    try:
        return jsonify({"count": len(unseen_ids(settings, request.args)), "max": settings["max_per_sync"],
                        "provider": settings["provider"],
                        "period": bool(request.args.get("since") or request.args.get("until"))})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.get("/api/ai-estimate")
def ai_estimate():
    """Quante mail filtrate passerebbero dall'AI (esclusi mittenti fissi e correzioni tue)."""
    settings = load_settings()
    sender = (request.args.get("sender") or "").lower()
    pending = [m for m in db.list_emails(request.args.get("category") or None, "proposta", **filters_from(request.args))
               if not sender_rule(m["sender"], settings) and (not sender or _address(m["sender"]) == sender)]
    manual = sum(m["source"] == "manuale" for m in pending)
    return jsonify({"count": len(pending) - manual, "manual": manual, "provider": settings["provider"], "parallel": AI_PARALLEL,
                    "sender": sender or None, "fixed_sender": bool(sender and sender_rule(sender, settings))})


@app.post("/api/sync/stop")
def stop_sync():
    stop_requested.set()
    sync_state["message"] = tx("mi_fermo")
    return jsonify(sync_state)


@app.get("/api/sync")
def sync_status():
    return jsonify(sync_state)


# ---------------- mail ----------------

def filters_from(src) -> dict:
    """Filtri per data e letta/non letta, dalla query string o dal corpo JSON."""
    unread = src.get("unread")
    exclude = src.get("exclude") or []
    if isinstance(exclude, str):
        exclude = [c for c in exclude.split(",") if c]
    return {"state": src.get("state") if src.get("state") in ("proposta", "applicata") else None,
            "exclude": [c for c in exclude if c in CATEGORIES] or None, "since": src.get("since") or None, "until": src.get("until") or None, "q": (src.get("q") or "").strip() or None,
            "unread": int(unread) if unread in ("0", "1", 0, 1) else None}


def refresh_unread():
    """Chiede a Gmail quali mail sono ancora non lette (solo gli id: pochi secondi)."""
    try:
        db.set_unread_from(set(gmail().list_ids("is:unread", 200000)))
    except Exception:
        traceback.print_exc()


@app.get("/api/emails")
def emails():
    mails = db.list_emails(request.args.get("category") or None, request.args.get("status") or None,
                           **filters_from(request.args))
    sender = (request.args.get("sender") or "").lower()
    if sender:
        mails = [m for m in mails if _address(m["sender"]) == sender]
    return jsonify(mails)


@app.get("/api/emails/<mail_id>/text")
def email_text(mail_id):
    """Il testo completo, scaricato al momento da Gmail."""
    try:
        full = gmail().get_text(mail_id)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    return jsonify({"to": full.get("to", ""), "body": full["body"],
                    "unread": "UNREAD" in full.get("gmail_labels", [])})


@app.post("/api/emails/<mail_id>/read")
def email_read(mail_id):
    try:
        gmail().mark_read(mail_id)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    db.mark_read(mail_id)
    return jsonify({"ok": True})


@app.get("/api/summary")
def summary():
    return jsonify({
        "demo": DEMO,
        "counts": db.counts(**filters_from(request.args)),
        "categories": categories(load_settings()),
    })


@app.post("/api/emails/<mail_id>/category")
def change_category(mail_id):
    body = request.get_json(force=True)
    category = body.get("category")
    if category not in CATEGORIES:
        return jsonify({"error": tx("categoria_non_valida")}), 400
    mail = db.get_email(mail_id)
    if not mail:
        return jsonify({"error": tx("mail_non_trovata")}), 404
    db.set_category(mail_id, category)

    # "Ricorda questo mittente": lo mette nella lista di questa categoria e lo toglie dalle altre
    if body.get("remember"):
        address = _address(mail["sender"])
        settings = load_settings()
        rules = settings["sender_rules"]
        for cat in rules:
            rules[cat] = [p for p in rules[cat] if p != address]
        rules[category].append(address)
        save_settings({"sender_rules": rules})
        apply_sender_rules()
    return jsonify(db.get_email(mail_id))


@app.post("/api/emails/category")
def change_category_many():
    """Sposta più mail insieme in una categoria (solo in Edvige: Gmail cambia quando applichi)."""
    body = request.get_json(force=True)
    category, ids = body.get("category"), body.get("ids") or []
    if category not in CATEGORIES:
        return jsonify({"error": tx("categoria_non_valida")}), 400
    for mail_id in ids:
        db.set_category(mail_id, category)
    return jsonify({"moved": len(ids)})


def apply_sender_rules() -> int:
    """Applica subito le liste di mittenti alle proposte già presenti (senza rileggere Gmail)."""
    settings = load_settings()
    changed = 0
    for mail in db.list_emails(status="proposta"):
        if mail["source"] == "manuale":
            continue
        hit = (expiry_rule(mail, settings) or photo_rule(mail, settings) or event_rule(mail, settings) or offer_rule(mail, settings)
               or sender_rule(mail["sender"], settings) or login_rule(mail, settings) or job_rule(mail, settings))
        if hit:
            hit = final_rules(mail, *hit, settings)
            if hit[0] != mail["category"]:
                db.save_classification(mail["id"], hit[0], hit[1], "regola")
                changed += 1
        else:  # importo sopra/sotto la soglia, età della mail
            cat, reason = mail["category"], mail["reason"] or ""
            if mail["source"] == "ai":  # Importanti dell'AI su mail di anni fa
                cat, reason = old_ai_rule(mail, cat, reason, settings)
            cat, reason = final_rules(mail, cat, reason, settings)
            if cat != mail["category"]:
                db.save_classification(mail["id"], cat, reason, mail["source"])
                changed += 1
    return changed


@app.post("/api/emails/<mail_id>/apply")
def apply_email(mail_id):
    try:
        return jsonify({"ok": apply_one(mail_id)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.post("/api/apply")
def apply_many():
    """Applica tutte le proposte di una categoria (o di tutte)."""
    body = request.get_json(silent=True) or {}
    category, filters = body.get("category"), filters_from(body)
    sender = (body.get("sender") or "").lower()          # solo le mail di un mittente
    only = set(body["ids"]) if body.get("ids") else None  # solo queste mail
    settings = load_settings()
    applied, errors = 0, []
    # A blocchi: una richiesta a Gmail ogni 1000 mail della stessa categoria
    for cat, c in categories(settings).items():
        label = c["label"]
        if category and cat != category:
            continue
        ids = [m["id"] for m in db.list_emails(cat, "proposta", **filters)
               if (not sender or _address(m["sender"]) == sender) and (only is None or m["id"] in only)]
        if not ids:
            continue
        try:
            read = cat in settings["read_categories"]
            gmail().apply_batch(ids, label, archive=cat in settings["archive_categories"], mark_read=read,
                                others=all_labels(settings))
            db.mark_applied_many(ids, read=read)
            applied += len(ids)
        except Exception as e:
            errors.append(f"{label}: {e}")
    return jsonify({"applied": applied, "errors": errors})


# ---------------- mittenti ----------------

@app.get("/api/senders")
def senders():
    """Mittenti raggruppati, dal più frequente: quante mail, quante da applicare, dove sono finite."""
    settings = load_settings()
    groups: dict[str, dict] = {}
    for m in db.list_emails(request.args.get("category") or None, **filters_from(request.args)):
        addr = _address(m["sender"])
        g = groups.setdefault(addr, {"address": addr, "name": _name(m["sender"]), "count": 0,
                                     "pending": 0, "unread": 0, "categories": {}})
        g["unread"] += m["unread"] == 1
        g["count"] += 1
        g["pending"] += m["status"] == "proposta"
        g["categories"][m["category"]] = g["categories"].get(m["category"], 0) + 1
    for g in groups.values():
        hit = sender_rule(g["address"], settings)
        g["rule"] = hit[0] if hit else None
    return jsonify(sorted(groups.values(), key=lambda g: (-g["pending"], -g["count"])))


@app.post("/api/senders")
def set_sender():
    """Mette un mittente in una categoria: lo memorizza e sposta tutte le sue mail non ancora applicate."""
    body = request.get_json(force=True)
    address, category = (body.get("address") or "").strip().lower(), body.get("category")
    if not address or category not in CATEGORIES:
        return jsonify({"error": tx("dati_non_validi")}), 400
    settings = load_settings()
    rules = settings["sender_rules"]
    for cat in rules:
        rules[cat] = [p for p in rules[cat] if p != address]
    rules[category].append(address)
    save_settings({"sender_rules": rules})
    reason = tx("mittente_nella_lista", name_of(settings, category), address)
    moved = 0
    for m in db.list_emails(status="proposta"):
        if _address(m["sender"]) == address:
            db.save_classification(m["id"], category, reason, "regola")
            moved += 1
    return jsonify({"moved": moved})


# ---------------- impostazioni ----------------

# ---------------- pulizia automatica ----------------

TASK_NAME = "Edvige Sort - pulizia"


def cleanup_task_active() -> bool:
    """C'è l'attività pianificata di Windows che lancia cleanup.py ogni giorno?"""
    import subprocess
    try:
        return subprocess.run(["schtasks", "/query", "/tn", TASK_NAME], capture_output=True).returncode == 0
    except OSError:
        return False


def inbox_labelled(settings) -> dict:
    """Mail con un'etichetta Edvige da archiviare che sono ancora in Posta in arrivo."""
    from cleanup import search_label
    return {cat: gmail().list_ids(f"label:{search_label(label_of(settings, cat))} in:inbox", 100000)
            for cat in settings["archive_categories"] if cat in CATEGORIES}


@app.get("/api/archive-labelled")
def archive_labelled_preview():
    try:
        return jsonify({cat: len(ids) for cat, ids in inbox_labelled(load_settings()).items()})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.post("/api/archive-labelled")
def archive_labelled():
    """Archivia le mail già etichettate delle categorie da archiviare (come se le avessi applicate adesso)."""
    try:
        found = inbox_labelled(load_settings())
        ids = [i for v in found.values() for i in v]
        gmail().archive_many(ids)
        return jsonify({"archived": len(ids)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.get("/api/cleanup")
def cleanup_preview():
    """Quante mail andrebbero oggi nel Cestino (senza toccarle), ultima pulizia e stato dell'attività."""
    import cleanup
    res = cleanup.run(gmail(), load_settings(), dry_run=True) if not DEMO else {"categories": {}}
    log = cleanup.load_log()
    return jsonify({"preview": res, "last": log[0] if log else None, "scheduled": cleanup_task_active()})


@app.post("/api/cleanup")
def cleanup_now():
    import cleanup
    if DEMO:
        return jsonify({"categories": {}, "demo": True})
    return jsonify(cleanup.run(gmail(), load_settings()))


@app.get("/api/settings")
def get_settings():
    from config import MANUAL_ONLY, REQUIRED
    s = load_settings()
    # Per la pagina Impostazioni: le categorie già complete, e quali non si possono spegnere o dare all'AI
    s["_categories"], s["_required"], s["_manual_only"] = categories(s), list(REQUIRED), list(MANUAL_ONLY)
    return jsonify(s)


@app.post("/api/settings")
def set_settings():
    before = {k: c["label"] for k, c in categories(load_settings()).items()}
    settings = save_settings(request.get_json(force=True))
    # Etichetta di una categoria cambiata: la si rinomina anche in Gmail, così le mail la seguono
    renamed, rename_errors = [], []
    for key, c in categories(settings).items():
        if before.get(key) and c["label"] != before[key] and not DEMO:
            try:
                if gmail().rename_label(before[key], c["label"]):
                    renamed.append(f"{before[key]} → {c['label']}")
            except Exception as e:
                rename_errors.append(f"{before[key]}: {e}")
    settings["_renamed"], settings["_rename_errors"] = renamed, rename_errors
    settings["_updated"] = apply_sender_rules()  # quante proposte sono cambiate grazie alle liste
    return jsonify(settings)


# ---------- primo avvio: collegare Gmail ----------
@app.get("/api/setup")
def setup_state():
    from gmail_client import CREDENTIALS_PATH, TOKEN_PATH
    return jsonify({"demo": DEMO, "credentials": DEMO or CREDENTIALS_PATH.exists(),
                    "token": DEMO or TOKEN_PATH.exists()})


@app.post("/api/setup/credentials")
def setup_credentials():
    """Riceve il file JSON scaricato da Google Cloud e lo salva come credentials.json."""
    from gmail_client import CREDENTIALS_PATH
    f = request.files.get("file")
    try:
        data = json.loads(f.read().decode("utf-8-sig"))
    except Exception:
        return jsonify({"error": tx("file_illeggibile")}), 400
    info = data.get("installed") if isinstance(data, dict) else None
    if not info or not info.get("client_id") or not info.get("client_secret"):
        kind = tx("tipo_app_web") if isinstance(data, dict) and "web" in data else tx("tipo_altro")
        return jsonify({"error": tx("file_tipo_sbagliato", kind)}), 400
    CREDENTIALS_PATH.write_text(json.dumps(data), encoding="utf-8")
    return jsonify({"ok": True})


@app.post("/api/setup/login")
def setup_login():
    """Apre il browser per l'accesso a Google (aspetta che tu abbia finito) e dice con che account."""
    global _gmail
    from gmail_client import TOKEN_PATH
    if sync_state["running"]:
        return jsonify({"error": tx("sta_lavorando")}), 409
    old = TOKEN_PATH.read_bytes() if TOKEN_PATH.exists() else None
    if (request.get_json(silent=True) or {}).get("reset") and old:
        TOKEN_PATH.unlink()          # "Ricollega Gmail": si rifà l'accesso da capo
    try:
        _gmail = None
        email = gmail().service.users().getProfile(userId="me").execute()["emailAddress"]
        return jsonify({"ok": True, "email": email})
    except Exception as e:
        _gmail = None
        if old and not TOKEN_PATH.exists():
            TOKEN_PATH.write_bytes(old)  # accesso non riuscito: si torna a quello di prima
        return jsonify({"error": str(e)}), 500


@app.post("/api/shutdown")
def shutdown():
    """Spegne Edvige (gira in sottofondo, senza finestre da chiudere)."""
    if sync_state["running"]:
        return jsonify({"error": tx("sta_lavorando")}), 409
    threading.Timer(0.5, lambda: os._exit(0)).start()
    return jsonify({"ok": True})


@app.get("/lingua.js")
def lingua_js():
    """I testi dell'interfaccia nella lingua scelta (lingua/<codice>.json)."""
    from lingua import TESTI
    body = "window.TESTI = " + json.dumps(TESTI.get("interfaccia", {}), ensure_ascii=False) + ";"
    return app.response_class(body, mimetype="application/javascript")


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# Indirizzi usa-e-getta, uno per messaggio (es. msg-5f2e8cef2f7222.80356705@negozio-esempio.it),
# tipici dei marketplace: li tratto come un mittente solo, "msg-*@negozio-esempio.it".
PER_MESSAGE = re.compile(r"^msg-[0-9a-f]+\.\d+@")


def _name(sender: str) -> str:
    address = _address(sender)
    if address.startswith("msg-*@"):
        return tx("messaggi_di", address.split("@")[1].split(".")[0].capitalize())
    name = sender.split("<")[0].strip().strip('"') if "<" in sender else ""
    return name or address


def _address(sender: str) -> str:
    if "<" in sender and ">" in sender:
        sender = sender[sender.index("<") + 1: sender.index(">")]
    return PER_MESSAGE.sub("msg-*@", sender.strip().lower())


if __name__ == "__main__":
    port = 5055
    print(f"\n  Edvige Sort{' (DEMO)' if DEMO else ''}: apri http://127.0.0.1:{port}\n")
    # Solo 127.0.0.1: l'interfaccia è raggiungibile solo da questo computer.
    if not DEMO:  # allinea subito lo stato letta/non letta con Gmail
        threading.Thread(target=refresh_unread, daemon=True).start()
    threading.Thread(target=auto_check_loop, daemon=True).start()
    app.run(host="127.0.0.1", port=port, debug=False)
