# Week 2 Project Overview — GSC SEO Performance RAG

**Course:** Gen AI — Week 2: Build Your RAG Application  
**Project title:** GSC SEO Performance Assistant  
**Build track:** Track 2 — LangChain + LangGraph (Python)  
**Status:** v1 combined app working (Dashboard + Ask RAG + CLI; smoke-tested)  
**Related Week 1:** GSC SEO Performance Dashboard → Week 2 keeps charts and adds grounded chat on the same export  
**Instructor paste doc:** [`SUBMISSION_GOOGLE_DOC.md`](./SUBMISSION_GOOGLE_DOC.md)

---

## 1. Project one-liner

My RAG app helps me and B2B / web clients answer SEO performance questions from Google Search Console exports and related audit write-ups in a chat interface with ~90% faithfulness.

---

## 2. Goal

Support web development and B2B clients who need faster insight into how their site is performing in Google Search — not just as charts, but as natural-language answers they can trust.

| Week | Deliverable | Job to be done |
|---|---|---|
| **Week 1** | Streamlit dashboard | *See* performance (charts / tables) |
| **Week 2** | Combined Streamlit + LangChain/LangGraph RAG | *Ask* questions → grounded, cited answers (same app) |

**What answers can include**

- Overall **analysis / summary** from the export (top queries, weak CTR pages, country/device gaps, etc.)
- **Light recommendations** only when tied to retrieved metrics (e.g. high impressions + low CTR → consider testing titles/meta)
- Clear **refusal** when the question is outside the corpus or date window

**What answers must not do**

- Invent clicks, CTR, position, or ranking “why” stories not in the data
- Replace Week 1 charts or call the live GSC API in v1

**Success looks like:** ingest a real GSC export → ask live SEO questions → show cited/grounded answers → demonstrate a clear “not in the data” path.

---

## 3. How we see this working

```
GSC .xlsx (+ optional audit notes)
        ↓
  clean / chunk (sheet + row aware, headers preserved)
        ↓
  embed (OpenRouter) → local Chroma
        ↓
  user question
        ↓
  retrieve top-k (sheet hints + “top/most” row bias)
        ↓
  generate grounded answer OR refuse
        ↓
  Streamlit Ask tab (or CLI) with citations
```

### Why this shape

Most RAG failures aren’t the model — they’re **chunking, retrieval ranking, and missing context**. Evals matter so we can tell apart:

1. **Retrieval miss** — wrong sheet/rows pulled  
2. **Generation drift** — right context, but invented metrics or overconfident advice  

The refuse path and a fixed eval set are how we keep faithfulness honest.

---

## 4. Use case (RAG framework)

| Field | Decision |
|---|---|
| **Use case** | SEO / web performance Q&A for practitioners and clients, surfaced in a combined Streamlit app (Dashboard + Ask) plus CLI. |
| **Corpus** | Google Search Console Performance on Search export for antarestech.com (Queries, Pages, Countries, Devices, Search appearance, Dates, Filters) plus optional short audit/analysis write-ups. English. Manual export is source of truth for v1 (not live GSC API). |
| **Ingestion + cleaning** | Load the workbook (and optional notes). Preserve sheet name + metric columns + date-range context so retrieved chunks stay interpretable. |
| **Ingestion + freshness** | Manual ingest per demo/session. Freshness = whatever export was loaded. Demo window: **Jun 1, 2025 – Aug 31, 2025**. |
| **Chunking + embedding** | Sheet/row-group chunks (~20 rows) with headers preserved; optional notes as prose docs. Embeddings via **OpenRouter** (`openai/text-embedding-3-small`). |
| **Retrieve** | Local **Chroma** dense retrieval + sheet-keyword hints and early-row bias for “top/most” questions. Top-k ~6. |
| **Generate + refuse** | Answer only from retrieved context. Weak/missing evidence → refuse rather than invent metrics. Chat via OpenRouter (`openai/gpt-4o-mini`). |
| **Latency ceiling** | Under ~10 seconds per question for the demo path. |
| **Eval target** | ~90% faithfulness on a fixed 10–15 question set. |

---

## 5. Stack (v1)

