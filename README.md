# TicketPilot

An IT support ticket assistant, built from scratch in Python, one version at a time.

**End goal:** pass in a ticket's details, and AI sets the priority and auto-assigns it to the right team.

---

## Current version: v3.0

**TicketPilot now runs on one PostgreSQL database, with hybrid search.** Tickets, knowledge base articles and their embeddings all live in PostgreSQL (with the pgvector extension). Ask KB finds articles by combining **keyword search** and **search by meaning**, then answers only from them, with citations.

### What's new in v3.0

- **One database for everything**: SQLite (tickets) and Chroma (KB embeddings) replaced by a single cloud PostgreSQL database ([Neon](https://neon.tech))
- **pgvector**: KB embeddings stored in a `vector(3072)` column; retrieval is one SQL query ordered by distance
- **Hybrid search**: PostgreSQL full-text (keyword) search and vector search, merged with **Reciprocal Rank Fusion**
- **Better answers to vague questions**: instead of refusing, the assistant asks a short clarifying question and offers the matching articles
- **Measured**: 21 labelled test questions, scored for retrieval, answers and refusals, comparing vector-only and hybrid search
- **One-step setup**: `python kb_index.py` creates the extension, tables and indexes on a fresh database, then loads the KB

### All features

- **Ask KB**: answers support questions from 20 KB articles, citing sources like `[KB0001]`, and says "I don't know" when the KB doesn't cover it
- **AI-assisted Create**: the AI suggests category, priority and reason; you accept or override
- **Tool calling**: before classifying, the AI looks up similar open tickets to spot duplicates and likely outages
- **AI-classified Import**, with structured JSON output checked by Pydantic
- **Retry with backoff** and safe fallbacks when the AI is unavailable
- View, Filter, Search, Close, and a Report by priority, status and category
- **Web page** (Streamlit) with Ask KB and Tickets tabs, plus the terminal menu

### Demo

```
8. ASK KB
Please enter your Question
what are the Infoblox DNS server IPs

PVP Corp's internal Infoblox DNS resolvers are 10.240.10.53 and 10.240.10.54 [KB0006].
Sources : KB0006
```

A vague question gets a clarifying question instead of a guess:

```
wifi not working

Which situation are you experiencing?
1. Wi-Fi keeps dropping in the office [KB0003]
2. Cannot reach internal sites (DNS resolution failure) [KB0006]
Sources : KB0003,KB0006
```

The knowledge base belongs to a made-up company, PVP Corp. Details like `PVP-SecureConnect`, `vpn2.pvpcom.com` and the Infoblox IPs exist only in these articles, so when an answer contains them, it came from the KB and not from the model's memory.

<!-- Add a screenshot here: ![TicketPilot demo](screenshot.png) -->

---

## How Ask KB works

```
INDEXING (python kb_index.py)
20 KB articles -> 80 chunks (one per section) -> embeddings -> PostgreSQL (kb_chunk table)

ANSWERING (every question)
                   ┌─ vector search  (meaning: embedding <=> question)  ─┐
question ──────────┤                                                     ├─ RRF merge -> top 5 chunks -> prompt -> answer with [KB] citations
                   └─ keyword search (exact words: PostgreSQL full-text) ─┘
```

1. **Chunking**: each article is split by section (Symptoms, Cause, Steps, If it still fails), with the article title added to every chunk so it makes sense on its own.
2. **Embeddings**: each chunk becomes a list of 3072 numbers representing its meaning, stored in a pgvector column.
3. **Keyword index**: PostgreSQL builds a `tsvector` column from each chunk automatically (lowercased, stop words removed, words reduced to their root), with a GIN index.
4. **Two searches**: vector search finds chunks closest in **meaning** (`<=>`, cosine distance); keyword search finds chunks sharing the **exact words** (`ts_rank`).
5. **Reciprocal Rank Fusion**: the two scores can't be compared, so the lists are merged by **position**: each chunk gets `1 / (60 + position)` from each list it appears in. Chunks that both searches agree on rise to the top.
6. **Generation**: the top 5 chunks go into the prompt, labelled with their KB number. The model answers only from them, cites each fact, asks a clarifying question when the question is vague, and says "I don't know" when no article is about the topic.

### Why hybrid?

| Question | Vector search | Keyword search |
|---|---|---|
| "I can't get online" | ✅ finds Wi-Fi articles by meaning | ❌ no shared words |
| "Event ID 4740" | may treat it as "some account error" | ✅ exact match |

Each covers the other's blind spot.

---

## How well does it work?

### Ask KB (v3.0)

21 answerable questions and 3 the KB can't answer, against 20 articles (80 chunks). Questions are written the way a user would ask, with the expected article decided before running anything. They include clear questions, vague ones ("printer broken"), exact terms ("Event ID 4740", "PVP-TAP-v9") and questions about things the KB doesn't cover (travel expenses, sick leave, parking badges).

| Score | Result | What it measures |
|---|---|---|
| **Retrieval** | **21/21** | Was the expected article among the 5 chunks sent to the model? |
| **Answers** | **19–21/21** (varies by run) | Did the answer cite the expected article? |
| **Refusals** | **3/3** | For questions the KB can't answer, did it say "I don't know"? |

**Retrieval is perfect in every run. The remaining misses are the model being over-cautious**: the right article is in front of it, but on very vague questions ("printer broken") or loose wording ("order a new monitor", when the article says "accessory") it sometimes answers "I don't know" instead. The model doesn't give the same answer every time, so the answer score moves between 19 and 21 from run to run.

Run it yourself with `python rag_eval.py`.

### Vector-only vs hybrid

Same questions, same prompt, 5 chunks each (switch with `SEARCH_MODE` in `rag.py`):

| | Vector only | Hybrid |
|---|---|---|
| Retrieval | 21/21 | 21/21 |
| Answers | 20/21 | 21/21 |
| Refusals | 3/3 | 3/3 * |

\* One hybrid run refused correctly but still cited unrelated articles in its "I don't know" reply, which the test counted as an answer. A prompt rule ("don't cite articles when you don't know") fixed that.

**What this shows, honestly:** on a 20-article KB, vector search alone already finds the right article for every question, including the exact-term ones, because each term appears in only one article. Hybrid matched it, and fixed one real case: for **"how do I order a new monitor"**, vector-only answered "I don't know", while hybrid found the accessory-ordering article through the word "order". Hybrid stays on as the default because its advantage grows with KB size, when many similar articles differ only in an error code or product name.

### Prompt tuning

| Change | Answers | Refusals |
|---|---|---|
| Original rule: "If the articles don't contain the answer, say you don't know" | 15/17 | 3/3 |
| New rules: answer if an article covers the topic; ask a clarifying question if vague; refuse only if no article is about it | **17/17** | **3/3** |

Every miss before this change was a **refusal with the right article retrieved**. One rewritten rule fixed them without making the model answer questions it shouldn't.

### Migration check

Moving from Chroma to PostgreSQL kept retrieval identical (17/17 before and after), confirming the migration didn't change what the search finds.

### Ticket classification (v1.0)

| Prompt version | Result |
|---|---|
| First prompt (category names only) | 6/10 |
| Improved prompt (definitions, ordered rules, examples) | **8/11 overall, category correct on 11/11** |

Run it with `python llm.py`.

---

## How to run

Requires **Python 3**, a free **Gemini API key** from [Google AI Studio](https://aistudio.google.com/), and a free **PostgreSQL database** from [Neon](https://neon.tech) (pgvector is included).

```bash
# 1. Get the code
git clone https://github.com/priyatam0050/TicketPilot.git
cd TicketPilot

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install the packages
pip install -r requirements.txt

# 4. Create your settings file, then add your Gemini API key and Neon connection string
cp .env.example .env

# 5. Set up the database and load the knowledge base
#    (creates the pgvector extension, tables and indexes, then indexes the KB articles)
python3 kb_index.py

# 6. Run the terminal app, or the web page
python3 main.py
streamlit run app.py
```

**Tickets:** the `ticket` table is created automatically on first run. `migrate.py` is the one-time script I used to copy existing tickets from the old SQLite database.

### Settings (`.env`)

| Setting | What it does | Default |
|---|---|---|
| `GEMINI_API_KEY` | Your Gemini API key (keep it secret) | none, required |
| `GEMINI_MODEL` | The model that classifies tickets and writes answers | none, required |
| `EMBED_MODEL` | The model that turns text into embeddings | none, required (`gemini-embedding-001`) |
| `DATABASE_URL` | PostgreSQL connection string (contains a password: keep it secret) | none, required |
| `API_URL` | Where tickets are imported from | `https://jsonplaceholder.typicode.com/posts` |
| `IMPORT_LIMIT` | How many items to import | `20` |

`.env` is never committed. `.env.example` is the template.

---

## Project structure

```
TicketPilot/
├── main.py            # Terminal menu: takes user input and calls everything else
├── app.py             # Web page (Streamlit): Ask KB and Tickets tabs
├── rag.py             # Ask KB: vector_search, keyword_search, search_kb (hybrid, RRF), answer_question
├── rag_eval.py        # 24 labelled test questions: scores retrieval, answers and refusals
├── kb_index.py        # Database setup + indexing: chunks articles, creates embeddings, stores them in kb_chunk
├── kb_loader.py       # Reads the KB articles from the KB folder
├── KB/                # Knowledge base articles (KB0001.md, ...), one file per article
├── llm.py             # Ticket classification: system instruction, tool calling, retry, evaluation
├── models.py          # Ticket (one ticket) and TicketStore (PostgreSQL storage)
├── importer.py        # Fetches posts from the API, classifies them, maps them to tickets
├── schema.py          # Pydantic models: TicketIn (incoming data), TicketClassification (AI reply)
├── migrate.py         # One-time copy of tickets from SQLite to PostgreSQL
├── requirements.txt   # Packages needed to run
├── .env.example       # Template for settings
└── .gitignore         # Keeps .env, .venv and old local databases out of the repo
```

### How it's designed

| Part | Responsibility |
|---|---|
| `TicketStore` | The only part that touches the `ticket` table. Moving it from SQLite to PostgreSQL needed no changes in `main.py`, `app.py` or `llm.py`. |
| `get_connection()` | The one place that connects to the KB tables, and creates them if they don't exist. |
| `vector_search` / `keyword_search` | One search each, both returning the same chunk shape. |
| `search_kb` | Merges the two with Reciprocal Rank Fusion. Returns the same shape as in v2.0, so `answer_question` didn't change. |
| `answer_question` | Builds the prompt, asks the model, and returns the answer with the sources it cited. Always returns the same shape, even on failure. |

The AI never touches the database directly. It only suggests or asks; the code decides what runs.

---

## Known limitations

- **Answers vary between runs** (19–21/21 on the same test), and the model is sometimes over-cautious on very vague questions.
- **No follow-up conversation.** When Ask KB asks a clarifying question, the user can't reply to it: each question starts fresh, with no memory. Planned for the agent in v4.0.
- **Rate limits.** The free Gemini tier allows 100 embedding requests per minute, and `kb_index.py` embeds all chunks in one go. Fine for 80 chunks; a bigger KB needs batching with pauses.
- **One long-lived ticket connection.** `TicketStore` keeps one connection open for the whole session, and a cloud database may close it after long inactivity. A connection pool or automatic reconnect fits v5.0.
- **No vector index.** pgvector's indexes support up to 2000 dimensions; these embeddings have 3072. With 80 chunks, checking every row takes milliseconds, but a large KB would need smaller embeddings and an index.
- **Similar-ticket lookup still uses `ILIKE`** (keyword matching), so spelling differences can hide duplicates.
- **The test set is small** (24 questions), and the expected article for a vague question is partly a judgement call.
- Priority is decided from the title alone. Importing twice creates duplicate tickets.

---

## Roadmap

| Version | What it adds |
|---|---|
| **v0.1** ✅ | Ticket tracker with classes + CSV storage |
| **v0.2** ✅ | SQLite database, API import with validation, report, search, `.env` settings |
| **v1.0** ✅ | **AI sets the priority** and category, with a reason and human override |
| **v2.0** ✅ | **Answers support questions from a knowledge base**, with citations (RAG) |
| **v3.0** ✅ | **PostgreSQL + pgvector**, hybrid search, measured answer quality |
| v4.0 | **AI agent auto-assigns tickets** to the right team, and escalates to a human when unsure |
| v5.0 | Web API, deployed on the cloud |
| v6.0 | Works with AI assistants through MCP |

---

## What I learned

### v3.0
- **PostgreSQL** with `psycopg`: `%s` placeholders, `ILIKE` for case-insensitive search, `ON CONFLICT` for safe re-runs
- **Migrating** from SQLite: a one-time script, and checking the counts match on both sides
- **pgvector**: a `vector` column, the `<=>` cosine-distance operator, and passing vectors from Python with `register_vector`
- **Upserts** with `ON CONFLICT … DO UPDATE SET … = EXCLUDED.…`, so edited articles get re-indexed
- **Full-text search**: `tsvector`, stemming and stop words, generated columns, GIN indexes, `ts_rank`; and why matching every word (AND) fails on natural questions, so I switched to OR
- **Hybrid search with Reciprocal Rank Fusion**: merging two rankings by position when their scores aren't comparable
- **Measuring a change fairly**: same questions, same prompt, same number of chunks, only the search method different
- **Prompt tuning**: one rule change (clarify instead of refuse) took answers from 15/17 to 17/17; a later rule shifted behaviour elsewhere, so every change gets re-tested
- **Cloud database issues SQLite never had**: idle-in-transaction timeouts (fixed with `autocommit=True`), a home router's DNS refusing cloud hostnames (diagnosed with `nslookup`), and API rate limits (429)
- Keeping code out of iCloud-synced folders: files evicted to the cloud made imports take minutes

### v2.0
- **RAG end to end, without a framework**: chunk, embed, store, retrieve, generate
- **Embeddings**: similar meanings give similar numbers; scores are relative, so ranking matters more than the number
- **Chunking**: each chunk needs enough context (the article title) to stand alone
- **Grounding**: answering only from the retrieved text, citing sources, saying "I don't know"
- **Evaluating RAG in two parts** (retrieval and answers), and debugging the evaluation itself: a wrong label, a duplicate article and a strict format check all looked like AI mistakes at first
- **Tool calling**: the model asks for a function, my code checks the name and runs it, then sends the result back

### v1.0
- Calling an LLM from code; **system instructions**, few-shot prompting and **structured output** with Pydantic `Literal`
- **Measuring accuracy** on a labelled test set, then improving the prompt from the misses
- **Retry with backoff**, designing for failure, and keeping a **human in the loop**

### v0.2
- Calling APIs with `requests`, validating data with **Pydantic**, and **SQL** with SQLite
- `?` placeholders to prevent SQL injection; virtual environments, `requirements.txt` and `.env`

### v0.1
- Splitting code across files, `pathlib`, CSV, `@property` validation and `try/except`

---

Built by Preetham Patchipulusu as a learn-by-building project.