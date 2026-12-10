"""HTTP endpoints: upload, list, delete documents and ask questions."""

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.config import settings
from app.dependencies import get_embedder, get_llm, get_store, store_lock
from app.indexing import index_document
from app.ingestion.ingest import ingest_document
from app.ingestion.validation import validate_upload
from app.qa import Answer, LLMError, answer_question

router = APIRouter()


class DocumentInfo(BaseModel):
    document_id: str
    source_filename: str
    file_type: str
    chunk_count: int


class DeleteResponse(BaseModel):
    document_id: str
    deleted_chunks: int


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)


@router.post("/documents", response_model=DocumentInfo, status_code=201, tags=["Documents"])
def upload_document(
    file: UploadFile,
    store=Depends(get_store),
    embedder=Depends(get_embedder),
) -> DocumentInfo:
    if not file.filename:
        raise HTTPException(400, "Missing filename")

    limit = settings.MAX_UPLOAD_BYTES
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File exceeds the maximum size of {limit} bytes")

    try:
        safe_name = validate_upload(file.filename, len(data))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / safe_name
        path.write_bytes(data)
        try:
            document = ingest_document(path)
        except ValueError as exc:
            # Loader messages contain the temp path: never leak it.
            raise HTTPException(422, str(exc).replace(str(path), safe_name)) from exc

    with store_lock:
        chunk_count = index_document(document, store, embedder)

    return DocumentInfo(
        document_id=document.document_id,
        source_filename=document.source_filename,
        file_type=document.file_type,
        chunk_count=chunk_count,
    )


@router.get("/documents", response_model=list[DocumentInfo], tags=["Documents"])
def list_documents(store=Depends(get_store)) -> list[dict]:
    with store_lock:
        return store.list_documents()


@router.delete("/documents/{document_id}", response_model=DeleteResponse, tags=["Documents"])
def delete_document(document_id: str, store=Depends(get_store)) -> DeleteResponse:
    with store_lock:
        removed = store.delete_document(document_id)
    if removed == 0:
        raise HTTPException(404, "Document not found")
    return DeleteResponse(document_id=document_id, deleted_chunks=removed)


@router.post("/ask", response_model=Answer, tags=["Question answering"])
def ask(
    request: AskRequest,
    store=Depends(get_store),
    embedder=Depends(get_embedder),
    llm=Depends(get_llm),
) -> Answer:
    try:
        with store_lock:
            return answer_question(
                request.question, store, embedder, llm, top_k=request.top_k
            )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(503, "The language model is unavailable, try again shortly") from exc
