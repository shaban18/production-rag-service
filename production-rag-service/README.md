# Production RAG Service

A portfolio-stage Retrieval-Augmented Generation (RAG) application. Upload TXT, PDF, or DOCX files, extract and chunk their text, create local embeddings, store vectors in Qdrant, and ask questions with document-grounded answers and citations. The answer pipeline refuses when it cannot find relevant supporting context or valid citations.

## Current implementation

- TXT ingestion with UTF-8 handling.
- PDF extraction with PyMuPDF, preserving page numbers.
- DOCX extraction with `python-docx`; DOCX citations identify the file but do not claim fixed page numbers.
- Upload validation, extension allow-list, size limit, and filename sanitization.
- Configurable text chunking with overlap.
- Local embeddings through FastEmbed (`BAAI/bge-small-en-v1.5`).
- Local on-disk Qdrant vector store.
- Grounded question answering with relevance threshold and citation validation.
- LiteLLM gateway with configured model fallback.
- FastAPI endpoints and a small browser frontend.
- Unit/API tests using an in-memory Qdrant store and fake model/embedder objects.

## Requirements

- Python 3.13 is the recommended version for this project.
- A Gemini API key for live question answering.
- Internet access on first run may be required for installing Python packages and downloading the embedding model.

## Windows PowerShell setup

Run these commands from the project folder:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Open `.env` and set `GEMINI_API_KEY` to your own key. Do not commit or share `.env`.

Start the API and frontend:

```powershell
uvicorn app.main:app --reload
```

Then open `http://127.0.0.1:8000`. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

## Run tests

```powershell
python -m pytest -q
```

The tests are designed to use an in-memory Qdrant store and fake LLM/embedder implementations. They should not require a live Gemini API key or download the embedding model.

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/documents` | Upload and index a TXT, PDF, or DOCX file (`multipart/form-data`, field `file`) |
| `GET` | `/documents` | List indexed documents |
| `DELETE` | `/documents/{document_id}` | Delete a document and its chunks |
| `POST` | `/ask` | Ask a question (`{"question": "...", "top_k": 5}`) |

## Current limitations

- Scanned/image-only PDFs are rejected; OCR is not implemented.
- DOCX pagination is not stable, so citations do not claim Word page numbers.
- DOCX headers, footers, nested tables, text boxes, and embedded images are not extracted.
- The Qdrant database is local runtime data and is created automatically under `data/qdrant`; it is intentionally not included in this clean source archive.
- The project has not yet been verified as a production deployment: authentication, authorization, multi-user isolation, rate limiting, background ingestion, and deployment hardening remain future work.

## Project layout

```text
production-rag-service/
├── app/
│   ├── ingestion/
│   ├── config.py
│   ├── dependencies.py
│   ├── embeddings.py
│   ├── indexing.py
│   ├── llm_gateway.py
│   ├── main.py
│   ├── qa.py
│   ├── routes.py
│   └── vector_store.py
├── data/
│   └── corpus/
│       └── sample.txt
├── frontend/
│   └── index.html
├── tests/
│   └── unit/
├── .env.example
├── .gitignore
├── requirements-dev.txt
└── requirements.txt
```
