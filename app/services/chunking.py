
def split_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 200
):
    if not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be non-negative and smaller than chunk_size"
        )

    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + chunk_size, text_length)

        if end < text_length:
            boundary = text.rfind(" ", start, end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        # Stop after processing the final chunk.
        if end >= text_length:
            break

        next_start = end - overlap

        # Ensure the loop always makes forward progress.
        if next_start <= start:
            next_start = end

        start = next_start

    return chunks
