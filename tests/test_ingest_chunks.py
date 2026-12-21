from justino.ingest import chunk_text


def test_chunk_respects_limit():
    text = "\n".join(f"Parágrafo {i}. " + "x" * 300 for i in range(10))
    assert all(len(c) <= 700 for c in chunk_text(text))


def test_chunk_keeps_short_text_whole():
    assert chunk_text("Art. 1º Curto.") == ["Art. 1º Curto."]


def test_chunk_never_empty():
    assert chunk_text("   ") == ["   "] or chunk_text("   ")
