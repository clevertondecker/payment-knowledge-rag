"""
Content curation assistant — suggests where to place new content
and can automatically insert it into the knowledge base document.
Uses Mistral (via Ollama) for better reasoning on structural tasks.
"""

import re
import json
import requests
from pathlib import Path

from app.retrieval.hybrid_search import hybrid_search

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "mistral"

DOC_PATH = Path("docs/payments_knowledge_base.md")

SYSTEM_PROMPT = """You are a technical documentation editor for payment systems.
Your task is to analyze new content and suggest where it should be inserted in the existing document.

Rules:
- Answer in English
- Be objective and direct
- Analyze whether the content already exists (fully, partially, or not)
- If it fully exists, say not to insert
- If it partially exists, suggest which section to edit and what to add
- If it doesn't exist, suggest creating a new section and where to position it
- Suggest a heading (## Title) if it's a new section"""

AUTO_INSERT_PROMPT = """You are a technical documentation editor for payment systems.
Your task is to decide EXACTLY how to insert new content into the existing document.

Respond ONLY with valid JSON, no markdown, no explanation. The format:

If CREATING a new section:
{{"action": "CREATE", "after_section": "## X. Title of previous section", "heading": "## N. New title", "body": "Content formatted in markdown"}}

If EDITING an existing section (appending content):
{{"action": "EDIT", "target_section": "## X. Section title", "append_content": "Additional content formatted in markdown"}}

If the content already exists and should not be inserted:
{{"action": "SKIP", "reason": "Reason"}}

Rules for body/append_content:
- Format in markdown (use ### for sub-headings, - for lists)
- Maintain the style of the existing document
- Do not repeat information that already exists"""


def _get_existing_sections() -> list[str]:
    """Read the current document and extract section headings."""
    if not DOC_PATH.exists():
        return []
    text = DOC_PATH.read_text(encoding="utf-8")
    sections = []
    for line in text.split("\n"):
        if line.startswith("## "):
            sections.append(line.strip())
    return sections


def _read_document() -> str:
    """Read the full document."""
    if not DOC_PATH.exists():
        return ""
    return DOC_PATH.read_text(encoding="utf-8")


def _call_ollama(system: str, prompt: str) -> str:
    """Call Ollama with Mistral model."""
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "system": system,
            "prompt": prompt,
            "stream": False,
        },
    )
    response.raise_for_status()
    return response.json()["response"]


def _parse_json_response(text: str) -> dict:
    """Extract JSON from LLM response, handling markdown code blocks."""
    # Try to find JSON in code block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    # Try direct parse
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError(f"Could not parse JSON from response: {text[:200]}")


def _insert_section(doc_text: str, after_section: str, heading: str, body: str) -> str:
    """Insert a new section after the specified section."""
    lines = doc_text.split("\n")
    insert_idx = None

    # Find the end of the target section (next ## or end of file)
    found_target = False
    for i, line in enumerate(lines):
        if line.strip() == after_section.strip():
            found_target = True
            continue
        if found_target and line.startswith("## "):
            insert_idx = i
            break

    if insert_idx is None and found_target:
        insert_idx = len(lines)  # Insert at end

    if insert_idx is None:
        # Section not found — append at end
        insert_idx = len(lines)

    new_section = f"\n{heading}\n\n{body}\n"
    lines.insert(insert_idx, new_section)
    return "\n".join(lines)


def _append_to_section(doc_text: str, target_section: str, content: str) -> str:
    """Append content to an existing section."""
    lines = doc_text.split("\n")
    insert_idx = None

    # Find the end of the target section (next ## or end of file)
    found_target = False
    for i, line in enumerate(lines):
        if line.strip() == target_section.strip():
            found_target = True
            continue
        if found_target and line.startswith("## "):
            insert_idx = i
            break

    if insert_idx is None and found_target:
        insert_idx = len(lines)

    if insert_idx is None:
        insert_idx = len(lines)

    lines.insert(insert_idx, f"\n{content}\n")
    return "\n".join(lines)


def suggest_placement(new_content: str) -> dict:
    """Analyze new content and suggest where to place it."""
    sections = _get_existing_sections()
    sections_text = "\n".join(sections) if sections else "(empty document)"

    results = hybrid_search(new_content[:500], top_k=3)
    similar_text = ""
    if results:
        similar_text = "\n\n".join(
            f"[Section: {r.section}] (similarity: {r.score:.4f})\n{r.content[:300]}"
            for r in results
        )
    else:
        similar_text = "(no similar excerpts found)"

    prompt = f"""EXISTING SECTIONS IN THE DOCUMENT:
{sections_text}

EXCERPTS MOST SIMILAR TO THE NEW CONTENT:
{similar_text}

NEW CONTENT TO INSERT:
{new_content}

Analyze and answer:
1. Does this content already exist in the document? (FULLY, PARTIALLY, or NO)
2. Recommended action: SKIP, EDIT existing section, or CREATE new section?
3. If EDIT: which section and what to add?
4. If CREATE: suggested heading and position (after which section?)
5. Brief justification"""

    print("Analyzing content with Mistral...")
    suggestion = _call_ollama(SYSTEM_PROMPT, prompt)

    return {
        "suggestion": suggestion,
        "similar_sections": [
            {"section": r.section, "score": round(r.score, 4)}
            for r in results
        ],
    }


def add_content(new_content: str) -> dict:
    """Automatically analyze, insert content into the document, and re-ingest."""
    sections = _get_existing_sections()
    sections_text = "\n".join(sections) if sections else "(empty document)"

    results = hybrid_search(new_content[:500], top_k=3)
    similar_text = ""
    if results:
        similar_text = "\n\n".join(
            f"[Section: {r.section}]\n{r.content[:300]}"
            for r in results
        )
    else:
        similar_text = "(no similar excerpts found)"

    prompt = f"""EXISTING SECTIONS IN THE DOCUMENT:
{sections_text}

EXCERPTS MOST SIMILAR TO THE NEW CONTENT:
{similar_text}

NEW CONTENT TO INSERT:
{new_content}

Decide the action and respond ONLY with valid JSON."""

    # 1. Ask Mistral what to do
    print("Analyzing content with Mistral...")
    raw_response = _call_ollama(AUTO_INSERT_PROMPT, prompt)

    try:
        decision = _parse_json_response(raw_response)
    except (json.JSONDecodeError, ValueError) as e:
        return {
            "action": "ERROR",
            "message": f"Mistral returned an invalid response: {str(e)}",
            "raw_response": raw_response,
        }

    action = decision.get("action", "SKIP")

    # 2. Execute the action
    if action == "SKIP":
        return {
            "action": "SKIP",
            "message": decision.get("reason", "Content already exists in the document."),
        }

    doc_text = _read_document()

    if action == "CREATE":
        new_doc = _insert_section(
            doc_text,
            decision["after_section"],
            decision["heading"],
            decision["body"],
        )
        DOC_PATH.write_text(new_doc, encoding="utf-8")
        result_msg = f"Section created: {decision['heading']}"

    elif action == "EDIT":
        new_doc = _append_to_section(
            doc_text,
            decision["target_section"],
            decision["append_content"],
        )
        DOC_PATH.write_text(new_doc, encoding="utf-8")
        result_msg = f"Content added to section: {decision['target_section']}"

    else:
        return {
            "action": "ERROR",
            "message": f"Unknown action: {action}",
        }

    # 3. Re-ingest the document
    print("Re-ingesting document...")
    from app.ingest.embeddings import ingest_file
    doc_id = ingest_file(str(DOC_PATH))

    return {
        "action": action,
        "message": result_msg,
        "document_id": doc_id,
        "decision": decision,
    }
