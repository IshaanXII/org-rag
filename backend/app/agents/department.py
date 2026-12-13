from .. import models
from ..rag.embeddings import EmbeddingError, embed_query
from ..rag.vectorstores.base import RetrievedChunk, VectorStoreError
from ..rag.vectorstores.factory import get_vector_store


class DepartmentAgent:
    """A specialist retrieval agent that owns one department's knowledge base."""

    def __init__(self, department: models.Department) -> None:
        self.department = department
        self.slug = department.slug
        self.name = department.name

    @property
    def tool_name(self) -> str:
        return f"search_{self.slug.replace('-', '_')}"

    @property
    def tool_spec(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.tool_name,
                "description": (
                    f"Search the {self.name} knowledge base. Covers: "
                    f"{self.department.description or 'department documents and policies'}. "
                    f"Use this agent for questions about {self.name} topics. "
                    "Only passages the current user is authorised to read are returned."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": (
                                "A focused search query with the key terms and entities "
                                "needed to answer the user's question."
                            ),
                        }
                    },
                    "required": ["query"],
                },
            },
        }

    def search(self, query: str, allowed_visibilities: list[str], top_k: int) -> list[RetrievedChunk]:
        try:
            embedding = embed_query(query)
            store = get_vector_store(self.department.backend)
            chunks = store.query(
                department_slug=self.slug,
                query_embedding=embedding,
                top_k=top_k,
                allowed_visibilities=allowed_visibilities,
            )
        except (EmbeddingError, VectorStoreError) as exc:
            raise type(exc)(f"{self.name}: {exc}") from exc

        for chunk in chunks:
            chunk.department_name = self.name
            chunk.department_slug = self.slug
        return chunks
