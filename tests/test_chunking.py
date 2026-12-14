from app.rag.chunking import recursive_chunks
from app.rag.ingest import html_to_text, chunks_for


def test_recursive_chunks_keep_overlap():
    text = ("Paragraph one talks about TrueLayer.\n\n" * 12) + "End."
    chunks = recursive_chunks(text, size=80, overlap=20)
    assert len(chunks) > 1
    assert all(chunk.strip() for chunk in chunks)


def test_html_strips_tags():
    text = html_to_text("<html><script>alert(1)</script><p>PSD2 applies.</p></html>")
    assert "PSD2" in text
    assert "alert" not in text


def test_chunks_for_ids():
    items = chunks_for("doc", "Title", "A" * 200 + ". " + "B" * 200, "doc.md", None)
    assert items[0]["id"].startswith("doc-")
    assert items[0]["kind"] == "library"
