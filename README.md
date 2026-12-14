# TicketPilot

An IT support ticket assistant, built from scratch in Python, one version at a time.

**Goal (reached in v4.0):** pass in a ticket's details, and AI sets the priority and auto-assigns it to the right team, or hands it to a human when unsure.

---

## Current version: v4.0

**TicketPilot now triages tickets end to end.** When a ticket is created, the AI sets its priority, then an **AI agent picks the right support team** and assigns it, with a confidence level and a one-sentence reason. When the ticket is too vague, or could belong to more than one team, the agent **escalates it to a human** instead of guessing.

### What's new in v4.0

- **Auto-assign agent**: an LLM with 5 tools (look up teams, search the KB, find similar tickets, assign, escalate) that decides which tools to call and in what order
- **Escalates when unsure**: vague or multi-team tickets go to a **Service Desk Triage** queue for a human, with the reason why
- **Guardrails in code**: the agent's choices are validated before anything is saved (real team, valid confidence, existing ticket), a round limit stops it from looping, and a fallback escalates any ticket it couldn't decide on
- **7 support teams** stored in PostgreSQL, each with a description the agent reads to decide
- **Measured**: 24 labelled test tickets, including 6 hard ones; **0 wrong assignments** after one round of fixes
- **Streamlit**: Team and Confidence columns, a team filter, and a **Needs review** count

### All features

- **Auto-assign** (v4.0): the agent routes each new ticket to one of 7 teams, or escalates it to a human
- **AI-assisted Create**: the AI suggests category, priority and reason; you accept or override
- **Ask KB**: answers support questions from 20 KB articles with hybrid search, citing sources like `[KB0001]`, and says "I don't know" when the KB doesn't cover it
- **Tool calling**: the AI looks up similar open tickets to spot duplicates and likely outages
- **AI-classified Import**, with structured JSON output checked by Pydantic
- **Retry with backoff** and safe fallbacks when the AI is unavailable
- View, Filter, Search, Close, and a Report by priority, status and category
- **Web page** (Streamlit) with Ask KB and Tickets tabs, plus the terminal menu

### Demo

A clear ticket is assigned. The trace shows each tool the agent chose:

```
Please enter Title
Outlook keeps crashing when I open it
AI Suggests Category = Software, Priority = P2
INC0000135 Created Succesfully
Assigning to the right Team .....
Round 0 → list_groups {}
Round 1 → assign_ticket {'confidence': 'High', 'group': 'Messaging & Collaboration Team', ...}
Team : Messaging & Collaboration Team
Confidence : High
Reason : Messaging & Collaboration Team handles all Outlook issues, including crashes.
```

A vague ticket goes to a human instead of a guess:

```
something is not working, please help
Round 0 → list_groups {}
Round 1 → escalate_ticket {'reason': "...completely vague and could refer to any IT issue."}
!! Sent to Human Review - Escalated by AI: The ticket title 'something is not working, please help' is completely vague and could refer to any IT issue.
```

A ticket that spans two teams is escalated too:

```
VPN won't connect and Outlook isn't syncing
Round 1 → escalate_ticket {'reason': 'Ticket involves both VPN connectivity (Network Team) and Outlook syncing (Messaging & Collaboration Team)...'}
```

The knowledge base and teams belong to a made-up company, PVP Corp. Details like `PVP-SecureConnect`, `vpn2.pvpcom.com` and the Infoblox IPs exist only in these articles, so when an answer contains them, it came from the KB and not from the model's memory.

<!-- Add a screenshot here: ![TicketPilot demo](screenshot.png) -->

---

## How the auto-assign agent works

```
new ticket ─► AI ─► "call list_groups"   ─► code runs it ─► 7 teams back to the AI
               ─► "call search_kb"       ─► code runs it ─► KB articles back
               ─► "call similar_tickets" ─► code runs it ─► open tickets back
               ─► "call assign_ticket"   ─► code VALIDATES, then saves ─► done ✅
                  (or "call escalate_ticket" ─► Service Desk Triage ─► a human decides)
```

1. **The AI chooses the order.** The code doesn't script the steps. Each round, the AI asks for one or more tools, the code runs them and sends the results back, and the AI decides what to do next. A clear ticket takes 2 rounds; an unclear one may search the KB first.
2. **Read tools vs action tools.** `list_groups`, `search_kb` and `similar_tickets` only look things up. `assign_ticket` and `escalate_ticket` change data, so the code validates them first: the team must exist, the confidence must be High, Medium or Low, and the ticket must exist. An invalid choice is returned to the AI as an error message it can correct.
3. **The AI can't choose which ticket to change.** The ticket number is passed in by the code, not by the AI, so a mistake can never touch another ticket.
4. **Escalate rather than guess.** The instructions and tool descriptions tell the agent to escalate when a ticket is vague or fits more than one team. A wrong assignment sends a ticket to the wrong team and wastes their time; an escalation costs one human look.
5. **The code guarantees an outcome.** The loop stops as soon as the agent assigns or escalates, or after 7 rounds. If the agent stops without deciding, the code escalates the ticket itself, so **every ticket ends up with a team**.

