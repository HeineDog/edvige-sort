"""Testi di Edvige: uno file per lingua in lingua/<codice>.json (it.json è quello di partenza).
La lingua si sceglie con "lingua" in data/settings.json; i testi che mancano restano in italiano."""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
FOLDER = BASE_DIR / "lingua"


def _load(code: str) -> dict:
    try:
        return json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _chosen() -> str:
    try:
        return json.loads((BASE_DIR / "data" / "settings.json").read_text(encoding="utf-8")).get("lingua", "it")
    except (OSError, ValueError):
        return "it"


LANG = _chosen()
TESTI = _load("it")
if LANG != "it":  # la lingua scelta sopra all'italiano, sezione per sezione
    for section, values in _load(LANG).items():
        if isinstance(values, dict):
            TESTI.setdefault(section, {}).update(values)


def tx(key: str, *args, section: str = "server") -> str:
    """Il testo con quella chiave, con {0}, {1}... sostituiti dagli argomenti."""
    text = TESTI.get(section, {}).get(key, key)
    for i, a in enumerate(args):
        text = text.replace("{%d}" % i, str(a))
    return text
