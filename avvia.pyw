"""Avvia Edvige Sort con un doppio clic: la fa partire in sottofondo (se non è già accesa)
e apre la sua pagina nel browser.

    avvia.pyw              avvia e apre la pagina
    avvia.pyw --nascosto   avvia soltanto (per l'avvio automatico all'accensione del PC)
    avvia.pyw --demo       mail finte al posto di Gmail, per provare
"""
import ctypes
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:5055"


def is_running() -> bool:
    try:
        urllib.request.urlopen(URL + "/api/sync", timeout=2)
        return True
    except Exception:
        return False


def start_server() -> bool:
    data = HERE / "data"
    data.mkdir(exist_ok=True)
    pythonw = Path(sys.executable).with_name("pythonw.exe")   # pythonw: nessuna finestra nera
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    args = [str(exe), str(HERE / "app.py")] + (["--demo"] if "--demo" in sys.argv else [])
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    with open(data / "server.log", "wb") as out, open(data / "server.err.log", "wb") as err:
        subprocess.Popen(args, cwd=HERE, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                         creationflags=flags, close_fds=True)
    for _ in range(60):          # fino a 30 secondi
        if is_running():
            return True
        time.sleep(0.5)
    return False


def show_error(text: str):
    ctypes.windll.user32.MessageBoxW(0, text, "Edvige Sort", 0x10)


if not is_running() and not start_server():
    log = HERE / "data" / "server.err.log"
    tail = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-8:] if log.exists() else []
    show_error("Edvige non è partita.\n\n" + ("\n".join(tail) or "Nessun dettaglio.") +
               "\n\nSe il problema resta, rilancia «Installa Edvige».")
    sys.exit(1)
if "--nascosto" not in sys.argv:
    webbrowser.open(URL)
