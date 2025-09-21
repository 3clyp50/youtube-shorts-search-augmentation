# YouTube Shorts Selector – Arte & Scienza

> Un capolavoro di funzionalità ed eleganza, creato su misura per Agostino.

## 1 · Core Philosophy
"Arte & Scienza" è la bussola: bellezza e rigore ingegneristico fuse in un unico strumento. Ogni scelta architetturale, di UX o di codice deve risuonare con questo principio.

---

## 2 · Three-Phase Workflow
| Phase | Stato | Descrizione |
|-------|-------|-------------|
| **Scegliere** (Choose) | ✅ Completato | Ricerca Shorts, filtraggio duplicati, download in background all'atto del "Salva". |
| **Ritoccare** (Retouch) | 🔄 In Rifondazione | **Visione:** Editor avanzato ispirato a standard professionali (es. Meta Reels UI). Layout a due colonne: pannello controlli a sinistra (con tab per Audio, Ritaglio, Testo) e preview a destra. Timeline dettagliata in basso per precisione millimetrica. |
| **Creare** (Create) | 📝 Planned | Export finale del montaggio e upload/social share. |

---

## 3 · Feature Matrix (agg. 2025-07)
- Traduzione e augmentation delle query potenziata da AI, con fallback multipli e gestione multilingua.
- YouTube Data API v3 (maxResults 50).
- Persistenza SQLite con stato video (`DISCOVERED → SAVED → DOWNLOADING → DOWNLOADED → EDITING → EDITED`).
- Download asincrono con fallback robusto (`pytube → yt-dlp`) in `downloads/`.
- Barra di avanzamento live per download e trim via endpoint `/progress/{id}`.
- Static file serving `/videos/{id}.mp4` + trim `/edit-video/{id}` → `edited/`.
- Frontend React 18 + Vite, animazioni Framer Motion, UI chiara e minimale.

**Progresso Ritoccare v1.5 → v2**
* ✅ Layout a due colonne (pannello controlli | preview video) introdotto (`EditorPanel` + `VideoPreview`).
* ✅ Timeline MVP estratta in componente dedicato `Timeline.jsx` (basata su `rc-slider`).
* ✅ Struttura a tab pronta per estensioni future (Audio, Testo, Ottimizzazioni).
* ✅ Controlli player integrati (Play/Pause/Stop) sopra la timeline e loop in/out automatico.
* ✅ Riprogettazione della vista thumbnails: da card a lista, per un'efficienza e leggibilità superiori.
* 🔜 Scrub di anteprima al mouseover sul video.
* 🔜 Zoom timeline e multi-traccia.

---

## 4 · High-Level Architecture
```mermaid
flowchart TD
  subgraph Frontend [React SPA]
    direction LR
    subgraph Scegliere
      S_UI["Ricerca & Selezione"]
    end
    subgraph Ritoccare
      direction TB
      R_Panel["Pannello Controlli"]
      R_Timeline["Timeline"]
    end
    subgraph Creare
        C_UI["Montaggio Finale"]
    end
  end

  Frontend -->|REST| API["FastAPI"]
  API --> DB[(SQLite)]
  API --> YT[YouTube Data API]
  API --> TR[Translation Stack]
  API --> FF[FFmpeg]:::bg
  FF --> FS[downloads / edited]
  classDef bg fill:#ffd,stroke:#333;
```
- **Frontend**: SPA divisa in tre tab. La sezione "Ritoccare" evolverà in un'interfaccia di editing complessa con layout a due colonne e timeline dedicata.
- **Backend**: FastAPI + BackgroundTasks. FFmpeg chiamato in shell. CORS aperto per `localhost:5173`.

#### 4.1 · Nota Architetturale: Gestione Ottimizzata della YouTube API
L'interazione con la YouTube Data API v3 è un punto nevralgico. La nostra strategia si è evoluta per massimizzare l'efficienza e la resilienza, affrontando la sfida della **quota giornaliera** (10.000 unità, con 100 unità per ricerca).

Per evitare il rapido esaurimento e gli errori `403 Forbidden`, il backend implementa un **caching con paginazione intelligente**:
1.  **Cache Locale:** La prima ricerca per una keyword recupera 50 risultati e li memorizza lato server.
2.  **Servizio Rapido:** I video successivi vengono serviti da questa cache, azzerando le chiamate API.
3.  **Paginazione:** Esaurita la cache, si utilizza il `nextPageToken` di YouTube per caricare la pagina di risultati *successiva*, invece di eseguire una nuova ricerca da capo.