| Layer | Choice | Why |
|---|---|---|
| Language / runtime | Python 3.12 (uv) in VS Code | Track 2; easy to demo and submit on GitHub |
| Orchestration | LangChain + LangGraph | Explicit retrieve → answer / refuse graph |
| Embeddings + LLM | OpenRouter (Dec cohort $10 credits); Mistral fallback | Course credits; not Nebius |
| Vector store | Local Chroma | Reliable offline demo; Pinecone skipped |
| Interface | Combined Streamlit app (Dashboard + Ask RAG) + CLI | Instructors see Week 1 charts and Week 2 grounded chat in one place |
| Observability (optional) | Langfuse Core credits | Traces / eval screenshots later |

**Out of scope for Week 2:** live GSC API, Pinecone-hosted index, production multi-tenant hosting.

---

## 6. Features (v1 — implemented)

1. **Combined localhost UI** — `streamlit run app.py` → Dashboard + Ask (RAG)  
2. **Week 1 charts** — same GSC explorer experience in the Dashboard tab  
3. **Ingest / index** — chunk → embed → Chroma (`data/chroma/run_*`, gitignored)  
4. **Ask questions** — compact chat UI + CLI `ingest` / `chat` / `ask`  
5. **Grounded answers** — citations back to sheet/row sources  
6. **Refusal path** — no invented metrics when unsupported  
7. **Evaluation** — still to formalize (10–15 questions + faithfulness notes)

### Quick start

```bash
cd /Users/kvelasquez/Projects/gsc-seo-rag
source .venv/bin/activate
streamlit run app.py
# http://localhost:8501
```

---

## 7. Example demo questions

- Which queries drove the most clicks in this export?  
- Which pages have high impressions but low CTR?  
- What are the top landing pages by clicks?  
- Are there country or device gaps worth noting?  
- What does the audit note say about the biggest opportunity?  
- What was performance outside this export’s date range? → **refuse / not in the data**

**Smoke-tested (Dec 18):** top-queries answer grounded in `Queries:1-20`; Jan 2020 correctly refused.

---

## 8. Deliverables

1. Project documentation (this overview + submission Google Doc draft)  
2. GitHub repo with LangChain / LangGraph code  
3. Video demo (≤5 min): ingest → questions → grounded answers; mention AI coding tools  
4. Evaluation notes (faithfulness / failure analysis)  
5. Combined dashboard + chat UI — **done**  

---

## 9. Dataset

| Item | Detail |
|---|---|
| Property | antarestech.com |
| Source | Google Search Console → Performance on Search |
| Demo file (local) | Week 1 export `.xlsx` (not committed) |
| Date window | Jun 1, 2025 – Aug 31, 2025 |
| Sheets | Queries, Pages, Countries, Devices, Search appearance, Dates, Filters |
| Metrics | Clicks, Impressions, CTR, Position |
| Index size (v1) | ~121 chunks after ingest |
| GitHub | Do not publish the raw client export unless intentionally anonymized |

---

## 10. Prompts and instructions

**System (v1):** answer only from retrieved GSC/context; cite sheet/row identifiers; refuse if unsupported; never invent clicks/CTR/position; light recommendations only when tied to retrieved metrics.

**Retrieval helper:** expand the user question with preferred sheet names and re-rank so “top/most” questions prefer early rows (GSC exports are click-sorted).

Source: `src/gsc_seo_rag/prompts.py` + ranking logic in `src/gsc_seo_rag/graph.py`.

---

## 11. Iterations and learnings

| Iteration | What happened | Learning |
|---|---|---|
| Dense-only retrieve | “Top queries by clicks” pulled Countries/Dates instead of Queries | Sheet-keyword hints + candidate re-ranking needed |
| Early-row bias | After ranking, `Queries:1-20` surfaced correctly | “Top/most” should prefer low `row_start` on click-sorted exports |
| Refuse path | Out-of-window dates refused without inventing metrics | Keep refusal language explicit for the demo |
| Combined UI | Week 1 charts + Week 2 chat in one app | Stronger continuity story for instructors |
| Chroma re-index | Folder wipe while Streamlit held SQLite → readonly | New `run_*` persist dir per re-index |

*(More rows to add after the formal eval set.)*

---

## 12. Next steps

| Step | Status |
|---|---|
| Shareable overview + this project overview | Done |
| Scaffold + CLI + combined Streamlit | Done |
| Ingest Antares → Chroma + smoke tests | Done |
| Eval set (10–15 Qs) + faithfulness notes | **Next** |
| GitHub repo | Done — https://github.com/KVBuilds/gsc-seo-rag |
| Demo video + form submit | Last |

**Demo prep:** local working notes stay off GitHub.
