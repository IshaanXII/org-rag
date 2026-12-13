from types import SimpleNamespace

from app.agents import orchestrator
from app.agents.orchestrator import (
    _create_completion,
    build_sources,
    dedupe_chunks,
    is_smalltalk,
    looks_org_related,
    select_evidence,
)
from app.agents.types import AgentError
from app.rag.vectorstores.base import RetrievedChunk


def make_chunk(document_id: int, chunk_index: int, score: float, department="hr"):
    return RetrievedChunk(
        chunk_id=f"{department}:{document_id}:{chunk_index}",
        document_id=document_id,
        filename=f"doc-{document_id}.md",
        department_slug=department,
        department_name=department.upper(),
        chunk_index=chunk_index,
        visibility="internal",
        content=f"Content for {document_id}-{chunk_index}. " * 60,
        score=score,
    )


def test_dedupe_keeps_highest_scoring_copy():
    low = make_chunk(1, 0, 0.4)
    high = make_chunk(1, 0, 0.9)
    assert dedupe_chunks([low, high]) == [high]


def test_select_evidence_limits_documents_and_total():
    chunks = [make_chunk(1, index, 1 - index * 0.05) for index in range(5)]
    selected = select_evidence(chunks, limit=10)
    assert len(selected) == 3
    assert [chunk.chunk_index for chunk in selected] == [0, 1, 2]

    many = [make_chunk(document_id, 0, 0.9 - document_id * 0.01) for document_id in range(20)]
    assert len(select_evidence(many, limit=10)) == 10


def test_build_sources_numbers_and_truncates():
    sources = build_sources([make_chunk(1, 0, 0.75), make_chunk(2, 0, 0.5)])
    assert [source["n"] for source in sources] == [1, 2]
    assert sources[0]["department"] == "HR"
    assert len(sources[0]["snippet"]) <= 500


def test_smalltalk_detection():
    assert is_smalltalk("Hello there")
    assert is_smalltalk("Thanks!")
    assert not is_smalltalk("What is the leave policy for new employees?")


def test_org_related_detection():
    departments = [
        SimpleNamespace(name="Human Resources", slug="hr"),
        SimpleNamespace(name="Finance & Accounts", slug="finance"),
    ]
    assert looks_org_related("How many vacation days do I get?", departments)
    assert looks_org_related("What does finance say about budget approvals?", departments)
    assert not looks_org_related("Explain the CAP theorem in distributed systems", departments)


class FakeRateLimitError(Exception):
    status_code = 429


def make_fake_client(failures: int, message: str):
    state = {"calls": 0}

    class Completions:
        def create(self, **_kwargs):
            state["calls"] += 1
            if state["calls"] <= failures:
                raise FakeRateLimitError(message)
            return "ok"

    return SimpleNamespace(chat=SimpleNamespace(completions=Completions())), state


def test_completion_retries_rate_limits(monkeypatch):
    client, state = make_fake_client(1, "429 quota exceeded; retry in 0.1s")
    monkeypatch.setattr(orchestrator.time, "sleep", lambda _seconds: None)
    assert _create_completion(client, model="test") == "ok"
    assert state["calls"] == 2


def test_completion_stops_on_daily_quota(monkeypatch):
    client, state = make_fake_client(3, "429 daily quota exceeded")
    monkeypatch.setattr(orchestrator.time, "sleep", lambda _seconds: None)
    try:
        _create_completion(client, model="test")
    except AgentError as exc:
        assert "daily quota" in str(exc).lower()
    else:
        raise AssertionError("Expected AgentError for daily quota")
    assert state["calls"] == 1
