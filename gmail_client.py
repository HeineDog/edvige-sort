"""Accesso a Gmail: lettura mail, etichette, archiviazione. Non cancella mai niente."""
import base64
import threading
from html import unescape as html_unescape
from email.utils import parsedate_to_datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config import BASE_DIR, DATA_DIR

# gmail.modify permette di leggere e cambiare etichette, NON di cancellare definitivamente.
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
CREDENTIALS_PATH = BASE_DIR / "credentials.json"   # scaricato da Google Cloud Console
TOKEN_PATH = DATA_DIR / "token.json"                # creato al primo accesso

BODY_CHARS = 4000  # quanto testo della mail mandiamo al classificatore


class GmailClient:
    def __init__(self, interactive: bool = True):
        # interactive=False (pulizia pianificata): se serve un nuovo login, errore invece di aprire il browser
        self._creds = self._credentials(interactive)
        self._local = threading.local()
        self._label_ids: dict[str, str] = {}

    @property
    def service(self):
        """Una connessione per thread: quella di Google non regge due richieste insieme
        (un ripasso in corso + un clic nella pagina facevano cadere Edvige)."""
        if not hasattr(self._local, "service"):
            self._local.service = build("gmail", "v1", credentials=self._creds, cache_discovery=False)
        return self._local.service

    @staticmethod
    def _credentials(interactive: bool = True) -> Credentials:
        creds = None
        if TOKEN_PATH.exists():
            creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
        if creds and creds.valid:
            return creds
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                if not interactive:
                    raise RuntimeError("L'accesso a Gmail è scaduto: apri Edvige e rifai il login.")
                creds = None
        if not (creds and creds.valid):
            if not interactive:
                raise RuntimeError("Serve un nuovo login a Gmail: apri Edvige e rifai il login.")
            if not CREDENTIALS_PATH.exists():
                raise FileNotFoundError(
                    "Manca credentials.json nella cartella di Edvige. Vedi LEGGIMI.md, passo 1.")
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
            creds = flow.run_local_server(port=0)  # apre il browser per il consenso Google
        DATA_DIR.mkdir(exist_ok=True)
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        return creds

    # ---------- lettura ----------

    def list_ids(self, query: str, limit: int) -> list[str]:
        ids, page = [], None
        while len(ids) < limit:
            resp = self.service.users().messages().list(
                userId="me", q=query, maxResults=min(500, limit - len(ids)), pageToken=page).execute(num_retries=5)
            ids += [m["id"] for m in resp.get("messages", [])]
            page = resp.get("nextPageToken")
            if not page:
                break
        return ids

    def get(self, msg_id: str) -> dict:
        msg = self.service.users().messages().get(userId="me", id=msg_id, format="full").execute(num_retries=5)
        return _parse(msg)

    def get_text(self, msg_id: str) -> dict:
        """La mail completa, testo intero (per leggerla dentro Edvige). Non la segna come letta."""
        msg = self.service.users().messages().get(userId="me", id=msg_id, format="full").execute(num_retries=5)
        return _parse(msg, body_chars=None)

    def mark_read(self, msg_id: str):
        self.service.users().messages().modify(
            userId="me", id=msg_id, body={"removeLabelIds": ["UNREAD"]}).execute(num_retries=5)

    def trash_many(self, msg_ids: list[str]) -> int:
        """Sposta nel Cestino (recuperabili per 30 giorni). Non elimina mai definitivamente:
        il permesso gmail.modify non lo consentirebbe nemmeno."""
        import time
        done = 0
        for i in range(0, len(msg_ids), 50):
            chunk, failed = msg_ids[i:i + 50], []
            batch = self.service.new_batch_http_request(
                callback=lambda rid, resp, exc: failed.append(rid) if exc else None)
            for msg_id in chunk:
                batch.add(self.service.users().messages().trash(userId="me", id=msg_id), request_id=msg_id)
            batch.execute()
            for msg_id in failed:  # di solito "troppe richieste": riprova con attesa
                self.service.users().messages().trash(userId="me", id=msg_id).execute(num_retries=8)
            done += len(chunk)
            time.sleep(1)  # resta sotto il limite di Gmail
        return done

    def get_many(self, msg_ids: list[str], light: bool = False) -> list[dict]:
        """Più mail in una sola richiesta HTTP (batch di Gmail, max 50 consigliato).
        light=True scarica solo intestazioni e anteprima: basta per le regole ed è molto più veloce.
        Le mail per cui Gmail risponde "troppe richieste" vengono riprovate una alla volta."""
        results: dict[str, dict] = {}
        failed: list[str] = []

        def callback(request_id, response, exception):
            if exception is None:
                results[request_id] = _parse(response)
            else:
                failed.append(request_id)

        batch = self.service.new_batch_http_request(callback=callback)
        for msg_id in msg_ids:
            kwargs = ({"format": "metadata", "metadataHeaders": METADATA_HEADERS} if light else {"format": "full"})
            batch.add(self.service.users().messages().get(userId="me", id=msg_id, **kwargs), request_id=msg_id)
        batch.execute()
        for msg_id in failed:  # di solito per il limite di richieste al minuto: execute riprova con attesa
            kwargs = ({"format": "metadata", "metadataHeaders": METADATA_HEADERS} if light else {"format": "full"})
            msg = self.service.users().messages().get(userId="me", id=msg_id, **kwargs).execute(num_retries=8)
            results[msg_id] = _parse(msg)
        return [results[i] for i in msg_ids if i in results]


    # ---------- azioni ----------

    def _label_id(self, name: str) -> str:
        if not self._label_ids:
            for lab in self.service.users().labels().list(userId="me").execute(num_retries=5).get("labels", []):
                self._label_ids[lab["name"]] = lab["id"]
        if name not in self._label_ids:
            created = self.service.users().labels().create(
                userId="me", body={"name": name, "labelListVisibility": "labelShow",
                                   "messageListVisibility": "show"}).execute(num_retries=5)
            self._label_ids[name] = created["id"]
        return self._label_ids[name]

    def _other_edvige(self, label_name: str, others: list[str] | None = None) -> list[str]:
        """Le altre etichette di Edvige (quelle delle categorie, più ogni "Edvige/..."):
        una mail che cambia categoria perde quella vecchia."""
        self._label_id(label_name)
        mine = set(others or ())
        return [i for n, i in self._label_ids.items() if n != label_name and (n in mine or n.startswith("Edvige/"))]

    def rename_label(self, old: str, new: str) -> bool:
        """Rinomina un'etichetta in Gmail (le mail la tengono). False se la vecchia non c'è o la nuova esiste già."""
        if not self._label_ids:  # carica l'elenco delle etichette senza crearne
            for lab in self.service.users().labels().list(userId="me").execute(num_retries=5).get("labels", []):
                self._label_ids[lab["name"]] = lab["id"]
        if old not in self._label_ids or new in self._label_ids:
            return False
        lid = self._label_ids.pop(old)
        self.service.users().labels().patch(userId="me", id=lid, body={"name": new}).execute(num_retries=5)
        self._label_ids[new] = lid
        return True

    def apply(self, msg_id: str, label_name: str, archive: bool, mark_read: bool = False, others: list[str] | None = None):
        body = {"addLabelIds": [self._label_id(label_name)], "removeLabelIds": self._other_edvige(label_name, others)}
        if mark_read:
            body["removeLabelIds"].append("UNREAD")
        if archive:
            body["removeLabelIds"].append("INBOX")  # archivia: la mail resta in "Tutti i messaggi"
        self.service.users().messages().modify(userId="me", id=msg_id, body=body).execute(num_retries=5)

    def apply_batch(self, msg_ids: list[str], label_name: str, archive: bool, mark_read: bool = False,
                    others: list[str] | None = None):
        """Come apply, ma fino a 1000 mail per richiesta (molto più veloce per l'arretrato)."""
        label, others = self._label_id(label_name), self._other_edvige(label_name, others)
        for i in range(0, len(msg_ids), 1000):
            body = {"ids": msg_ids[i:i + 1000], "addLabelIds": [label],
                    "removeLabelIds": others + (["INBOX"] if archive else []) + (["UNREAD"] if mark_read else [])}
            self.service.users().messages().batchModify(userId="me", body=body).execute(num_retries=5)


    def archive_many(self, msg_ids: list[str]):
        """Toglie le mail da Posta in arrivo (restano nelle loro etichette e in Tutti i messaggi)."""
        for i in range(0, len(msg_ids), 1000):
            self.service.users().messages().batchModify(
                userId="me", body={"ids": msg_ids[i:i + 1000], "removeLabelIds": ["INBOX"]}).execute(num_retries=5)


