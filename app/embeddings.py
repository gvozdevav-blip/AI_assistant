import os
import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = "bge-m3"

def embed(texts:list[str]) -> list[list[float]]:
    resp = httpx.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts},
        timeout = 600
    )

    resp.raise_for_status()

    return resp.json()["embeddings"]