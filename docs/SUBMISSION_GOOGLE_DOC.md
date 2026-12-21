# Week 2 Project – Build Your RAG Application

**Kevin Velasquez**  
**Course:** Gen AI (The Gen Academy) — Week 2  
**Track:** Track 2 — LangChain + LangGraph (code-heavy)  
**Project:** GSC SEO Performance Assistant  
**Coding assistant:** Cursor  

---

## 1. Project overview (shareable)

### One-liner

My RAG app helps me and B2B / web clients answer SEO performance questions from Google Search Console exports (and optional audit notes) in a grounded chat interface targeting ~90% faithfulness.

### Continuity from Week 1

| Week | Deliverable | Job to be done |
|---|---|---|
| **Week 1** | Streamlit GSC dashboard | *See* performance (charts / tables) |
| **Week 2** | Same Streamlit app + LangChain/LangGraph RAG | *Ask* grounded questions on the **same export** |

Same property and export story: **antarestech.com** Performance on Search workbook (demo window **Jun 1 – Aug 31, 2025**).

Week 1 proved visual exploration. Week 2 keeps that dashboard and adds retrieval + grounded generation in an **Ask (RAG)** tab — one localhost app, one file, two jobs.

### Problem / goal

Clients already have Search Console data, but answering “what declined?” or “where’s the CTR opportunity?” still means digging through spreadsheets. This assistant should load a GSC workbook, let users explore charts **and** ask natural-language questions, retrieve the right slices, and answer **only from that evidence** — or clearly say it doesn’t know.

**Success looks like:** upload/load export → show dashboard → index for chat → ask live SEO questions → grounded answers with sources → demonstrate a clear “not in the data” path.

---

## 2. How it works

```
GSC .xlsx (upload or local demo)
        ↓
  ┌─────────────────┬──────────────────────┐
  │  Dashboard      │  Ask (RAG)           │
  │  charts/tables  │  chunk → embed       │
  │  (Week 1 UX)    │  → Chroma → retrieve │
  │                 │  → generate / refuse │
  └─────────────────┴──────────────────────┘
```

### What the assistant *should* do

- Summarize / analyze what’s **in the export** (top queries, weak CTR pages, country/device gaps, etc.)
- Give **light recommendations only when tied to retrieved metrics** (e.g. high impressions + low CTR → consider testing titles/snippets)
- Cite which sheet / rows support the answer
- Refuse when the question is outside the corpus or date window (“Answers from your export · says when it doesn’t know”)

### What it should *not* do

- Invent clicks, CTR, position, or ranking “why” stories not in the data
- Call the live GSC API in v1 (manual export is the source of truth)
- Treat Overview snapshot cards as search-filtered (sidebar **Search queries/pages/countries** apply on those **tabs**, not Overview highlights)

### Stack (v1)

| Layer | Choice | Why |
|---|---|---|
| Orchestration | LangChain + LangGraph | Track 2; explicit retrieve → answer / refuse flow |
| Embeddings + LLM | OpenRouter (`text-embedding-3-small` + `gpt-4o-mini`) | Dec cohort credits; OpenAI-compatible gateway |
| Vector store | Local Chroma (fresh run folder per re-index) | Reliable laptop demo; no Pinecone |
| Interface | Combined Streamlit: **Dashboard** + **Ask (RAG)** (+ CLI) | Instructors already saw Week 1 charts; Week 2 sweetens with chat |
| Observability (optional) | Langfuse Core credits | Traces / eval screenshots later |

### RAG framework decisions

- **Corpus:** Multi-sheet GSC Performance on Search Excel (+ optional short audit markdown)
- **Freshness:** Manual load / index per demo; date window documented in chunks
- **Chunking:** Sheet/row-group chunks (~20 rows) with headers preserved (~121 chunks on Antares demo)
- **Retrieve:** Chroma dense retrieval + sheet-keyword hints + early-row bias for “top/most” questions; top-k ~6
- **Generate:** Grounded answers + refusal when evidence is weak
- **Latency target:** Under ~10 seconds per question for the demo path
- **Eval target:** ~90% faithfulness on a fixed 10–15 question set *(eval write-up still next)*