METADATA_HEADERS = ["From", "To", "Subject", "Date", "List-Unsubscribe", "List-Id", "Precedence", "Auto-Submitted"]


def _parse(msg: dict, body_chars: int | None = BODY_CHARS) -> dict:
    """Trasforma un messaggio dell'API Gmail nel dizionario usato da Edvige."""
    headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
    try:
        received = parsedate_to_datetime(headers.get("date", "")).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        received = ""
    if not received and msg.get("internalDate"):  # intestazione Date assente o rotta: si usa l'ora di arrivo in Gmail
        from datetime import datetime
        received = datetime.fromtimestamp(int(msg["internalDate"]) / 1000).astimezone().isoformat(timespec="seconds")
    body = _extract_text(msg["payload"]) or msg.get("snippet", "")
    return {
        "id": msg["id"],
        "thread_id": msg.get("threadId"),
        "sender": headers.get("from", ""),
        "to": headers.get("to", ""),
        "subject": headers.get("subject", "(senza oggetto)"),
        "snippet": html_unescape(msg.get("snippet", "")),  # Gmail manda &quot; &#39; ecc.
        "received_at": received,
        "list_unsubscribe": "list-unsubscribe" in headers,
        # Segnali di "mail automatica di massa": mailing list, notifiche, risposte automatiche
        "list_id": "list-id" in headers,
        "precedence": headers.get("precedence", "").lower(),
        "auto_submitted": headers.get("auto-submitted", "no").lower() != "no",
        "gmail_labels": msg.get("labelIds", []),
        "body": body[:body_chars] if body_chars else body,
        "attachments": _attachments(msg["payload"]),
    }