Questo design non solo previene il superamento della quota, ma migliora drasticamente la latenza percepita dall'utente. È un esempio perfetto di come un vincolo tecnico possa ispirare una soluzione ingegneristica superiore, in pieno stile "Arte & Scienza".

---

## 5 · Setup rapido
```bash
# backend
python -m venv venv && source venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env   # inserisci le tue chiavi
uvicorn backend.main:app --reload  # http://localhost:8000

# frontend
cd frontend && npm install
npm run dev  # http://localhost:5173
```
Variabili richieste:
```
YOUTUBE_API_KEY=...
NEBIUS_API_KEY=...   # facoltativa ma consigliata
DEEPL_API_KEY=...
GOOGLE_TRANSLATE_API_KEY=...
```

---

## 6 · Comandi utili
| Scopo | Comando |
|-------|---------|
| Lanciare lint Python | `ruff check backend` |
| Eseguire tests (TODO) | `pytest` |
| Build frontend prod | `npm run build` |
| Avviare container FFmpeg (prod) | `docker compose up -d` (placeholder) |

---

## 7 · API Surface (v0.3 - in evoluzione)
| Method | Path | Payload / Query | Risultato |
|--------|------|-----------------|-----------|
| GET | `/next-video?keywords=...` | – | Dati video |
| POST | `/video/{id}` | `{ status: "..." }` | Trigger download/skip |
| GET | `/saved-videos` | – | Lista video salvati |
| GET | `/progress/{id}` | – | `{ progress, status }` |
| POST | `/edit-video/{id}` | `{ start, end }` | Avvia trim FFmpeg (async) |
| GET | `/videos/{id}.mp4` | – | Static file |
| POST | `/compose` (PLANNED) | `{ clips: [...], audio: "..."}` | Avvia montaggio finale |

---

## 8 · Directory tree (essenziale)
```
youtube_shorts_selector/
├─ backend/
│  ├─ main.py
│  ├─ database.py
│  └─ downloads/
│  └─ edited/
├─ frontend/
│  ├─ src/
│  │  ├─ App.jsx
│  │  ├─ components/
│  │  │  ├─ RitoccareView.jsx  # Evolverà in un container per l'editor
│  │  │  ├─ EditorPanel.jsx
│  │  │  ├─ Timeline.jsx
│  │  │  └─ ...
│  │  └─ styles.css
│  └─ package.json
└─ README.md (questo file)
```

---

## 9 · Risk Register & Mitigation
| Rischio | Impatto | Mitigazione |
|---------|---------|-------------|
| Complessità UX editor | ⚠️ Alta | Adozione di un pattern UI consolidato (Meta Reels) per guidare lo sviluppo. Sviluppo per componenti (Timeline, Pannello Controlli) per isolare la complessità. |
| Complessità FFmpeg | Med-Alta | Creare una libreria di comandi FFmpeg ben testata e modulare lato backend per supportare overlay (audio, testo). |
| Stato async non visibile | Basso | Polling `/saved-videos` efficace. Upgrade a WebSocket solo se necessario. |
| Carico server (FFmpeg) | Med-Alta | Queue BackgroundTasks (max concurrency 1 in dev). Per la produzione, un sistema di code dedicato (es. Celery). |

---

## 10 · Roadmap breve
1. **Anteprima Scrub Video**: seek temporaneo al movimento mouse (senza audio).
2. **Zoom & Multi-track Timeline** (v2.1).
3. **Backend per Montaggio**: Endpoint `/compose` per unire clip e aggiungere audio.
4. **Dockerfile Multistage**: Preparazione per la produzione con FFmpeg statico.
5. **CI/CD**: GitHub Actions per lint, test e build.

---

## 11 · Guida per l'Assistente AI
> L'obiettivo per la fase 'Ritoccare' è evolvere dall'attuale MVP a un editor più sofisticato, ispirato all'interfaccia di creazione Reel di Meta (vedi screenshot di riferimento forniti dall'utente). Questo implica un refactoring significativo della UI, passando da una semplice griglia/strip a un layout a due colonne (controlli a sinistra, preview a destra) con una timeline dettagliata in basso. Le modifiche lato backend seguiranno per supportare funzionalità come l'aggiunta di audio e testo. La filosofia è "Arte & Scienza": ogni funzionalità deve essere robusta e presentata con eleganza.

---

## 12 · License
MIT © 2024-2025 – Progetto realizzato con Arte & Scienza. 