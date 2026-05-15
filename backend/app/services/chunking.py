import re
from uuid import uuid4


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def chunk_markdown(
    markdown: str,
    doc_id: str,
    notebook_id: str,
    doc_name: str,
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[dict[str, object]]:
    sections = _split_sections(markdown)
    chunks: list[dict[str, object]] = []

    for heading, text in sections:
        for part in _split_text(text, chunk_size, chunk_overlap):
            if not part.strip():
                continue
            chunks.append(
                {
                    "chunk_id": str(uuid4()),
                    "doc_id": doc_id,
                    "notebook_id": notebook_id,
                    "doc_name": doc_name,
                    "heading": heading,
                    "text": part,
                    "position": len(chunks),
                    "char_count": len(part),
                }
            )

    return chunks


def _split_sections(markdown: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = []
    current_heading = "Untitled"
    current_lines: list[str] = []

    for line in markdown.splitlines():
        match = HEADING_RE.match(line.strip())
        if match:
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = match.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_heading, current_lines))

    return [(heading, "\n".join(lines).strip()) for heading, lines in sections if "\n".join(lines).strip()]


def _split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", text) if paragraph.strip()]
    parts: list[str] = []

    for paragraph in paragraphs:
        if len(paragraph) <= chunk_size:
            parts.append(paragraph)
            continue

        start = 0
        while start < len(paragraph):
            end = min(start + chunk_size, len(paragraph))
            parts.append(paragraph[start:end])
            if end == len(paragraph):
                break
            start = max(end - chunk_overlap, start + 1)

    return parts
