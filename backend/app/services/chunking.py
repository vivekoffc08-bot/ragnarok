import re


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text: str, size: int = 1000, overlap: int = 150) -> list[dict]:
    """Split near paragraph/sentence boundaries, carrying a bounded overlap."""
    text = clean_text(text)
    if not text:
        return []
    if overlap < 0 or size <= 0 or overlap >= size:
        raise ValueError("Require size > overlap >= 0")

    paragraphs = re.split(r"\n\s*\n", text)
    spans: list[tuple[int, int]] = []
    cursor = 0
    for paragraph in paragraphs:
        start = text.find(paragraph, cursor)
        if start < 0:
            continue
        end = start + len(paragraph)
        if paragraph.strip():
            spans.append((start, end))
        cursor = end

    chunks: list[dict] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = max(text.rfind("\n\n", start, end), text.rfind(". ", start, end))
            if boundary > start + size // 2:
                end = boundary + (2 if text[boundary:boundary + 2] == ". " else 0)
        body = text[start:end].strip()
        if body:
            chunks.append({"content": body, "start_char": start, "end_char": end})
        if end >= len(text):
            break
        next_start = max(end - overlap, start + 1)
        start = next_start
    return chunks
