"""B11 file parsing — extract text/metadata for evidence context."""

from __future__ import annotations

from pathlib import Path

from pycore.core.logger import get_logger

logger = get_logger()

MAX_PARSE_CHARS = 8000


def parse_file_content(file_path: Path, mime_type: str, filename: str) -> tuple[str, str]:
    """Return (title, summary) for evidence_sources after parsing."""
    if mime_type == "application/pdf":
        return _parse_pdf(file_path, filename)
    if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _parse_docx(file_path, filename)
    if mime_type == "text/plain":
        return _parse_txt(file_path, filename)
    if mime_type.startswith("image/"):
        return _parse_image_metadata(file_path, filename, mime_type)
    return filename, "不支持的文件类型，未解析内容"


def _parse_pdf(file_path: Path, filename: str) -> tuple[str, str]:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        parts: list[str] = []
        for page in reader.pages[:20]:
            text = page.extract_text() or ""
            if text.strip():
                parts.append(text.strip())
        summary = "\n".join(parts)[:MAX_PARSE_CHARS]
        if not summary:
            summary = "PDF 文件已上传，未能提取文本内容"
        return filename, summary
    except Exception as exc:
        logger.warning("PDF parse failed", filename=filename, detail=str(exc))
        return filename, f"PDF 解析失败：{exc}"


def _parse_docx(file_path: Path, filename: str) -> tuple[str, str]:
    try:
        from docx import Document

        doc = Document(str(file_path))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        summary = "\n".join(parts)[:MAX_PARSE_CHARS]
        if not summary:
            summary = "Word 文件已上传，未能提取文本内容"
        return filename, summary
    except Exception as exc:
        logger.warning("DOCX parse failed", filename=filename, detail=str(exc))
        return filename, f"Word 解析失败：{exc}"


def _parse_txt(file_path: Path, filename: str) -> tuple[str, str]:
    try:
        text = file_path.read_text(encoding="utf-8", errors="replace")
        summary = text[:MAX_PARSE_CHARS]
        return filename, summary or "文本文件为空"
    except Exception as exc:
        logger.warning("TXT parse failed", filename=filename, detail=str(exc))
        return filename, f"文本读取失败：{exc}"


def _parse_image_metadata(file_path: Path, filename: str, mime_type: str) -> tuple[str, str]:
    size = file_path.stat().st_size
    return filename, f"图片文件（{mime_type}，{size} 字节），仅作配图参考元数据"
