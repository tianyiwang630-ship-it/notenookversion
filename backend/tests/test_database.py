from pathlib import Path
from uuid import uuid4

from backend.app.core.database import Database


def test_database_creates_notebook_document_chunks_and_assets():
    test_dir = Path("backend/runtime_test")
    test_dir.mkdir(exist_ok=True)
    db = Database(test_dir / f"{uuid4()}.db")
    db.initialize()

    notebook = db.create_notebook("Research")
    document = db.create_document(notebook["id"], "demo.md", "text/markdown", "uploads/demo.md", "parsed/demo.md")
    chunks = db.replace_document_chunks(
        document["id"],
        notebook["id"],
        [
            {
                "chunk_id": "c1",
                "doc_id": document["id"],
                "notebook_id": notebook["id"],
                "doc_name": "demo.md",
                "heading": "Intro",
                "text": "hello world",
                "position": 0,
                "char_count": 11,
            }
        ],
    )
    asset = db.create_asset(notebook["id"], "quiz", "Demo Quiz", [document["id"]], ["c1"], {"title": "Demo", "questions": []})

    assert db.list_notebooks()[0]["name"] == "Research"
    assert db.list_documents(notebook["id"])[0]["filename"] == "demo.md"
    assert chunks[0]["chunk_id"] == "c1"
    assert db.get_chunks_by_notebook(notebook["id"])[0]["text"] == "hello world"
    assert db.get_asset(asset["id"])["content_json"]["title"] == "Demo"
