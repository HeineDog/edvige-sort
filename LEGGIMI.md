# Edvige Sort 🦉

*Ti porta solo la posta che conta.*

Edvige Sort è un programma gratuito per Windows che smista la tua Gmail. Gira **solo sul tuo PC**:
legge le mail nuove, propone per ognuna una categoria e te le mostra in una pagina locale
(http://127.0.0.1:5055). Tu controlli, correggi dove serve e premi **Applica**: solo allora in Gmail
compare l'etichetta (es. `Edvige/Importante`) e, per le categorie che scegli, la mail viene archiviata.

**Cosa NON fa:** non cancella mai definitivamente niente. "Archiviare" toglie la mail dalla Posta in
arrivo, ma resta in "Tutti i messaggi" e sotto la sua etichetta. Anche la pulizia automatica (se la
attivi) sposta solo nel Cestino, da cui si recupera per 30 giorni.

---

## Installazione (una volta sola)

1. Scarica la cartella di Edvige dove vuoi (per esempio `D:\Programmi\Edvige`).
2. Doppio clic su **`Installa Edvige.bat`**. L'installatore:
   - controlla che ci sia Python 3.10 o più nuovo e, se manca, si offre di installarlo;
   - scarica le librerie in `.venv`, dentro la cartella di Edvige;
   - crea il collegamento **Edvige Sort** sul Desktop e nel menu Start;
   - chiede se far partire Edvige da sola quando accendi il PC (in sottofondo, senza finestre).
3. Al primo avvio Edvige ti guida a **collegare Gmail**: circa 10 minuti, una volta sola (vedi sotto).

L'installatore si può rilanciare quando vuoi, per esempio dopo un aggiornamento. Per togliere i
collegamenti e l'avvio automatico: `installa.ps1 -Rimuovi` (i tuoi dati restano).

### Collegare Gmail

Google non permette a un programma di leggere la posta senza una "app" registrata. Te la crei tu,
gratis, e la usi solo tu. La pagina di primo avvio di Edvige ha i link diretti; in breve:

1. Su https://console.cloud.google.com crea un progetto e abilita la **Gmail API**.
2. Configura la schermata di consenso: nome app, la tua email, pubblico **Esterno**; in *Pubblico →
   Utenti di prova* aggiungi il tuo indirizzo Gmail.
3. Crea un client di tipo **App desktop** e scarica il JSON.
4. In Edvige carica il file e premi **Accedi a Google**. Google avviserà che l'app "non è verificata":
   è normale, perché è la tua. Premi *Avanzate → Vai a Edvige Sort*. Il permesso richiesto è
   `gmail.modify`: leggere e mettere etichette, senza poter cancellare definitivamente.

**Accesso che scade ogni 7 giorni.** Finché l'app è "in fase di test", Google fa scadere l'accesso
ogni settimana. Per evitarlo, in *Pubblico* premi **Pubblica app**: Google chiede una home page e
un'informativa sulla privacy (vanno bene due pagine semplici, come quelle in `docs/`, pubblicate per
esempio con GitHub Pages). Poi in Edvige: *Impostazioni → Avanzate → Ricollega Gmail*.

## Avvio

Doppio clic su **Edvige Sort** (Desktop o menu Start): se Edvige è spenta la accende, poi apre la
pagina. Edvige gira in sottofondo; per spegnerla c'è *Impostazioni → Avanzate → Spegni Edvige*.

**Prova senza Gmail:** `.venv\Scripts\pythonw.exe avvia.pyw --demo` mostra 10 mail finte, con la
classificazione vera e la modalità scelta in Impostazioni. Usa un database e impostazioni separati.

---

## Come si usa

1. Edvige controlla da sola le mail nuove ogni 5 minuti (si cambia in Impostazioni → Avanzate;
   0 = mai) e propone una categoria. Per non aspettare c'è **Controlla nuove mail** (in alto).
2. Guarda le proposte. Per correggere, scegli un'altra categoria sulla mail; spunta **ricorda il
   mittente** se vuoi che le sue mail vadano sempre lì.
3. **Applica** (sulla mail, su un mittente o "Applica tutte"): solo ora cambia qualcosa in Gmail.

Altre cose utili:
- **Filtri:** cerca per testo, periodo (quest'anno, l'anno scorso, date a scelta), lette/non lette,
  già etichettate o no, e nascondi le categorie che non ti interessano. Valgono anche per i
  contatori e per "Applica tutte".
- **Per mittente:** i mittenti con più mail sono in alto. Un clic su una categoria sposta tutte le
  loro mail e memorizza il mittente.
