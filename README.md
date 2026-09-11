# RAG Chat Microservices

A microservices-based Retrieval-Augmented Generation (RAG) chatbot. Upload PDFs, and ask questions about them — the system retrieves relevant chunks, falls back to live web search when needed, grades its own answers for hallucination and usefulness, and remembers recent conversation context.

Built as a follow-up to an IBM DevOps certification, applying a microservices architecture (Docker Compose + Nginx reverse proxy) to an existing RAG project.

## Architecture

Four containers behind an Nginx reverse proxy, sharing a persistent Docker volume for the vector store and SQLite database.

```mermaid
graph LR
    Client([Client]) -->|":8080"| Nginx[Nginx Reverse Proxy]
    Nginx -->|"/upload"| Docloader["docloader service<br/>(Flask, :5000)"]
    Nginx -->|"/square"| Genchain["genchain service<br/>(Flask, :5000)"]

    Docloader -->|"embed chunks"| MxbiEmb["mxbi-emb service<br/>(llamafile, :8082)"]
    Genchain -->|"embed queries"| MxbiEmb

    Docloader -->|"write chunks + text"| DB[("Shared volume /db<br/>Chroma + SQLite")]
    Genchain -->|"read/write"| DB

    Genchain -->|"LLM calls"| Gemini["Google Gemini API"]
    Genchain -->|"web fallback"| GSearch["Google Custom Search"]

    style DB fill:#eee,stroke:#999
```

**Services**

| Service | Role | Port |
|---|---|---|
| `nginx` | Reverse proxy, routes `/upload` and `/square` | 8080 |
| `docloader` | Accepts PDF uploads, converts to Markdown, chunks, embeds, and stores | 5001 → 5000 |
| `genchain` | LangGraph RAG pipeline that answers questions | 5000 |
| `mxbi-emb` | Local embedding server (`mxbai-embed-large`, served via llamafile) | 8082 |

Vector data (Chroma) and structured text (SQLite) both persist on the shared `mainvol` Docker volume, so ingestion in `docloader` is immediately queryable from `genchain`.

## How a question gets answered

`genchain` runs a [LangGraph](https://langchain-ai.github.io/langgraph/) state machine (`mainscript.py`) that routes, retrieves, generates, and self-grades before responding.

```mermaid
flowchart TD
    Start([START]) --> Init["initialize<br/>(load conversation summary)"]
    Init -->|"related to history"| Transform["transform_query<br/>(rephrase as standalone)"]
    Init -->|"not related"| Route["route_questionn"]
    Transform --> Route

    Route -->|"topic: Python docs"| Retrieve["retrieve<br/>(RAG-Fusion over Chroma + SQLite)"]
    Route -->|"topic: everything else"| WebSearch["web_search<br/>(Google Custom Search)"]

    Retrieve --> Generate["generate<br/>(Gemini answer)"]
    WebSearch --> Generate

    Generate -->|"hallucination check fails"| Generate
    Generate -->|"doesn't answer question"| WebSearch
    Generate -->|"grounded + useful"| Summarize["summarize_conversation<br/>(save memory)"]
    Summarize --> End([END])
```

Key steps:
- **Routing** — an LLM call classifies the question as `vectorstore` (Python docs) or `web-search`.
- **Retrieval (RAG-Fusion)** — `fetch.py` generates 4 query variants, retrieves candidates for each from Chroma, fuses rankings with Reciprocal Rank Fusion, then pulls the full chunk text from SQLite by id.
- **Self-grading** — after generation, a hallucination grader checks the answer is grounded in the retrieved documents, and an answer grader checks it actually addresses the question. Failure loops back (max one retry) or falls back to web search.
- **Memory** — each turn's summary is embedded and stored in Chroma (`conv_memory.py`) with a 24-hour TTL, so follow-up questions can be rephrased as standalone questions using recent context.

## Tech stack

- **Orchestration:** Docker Compose, Nginx
- **RAG pipeline:** LangChain, LangGraph
- **LLM:** Google Gemini (`gemini-2.0-flash`) via `langchain-google-genai`
- **Embeddings:** `mxbai-embed-large-v1` served locally via [llamafile](https://github.com/Mozilla-Ocho/llamafile)
- **Vector store:** Chroma
- **Structured store:** SQLite
- **PDF parsing:** `pdf4llm`
- **API:** Flask + Flask-RESTful, served with Gunicorn

## Quick start

**Prerequisites:** Docker and Docker Compose.

1. Clone the repo and create a `dev.env` file in the project root with:

   ```env
   genaikey=your_google_generative_ai_key
   GOOGLE_API_KEY=your_google_api_key
   GOOGLE_CSE_ID=your_google_custom_search_engine_id
   ```

2. Bring up the stack:

   ```bash
   docker compose --env-file ./dev.env up
   ```

3. Upload a PDF to ingest it:

   ```bash
   curl -X POST http://localhost:8080/upload \
     -F "file=@/path/to/document.pdf"
   ```

4. Ask a question:

   ```bash
   curl -X POST http://localhost:8080/square \
     -H "Content-Type: application/json" \
     -d '{"prompt": "What does this document say about installation?"}'
   ```

   Response:

   ```json
   { "answer": "..." }
   ```

## Configuration

| Variable | Used by | Purpose |
|---|---|---|
| `genaikey` | `genchain` | Google Generative AI (Gemini) API key |
| `GOOGLE_API_KEY` | `genchain` | Google Custom Search API key |
| `GOOGLE_CSE_ID` | `genchain` | Google Custom Search engine ID |

All three are loaded from `dev.env` (git-ignored) and passed into the `genchain` container via `compose.yaml`.

## Project structure

```
.
├── compose.yaml            # Service orchestration
├── nginx.conf               # Reverse proxy routing (/upload, /square)
├── docloader/
│   ├── flaskdocload.py      # Upload endpoint
│   ├── dockloaderv2.py      # PDF -> Markdown -> chunks -> Chroma + SQLite
│   └── Dockerfile
├── genchain/
│   ├── flaskfile.py         # /square endpoint
│   ├── mainscript.py        # LangGraph RAG workflow
│   ├── fetch.py             # RAG-Fusion retrieval
│   ├── conv_memory.py       # Conversation summary memory (Chroma, 24h TTL)
│   └── Dockerfile
└── mxbi-emb/
    └── Dockerfile            # Local embedding server (llamafile)
```

## Notes / known limitations

- `docloader/flaskdocload.py` only allows `.pdf` uploads and processes the entire `data/` folder on each upload rather than just the new file.
- Embedding and LLM API keys (e.g. `openai_api_key="sk-1234"`) are placeholders used to satisfy the `OpenAIEmbeddings` client while actually pointing at the local `mxbi-emb` server — not real OpenAI keys.
- The Gemini API key is currently read from the `genaikey` env var, which is a slightly unconventional name if you're wiring this into other tooling.

## Contributing

1. Fork the repo and create a feature branch.
2. Keep service boundaries intact — changes to `docloader` shouldn't require changes to `genchain` and vice versa.
3. Open a PR describing what changed and why.

## License

MIT — see [LICENSE](./LICENSE).

commands:
docker compose --env-file ./dev.env up    
