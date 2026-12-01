# Author: Amol Navgire
import hashlib
import math
import time
from httpx import Client, HTTPError

from app.core.config import get_settings


class MockEmbeddingProvider:
    name = "mock"

    def __init__(self, dimensions: int = 384):
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        import re
        vectors = []
        for text in texts:
            values = [0.0] * self.dimensions
            tokens = re.findall(r"[a-zA-Z0-9$]+", text.lower())
            for token in tokens:
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                index = int.from_bytes(digest[:4], "big") % self.dimensions
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                values[index] += sign
            norm = math.sqrt(sum(value * value for value in values)) or 1.0
            vectors.append([value / norm for value in values])
        return vectors


class OpenAIEmbeddingProvider:
    name = "openai-compatible"

    def __init__(self, model: str, dimensions: int, api_key: str, api_base: str):
        self.model = model
        self.dimensions = dimensions
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.api_key:
            raise RuntimeError("Embedding API key is not configured")
        with Client(timeout=30.0) as client:
            for attempt in range(3):
                try:
                    response = client.post(
                        f"{self.api_base}/embeddings",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json={"model": self.model, "input": texts, "dimensions": self.dimensions},
                    )
                    response.raise_for_status()
                    data = response.json()["data"]
                    vectors = [item["embedding"] for item in sorted(data, key=lambda item: item["index"])]
                    if len(vectors) != len(texts):
                        raise RuntimeError("Embedding provider returned an incomplete batch")
                    if any(len(vector) != self.dimensions for vector in vectors):
                        raise RuntimeError("Embedding provider returned an incompatible dimension")
                    return vectors
                except HTTPError as exc:
                    retryable = exc.response is None or exc.response.status_code == 429 or exc.response.status_code >= 500
                    if not retryable or attempt == 2:
                        raise RuntimeError("Embedding provider request failed") from exc
                    time.sleep(2 ** attempt)


def get_embedding_provider():
    settings = get_settings()
    if settings.embedding_provider == "mock":
        return MockEmbeddingProvider(settings.embedding_dimensions)
    return OpenAIEmbeddingProvider(
        settings.embedding_model,
        settings.embedding_dimensions,
        settings.embedding_api_key,
        settings.embedding_api_base or settings.openai_api_base or "https://api.openai.com/v1",
    )