The team descriptions live in the `assignment_group` table. They are the most important input: the eval's one wrong assignment was fixed by adding a single phrase to a description.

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

### Auto-assign agent (v4.0)

24 labelled test tickets: 12 clear ones (2 per team), 3 vague ones, 3 boundary cases ("my account was hacked", "Outlook crashes after the Windows update") and **6 hard ones** written the way users really write, without the keywords from the team descriptions ("New joiner starting Monday needs all accounts set up", "I left my company laptop in a taxi", "VPN won't connect and Outlook isn't syncing"). Each test ticket is created, processed, checked and then deleted, so the eval leaves no data behind.

| Run | Correct team | Vague/multi-team escalated | Wrong assignments ⚠️ | Over-escalated |
|---|---|---|---|---|
| First set (18 tickets) | 18/18 | – | 0 | 0 |
| + 6 hard tickets | 18/20 | 4/4 | 1 | 1 |
| **After 2 fixes** | **19/20** | **4/4** | **0** | 1 |

**Wrong assignments are the number that matters most.** A wrong team bounces the ticket around; an escalation is a safe failure that costs one human look.

**What the first perfect score taught me:** 4 of the first 18 test tickets used the same wording as the team examples, so the agent was matching words rather than understanding. Hard tickets without those keywords exposed two real problems:

| Failure | Cause | Fix |
|---|---|---|
| "New joiner… needs all accounts set up" was escalated by the fallback | The agent replied with text instead of deciding | Instruction: "Never reply with plain text or ask the user questions. Always finish by calling assign_ticket or escalate_ticket." |
| "I left my company laptop in a taxi" went to Hardware with **High** confidence | Lost devices weren't in any team description | Added "lost or stolen devices (risk of data exposure)" to Information Security |

**The remaining miss is a judgement call, and the same ticket passed in the previous run:** "Microsoft Teams calendar invites are not syncing" was escalated as "could be Messaging (calendar sync) or Desktop (Teams app)". The model doesn't give the same answer every time, so one run is a sample, not a final score. I stopped tuning here on purpose: changing descriptions until every test passes would fit the agent to these 24 tickets, not to real users.

Run it yourself with `python agent_eval.py` (it pauses between tickets to stay within the free-tier rate limit).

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

# 6. Load the 7 support teams the agent assigns to
python3 seed_groups.py

