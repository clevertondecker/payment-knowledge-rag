"""
Splits text into chunks by markdown sections with metadata extraction.
"""

import re
from dataclasses import dataclass


@dataclass
class Chunk:
    content: str
    title: str = ""
    section: str = ""
    topic: str = ""
    entity: str = ""
    chunk_index: int = 0


# Keywords mapped to topics
TOPIC_KEYWORDS: dict[str, list[str]] = {
    "routing": ["routing", "route", "resolver"],
    "settlement": ["settlement", "clearing", "reconciliation"],
    "merchant": ["merchant", "collector", "merchant account", "merchant number"],
    "payment_flow": ["transaction", "payment", "authorization", "capture"],
    "regulation": ["regulation", "compliance", "aml", "regulatory"],
    "architecture": ["architecture", "system", "service", "api"],
}

# Entities to detect
ENTITY_KEYWORDS: list[str] = [
    "PayFac",
    "PSP",
    "Collector",
    "Merchant Account",
    "Merchant Number",
    "Acquirer",
    "Card Network",
    "Issuing Bank",
    "Payment Route",
]


def chunk_by_sections(text: str, max_chunk_size: int = 1500) -> list[Chunk]:
    """Split markdown text into chunks by ## headings, with metadata."""
    title = _extract_title(text)
    sections = _split_sections(text)

    chunks = []
    for heading, body in sections:
        content = f"## {heading}\n\n{body}".strip() if heading else body.strip()
        if not content:
            continue

        # Split oversized sections
        sub_chunks = _split_if_too_large(content, max_chunk_size)
        for sub in sub_chunks:
            chunk = Chunk(
                content=sub,
                title=title,
                section=heading,
                topic=_detect_topic(sub),
                entity=_detect_entity(sub),
                chunk_index=len(chunks),
            )
            chunks.append(chunk)

    # Re-index
    for i, chunk in enumerate(chunks):
        chunk.chunk_index = i

    return chunks


def _extract_title(text: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _split_sections(text: str) -> list[tuple[str, str]]:
    """Split by ## headings. Returns list of (heading, body)."""
    pattern = re.compile(r"^##\s+(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(text))

    if not matches:
        return [("", text)]

    sections = []

    # Content before the first ##
    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.append(("", preamble))

    for i, match in enumerate(matches):
        heading = match.group(1).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        sections.append((heading, body))

    return sections


def _split_if_too_large(text: str, max_size: int) -> list[str]:
    if len(text) <= max_size:
        return [text]

    # Split by ### sub-headings first
    parts = re.split(r"(?=^###\s)", text, flags=re.MULTILINE)
    if len(parts) > 1:
        result = []
        current = ""
        for part in parts:
            if len(current) + len(part) > max_size and current:
                result.append(current.strip())
                current = part
            else:
                current += part
        if current.strip():
            result.append(current.strip())
        return result

    # Fallback: split by paragraphs
    paragraphs = text.split("\n\n")
    result = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 > max_size and current:
            result.append(current.strip())
            current = para
        else:
            current = current + "\n\n" + para if current else para
    if current.strip():
        result.append(current.strip())
    return result


def _detect_topic(text: str) -> str:
    text_lower = text.lower()
    best_topic = ""
    best_count = 0
    for topic, keywords in TOPIC_KEYWORDS.items():
        count = sum(text_lower.count(kw.lower()) for kw in keywords)
        if count > best_count:
            best_count = count
            best_topic = topic
    return best_topic


def _detect_entity(text: str) -> str:
    """Return the most mentioned entity in the text."""
    text_lower = text.lower()
    best_entity = ""
    best_count = 0
    for entity in ENTITY_KEYWORDS:
        count = text_lower.count(entity.lower())
        if count > best_count:
            best_count = count
            best_entity = entity
    return best_entity
