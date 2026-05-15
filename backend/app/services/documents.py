from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from markitdown import MarkItDown


async def save_and_parse_upload(file: UploadFile, uploads_dir: Path, parsed_dir: Path) -> tuple[str, str, str]:
    uploads_dir.mkdir(parents=True, exist_ok=True)
    parsed_dir.mkdir(parents=True, exist_ok=True)

    original_name = Path(file.filename or "document").name
    suffix = Path(original_name).suffix
    file_id = str(uuid4())
    upload_path = uploads_dir / f"{file_id}{suffix}"
    parsed_path = parsed_dir / f"{file_id}.md"

    data = await file.read()
    upload_path.write_bytes(data)

    if suffix.lower() in {".txt", ".md", ".markdown"}:
        markdown = data.decode("utf-8", errors="ignore")
    else:
        converter = MarkItDown(enable_plugins=False)
        result = converter.convert(str(upload_path))
        markdown = result.text_content

    parsed_path.write_text(markdown, encoding="utf-8")
    return str(upload_path), str(parsed_path), markdown
