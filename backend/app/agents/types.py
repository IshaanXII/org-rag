from dataclasses import dataclass


class AgentError(RuntimeError):
    pass


@dataclass
class ChatResult:
    answer: str
    sources: list[dict]
    agents_used: list[str]
    warnings: list[str]
