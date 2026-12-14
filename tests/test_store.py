from pathlib import Path

from app.rag.embeddings import HashEmbedder
from app.rag.store import VectorStore


def test_hybrid_search(tmp_path: Path):
    store = VectorStore(tmp_path, HashEmbedder())
    store.add_many(
        [
            {"id": "a-000", "title": "DORA", "text": "DORA is the EU digital operational resilience regulation for ICT risk.", "source": "a.md", "url": None, "kind": "library"},
            {"id": "b-000", "title": "Cooking", "text": "Sourdough needs a long cold ferment and a Dutch oven.", "source": "b.md", "url": None, "kind": "library"},
        ]
    )
    hits = store.search("DORA ICT third party", k=2)
    assert hits
    assert hits[0]["id"] == "a-000"
