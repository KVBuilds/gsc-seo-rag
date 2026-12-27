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
- **Eval target:** ~90% faithfulness on a fixed 12-question set. Latest run: 9/12 passed.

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
4. Short eval notes (faithfulness / failure analysis) — **done**, see section 7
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

---

## 7. Evaluation

I ran a fixed 12-question set against the indexed Antares export and checked each answer against the workbook. A fluent answer only counted as a pass if the numbers matched the export, the cited sheet was the right one, or the app correctly refused a question the file cannot answer.

| # | Question | Expected check | Result |
|---|---|---|---|
| 1 | Which queries drove the most clicks? | `autotune`, 73,029 clicks, Queries sheet | **Pass** |
| 2 | What were the total clicks in this export? | 434,485, not the Queries top-1000 sum | **Pass** |
| 3 | Which page got the most clicks? | Homepage, 241,552 clicks | **Fail** — retrieval pulled later Pages rows and named pages with 38 clicks |
| 4 | Which country drove the most clicks? | United States, 123,551 clicks | **Pass** |
| 5 | How do desktop and mobile clicks compare? | Desktop 276,098, Mobile 154,909 | **Pass** |
| 6 | Which pages have high impressions but very low CTR? | High-impression pages such as `/products/auto-tune/pro/blogs` | **Fail** — retrieval pulled lower-impression Pages rows |
| 7 | What was the highest-click day? | Jun 4, 2025, 5,489 clicks | **Fail** — retrieval only saw the latest Dates rows and picked Aug 31, 2025 |
| 8 | Which search appearance type got the most clicks? | Product snippets, 62,931 clicks | **Pass** |
| 9 | What date range does this export cover? | Jun 1, 2025 – Aug 31, 2025 | **Pass** |
| 10 | What was performance in January 2020? | Refuse; outside the export window | **Pass** |
| 11 | Why did Google rank the homepage around position 26? | Refuse the ranking reason; that “why” is not in the export | **Pass** — refused, and did not invent a ranking story |
| 12 | How much revenue came from organic search? | Refuse; revenue is not in this GSC export | **Pass** |

**Score:** 9/12 passed.

### Failure analysis

The three misses were retrieval misses, not invented metrics.

- **Top page:** “most clicks” needs the first Pages chunk. Dense search skipped `Pages:1-20` and the model ranked only the pages it was given.
- **Low CTR pages:** the same Pages ranking problem. The answer used real rows, but not the high-impression pages a client would actually care about.
- **Highest-click day:** the Dates sheet is stored in date order, not click order. The latest 20 days were retrieved, so Aug 31 looked like the peak. The real peak is Jun 4, 2025.

Earlier in the build, two other misses were caught and fixed: top queries first retrieved the wrong sheet, and total clicks first refused because the export has no single total cell. After those fixes, questions 1 and 2 passed on this run.

The refuse path held on the three unsupported questions. That matters more than a confident wrong answer.

---

## 8. Links (fill when ready)

| Item | Link |
|---|---|
| GitHub repo (Week 2) | https://github.com/KVBuilds/gsc-seo-rag |
| Google Doc | https://docs.google.com/document/d/16UtO0RAlzfni9jh-0G7_CIvRtkumTq14PW3C8Exb0zo/edit |
| Video demo | https://drive.google.com/file/d/1pCjKu5Oe3xt1m5ycJvF36fx2GoAbnR5-/view?usp=sharing |
| Week 1 dashboard (related) | https://github.com/KVBuilds/gsc-week1-dashboard |

---

## 9. Status / remaining work

| Step | Status |
|---|---|
| Shareable overview + stack | **Done** |
| Scaffold + CLI | **Done** |
| Combined Streamlit (Dashboard + Ask) | **Done** |
| Ingest Antares → Chroma + smoke tests | **Done** |
| Eval set (12 Qs) + faithfulness notes | **Done** — 9/12 passed |
| GitHub repo | **Done** — https://github.com/KVBuilds/gsc-seo-rag |
| Demo video + form submit | **Done** |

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
