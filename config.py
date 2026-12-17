"""Impostazioni dell'app, salvate in data/settings.json e modificabili dall'interfaccia."""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
SETTINGS_PATH = DATA_DIR / "settings.json"

# Categorie: chiave -> (etichetta Gmail, descrizione per il modello)
# Assegnate mai dall'AI: "pagamenti_plus" (solo dall'importo) e "conversazioni" (solo a mano)
MANUAL_ONLY = ("pagamenti_plus", "conversazioni")
CATEGORIES = {
    "importante": ("Edvige/Importante", "Richiede attenzione o un'azione: persone reali che scrivono a me, bollette o pagamenti da fare, scadenze, solleciti, documenti, sanità, codici e avvisi di sicurezza."),
    "lavoro": ("Edvige/Lavoro", "Ricerca di lavoro e lavoro: colloqui, candidature, recruiter e selezionatori che scrivono a me, proposte di assunzione, contratti di lavoro, buste paga e CU, comunicazioni del datore di lavoro. NON le notifiche automatiche di LinkedIn/Indeed né gli annunci di lavoro inviati a tutti."),
    "pagamenti": ("Edvige/Pagamenti", "Movimenti di denaro già avvenuti, da tenere come promemoria: ricevute, pagamenti inviati o ricevuti, bonifici, addebiti e accrediti, rimborsi, fatture già pagate, estratti conto. NON pubblicità di banche o finanziamenti."),
    # Assegnata solo dall'importo (mai dall'AI): pagamenti sopra la soglia "plus_threshold"
    "pagamenti_plus": ("Edvige/Pagamenti Plus", "Pagamenti, ricevute e fatture sopra la soglia di importo."),
    "da_leggere": ("Edvige/Da leggere", "Utile ma non urgente: conferme d'ordine, spedizioni, iscrizioni, notifiche di servizi che uso davvero."),
    "newsletter": ("Edvige/Newsletter", "Newsletter, aggiornamenti periodici, contenuti a cui mi sono iscritto."),
    # Messa solo da te, a mano (mai dall'AI né dalle regole): vecchie conversazioni da tenere per ricordo
    "conversazioni": ("Edvige/Conversazioni", "Vecchie conversazioni tenute per ricordo."),
    "spazzatura": ("Edvige/Scartate", "Pubblicità, promozioni, offerte, notifiche social, spam, roba che non leggerò mai."),
}

