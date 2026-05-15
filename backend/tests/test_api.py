from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.llm import FakeChatClient, FakeEmbeddingClient


def test_api_uploads_text_document_and_answers_with_sources():
    data_dir = Path("backend/runtime_test") / str(uuid4())
    app = create_app(data_dir=data_dir, chat_client=FakeChatClient(), embedding_client=FakeEmbeddingClient())
    client = TestClient(app)

    notebook_response = client.post("/api/notebooks", json={"name": "Demo"})
    notebook_response.raise_for_status()
    notebook_id = notebook_response.json()["id"]

    upload_response = client.post(
        f"/api/notebooks/{notebook_id}/documents",
        files={"file": ("demo.txt", b"# Intro\n\nFastAPI supports RAG demos.", "text/plain")},
    )
    upload_response.raise_for_status()

    chat_response = client.post(f"/api/notebooks/{notebook_id}/chat", json={"question": "What supports RAG demos?"})
    chat_response.raise_for_status()
    body = chat_response.json()

    assert "FastAPI" in body["answer"]
    assert body["sources"][0]["doc_name"] == "demo.txt"


def test_chat_requires_configured_llm_api_key_for_real_app():
    data_dir = Path("backend/runtime_test") / str(uuid4())
    app = create_app(data_dir=data_dir, openai_api_key="", embedding_client=FakeEmbeddingClient())
    client = TestClient(app)

    notebook_response = client.post("/api/notebooks", json={"name": "Demo"})
    notebook_id = notebook_response.json()["id"]

    response = client.post(f"/api/notebooks/{notebook_id}/chat", json={"question": "Hello?"})

    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]
