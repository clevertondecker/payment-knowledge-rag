"""
Reads .md, .txt, and .docx files and returns raw text content.
"""

from pathlib import Path

from docx import Document as DocxDocument


def parse_file(filepath: str) -> str:
    """Parse a file and return its text content."""
    path = Path(filepath)
    suffix = path.suffix.lower()

    parsers = {
        ".md": _parse_text,
        ".txt": _parse_text,
        ".docx": _parse_docx,
    }

    parser = parsers.get(suffix)
    if parser is None:
        raise ValueError(f"Unsupported file type: {suffix}")

    return parser(path)


def _parse_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _parse_docx(path: Path) -> str:
    doc = DocxDocument(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)
