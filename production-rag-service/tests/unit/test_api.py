"""API tests: real routes, fake embedder and LLM, in-memory store."""

import json

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.dependencies import get_embedder, get_llm, get_store
from app.main import app


class FakeLLM:
    def generate(self, system, prompt):
        return json.dumps({"sufficient": True, "answer": "Bananas are yellow.", "citations": [1]})


@pytest.fixture
def client(store, embedder):
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_llm] = lambda: FakeLLM()
    yield TestClient(app)
    app.dependency_overrides.clear()


def upload(client, name="fruit.txt", data=b"bananas are yellow fruit", ctype="text/plain"):
    return client.post("/documents", files={"file": (name, data, ctype)})


def test_health_still_works(client):
    assert client.get("/health").json()["status"] == "healthy"


def test_frontend_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Production RAG Service" in response.text


def test_upload_list_ask_delete_flow(client):
    created = upload(client)
    assert created.status_code == 201
    info = created.json()
    assert info["source_filename"] == "fruit.txt" and info["chunk_count"] == 1

    assert [d["document_id"] for d in client.get("/documents").json()] == [info["document_id"]]

    asked = client.post("/ask", json={"question": "bananas are yellow fruit"})
    body = asked.json()
    assert asked.status_code == 200 and not body["refused"]
    assert body["citations"][0]["source_filename"] == "fruit.txt"

    assert client.delete(f"/documents/{info['document_id']}").status_code == 200
    assert client.get("/documents").json() == []


def test_reuploading_same_file_does_not_duplicate(client):
    upload(client)
    upload(client)
    assert len(client.get("/documents").json()) == 1


def test_unrelated_question_is_refused(client):
    upload(client)
    body = client.post("/ask", json={"question": "quantum chromodynamics"}).json()
    assert body["refused"] and body["reason"] == "no_relevant_context"


def test_ask_with_no_documents_is_refused(client):
    assert client.post("/ask", json={"question": "anything"}).json()["refused"]


def test_pdf_upload_keeps_page_number(client):
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "first page")
    pdf.new_page().insert_text((72, 72), "bananas are yellow fruit")
    data = pdf.tobytes()
    pdf.close()
    assert upload(client, "fruit.pdf", data, "application/pdf").status_code == 201
    body = client.post("/ask", json={"question": "bananas are yellow fruit"}).json()
    assert body["citations"][0]["page_number"] == 2


def test_unsupported_type_is_400(client):
    assert upload(client, "tool.exe", b"MZ").status_code == 400


def test_empty_file_is_400(client):
    assert upload(client, "empty.txt", b"").status_code == 400


def test_oversized_file_is_413(client, monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 10)
    assert upload(client, "big.txt", b"x" * 11).status_code == 413


def test_corrupt_pdf_is_422_and_does_not_leak_paths(client):
    response = upload(client, "bad.pdf", b"not a pdf")
    assert response.status_code == 422
    assert "Temp" not in response.text and "tmp" not in response.text.lower()


def test_image_only_pdf_is_422(client):
    pdf = pymupdf.open()
    pdf.new_page()
    data = pdf.tobytes()
    pdf.close()
    assert upload(client, "blank.pdf", data, "application/pdf").status_code == 422


def test_traversal_filename_is_sanitized(client):
    response = upload(client, "../../evil.txt", b"some text here")
    assert response.status_code == 201
    assert response.json()["source_filename"] == "evil.txt"


def test_delete_unknown_document_is_404(client):
    assert client.delete("/documents/nope").status_code == 404


@pytest.mark.parametrize("payload", [{"question": ""}, {}, {"question": "x" * 2001}, {"question": "hi", "top_k": 0}])
def test_invalid_ask_requests_are_422(client, payload):
    assert client.post("/ask", json=payload).status_code == 422
