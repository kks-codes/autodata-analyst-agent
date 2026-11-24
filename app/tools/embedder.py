from fastembed import TextEmbedding

# Load the model once. The first run downloads it (about 130 MB), so it's slow only once.
_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn a list of strings into a list of vectors (lists of floats)."""
    return [vec.tolist() for vec in _model.embed(texts)]


def embed_query(text: str) -> list[float]:
    """Embed one search question."""
    return embed_texts([text])[0]


if __name__ == "__main__":
    v = embed_query("What is the refund policy?")
    print("vector length:", len(v))
    print("first 5 numbers:", v[:5])