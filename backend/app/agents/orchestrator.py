import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .. import models
from ..config import settings
from ..rag.embeddings import EmbeddingError, get_openai_client
from ..rag.vectorstores.base import RetrievedChunk
from ..security import allowed_visibilities
from .department import DepartmentAgent
from .prompts import (
    EVIDENCE_HEADER,
    NO_EVIDENCE_NOTE,
    ROUTER_SYSTEM_PROMPT,
    SYNTHESIS_SYSTEM_PROMPT,
    WARNINGS_HEADER,
    format_department_lines,
    today,
)
from .types import AgentError, ChatResult

logger = logging.getLogger(__name__)

SMALLTALK_PATTERN = re.compile(
    r"^(hi|hello|hey|good\s+(morning|afternoon|evening)|thanks|thank\s+you|"
    r"who\s+are\s+you|what\s+can\s+you\s+do|help)\b",
    re.IGNORECASE,
)

ORG_KEYWORD_PATTERN = re.compile(
    r"\b("
    r"polic(y|ies)|leave|vacation|holiday|payroll|salary|salaries|compensation|benefits?|"
    r"insurance|onboarding|offboarding|performance|appraisal|expenses?|reimbursement|"
    r"invoices?|budget|finance|financial|tax|audit|contracts?|legal|compliance|privacy|"
    r"lawsuit|court|vpn|laptops?|software|access|security|incident|servers?|network|"
    r"procurement|vendors?|logistics|facilities|office|travel|campaign|brand|marketing|"
    r"customers?|sales|pricing|proposals?|procedures?|guidelines?|handbook|documents?|"
    r"reports?|training|meeting|company|organization|internal|hr|department|employee"
    r")\b",
    re.IGNORECASE,
)


def is_smalltalk(question: str) -> bool:
    stripped = question.strip()
    return len(stripped.split()) <= 10 and bool(SMALLTALK_PATTERN.match(stripped))


def looks_org_related(question: str, departments: list[models.Department]) -> bool:
    lowered = question.lower()
    if ORG_KEYWORD_PATTERN.search(lowered):
        return True
    for department in departments:
        if department.name.lower() in lowered or department.slug.lower() in lowered:
            return True
    return False


def dedupe_chunks(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    best: dict[tuple[str, int, int], RetrievedChunk] = {}
    for chunk in chunks:
        key = (chunk.department_slug, chunk.document_id, chunk.chunk_index)
        if key not in best or chunk.score > best[key].score:
            best[key] = chunk
    return list(best.values())


def select_evidence(chunks: list[RetrievedChunk], limit: int) -> list[RetrievedChunk]:
    ranked = sorted(dedupe_chunks(chunks), key=lambda chunk: chunk.score, reverse=True)
    per_document: dict[tuple[str, int], int] = {}
    selected: list[RetrievedChunk] = []
    for chunk in ranked:
        document_key = (chunk.department_slug, chunk.document_id)
        count = per_document.get(document_key, 0)
        if count >= 3:
            continue
        selected.append(chunk)
        per_document[document_key] = count + 1
        if len(selected) >= limit:
            break
    return selected


def build_sources(evidence: list[RetrievedChunk]) -> list[dict]:
    sources = []
    for index, chunk in enumerate(evidence, start=1):
        snippet = chunk.content.strip()
        if len(snippet) > 500:
            snippet = snippet[:497].rstrip() + "..."
        sources.append(
            {
                "n": index,
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "department": chunk.department_name,
                "department_slug": chunk.department_slug,
                "filename": chunk.filename,
                "chunk_index": chunk.chunk_index,
                "visibility": chunk.visibility,
                "snippet": snippet,
                "score": round(float(chunk.score), 4),
            }
        )
    return sources


def _history_messages(history: list[dict]) -> list[dict]:
    messages = []
    for item in history[-6:]:
        role = item.get("role")
        content = (item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:1500]})
    return messages


