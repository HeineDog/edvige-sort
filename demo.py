"""Modalità demo: mail finte al posto di Gmail. La classificazione è quella vera,
con il "cervello" scelto in Impostazioni (regole, Ollama o Claude)."""

# (mittente, oggetto, testo, ha link di disiscrizione, etichette che Gmail avrebbe messo)
SAMPLES = [
    ("Marco Rossi <marco.rossi@gmail.com>", "Cena sabato?", "Ciao! Ci sei sabato sera per una pizza? Fammi sapere entro giovedì.", False, ["CATEGORY_PERSONAL", "IMPORTANT"]),
    ("Enel Energia <noreply@enel.it>", "La tua bolletta di dicembre", "È disponibile la bolletta di dicembre: importo 84,20 €, scadenza 05/01.", False, ["CATEGORY_UPDATES"]),
    ("Amazon.it <spedizioni@amazon.it>", "Il tuo ordine è stato spedito", "Il tuo pacco arriverà martedì 16 dicembre.", False, ["CATEGORY_UPDATES"]),
    ("LinkedIn <notifications@linkedin.com>", "Hai 5 nuove notifiche", "Scopri chi ha visualizzato il tuo profilo questa settimana.", True, ["CATEGORY_SOCIAL"]),
    ("Zalando <news@zalando.it>", "-50% solo per oggi!", "Offerte imperdibili sui saldi invernali. Approfittane subito!", True, ["CATEGORY_PROMOTIONS"]),
    ("Il Post <newsletter@ilpost.it>", "Charlie, la newsletter del lunedì", "Le cose da sapere sul mondo dei giornali questa settimana.", True, ["CATEGORY_UPDATES"]),
    ("Google <no-reply@accounts.google.com>", "Avviso di sicurezza", "Nuovo accesso al tuo account da Windows. Se non sei stato tu, controlla.", False, ["CATEGORY_UPDATES", "IMPORTANT"]),
    ("Studio Bianchi <segreteria@studiobianchi.it>", "Documenti per la dichiarazione", "Ci servono entro fine mese le ricevute delle spese mediche.", False, ["CATEGORY_PERSONAL"]),
    ("Facebook <notification@facebookmail.com>", "Giulia ha commentato una foto", "Giulia ha commentato una foto in cui sei taggato.", True, ["CATEGORY_SOCIAL"]),
    ("Spotify <no-reply@spotify.com>", "Il tuo Wrapped è qui", "Scopri cosa hai ascoltato di più quest'anno.", True, ["CATEGORY_PROMOTIONS"]),
]


class FakeGmail:
    def __init__(self):
        self.applied: list[tuple] = []

    def list_ids(self, query, limit):
        return [f"demo{i}" for i in range(len(SAMPLES))][:limit]

    def get(self, msg_id):
        i = int(msg_id[4:])
        sender, subject, body, unsub, labels = SAMPLES[i]
        return {"id": msg_id, "thread_id": msg_id, "sender": sender, "to": "io@gmail.com",
                "subject": subject, "snippet": body[:120], "received_at": f"2026-12-{14 - i:02d}T09:00:00",
                "list_unsubscribe": unsub, "gmail_labels": ["INBOX", *labels], "body": body}

    def get_many(self, msg_ids, light=False):
        return [self.get(i) for i in msg_ids]

    def get_text(self, msg_id):
        return self.get(msg_id)

    def mark_read(self, msg_id):
        pass

    def apply(self, msg_id, label, archive, mark_read=False):
        self.applied.append((msg_id, label, archive, mark_read))
        print(f"[demo] {msg_id}: etichetta '{label}'{' + archiviata' if archive else ''}{' + letta' if mark_read else ''}", flush=True)

    def apply_batch(self, msg_ids, label, archive, mark_read=False):
        for msg_id in msg_ids:
            self.apply(msg_id, label, archive, mark_read)
