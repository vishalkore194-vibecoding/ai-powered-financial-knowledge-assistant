
from app.services.chunking import split_text, split_pages


def test_empty_text_returns_no_chunks():
    assert split_text("") == []
    assert split_text("   ") == []


def test_normal_text_returns_chunks():
    text = "This is a financial document.\nIt contains useful information."

    chunks = split_text(text, chunk_size=100, overlap=10)

    assert len(chunks) == 1
    assert "financial document" in chunks[0]


def test_chunks_respect_size_limit():
    text = " ".join(["financial"] * 100)

    chunks = split_text(text, chunk_size=100, overlap=10)

    assert len(chunks) > 1
    assert all(len(chunk) <= 100 for chunk in chunks)


def test_long_line_is_split():
    text = "A" * 250

    chunks = split_text(text, chunk_size=100, overlap=20)

    assert len(chunks) == 3
    assert all(len(chunk) <= 100 for chunk in chunks)


def test_invalid_chunk_size_raises_error():
    try:
        split_text("Some text", chunk_size=0)
        assert False, "Expected ValueError"
    except ValueError:
        pass


def test_invalid_overlap_raises_error():
    try:
        split_text("Some text", chunk_size=100, overlap=100)
        assert False, "Expected ValueError"
    except ValueError:
        pass


def test_split_pages_preserves_page_numbers():
    pages = [
        "First page contains financial information.",
        "Second page contains tax information."
    ]

    chunks = split_pages(pages, chunk_size=100, overlap=10)

    assert len(chunks) == 2
    assert chunks[0]["page_number"] == 1
    assert chunks[1]["page_number"] == 2



def test_overlap_does_not_make_next_chunk_oversize():
    text = "a" * 90 + "\n" + "b" * 90
    chunks = split_text(text, chunk_size=100, overlap=20)
    assert all(len(chunk) <= 100 for chunk in chunks)
    assert "b" * 90 in chunks[-1]
