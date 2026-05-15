import json
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS notebooks (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    notebook_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    upload_path TEXT NOT NULL,
                    parsed_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ready',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (notebook_id) REFERENCES notebooks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    notebook_id TEXT NOT NULL,
                    doc_name TEXT NOT NULL,
                    heading TEXT NOT NULL,
                    text TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    char_count INTEGER NOT NULL,
                    faiss_position INTEGER,
                    FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE,
                    FOREIGN KEY (notebook_id) REFERENCES notebooks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    notebook_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (notebook_id) REFERENCES notebooks(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS assets (
                    id TEXT PRIMARY KEY,
                    notebook_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    source_doc_ids_json TEXT NOT NULL,
                    source_chunk_ids_json TEXT NOT NULL,
                    content_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (notebook_id) REFERENCES notebooks(id) ON DELETE CASCADE
                );
                """
            )

    def create_notebook(self, name: str) -> dict[str, Any]:
        notebook_id = str(uuid4())
        with self.connect() as conn:
            conn.execute("INSERT INTO notebooks (id, name) VALUES (?, ?)", (notebook_id, name))
            return self._get_one(conn, "SELECT * FROM notebooks WHERE id = ?", (notebook_id,))

    def list_notebooks(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            return self._get_many(conn, "SELECT * FROM notebooks ORDER BY created_at DESC")

    def create_document(
        self, notebook_id: str, filename: str, mime_type: str, upload_path: str, parsed_path: str
    ) -> dict[str, Any]:
        doc_id = str(uuid4())
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (id, notebook_id, filename, mime_type, upload_path, parsed_path)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (doc_id, notebook_id, filename, mime_type, upload_path, parsed_path),
            )
            return self._get_one(conn, "SELECT * FROM documents WHERE id = ?", (doc_id,))

    def list_documents(self, notebook_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            return self._get_many(
                conn, "SELECT * FROM documents WHERE notebook_id = ? ORDER BY created_at DESC", (notebook_id,)
            )

    def replace_document_chunks(
        self, doc_id: str, notebook_id: str, chunks: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            for chunk in chunks:
                conn.execute(
                    """
                    INSERT INTO chunks
                    (chunk_id, doc_id, notebook_id, doc_name, heading, text, position, char_count, faiss_position)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk["chunk_id"],
                        doc_id,
                        notebook_id,
                        chunk["doc_name"],
                        chunk.get("heading") or "",
                        chunk["text"],
                        chunk["position"],
                        chunk["char_count"],
                        chunk.get("faiss_position"),
                    ),
                )
            return self._get_many(conn, "SELECT * FROM chunks WHERE doc_id = ? ORDER BY position ASC", (doc_id,))

    def set_chunk_faiss_positions(self, positions: dict[str, int]) -> None:
        with self.connect() as conn:
            for chunk_id, faiss_position in positions.items():
                conn.execute(
                    "UPDATE chunks SET faiss_position = ? WHERE chunk_id = ?",
                    (faiss_position, chunk_id),
                )

    def get_chunks_by_notebook(self, notebook_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            return self._get_many(
                conn, "SELECT * FROM chunks WHERE notebook_id = ? ORDER BY doc_name, position", (notebook_id,)
            )

    def get_chunks_by_ids(self, chunk_ids: list[str]) -> list[dict[str, Any]]:
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        with self.connect() as conn:
            rows = self._get_many(conn, f"SELECT * FROM chunks WHERE chunk_id IN ({placeholders})", tuple(chunk_ids))
        order = {chunk_id: index for index, chunk_id in enumerate(chunk_ids)}
        return sorted(rows, key=lambda row: order.get(row["chunk_id"], len(order)))

    def create_chat_message(
        self, notebook_id: str, role: str, content: str, sources: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        message_id = str(uuid4())
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, notebook_id, role, content, sources_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (message_id, notebook_id, role, content, json.dumps(sources or [], ensure_ascii=False)),
            )
            return self._decode_row(self._get_one(conn, "SELECT * FROM chat_messages WHERE id = ?", (message_id,)))

    def list_chat_messages(self, notebook_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = self._get_many(
                conn,
                "SELECT * FROM chat_messages WHERE notebook_id = ? ORDER BY created_at DESC LIMIT ?",
                (notebook_id, limit),
            )
        return [self._decode_row(row) for row in reversed(rows)]

    def create_asset(
        self,
        notebook_id: str,
        asset_type: str,
        title: str,
        source_doc_ids: list[str],
        source_chunk_ids: list[str],
        content_json: dict[str, Any],
    ) -> dict[str, Any]:
        asset_id = str(uuid4())
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO assets
                (id, notebook_id, type, title, source_doc_ids_json, source_chunk_ids_json, content_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset_id,
                    notebook_id,
                    asset_type,
                    title,
                    json.dumps(source_doc_ids, ensure_ascii=False),
                    json.dumps(source_chunk_ids, ensure_ascii=False),
                    json.dumps(content_json, ensure_ascii=False),
                ),
            )
            return self._decode_row(self._get_one(conn, "SELECT * FROM assets WHERE id = ?", (asset_id,)))

    def list_assets(self, notebook_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = self._get_many(
                conn, "SELECT * FROM assets WHERE notebook_id = ? ORDER BY created_at DESC", (notebook_id,)
            )
        return [self._decode_row(row) for row in rows]

    def get_asset(self, asset_id: str) -> dict[str, Any]:
        with self.connect() as conn:
            return self._decode_row(self._get_one(conn, "SELECT * FROM assets WHERE id = ?", (asset_id,)))

    def _get_one(self, conn: sqlite3.Connection, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any]:
        row = conn.execute(query, params).fetchone()
        if row is None:
            raise KeyError("Row not found")
        return dict(row)

    def _get_many(self, conn: sqlite3.Connection, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        return [dict(row) for row in conn.execute(query, params).fetchall()]

    def _decode_row(self, row: dict[str, Any]) -> dict[str, Any]:
        decoded = dict(row)
        for key in ("sources_json", "source_doc_ids_json", "source_chunk_ids_json"):
            if key in decoded:
                decoded[key.replace("_json", "")] = json.loads(decoded.pop(key))
        if "content_json" in decoded and isinstance(decoded["content_json"], str):
            decoded["content_json"] = json.loads(decoded["content_json"])
        return decoded
