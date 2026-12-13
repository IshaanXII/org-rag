import re


def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 200) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph/sentence boundaries."""
    if not text or not text.strip():
        return []
    text = text.replace("\r\n", "\n").strip()
    if len(text) <= chunk_size:
        return [text]

    min_boundary = max(int(chunk_size * 0.55), 1)
    chunks: list[str] = []
    start = 0
    seen: set[str] = set()

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            window_start = start + min_boundary
            split = text.rfind("\n\n", window_start, end)
            if split == -1:
                split = text.rfind("\n", window_start, end)
            if split == -1:
                split = max(
                    text.rfind(". ", window_start, end),
                    text.rfind("? ", window_start, end),
                    text.rfind("! ", window_start, end),
                )
                if split != -1:
                    split += 1
            if split == -1:
                split = text.rfind(" ", window_start, end)
            if split != -1:
                end = split

        chunk = text[start:end].strip()
        if chunk and chunk not in seen:
            seen.add(chunk)
            chunks.append(chunk)

        if end >= len(text):
            break
        next_start = max(end - overlap, start + 1)
        start = next_start

    return chunks


def estimate_tokens(text: str) -> int:
    """Rough token estimate (about 4 characters per token for English)."""
    return max(1, len(re.findall(r"\S+", text)))
