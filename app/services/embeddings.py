from threading import Lock

_model = None
_model_lock = Lock()


def get_embedding_model():
    global _model

    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(
                    "sentence-transformers/all-MiniLM-L6-v2"
                )

    return _model


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    model = get_embedding_model()

    vectors = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    return vectors.tolist()


def generate_single_embedding(text: str) -> list[float]:
    if not text.strip():
        raise ValueError("Text cannot be empty.")

    return generate_embeddings([text])[0]
