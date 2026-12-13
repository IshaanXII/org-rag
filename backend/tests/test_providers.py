from math import sqrt
from types import SimpleNamespace

import pytest

from app.agents import orchestrator
from app.config import settings
from app.rag import embeddings
from app.rag.embeddings import EmbeddingError


def fake_client(vectors, indexed=True):
    data = [
        SimpleNamespace(index=index if indexed else None, embedding=vector)
        for index, vector in enumerate(vectors)
    ]
    return SimpleNamespace(embeddings=SimpleNamespace(create=lambda **_: SimpleNamespace(data=data)))


def test_gemini_embeddings_are_truncated_normalized_and_ordered(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "google")
    monkeypatch.setattr(settings, "embedding_dimensions", 3)
    monkeypatch.setattr(settings, "openai_embedding_model", "gemini-embedding-001")
    monkeypatch.setattr(
        embeddings,
        "get_openai_client",
        lambda: fake_client([[0, 3, 0, 99], [4, 0, 0, 99]]),
    )

    vectors = embeddings.embed_texts(["first", "second"])

    assert vectors == [[0.0, 1.0, 0.0], [1.0, 0.0, 0.0]]
    assert all(abs(sqrt(sum(value * value for value in vector)) - 1) < 1e-9 for vector in vectors)


def test_gemini_embeddings_without_indexes_preserve_response_order(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "google")
    monkeypatch.setattr(settings, "embedding_dimensions", 2)
    monkeypatch.setattr(
        embeddings,
        "get_openai_client",
        lambda: fake_client([[1, 0, 9], [0, 1, 9]], indexed=False),
    )

    vectors = embeddings.embed_texts(["first", "second"])

    assert vectors == [[1.0, 0.0], [0.0, 1.0]]


def test_openai_embedding_dimension_mismatch_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "embedding_dimensions", 3)
    monkeypatch.setattr(
        embeddings,
        "get_openai_client",
        lambda: fake_client([[1, 0, 0, 1]]),
    )

    with pytest.raises(EmbeddingError, match="EMBEDDING_DIMENSIONS"):
        embeddings.embed_texts(["text"])


def test_google_tool_message_keeps_thought_signature(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "google")
    call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(name="search_hr", arguments="{}"),
        extra_content={"google": {"thought_signature": "signature"}},
    )
    message = SimpleNamespace(content=None, tool_calls=[call])

    payload = orchestrator._assistant_tool_message(message)

    assert payload["tool_calls"][0]["extra_content"] == call.extra_content


def test_other_providers_do_not_replay_google_extra_content(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(name="search_hr", arguments="{}"),
        extra_content={"google": {"thought_signature": "signature"}},
    )
    message = SimpleNamespace(content=None, tool_calls=[call])

    payload = orchestrator._assistant_tool_message(message)

    assert "extra_content" not in payload["tool_calls"][0]
