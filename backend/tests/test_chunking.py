import re

from app.rag.chunking import chunk_text


def test_empty_text_returns_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n  ") == []


def test_short_text_is_a_single_chunk():
    text = "The leave policy grants 20 days of annual leave."
    assert chunk_text(text) == [text]


def test_long_text_splits_without_empty_chunks():
    paragraph = (
        "This is a sentence about the expense policy. It includes receipts, approvals, "
        "and reimbursement timelines for employees. "
    ) * 40
    chunks = chunk_text(paragraph, chunk_size=500, overlap=80)
    assert len(chunks) > 1
    assert all(chunk.strip() for chunk in chunks)
    assert all(len(chunk) <= 500 for chunk in chunks)


def test_overlap_keeps_context_between_chunks():
    text = " ".join(f"word{i}" for i in range(600))
    chunks = chunk_text(text, chunk_size=400, overlap=100)
    assert len(chunks) > 1
    first_words = set(re.findall(r"word\d+", chunks[0]))
    second_words = set(re.findall(r"word\d+", chunks[1]))
    assert first_words & second_words


def test_prefers_paragraph_boundaries():
    first = "A" * 200
    second = "B" * 200
    text = f"{first}\n\n{second}"
    chunks = chunk_text(text, chunk_size=250, overlap=20)
    assert chunks[0].startswith("A")
    assert chunks[-1].endswith("B")