# 7. Run the terminal app, or the web page
python3 main.py
streamlit run app.py
```

**Tickets:** the `ticket` and `assignment_group` tables (and the v4.0 columns `assignment_group`, `confidence`, `assign_reason`) are created automatically on first run. `migrate.py` is the one-time script I used to copy existing tickets from the old SQLite database.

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
├── app.py             # Web page (Streamlit): Ask KB and Tickets tabs, team filter, Needs review count
├── agent.py           # Auto-assign agent: instructions, 5 tool definitions, run_tool, process_ticket (the loop)
├── agent_eval.py      # 24 labelled test tickets: scores correct team, escalations, wrong assignments
├── seed_groups.py     # Loads the 7 support teams and their descriptions into assignment_group
├── rag.py             # Ask KB: vector_search, keyword_search, search_kb (hybrid, RRF), answer_question
├── rag_eval.py        # 24 labelled test questions: scores retrieval, answers and refusals
├── kb_index.py        # Database setup + indexing: chunks articles, creates embeddings, stores them in kb_chunk
├── kb_loader.py       # Reads the KB articles from the KB folder
├── KB/                # Knowledge base articles (KB0001.md, ...), one file per article
├── llm.py             # Ticket classification: system instruction, tool calling, retry, evaluation
├── models.py          # Ticket (one ticket) and TicketStore (PostgreSQL storage, assign/escalate with validation)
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
| `TicketStore` | The only part that touches the `ticket` and `assignment_group` tables. Moving it from SQLite to PostgreSQL needed no changes in `main.py`, `app.py` or `llm.py`. |
| `assign` / `escalate` | The only way a team gets saved. `assign` checks the ticket, team and confidence first; `escalate` is `assign` to Service Desk Triage with Low confidence and the AI's reason. |
| `run_tool` | Maps the tool name the AI asks for to the Python function, and returns errors as text instead of crashing, so the AI can read them. |
| `process_ticket` | The agent loop: sends all tool results back each round, stops on assign/escalate or after 7 rounds, and escalates if no decision was made. |
| `get_connection()` | The one place that connects to the KB tables, and creates them if they don't exist. |
| `vector_search` / `keyword_search` | One search each, both returning the same chunk shape. |
| `search_kb` | Merges the two with Reciprocal Rank Fusion. Returns the same shape as in v2.0, so `answer_question` didn't change. |
| `answer_question` | Builds the prompt, asks the model, and returns the answer with the sources it cited. Always returns the same shape, even on failure. |

The AI never touches the database directly. It only asks for tools; the code validates and decides what runs. **The AI decides, the code guarantees.**

---

## Known limitations

- **Answers vary between runs.** The same ticket can be assigned in one run and escalated in the next (seen in the eval), and Ask KB scores 19–21/21 on the same test.
- **Confidence is almost always "High"**, so it doesn't yet separate sure decisions from shaky ones. Better calibration (or a confidence threshold) is future work.
- **Each ticket takes 2–5 AI calls**, which adds a few seconds and counts against the free-tier rate limit; the eval pauses 10 seconds between tickets.
- **No follow-up conversation.** The agent can't ask the user for details; it escalates instead. Ask KB's clarifying questions can't be answered either.
- **Small test sets** (24 tickets, 24 questions), partly written by me, and some expected answers are judgement calls.
- **Tickets created before v4.0 have no team**; only new tickets are auto-assigned. Imported tickets aren't auto-assigned yet.
- **Rate limits.** The free Gemini tier allows 100 embedding requests per minute, and `kb_index.py` embeds all chunks in one go. Fine for 80 chunks; a bigger KB needs batching with pauses.
- **Long-lived connections.** Each part keeps one connection open, and a cloud database may close it after long inactivity. A connection pool or automatic reconnect fits v5.0.
- **No vector index.** pgvector's indexes support up to 2000 dimensions; these embeddings have 3072. With 80 chunks, checking every row takes milliseconds, but a large KB would need smaller embeddings and an index.
- **Similar-ticket lookup still uses `ILIKE`** (keyword matching), so spelling differences can hide duplicates.
- Priority and team are decided from the title alone. Importing twice creates duplicate tickets.

---

## Roadmap

| Version | What it adds |
|---|---|
| **v0.1** ✅ | Ticket tracker with classes + CSV storage |
| **v0.2** ✅ | SQLite database, API import with validation, report, search, `.env` settings |
| **v1.0** ✅ | **AI sets the priority** and category, with a reason and human override |
| **v2.0** ✅ | **Answers support questions from a knowledge base**, with citations (RAG) |
| **v3.0** ✅ | **PostgreSQL + pgvector**, hybrid search, measured answer quality |
| **v4.0** ✅ | **AI agent auto-assigns tickets** to the right team, and escalates to a human when unsure |
| v5.0 | Web API, deployed on the cloud |
| v6.0 | Works with AI assistants through MCP |

---

## What I learned

### v4.0
- **What makes an agent**: an LLM, tools and a loop. The AI chooses the next tool each round; my code runs it and sends the result back until it decides
- **Tool design**: the description tells the AI *when* to use a tool; `enum` limits values; giving the AI only the inputs it needs (no ticket number) limits what a mistake can break
- **Read tools vs action tools**, and **validating AI output** before it touches the database
- **Guardrails**: a round limit, a stop flag that exits both loops, and a deterministic fallback, so every ticket is routed even when the AI misbehaves
- **Sending several tool results in one round** (the AI sometimes asks for two tools at once)
- **Evaluating an agent**: separating safe failures (over-escalation) from dangerous ones (wrong team); spotting **data leakage** when a perfect score came from test tickets that copied the team examples; adding hard cases; checking for regressions after each fix; and stopping before **overfitting** to the test set
- **LLMs aren't deterministic**: one eval run is a sample
- **Python**: `try` / `except` / `finally` so test data is always cleaned up; `break` only exits the innermost loop; a trailing comma makes a tuple and `{ "text" }` makes a set
- **SQL**: `CREATE TABLE IF NOT EXISTS` never changes an existing table (use `ALTER TABLE … ADD COLUMN IF NOT EXISTS`); `SELECT *` with index numbers silently mixed up two columns, so I name columns now
- **Streamlit** reruns the whole script on every click; `@st.cache_resource` keeps one database connection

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