- **📖 Leggi** apre la mail dentro Edvige come solo testo, senza immagini né tracciamenti, e non la
  segna come letta.
- **🤖 Ripassa con l'AI** fa rileggere all'AI solo le mail che stai guardando.

### Smaltire l'arretrato (migliaia di mail)

1. *Impostazioni → Avanzate → Smaltisci l'arretrato*: smista con le sole regole tutte le non lette
   della Posta in arrivo (circa 20–30 minuti per 3.000 mail), senza cambiare niente in Gmail.
2. Vista **Per mittente**: sistema i mittenti più frequenti, bastano pochi minuti.
3. Facoltativo: *Salva e riclassifica* con l'AI attiva rifà solo le proposte rimaste.
4. **Applica tutte**: Gmail etichetta e archivia a blocchi di 1000, in pochi secondi.

---

## Impostazioni

La pagina *Impostazioni e regole* è divisa in sezioni:

| Sezione | Cosa si sceglie |
|---|---|
| **Chi smista le mail** | Solo regole, AI sul tuo PC (Ollama) o Claude; le tue regole scritte a parole per l'AI |
| **Categorie** | Accenderle o spegnerle, il nome, l'etichetta in Gmail, cosa ci va (lo legge l'AI) e la cartella delle etichette (`Edvige/`) |
| **Mittenti fissi** | Mittenti che vanno sempre in una categoria (`@banca.it` vale per tutto il dominio, `*` per qualsiasi testo) |
| **Regole automatiche** | Le regole gratuite, ognuna si può spegnere; le tue regole a scadenza ("testo \| giorni") |
| **Elenchi usati dalle regole** | Servizi di posta personale, domini di persone, parole da non buttare, mittenti di viaggi |
| **Quando applichi** | Quali categorie archiviare e segnare come lette |
| **Pulizia automatica** | Dopo quanti giorni le mail vanno nel Cestino, parole protette |
| **Avanzate** | Ricerca Gmail, arretrato, ricollega Gmail, spegni Edvige |

### Le categorie

| Categoria | Cosa ci va | All'inizio |
|---|---|---|
| Importanti | persone che ti scrivono, bollette da pagare, scadenze, documenti, sicurezza | sempre accesa |
| Pagamenti | ricevute, bonifici, addebiti, fatture pagate | accesa |
| Da leggere | ordini, spedizioni, servizi che usi | accesa |
| Newsletter | newsletter e aggiornamenti a cui sei iscritto | accesa |
| Scartate | pubblicità, promozioni, notifiche social, spam | sempre accesa |
| Lavoro | colloqui, candidature, comunicazioni del datore di lavoro | spenta |
| Pagamenti Plus | pagamenti sopra una soglia (decide l'importo, mai l'AI) | spenta |
| Conversazioni | vecchie conversazioni da tenere (solo a mano) | spenta |

Se spegni una categoria, le sue mail vanno in quella più vicina (es. Lavoro → Importanti). Se cambi
un'etichetta, al salvataggio Edvige la rinomina anche in Gmail.

### Le regole automatiche (gratis, sempre attive se non le spegni)

- Foto e video mandati da una persona → Importanti
- Colloqui e candidature → Lavoro
- Codici e avvisi di accesso, spedizioni, viaggi, appuntamenti e offerte scadute → Scartate dopo i
  giorni che scegli
- Schede Promozioni e Social di Gmail → Scartate
- Pagamenti sopra la soglia → Pagamenti Plus (euro, dollari, sterline o franchi)
- Mail più vecchie di N anni: si tengono Importanti, Lavoro, Pagamenti Plus e Conversazioni; il resto
  in Scartate, tranne quelle con le "parole da non buttare"

Le mail che hai spostato tu, a mano, non vengono mai cambiate dalle regole.

---

## Chi smista le mail

| Modalità | Costo | Cosa serve | Note |
|---|---|---|---|
| **Solo regole** (predefinita) | gratis | niente | Usa i segnali di Gmail, il link di disiscrizione delle newsletter e parole chiave come "bolletta", "scadenza", "sicurezza". |
| **AI sul tuo PC (Ollama)** | gratis | Ollama installato e un modello scaricato, 3–5 GB | Capisce il contenuto e le tue regole scritte a parole. Le mail non escono dal PC. |
| **Claude** | a consumo | account Anthropic | La più precisa. |

Il consiglio è di partire con **Solo regole** e passare a un modello AI solo se troppe mail
finiscono nel posto sbagliato. Mittenti fissi e regole automatiche valgono sempre.

### Usare Ollama (facoltativo)

