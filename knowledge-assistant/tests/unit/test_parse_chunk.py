from rag.common.schemas import ManifestEntry
from rag.ingestion.chunk import MAX_BODY_WORDS, chunk_words, windows
from rag.ingestion.parse import Word, boilerplate_lines, clean_page

ENTRY = ManifestEntry(
    path="data/raw/x.md",
    title="Doc Title",
    source_type="md",
    department="d",
    access_groups=["all-employees"],
    sha256="0" * 64,
    language="en",
)


def test_boilerplate_found_and_removed():
    pages = [
        f"12/5/26, 4:57 PM Header\n{body}\nhttps://x.example/page {i}/3"
        for i, body in enumerate(["alpha text", "beta", "gamma"], 1)
    ]
    boiler = boilerplate_lines(pages)
    cleaned = clean_page(pages[0], boiler)
    assert cleaned == "alpha text"


def test_rare_lines_are_kept():
    pages = ["same\nonly here", "same\nother", "same\nthird", "x\nfourth", "y\nfifth"]
    boiler = boilerplate_lines(pages)
    assert "only here" not in boiler and "same" in boiler  # 3 of 5 pages >= half


def test_hyphen_rejoined():
    assert clean_page("in-\nformation about", set()) == "information about"


def test_windows_short_doc():
    assert windows(39) == []
    assert windows(40) == [(0, 40)]
    assert windows(400) == [(0, 400)]


def test_windows_overlap_and_tail_merge():
    assert windows(800) == [(0, 400), (340, 740), (680, 800)]
    # 410 words: last window adds 10 new words -> merged into the first
    assert windows(410) == [(0, 410)]
    # 439 words is the largest merged body
    assert windows(439) == [(0, 439)]
    assert windows(440) == [(0, 400), (340, 440)]
    for n in range(40, 3000):
        spans = windows(n)
        assert spans[0][0] == 0 and spans[-1][1] == n
        assert all(e - s <= MAX_BODY_WORDS for s, e in spans)


def test_chunk_pages_and_prefix():
    words = [Word(f"w{i}", 1 if i < 300 else 2) for i in range(500)]
    chunks = chunk_words(words, ENTRY)
    assert [(c.page_start, c.page_end) for c in chunks] == [(1, 2), (2, 2)]
    assert chunks[0].content.startswith("Doc Title\n\nw0 ")
    assert chunks[1].chunk_index == 1 and chunks[1].access_groups == ["all-employees"]