DEFAULTS = {
    # Chi classifica: "regole" (gratis), "ollama" (gratis, AI sul PC) o "claude" (a pagamento)
    "provider": "regole",
    "ollama_model": "qwen3:4b",
    "model": "claude-opus-5-5",
    "effort": "low",
    # Ricerca Gmail usata per prendere le mail da classificare
    "query": "in:inbox",  # Edvige aggiunge da sola "senza etichetta Edvige" e il periodo dei filtri
    "max_per_sync": 30,
    # Categorie che, quando applichi, vengono anche tolte dalla Posta in arrivo (archiviate, MAI cancellate)
    "archive_categories": ["newsletter", "spazzatura"],
    # Quando applichi, segna anche come lette queste categorie
    "read_categories": ["importante", "lavoro", "pagamenti", "pagamenti_plus", "da_leggere", "newsletter", "conversazioni", "spazzatura"],
    # Se true, etichette e archiviazione vengono applicate subito dopo la classificazione.
    # Di default è false: l'app propone, tu approvi dall'interfaccia.
    "auto_apply": False,
    "rules": "Le mail di persone reali che mi scrivono direttamente sono importanti.\n"
             "Fatture, bollette, scadenze e documenti sono importanti.\n"
             "Notifiche di LinkedIn, Facebook, Instagram non sono mai importanti.",
    # Mittenti che vanno SEMPRE in una categoria, senza chiedere all'AI.
    # Per ogni categoria: indirizzi o pezzi di indirizzo (es. "@miabanca.it", "notifications@github.com")
    "sender_rules": {key: [] for key in CATEGORIES},
    # Pulizia giornaliera: dopo quanti giorni le mail di una categoria finiscono nel Cestino di Gmail
    # (da lì Gmail le elimina da solo dopo 30 giorni). Assente o 0 = mai. Le mail con la stella non si toccano.
    "cleanup_days": {"spazzatura": 60, "newsletter": 365},
    # Mail di accesso, codici e link di login: Importanti per questi giorni, poi Scartate (anche dopo l'applicazione)
    "login_expire_days": 7,
    # Pagamenti con un importo sopra questa cifra (in euro) vanno in "Pagamenti Plus"
    "plus_threshold": 100,
    # Mail più vecchie di così: restano solo Importanti, Lavoro, Pagamenti Plus e (nel dubbio) Da leggere
    "old_mail_days": 730,
    # Avvisi con una data nell'oggetto (appuntamenti, eventi, prenotazioni...): in Scartate N giorni dopo quella data
    "event_expire_days": 60,
    # Avvisi di spedizione e consegna ("è stato spedito", "in consegna"...): in Scartate dopo questi giorni (0 = mai)
    "ship_expire_days": 30,
    # Viaggi (treni, voli, hotel): in Scartate questi giorni dopo la data del viaggio (0 = mai)
    "travel_expire_days": 14,
    # Regole a scadenza scritte da te: se la mail contiene il testo (nell'oggetto, oppure nell'indirizzo
    # se il testo ha una "@") ed è più vecchia di "days" giorni, va in Scartate. Valgono sempre, senza AI.
    "expiry_rules": [],
    # Caselle personali (il nome prima dell'estensione: "gmail" vale per gmail.com, "libero" per libero.it...):
    # chi scrive da qui è una persona, non un'azienda (foto da tenere, mail vecchie nel dubbio in Da leggere)
    "personal_domains": ["gmail", "googlemail", "outlook", "hotmail", "live", "msn", "yahoo", "icloud", "me", "mac",
                         "proton", "protonmail", "gmx", "aol"],
    # Altri domini dove scrivono persone (università, la tua azienda...): ".edu" vale per tutti i domini .edu
    "people_domains": [],
    # Parole che rendono una mail da tenere per sempre, anche se vecchia (le parole di 4 lettere o meno valgono solo intere)
    "keep_words": ["codici di sicurezza", "puk", "pin", "polizz", "contratt", "diploma", "certificato", "rogito",
                   "atto notarile", "garanzia", "testament", "eredit", "mutuo"],
    # Regole automatiche: ognuna si può spegnere
    "auto_rules": {"foto": True, "lavoro": True, "accessi": True, "spedizioni": True, "viaggi": True,
                   "eventi": True, "offerte": True, "schede_gmail": True, "plus": True, "mail_vecchie": True},
    # Valuta degli importi (soglia di Pagamenti Plus): EUR, USD, GBP o CHF
    "currency": "EUR",
    # Pulizia: le mail con queste parole nell'oggetto non vanno mai nel Cestino da sole
    "protect_words": ["polizza", "contratto", "sinistro", "decesso", "certificato", "referto", "ricetta",
                      "prescrizione", "fattura", "codici di sicurezza", "posta certificata", "successione",
                      "eredità", "rogito", "notaio", "testamento"],
    # Mittenti di treni, voli e bus: le loro mail sono viaggi anche senza parole chiave nell'oggetto
    "travel_senders": ["ryanair.com", "easyjet.com", "flixbus.com", "flixbus.it", "trainline.com", "vueling.com",
                       "wizzair.com", "lufthansa.com", "airfrance.com", "klm.com"],
}


def load_settings() -> dict:
    DATA_DIR.mkdir(exist_ok=True)
    settings = json.loads(json.dumps(DEFAULTS))  # copia profonda
    if SETTINGS_PATH.exists():
        settings.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
    # Compatibilità con le versioni precedenti (solo "sempre importanti" / "sempre da scartare")
    rules = settings["sender_rules"]
    rules["importante"] = rules.get("importante", []) + settings.pop("always_important", [])
    rules["spazzatura"] = rules.get("spazzatura", []) + settings.pop("always_junk", [])
    for key in CATEGORIES:
        rules[key] = list(dict.fromkeys(p.strip().lower() for p in rules.get(key, []) if p.strip()))
    return settings


def save_settings(new_values: dict) -> dict:
    settings = load_settings()
    for key in DEFAULTS:
        if key in new_values:
            settings[key] = new_values[key]
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    return load_settings()
