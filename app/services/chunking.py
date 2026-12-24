def split_text(
    text: str,
    chunk_size: int = 1500,
    overlap: int = 200
):
    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid overlap value")

    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = [line.strip() for line in text.split("\n") if line.strip()]

    chunks = []
    current_chunk = ""

    for line in lines:
        if len(line) > chunk_size:
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = ""

            start = 0
            while start < len(line):
                end = min(start + chunk_size, len(line))
                piece = line[start:end].strip()

                if piece:
                    chunks.append(piece)

                if end >= len(line):
                    break

                start = end - overlap

            continue

        candidate = current_chunk + "\n" + line if current_chunk else line

        if len(candidate) <= chunk_size:
            current_chunk = candidate
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())

            overlap_text = current_chunk[-overlap:] if overlap > 0 else ""

            if overlap_text and " " in overlap_text:
                overlap_text = overlap_text[overlap_text.find(" ") + 1:]

            # The overlap must fit alongside the next complete line.
            available = chunk_size - len(line) - 1
            overlap_text = overlap_text[-available:] if available > 0 else ""
            current_chunk = overlap_text + "\n" + line if overlap_text else line

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


def split_pages(pages, chunk_size=1500, overlap=200):
    all_chunks = []

    for page_number, page_text in enumerate(pages, start=1):
        page_chunks = split_text(page_text, chunk_size, overlap)

        for chunk in page_chunks:
            all_chunks.append({
                "page_number": page_number,
                "chunk_text": chunk
            })

    return all_chunks