def _attachments(payload: dict) -> list[str]:
    """Allegati della mail come "tipo nome" (es. "image/jpeg IMG_0412.jpg"), per riconoscere foto e video."""
    found = []

    def walk(part):
        if part.get("filename"):
            found.append(f"{part.get('mimeType', '')} {part['filename']}")
        for sub in part.get("parts", []) or []:
            walk(sub)
    walk(payload)
    return found


def _extract_text(payload: dict) -> str:
    """Cerca la parte text/plain; se non c'è, usa text/html ripulito alla buona."""
    plain, html = [], []

    def walk(part):
        mime = part.get("mimeType", "")
        data = part.get("body", {}).get("data")
        if data:
            text = base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
            if mime == "text/plain":
                plain.append(text)
            elif mime == "text/html":
                html.append(text)
        for sub in part.get("parts", []) or []:
            walk(sub)

    walk(payload)
    if plain:
        return "\n".join(plain).strip()
    if html:
        import re
        import html as htmllib
        text = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", "\n".join(html))
        # Gli a capo dell'HTML diventano a capo veri, così il testo resta leggibile
        text = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h[1-6]|table)>", "\n", text)
        text = htmllib.unescape(re.sub(r"<[^>]+>", " ", text))
        text = re.sub(r"[ \t\r\f\v\xa0‌​]+", " ", text)
        return re.sub(r"\s*\n\s*", "\n", text).strip()
    return ""