def _tool_summary(agent: DepartmentAgent, chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return f"No accessible passages found in the {agent.name} knowledge base."
    lines = [f"Found {len(chunks)} relevant passage(s) in the {agent.name} knowledge base:"]
    for chunk in chunks:
        snippet = re.sub(r"\s+", " ", chunk.content).strip()[:280]
        lines.append(
            f"- {chunk.filename} (chunk {chunk.chunk_index}, visibility {chunk.visibility}, "
            f"score {chunk.score:.2f}): {snippet}"
        )
    return "\n".join(lines)


def _assistant_tool_message(message) -> dict:
    tool_calls = []
    for call in message.tool_calls:
        payload = {
            "id": call.id,
            "type": "function",
            "function": {
                "name": call.function.name,
                "arguments": call.function.arguments or "{}",
            },
        }
        if settings.provider == "google":
            extra_content = getattr(call, "extra_content", None)
            if extra_content is None:
                extra_content = (getattr(call, "model_extra", None) or {}).get("extra_content")
            if extra_content is not None:
                payload["extra_content"] = extra_content
        tool_calls.append(payload)
    return {"role": "assistant", "content": message.content or "", "tool_calls": tool_calls}


def _reasoning_options() -> dict:
    if settings.provider == "google":
        effort = settings.llm_reasoning_effort.strip()
        if effort:
            return {"reasoning_effort": effort}
    return {}


def _is_rate_limit(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    text = str(exc)
    return status == 429 or "429" in text or "RESOURCE_EXHAUSTED" in text


def _retry_delay_seconds(exc: Exception, attempt: int) -> float:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or {}
    retry_after = headers.get("retry-after") or headers.get("Retry-After")
    if retry_after:
        try:
            return min(max(float(retry_after), 1.0), 65.0)
        except ValueError:
            pass

    text = str(exc)
    for pattern in (
        r"retry in ([0-9.]+)s",
        r"retryDelay['\"]?\s*:\s*['\"]?([0-9.]+)s",
    ):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return min(max(float(match.group(1)) + 1.5, 2.0), 65.0)
    return min(15.0 * (attempt + 1), 60.0)


def _create_completion(client, **kwargs):
    """Call the model, waiting out free-tier 429 responses instead of failing fast."""
    attempts = 3
    for attempt in range(attempts):
        try:
            return client.chat.completions.create(**kwargs)
        except Exception as exc:  # noqa: BLE001
            if not _is_rate_limit(exc):
                raise
            text = str(exc).lower()
            if "per day" in text or "daily" in text:
                raise AgentError(
                    "The Gemini free-tier daily quota is exhausted. Try again after the quota resets."
                ) from exc
            if attempt == attempts - 1:
                raise AgentError(
                    "The Gemini free-tier rate limit was reached. Wait about a minute and try again."
                ) from exc
            delay = _retry_delay_seconds(exc, attempt)
            logger.warning(
                "Gemini rate limit reached; retrying in %.1f seconds (attempt %s/%s).",
                delay,
                attempt + 1,
                attempts,
            )
            time.sleep(delay)
    raise AgentError("The model could not complete the request.")


class Orchestrator:
    def __init__(self) -> None:
        self.max_steps = settings.max_agent_steps

    def answer(
        self,
        *,
        question: str,
        departments: list[models.Department],
        user: models.User,
        history: list[dict],
    ) -> ChatResult:
        try:
            client = get_openai_client()
        except EmbeddingError as exc:
            raise AgentError(str(exc)) from exc

        agents = [DepartmentAgent(department) for department in departments]
        agent_by_tool = {agent.tool_name: agent for agent in agents}

        chunks: list[RetrievedChunk] = []
        agents_used: list[str] = []
        warnings: list[str] = []
        tool_calls_made = False

        if agents:
            chunks, agents_used, warnings, tool_calls_made = self._route(
                client=client,
                question=question,
                history=history,
                agents=agents,
                agent_by_tool=agent_by_tool,
                user=user,
            )

        smalltalk = is_smalltalk(question) and not looks_org_related(question, departments)
        if (
            not chunks
            and agents
            and not smalltalk
            and (tool_calls_made or looks_org_related(question, departments))
        ):
            fallback_chunks, fallback_agents, fallback_warnings = self._fallback_search(
                question=question,
                agents=agents,
                user=user,
            )
            chunks.extend(fallback_chunks)
            for name in fallback_agents:
                if name not in agents_used:
                    agents_used.append(name)
            for warning in fallback_warnings:
                if warning not in warnings:
                    warnings.append(warning)

        evidence = select_evidence(chunks, settings.max_evidence_chunks)
        answer = self._synthesize(
            client=client,
            question=question,
            history=history,
            evidence=evidence,
            warnings=warnings,
        )
        return ChatResult(
            answer=answer,
            sources=build_sources(evidence),
            agents_used=agents_used,
            warnings=warnings,
        )

    def _route(self, *, client, question, history, agents, agent_by_tool, user):
        tools = [agent.tool_spec for agent in agents]
        system_prompt = ROUTER_SYSTEM_PROMPT.format(
            app_name=settings.app_name,
            department_lines=format_department_lines([agent.department for agent in agents]),
        )
        messages: list[dict] = [{"role": "system", "content": system_prompt}]
        messages.extend(_history_messages(history))
        messages.append(
            {
                "role": "user",
                "content": (
                    f"{question}\n\n"
                    "(Routing instruction: call the search tools for the departments most likely "
                    "to hold the answer. Do not answer the question yourself.)"
                ),
            }
        )

        chunks: list[RetrievedChunk] = []
        agents_used: list[str] = []
        warnings: list[str] = []
        tool_calls_made = False

        for _step in range(self.max_steps):
            try:
                response = _create_completion(
                    client,
                    model=settings.openai_chat_model,
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    temperature=0.0,
                    **_reasoning_options(),
                )
            except AgentError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise AgentError(f"Agent routing failed: {exc}") from exc

            message = response.choices[0].message
            if not message.tool_calls:
                break

            tool_calls_made = True
            messages.append(_assistant_tool_message(message))

            for call in message.tool_calls:
                agent = agent_by_tool.get(call.function.name)
                if agent is None:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": f"Unknown tool '{call.function.name}'.",
                        }
                    )
                    continue

                try:
                    arguments = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                query = str(arguments.get("query") or question).strip() or question

                try:
                    result = agent.search(
                        query,
                        allowed_visibilities(user, agent.department),
                        settings.top_k,
                    )
                except Exception as exc:  # noqa: BLE001
                    warning = f"{agent.name} search failed: {str(exc)[:300]}"
                    if warning not in warnings:
                        warnings.append(warning)
                    logger.warning("Department agent %s failed: %s", agent.name, exc)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": f"Search unavailable for {agent.name}.",
                        }
                    )
                    continue

                chunks.extend(result)
                if result and agent.name not in agents_used:
                    agents_used.append(agent.name)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": _tool_summary(agent, result)[:4000],
                    }
                )

        return chunks, agents_used, warnings, tool_calls_made

    def _fallback_search(self, *, question, agents, user):
        chunks: list[RetrievedChunk] = []
        agents_used: list[str] = []
        warnings: list[str] = []

        def search(agent: DepartmentAgent):
            try:
                return (
                    agent,
                    agent.search(question, allowed_visibilities(user, agent.department), 2),
                    None,
                )
            except Exception as exc:  # noqa: BLE001
                return agent, [], f"{agent.name} search failed: {str(exc)[:300]}"

        with ThreadPoolExecutor(max_workers=min(4, len(agents))) as executor:
            futures = [executor.submit(search, agent) for agent in agents]
            for future in as_completed(futures):
                agent, result, warning = future.result()
                if warning:
                    if warning not in warnings:
                        warnings.append(warning)
                    logger.warning(warning)
                    continue
                if result:
                    chunks.extend(result)
                    if agent.name not in agents_used:
                        agents_used.append(agent.name)

        ordered_agents = [agent.name for agent in agents if agent.name in agents_used]
        return chunks, ordered_agents, warnings

    def _synthesize(self, *, client, question, history, evidence, warnings) -> str:
        system_prompt = SYNTHESIS_SYSTEM_PROMPT.format(
            app_name=settings.app_name,
            today=today(),
        )

        if evidence:
            blocks = [EVIDENCE_HEADER]
            for index, chunk in enumerate(evidence, start=1):
                content = chunk.content.strip()
                if len(content) > 1800:
                    content = content[:1797].rstrip() + "..."
                blocks.append(
                    f"[{index}] Department: {chunk.department_name} | File: {chunk.filename} | "
                    f"Chunk: {chunk.chunk_index} | Visibility: {chunk.visibility}\n{content}"
                )
            system_prompt += "\n\n" + "\n\n".join(blocks)
        else:
            system_prompt += "\n\n" + NO_EVIDENCE_NOTE

        if warnings:
            system_prompt += "\n\n" + WARNINGS_HEADER + "\n" + "\n".join(
                f"- {warning}" for warning in warnings
            )

        messages: list[dict] = [{"role": "system", "content": system_prompt}]
        messages.extend(_history_messages(history))
        messages.append({"role": "user", "content": question})

        try:
            response = _create_completion(
                client,
                model=settings.openai_chat_model,
                messages=messages,
                temperature=0.2,
                max_tokens=4096 if settings.provider == "google" else 1600,
                **_reasoning_options(),
            )
        except AgentError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise AgentError(f"Answer generation failed: {exc}") from exc

        answer = (response.choices[0].message.content or "").strip()
        if not answer:
            raise AgentError("The language model returned an empty response. Please try again.")
        return answer


_orchestrator: Orchestrator | None = None


def get_orchestrator() -> Orchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = Orchestrator()
    return _orchestrator