1. Scarica e installa Ollama da https://ollama.com.
2. Se il disco C: è quasi pieno, salva i modelli su un altro disco **prima** di scaricarli:
   ```powershell
   setx OLLAMA_MODELS "D:\ollama-models"
   ```
   Poi chiudi Ollama dall'icona vicino all'orologio e riaprilo.
3. Scarica il modello (circa 2,5 GB):
   ```powershell
   ollama pull qwen3:4b
   ```
4. In Edvige vai su *Impostazioni → Chi smista le mail* e scegli **AI sul tuo PC**.

### Usare Claude (facoltativo, a pagamento)

Serve un account su https://platform.claude.com, che è separato dall'abbonamento a claude.ai, con un
po' di credito. Il modo più semplice è installare la CLI `ant` ed eseguire `ant auth login`; in
alternativa crea una chiave API e salvala con:
```powershell
setx ANTHROPIC_API_KEY "la-tua-chiave"
```
Poi in *Impostazioni* scegli **Claude**. `claude-haiku-5-5` costa molto meno di `claude-opus-5-5`
e di solito basta.

---

## Pulizia automatica (facoltativa)

Ogni giorno:
1. le mail scadute (codici di accesso, spedizioni, viaggi, appuntamenti, le tue regole a scadenza)
   passano in Scartate;
2. le mail etichettate da Edvige più vecchie dei giorni scelti in *Impostazioni → Pulizia automatica*
   vanno nel **Cestino** di Gmail. Gmail le elimina da solo dopo 30 giorni: fino ad allora si
   recuperano.

Non vengono mai toccate le mail con la stella e quelle con una **parola protetta** nell'oggetto
(polizza, contratto, fattura, referto…), a meno che non le abbia scartate tu a mano.

In *Impostazioni → Pulizia automatica* vedi cosa succederebbe oggi e puoi lanciarla a mano con
**Pulisci ora**. Per farla girare da sola ogni giorno alle 9:00 (o appena accendi il PC):
```powershell
.\attiva_pulizia.ps1
```
Per toglierla: `.\attiva_pulizia.ps1 -Disattiva`. Per una prova senza toccare niente:
`.venv\Scripts\python.exe cleanup.py --prova`.

---

## Consigli d'uso

- **Prima settimana:** lascia spento "Applica in automatico". Guarda le proposte, correggi gli errori
  e spunta **ricorda il mittente** quando serve.
- **Le tue regole scritte a parole** le leggono solo i modelli AI (Ollama o Claude).
- **Privacy:** con "solo regole" e con Ollama nessuna mail esce dal PC. Con Claude vengono inviati
  mittente, oggetto e i primi 4000 caratteri del testo. Il database, le impostazioni e l'accesso a
  Google restano sempre in `data/` sul tuo PC. Informativa completa: `docs/privacy.html`.

## Lingua

Tutti i testi dell'interfaccia, i messaggi e i nomi delle categorie stanno in **`lingua/it.json`**.
Per tradurre Edvige copia il file con il codice della lingua (es. `lingua/en.json`), traduci i valori
(non le chiavi) e scegli la lingua aggiungendo `"lingua": "en"` in `data/settings.json`; poi riavvia
Edvige. I testi che mancano restano in italiano. `{0}`, `{1}`… sono i pezzi che Edvige inserisce al
loro posto (numeri, nomi). Le regole automatiche invece cercano parole italiane nelle mail
("bolletta", "scadenza"…): per un'altra lingua vanno adattate in `classifier.py`.

## File

| File | Cosa contiene |
|---|---|
| `Installa Edvige.bat`, `installa.ps1` | installazione, collegamenti, avvio automatico |
| `avvia.pyw` | avvio con doppio clic (o in sottofondo con `--nascosto`) |
| `app.py` | server web e logica di sincronizzazione |
| `gmail_client.py` | accesso a Gmail (lettura, etichette, archiviazione) |
| `classifier.py` | regole gratuite + i tre modi di classificare (regole, Ollama, Claude) |
| `config.py` | categorie e impostazioni predefinite |
| `cleanup.py`, `attiva_pulizia.ps1` | pulizia automatica e la sua attività pianificata |
| `db.py` | database locale SQLite (`data/mail.db`) |
| `demo.py` | mail finte per `--demo` |
| `static/` | l'interfaccia e l'icona |
| `lingua/it.json`, `lingua.py` | i testi in italiano e il loro caricamento |
| `docs/` | home page e informativa sulla privacy (per Google) |
| `credentials.json`, `data/` | **segreti e dati personali: non condividerli** |
