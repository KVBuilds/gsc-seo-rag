# GSC SEO Performance Assistant (Week 2 RAG)

Gen Academy Week 2 — RAG over Google Search Console exports using **LangChain + LangGraph**, local **Chroma**, and **OpenRouter** credits.

**Repo:** [KVBuilds/gsc-seo-rag](https://github.com/KVBuilds/gsc-seo-rag)  
**Related Week 1:** [gsc-week1-dashboard](https://github.com/KVBuilds/gsc-week1-dashboard) (Streamlit charts). This repo turns the same data story into grounded Q&A.

## Shareable overview

Paste-ready write-up: [`docs/SUBMISSION_GOOGLE_DOC.md`](docs/SUBMISSION_GOOGLE_DOC.md)

Also see [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md).

## Stack

| Layer | Choice |
|---|---|
| Orchestration | LangChain + LangGraph |
| Embeddings + LLM | OpenRouter |
| Vector store | Local Chroma |
| Interface | Streamlit (Dashboard + Ask) and CLI |

## Setup (Python 3.12 via uv)

```bash
cd gsc-seo-rag
export PATH="$HOME/.local/bin:$PATH"
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
```

Copy `.env.example` → `.env` and set `OPENROUTER_API_KEY`. The raw GSC export is not in this repo.

## Usage

### Localhost UI (Week 1 dashboard + Week 2 RAG)

```bash
source .venv/bin/activate
streamlit run app.py
```

Opens at [http://localhost:8501](http://localhost:8501).

- **Dashboard** — same charts/tables experience as Week 1  
- **Ask (RAG)** — grounded chat over the same export (index from the tab)  
- Sidebar: upload a GSC Performance on Search `.xlsx`. A local demo export loads only if that Week 1 file is present on the machine.

### CLI

```bash
# Index a GSC export (pass the workbook path; the default path is local-only)
python -m gsc_seo_rag.cli ingest ./data/my-export.xlsx

# Interactive chat
python -m gsc_seo_rag.cli chat

# One-shot
python -m gsc_seo_rag.cli ask "Which queries drove the most clicks?"
```

Optional audit notes:

```bash
python -m gsc_seo_rag.cli ingest ./data/my-export.xlsx --notes ./data/audit-notes.md
```

## Project layout

```
src/gsc_seo_rag/
  cli.py      # ingest / chat / ask
  ingest.py   # GSC workbook → chunks → Chroma
  graph.py    # LangGraph retrieve → generate/refuse
  prompts.py
  llm.py      # OpenRouter chat + embeddings
  config.py
docs/         # overview + submission draft
data/         # local chroma + notes (exports gitignored)
```

## Next steps

1. Add 10–15 eval questions and faithfulness notes  
2. Fill prompts / iterations in the submission Google Doc  
3. Record ≤5 min demo and submit  
