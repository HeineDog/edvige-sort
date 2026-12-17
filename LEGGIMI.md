# Edvige Sort 🦉

*Ti porta solo la posta che conta.*

App locale che legge la tua Gmail, smista le mail e ti mostra tutto in una pagina web
(http://127.0.0.1:5055). Gira solo sul tuo PC e, nella modalità predefinita, è **gratis**.

**Cosa fa:** ogni mail nuova finisce in una di queste categorie: *Importanti*, *Pagamenti*,
*Da leggere*, *Newsletter* o *Scartate*. Tu controlli le proposte, correggi dove serve e premi
"Applica". Solo allora in Gmail viene messa l'etichetta `Edvige/...` e, per Newsletter e Scartate, la
mail viene archiviata.

**Mittenti fissi:** per ogni categoria puoi elencare mittenti che ci vanno sempre (*Impostazioni →
Mittenti fissi*, oppure "ricorda il mittente" su una mail, oppure la vista *Per mittente*). Le liste
valgono sempre, qualunque modalità tu usi, e hanno la precedenza su tutto.

**Filtri e lettura:** sopra ogni elenco puoi filtrare per periodo (quest'anno, l'anno scorso, date a
scelta) e per lette/non lette. I filtri valgono anche per i contatori e per "Applica tutte". "📖 Leggi"
apre la mail dentro Edvige come solo testo, senza immagini né tracciamenti, e non la segna come letta.
Per segnarla come letta c'è il pulsante apposito; per vederla com'è davvero c'è "Apri in Gmail".
Nella vista *Per mittente* basta cliccare sul nome per vedere le mail di quel mittente.

## Smaltire l'arretrato (migliaia di mail)

1. *Impostazioni → Smaltisci l'arretrato*: legge tutte le non lette della Posta in arrivo e le smista
   con le sole regole. Richiede circa 20–30 minuti per 3.000 mail, e non cambia niente in Gmail.
2. Vista **Per mittente**: i mittenti con più mail sono in alto. Un clic su una categoria sposta tutte
   le loro mail e memorizza il mittente per il futuro. Bastano pochi minuti per sistemare la gran parte
   delle mail.
3. Facoltativo: *Salva e riclassifica* con l'AI attiva rifà solo le proposte rimaste. I mittenti fissi
   non passano dall'AI.
4. **Applica tutte**: Gmail etichetta e archivia a blocchi di 1000, quindi bastano pochi secondi.

**Cosa NON fa:** non cancella mai niente. "Archiviare" toglie la mail dalla Posta in arrivo, ma la
trovi sempre in "Tutti i messaggi" e sotto la sua etichetta.

---

## Chi smista le mail

Si sceglie in *Impostazioni → Chi smista le mail*. In tutti i casi valgono sempre, e gratis, le tue
liste di mittenti fissi e le categorie Promozioni e Social che
Gmail assegna già da solo.

| Modalità | Costo | Cosa serve | Note |
|---|---|---|---|
| **Solo regole** (predefinita) | gratis | niente | Usa i segnali di Gmail, il link di disiscrizione delle newsletter e parole chiave come "bolletta", "scadenza", "sicurezza". |
| **AI sul tuo PC (Ollama)** | gratis | Ollama installato e un modello scaricato, 3–5 GB | Capisce il contenuto e le tue regole scritte a parole. Le mail non escono dal PC. |
| **Claude** | a consumo | chiave API Anthropic | La più precisa. |

Il consiglio è di partire con **Solo regole** e passare a un modello AI solo se troppe mail
finiscono nel posto sbagliato.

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
po' di credito. Crea una chiave API e salvala con:
```powershell
setx ANTHROPIC_API_KEY "la-tua-chiave"
```
In alternativa installa la CLI `ant` ed esegui `ant auth login`. Poi in *Impostazioni* scegli
**Claude**. `claude-haiku-5-5` costa circa 40 volte meno di `claude-opus-5-5` e di solito basta.

---

## Prova subito, senza configurare niente

```powershell
& "$env:USERPROFILE\.venvs\edvige\Scripts\python.exe" app.py --demo
```

Apri http://127.0.0.1:5055: vedi 10 mail finte al posto della tua Gmail. La classificazione è quella
vera, con la modalità scelta in Impostazioni.

---

## Configurazione di Gmail (una volta sola, circa 10 minuti)

Google non permette a un programma di leggere la tua posta senza una "app" registrata. Te la crei tu,
gratis, e la usi solo tu:

1. Vai su https://console.cloud.google.com/ e crea un nuovo progetto (es. "Edvige Sort").
2. **API e servizi → Libreria**: cerca **Gmail API** e premi *Abilita*.
3. **Schermata consenso OAuth / Google Auth Platform**:
   - tipo utente **Esterno**, nome app `Edvige Sort`, la tua email come contatto;
   - in **Pubblico → Utenti di prova** aggiungi **il tuo indirizzo Gmail**.
4. **Client → Crea client**: tipo **App desktop**. Scarica il JSON e salvalo in questa cartella con il
   nome **`credentials.json`**.

Al primo "Controlla nuove mail" si apre il browser: accedi e accetta. Google ti avviserà che l'app
"non è verificata". È normale, perché l'app è tua: premi *Avanzate → Vai a Edvige Sort*. Il permesso
richiesto è `gmail.modify`: leggere e mettere etichette, senza poter cancellare definitivamente.

## Avvio

```powershell
& "$env:USERPROFILE\.venvs\edvige\Scripts\python.exe" app.py
```

Poi apri http://127.0.0.1:5055 e premi **Controlla nuove mail**.

---

## Consigli d'uso

- **Prima settimana:** lascia spento "Applica in automatico". Guarda le proposte, correggi gli errori
  e spunta **ricorda il mittente** quando serve. Così le prossime mail di quel mittente vanno nella
  categoria giusta senza altri controlli.
- **Le tue regole scritte a parole** (in *Impostazioni*) le leggono solo i modelli AI, cioè Ollama o
  Claude. In modalità "solo regole" contano le liste di mittenti.
- **Privacy:** con "solo regole" e con Ollama nessuna mail esce dal PC. Con Claude vengono inviati
  oggetto, mittente e i primi 4000 caratteri del testo. Il database e il token Google restano sempre
  in `data/` sul tuo PC.

## File

| File | Cosa contiene |
|---|---|
| `app.py` | server web e logica di sincronizzazione |
| `gmail_client.py` | accesso a Gmail (lettura, etichette, archiviazione) |
| `classifier.py` | regole gratuite + i tre modi di classificare (regole, Ollama, Claude) |
| `config.py` | categorie e impostazioni predefinite |
| `db.py` | database locale SQLite (`data/mail.db`) |
| `demo.py` | mail finte per `--demo` |
| `static/index.html` | l'interfaccia |
| `credentials.json`, `data/token.json` | **segreti: non condividerli** |
