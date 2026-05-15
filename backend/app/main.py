from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.app.core.config import Settings, get_settings
from backend.app.core.database import Database
from backend.app.services.assets import validate_mindmap, validate_quiz
from backend.app.services.chunking import chunk_markdown
from backend.app.services.documents import save_and_parse_upload
from backend.app.services.indexing import FaissStore, rebuild_faiss_for_notebook
from backend.app.services.llm import (
    ChatClient,
    EmbeddingClient,
    LocalEmbeddingClient,
    MissingChatClient,
    OpenAICompatibleChatClient,
)
from backend.app.services.retrieval import NotebookBM25, reciprocal_rank_fusion


class NotebookCreate(BaseModel):
    name: str


class ChatRequest(BaseModel):
    question: str


def create_app(
    data_dir: Path | None = None,
    chat_client: ChatClient | None = None,
    embedding_client: EmbeddingClient | None = None,
    openai_api_key: str | None = None,
) -> FastAPI:
    settings = get_settings()
    if data_dir is not None:
        settings = settings.model_copy(update={"data_dir": data_dir})
    if openai_api_key is not None:
        settings = settings.model_copy(update={"openai_api_key": openai_api_key})

    db = Database(settings.database_path)
    db.initialize()
    faiss_store = FaissStore(settings.faiss_dir)
    missing_chat_config = []
    if not settings.openai_api_key:
        missing_chat_config.append("OPENAI_API_KEY")
    if not settings.chat_model:
        missing_chat_config.append("CHAT_MODEL")
    chat_service = chat_client or (
        OpenAICompatibleChatClient(settings) if not missing_chat_config else MissingChatClient(missing_chat_config)
    )
    embeddings = embedding_client or LocalEmbeddingClient(
        settings.local_embedding_model,
        local_files_only=settings.local_embedding_local_files_only,
    )

    app = FastAPI(title=settings.app_name)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_db() -> Database:
        return db

    def get_chat_client() -> ChatClient:
        return chat_service

    def get_embedding_client() -> EmbeddingClient:
        return embeddings

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/notebooks")
    def create_notebook(payload: NotebookCreate, database: Database = Depends(get_db)) -> dict[str, Any]:
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Notebook name is required")
        return database.create_notebook(name)

    @app.get("/api/notebooks")
    def list_notebooks(database: Database = Depends(get_db)) -> list[dict[str, Any]]:
        return database.list_notebooks()

    @app.post("/api/notebooks/{notebook_id}/documents")
    async def upload_document(
        notebook_id: str,
        file: UploadFile = File(...),
        database: Database = Depends(get_db),
        embedder: EmbeddingClient = Depends(get_embedding_client),
    ) -> dict[str, Any]:
        upload_path, parsed_path, markdown = await save_and_parse_upload(file, settings.uploads_dir, settings.parsed_dir)
        document = database.create_document(
            notebook_id,
            Path(file.filename or "document").name,
            file.content_type or "application/octet-stream",
            upload_path,
            parsed_path,
        )
        chunks = chunk_markdown(markdown, document["id"], notebook_id, document["filename"])
        stored_chunks = database.replace_document_chunks(document["id"], notebook_id, chunks)
        rebuild_faiss_for_notebook(database, faiss_store, notebook_id, embedder)
        return {**document, "chunk_count": len(stored_chunks)}

    @app.get("/api/notebooks/{notebook_id}/documents")
    def list_documents(notebook_id: str, database: Database = Depends(get_db)) -> list[dict[str, Any]]:
        return database.list_documents(notebook_id)

    @app.post("/api/notebooks/{notebook_id}/chat")
    def chat_endpoint(
        notebook_id: str,
        payload: ChatRequest,
        database: Database = Depends(get_db),
        chat_model: ChatClient = Depends(get_chat_client),
        embedder: EmbeddingClient = Depends(get_embedding_client),
    ) -> dict[str, Any]:
        question = payload.question.strip()
        if not question:
            raise HTTPException(status_code=400, detail="Question is required")
        contexts = _retrieve_contexts(database, faiss_store, embedder, notebook_id, question)
        history = database.list_chat_messages(notebook_id)
        database.create_chat_message(notebook_id, "user", question)
        try:
            answer = chat_model.answer(question, contexts, history)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        sources = [_source_from_chunk(chunk) for chunk in contexts]
        database.create_chat_message(notebook_id, "assistant", answer, sources)
        return {"answer": answer, "sources": sources}

    @app.post("/api/notebooks/{notebook_id}/assets/mindmap")
    def generate_mindmap(
        notebook_id: str,
        database: Database = Depends(get_db),
        chat_model: ChatClient = Depends(get_chat_client),
    ) -> dict[str, Any]:
        return _generate_asset(notebook_id, "mindmap", validate_mindmap, database, chat_model)

    @app.post("/api/notebooks/{notebook_id}/assets/quiz")
    def generate_quiz(
        notebook_id: str,
        database: Database = Depends(get_db),
        chat_model: ChatClient = Depends(get_chat_client),
    ) -> dict[str, Any]:
        return _generate_asset(notebook_id, "quiz", validate_quiz, database, chat_model)

    @app.get("/api/notebooks/{notebook_id}/assets")
    def list_assets(notebook_id: str, database: Database = Depends(get_db)) -> list[dict[str, Any]]:
        return database.list_assets(notebook_id)

    @app.get("/api/assets/{asset_id}")
    def get_asset(asset_id: str, database: Database = Depends(get_db)) -> dict[str, Any]:
        try:
            return database.get_asset(asset_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Asset not found") from exc

    def _generate_asset(notebook_id: str, asset_type: str, validator, database: Database, chat_model: ChatClient):
        chunks = database.get_chunks_by_notebook(notebook_id)[:12]
        if not chunks:
            raise HTTPException(status_code=400, detail="No indexed chunks available")
        try:
            content = validator(chat_model.generate_json(asset_type, chunks))
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        source_chunk_ids = sorted(set(_extract_source_ids(content, asset_type)))
        if not source_chunk_ids:
            source_chunk_ids = [chunk["chunk_id"] for chunk in chunks[:6]]
        source_doc_ids = sorted({chunk["doc_id"] for chunk in chunks if chunk["chunk_id"] in source_chunk_ids})
        return database.create_asset(notebook_id, asset_type, content["title"], source_doc_ids, source_chunk_ids, content)

    return app


def _retrieve_contexts(
    database: Database, faiss_store: FaissStore, embedder: EmbeddingClient, notebook_id: str, query: str
) -> list[dict[str, Any]]:
    chunks = database.get_chunks_by_notebook(notebook_id)
    bm25_hits = NotebookBM25(chunks).search(query, top_k=8)
    vector_hits = faiss_store.search(notebook_id, query, embedder, top_k=8)
    fused = reciprocal_rank_fusion(vector_hits, bm25_hits, limit=6)
    return database.get_chunks_by_ids([hit.chunk_id for hit in fused])


def _source_from_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": chunk["chunk_id"],
        "doc_id": chunk["doc_id"],
        "doc_name": chunk["doc_name"],
        "heading": chunk["heading"],
        "text": chunk["text"],
    }


def _extract_source_ids(content: dict[str, Any], asset_type: str) -> list[str]:
    if asset_type == "quiz":
        return [chunk_id for item in content["questions"] for chunk_id in item.get("source_chunk_ids", [])]

    ids: list[str] = []

    def walk(nodes: list[dict[str, Any]]) -> None:
        for node in nodes:
            ids.extend(node.get("source_chunk_ids", []))
            walk(node.get("children", []))

    walk(content.get("nodes", []))
    return ids


app = create_app()
