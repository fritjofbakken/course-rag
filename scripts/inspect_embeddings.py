"""Look inside the vector space (step 0.13). A learning and debugging tool, not part of the product.

(a) nearest neighbours of a few chunks, (b) cosine of hand-picked word and chunk pairs,
(c) a 2D PCA plot of all chunks.
Run: uv run --group inspect python scripts/inspect_embeddings.py   (needs Ollama for the word pairs)
"""

from course_rag.config import index_path
from course_rag.embed import OllamaEmbedder
from course_rag.index import load_index
from course_rag.search import cosine

# (a) Which chunks lie closest to these? One lecture slide, one lab page, one code file.
NEIGHBOUR_IDS = [
    "DAT575:Lectures/myL5-deadlocks.pdf:p15",
    "DAT575:Labs/Lab2/lab2.pdf:p5",
    "DAT575:Labs/Lab2/routing_template.cpp:L1-30",
]

# (b) Word pairs: same concept in two languages, look-alike words, unrelated words.
WORD_PAIRS = [
    ("deadlock", "dödläge"),
    ("deadlock", "livelock"),
    ("deadlock", "banana"),
    ("router", "switch"),
    ("virtual channel", "virtuell kanal"),
    ("wormhole flow control", "chocolate cake recipe"),
]

# (b) Chunk pairs from the error analysis: q04's winner p.5 vs the expected p.32 (near-duplicates?).
CHUNK_PAIRS = [
    ("DAT575:Lectures/myL3-routing.pdf:p5", "DAT575:Lectures/myL3-routing.pdf:p32"),
    ("DAT575:Lectures/myL3-routing.pdf:p30", "DAT575:Lectures/myL3-routing.pdf:p32"),
]


def short(chunk: dict, n: int = 80) -> str:
    return " ".join(chunk["text"].split())[:n]


def main() -> None:
    index = load_index(index_path())
    by_id = {c["id"]: c for c in index["chunks"]}

    print("(a) Nearest neighbours (cosine between stored chunk vectors)")
    for cid in NEIGHBOUR_IDS:
        me = by_id[cid]
        scored = sorted(((cosine(me["vector"], c["vector"]), c) for c in index["chunks"] if c["id"] != cid),
                        key=lambda pair: pair[0], reverse=True)
        print(f"\n  {cid.split(':', 1)[1]}: {short(me)!r}")
        for score, c in scored[:5]:
            print(f"    {score:.3f}  {c['id'].split(':', 1)[1]:42} {short(c, 60)!r}")
        print(f"    ...  farthest: {scored[-1][0]:.3f}  {scored[-1][1]['id'].split(':', 1)[1]}")

    print("\n(b) Chunk pairs")
    for a, b in CHUNK_PAIRS:
        print(f"    {cosine(by_id[a]['vector'], by_id[b]['vector']):.3f}  {a.split(':', 1)[1]} <-> {b.split(':', 1)[1]}")

    print("\n(b) Word pairs (embedded now with the index's model)")
    embedder = OllamaEmbedder(index["model"], prefix_version=0)  # word pairs: raw text, as measured in 0.13
    for a, b in WORD_PAIRS:
        print(f"    {cosine(embedder.embed_query(a), embedder.embed_query(b)):.3f}  {a!r} <-> {b!r}")

    pca_plot(index["chunks"])


def doc_type(file: str) -> str:
    """Colour group for the plot, from the path (good enough for one course)."""
    if not file.endswith((".pdf", ".docx")):
        return "code/config"
    return "lecture" if file.startswith("Lectures/") else "lab" if file.startswith("Labs/") else "exam/other"


def pca_plot(chunks: list[dict]) -> None:
    """(c) 1024 dims -> 2 with PCA, and how much of the variation the 2 dims keep."""
    import matplotlib.pyplot as plt  # only here: needs `uv run --group inspect`
    import numpy as np

    X = np.array([c["vector"] for c in chunks])          # 703 x 1024
    Xc = X - X.mean(axis=0)                              # PCA works on centred data
    _, S, Vt = np.linalg.svd(Xc, full_matrices=False)    # rows of Vt = directions of most variation
    coords = Xc @ Vt[:2].T                               # project every chunk onto the top 2
    explained = S**2 / (S**2).sum()
    print(f"\n(c) PCA: PC1 keeps {explained[0]:.1%}, PC2 {explained[1]:.1%}, together {explained[:2].sum():.1%}; "
          f"dims needed for 50 %: {int(np.searchsorted(explained.cumsum(), 0.5)) + 1}, "
          f"for 90 %: {int(np.searchsorted(explained.cumsum(), 0.9)) + 1}")

    types = [doc_type(c["file"]) for c in chunks]
    for t in sorted(set(types)):
        mask = [x == t for x in types]
        plt.scatter(coords[mask, 0], coords[mask, 1], s=8, label=t)
    for i, c in enumerate(chunks):
        if c["id"] in NEIGHBOUR_IDS:
            plt.annotate(c["id"].split(":", 1)[1], coords[i], fontsize=6)
    plt.title(f"PCA of {len(chunks)} chunks ({explained[:2].sum():.0%} of the variance)")
    plt.legend()
    out = index_path().parent.parent / "inspect" / "pca.png"   # outside the repo, next to the index
    out.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out, dpi=150)
    print(f"    plot -> {out}")


if __name__ == "__main__":
    main()