### Example demo questions

1. Which queries drove the most clicks in this export?  
2. Which pages have high impressions but low CTR?  
3. Are there country or device gaps worth noting?  
4. What was performance in January 2020? → **refuse / not in the data**

---

## 3. Deliverables

1. This documentation (overview, dataset, prompts, iterations, learnings)  
2. GitHub repo with LangChain / LangGraph + Streamlit app  
3. Video demo (≤5 min): load export → dashboard → index → grounded Q&A + refuse; mention Cursor  
4. Short eval notes (faithfulness / failure analysis) — *in progress*  
5. Combined UI (dashboard + chat) — **done** (was optional stretch; shipped for continuity)

**Out of scope for Week 2:** live GSC API, Pinecone-hosted index, production multi-tenant hosting.

---

## 4. Dataset

| Item | Detail |
|---|---|
| Property | antarestech.com |
| Source | Google Search Console → Performance on Search |
| Format | Multi-sheet `.xlsx` (Queries, Pages, Countries, Devices, Search appearance, Dates, Filters) |
| Metrics | Clicks, Impressions, CTR, Position |
| Demo window | Jun 1, 2025 – Aug 31, 2025 |
| Index size (v1) | ~121 chunks |
| GitHub | Do **not** publish the raw client export unless intentionally anonymized |

---

## 5. Prompts / instructions

Design principle: answer only from retrieved context; cite sources; refuse when unsupported; never invent metrics.

**System prompt (v1):** answer only from retrieved GSC/context; cite sheet/row identifiers; refuse if unsupported; never invent clicks/CTR/position; light recommendations only when tied to retrieved metrics.

**Retrieval helper:** expand the user question with preferred sheet names (Queries / Pages / Countries / …) and re-rank so “top/most” questions prefer early rows (GSC exports are click-sorted).

---

## 6. Iterations and learnings

| Iteration | What happened | Learning |
|---|---|---|
| Dense-only retrieve | “Top queries by clicks” pulled Countries/Dates | Sheet hints + candidate re-ranking needed |
| Early-row bias | After ranking, `Queries:1-20` surfaced correctly | “Top/most” should prefer low row starts on click-sorted exports |
| Refuse path | Out-of-window dates refused without inventing metrics | Keep refusal explicit for the live demo |
| Combined UI | Instructors already knew Week 1 dashboard | Same export → charts + RAG is a stronger continuity story |
| Chroma re-index | Wiping DB folder while Streamlit held it open → readonly SQLite | Re-index writes a **new** Chroma run folder instead |

*(Add formal 10–15 question eval scores before final submit.)*

---

## 7. Links (fill when ready)

| Item | Link |
|---|---|
| GitHub repo (Week 2) | https://github.com/KVBuilds/gsc-seo-rag |
| Video demo | *add Loom / recording* |
| Week 1 dashboard (related) | https://github.com/KVBuilds/gsc-week1-dashboard |

---

## 8. Status / remaining work

| Step | Status |
|---|---|
| Shareable overview + stack | **Done** |
| Scaffold + CLI | **Done** |
| Combined Streamlit (Dashboard + Ask) | **Done** |
| Ingest Antares → Chroma + smoke tests | **Done** |
| Eval set (10–15 Qs) + faithfulness notes | **Next** |
| GitHub repo | **Done** — https://github.com/KVBuilds/gsc-seo-rag |
| Demo video + form submit | Last |

**Credentials:** OpenRouter key in local `.env` (cohort credits). Models: `openai/gpt-4o-mini` + `openai/text-embedding-3-small`. Pinecone skipped. Nebius not used.

### How to run (local)

```bash
cd gsc-seo-rag
source .venv/bin/activate
streamlit run app.py
# → http://localhost:8501
```

Then upload a GSC Performance on Search `.xlsx` in the sidebar.

CLI still available: `python -m gsc_seo_rag.cli ingest ./data/my-export.xlsx` / `ask "…"`.
