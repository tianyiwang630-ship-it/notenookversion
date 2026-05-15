from backend.app.services.chunking import chunk_markdown


def test_chunk_markdown_keeps_heading_metadata_and_overlaps_long_text():
    markdown = "# Intro\n\n" + ("alpha beta gamma " * 80) + "\n\n## Details\n\nShort note."

    chunks = chunk_markdown(markdown, doc_id="doc1", notebook_id="nb1", doc_name="demo.md", chunk_size=120, chunk_overlap=20)

    assert len(chunks) > 2
    assert chunks[0]["heading"] == "Intro"
    assert chunks[0]["doc_id"] == "doc1"
    assert chunks[0]["notebook_id"] == "nb1"
    assert chunks[0]["doc_name"] == "demo.md"
    assert chunks[0]["position"] == 0
    assert chunks[1]["text"][:20] == chunks[0]["text"][-20:]
    assert chunks[-1]["heading"] == "Details"
