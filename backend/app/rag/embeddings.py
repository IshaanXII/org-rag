from functools import lru_cache
from math import sqrt

from openai import OpenAI

from ..config import settings


class EmbeddingError(RuntimeError):
    pass


def _normalize(vector: list[float]) -> list[float]:
    norm = sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


@lru_cache
def get_openai_client() -> OpenAI:
    key_name = "GOOGLE_API_KEY" if settings.provider == "google" else "OPENAI_API_KEY"
    api_key = settings.llm_api_key
    if not api_key:
        hint = (
            "Create a free key at https://aistudio.google.com/apikey and add it to .env."
            if settings.provider == "google"
            else "Add it to the .env file and restart the server."
        )
        raise EmbeddingError(f"{key_name} is not configured. {hint}")

    options: dict = {"api_key": api_key, "timeout": 60.0, "max_retries": 2}
    if base_url := settings.llm_base_url:
        options["base_url"] = base_url
    return OpenAI(**options)


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    try:
        client = get_openai_client()
        vectors: list[list[float]] = []
        batch_size = 32 if settings.provider == "google" else 96
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = client.embeddings.create(
                model=settings.openai_embedding_model,
                input=batch,
                dimensions=settings.embedding_dimensions,
            )
            ordered = list(response.data)
            if all(getattr(item, "index", None) is not None for item in ordered):
                ordered = sorted(ordered, key=lambda item: item.index)
            if len(ordered) != len(batch):
                raise EmbeddingError(
                    f"Embedding model '{settings.openai_embedding_model}' returned "
                    f"{len(ordered)} embeddings for {len(batch)} inputs."
                )
            for item in ordered:
                vector = list(item.embedding)
                if (
                    settings.provider == "google"
                    and len(vector) > settings.embedding_dimensions
                ):
                    vector = vector[: settings.embedding_dimensions]
                if len(vector) != settings.embedding_dimensions:
                    raise EmbeddingError(
                        f"Embedding model '{settings.openai_embedding_model}' returned "
                        f"{len(vector)}-dimensional vectors, but EMBEDDING_DIMENSIONS is "
                        f"{settings.embedding_dimensions}. Update EMBEDDING_DIMENSIONS and "
                        "recreate the vector collections before ingesting documents."
                    )
                vectors.append(_normalize(vector))
        return vectors
    except EmbeddingError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise EmbeddingError(f"Embedding generation failed: {exc}") from exc


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
