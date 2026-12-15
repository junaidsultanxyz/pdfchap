from pathlib import Path

import fitz

from pdfchap.cli import clean_title, extract_chapter, parse_chapters


def _utf16_hex_title(text: str, nul_padding: int = 16) -> str:
    """PDF hex string: UTF-16BE with BOM, padded with NUL code units (as some publisher ebooks do)."""
    data = text.encode("utf-16-be") + b"\x00\x00" * nul_padding
    return "<FEFF" + data.hex().upper() + ">"


def _make_book(tmp_path: Path, nul_padded_subsections: bool) -> Path:
    doc = fitz.open()
    for _ in range(6):
        doc.new_page()
    doc.set_toc(
        [
            [1, "Chapter 1: Introduction", 1],
            [2, "Exercises", 2],
            [2, "Summary", 3],
            [1, "Chapter 2: Loops", 4],
            [2, "Projects", 5],
            [1, "Index", 6],
        ]
    )
    if nul_padded_subsections:
        for xref in range(1, doc.xref_length()):
            kind, value = doc.xref_get_key(xref, "Title")
            if kind == "string" and value in ("Exercises", "Summary", "Projects"):
                doc.xref_set_key(xref, "Title", _utf16_hex_title(value))
    path = tmp_path / "book.pdf"
    doc.save(path)
    doc.close()
    return path


def test_clean_title_strips_surrogates_and_controls():
    assert clean_title("Exercises\udcc0\udc80\udcc0\udc80") == "Exercises"
    assert clean_title("  A\tB\x00  C ") == "A B C"


def test_extract_with_nul_padded_bookmark_titles(tmp_path):
    src = fitz.open(_make_book(tmp_path, nul_padded_subsections=True))
    full_toc = src.get_toc()
    chapters = parse_chapters(src, smart_chapters=True)
    assert [c["title"] for c in chapters] == ["Chapter 1: Introduction", "Chapter 2: Loops"]

    out_dir = tmp_path / "out"
    out_dir.mkdir()
    out = fitz.open(extract_chapter(src, chapters[0], full_toc, out_dir))
    assert len(out) == 3
    assert out.get_toc() == [
        [1, "Chapter 1: Introduction", 1],
        [2, "Exercises", 2],
        [2, "Summary", 3],
    ]


def test_unnumbered_subsections_keep_their_nesting(tmp_path):
    src = fitz.open(_make_book(tmp_path, nul_padded_subsections=False))
    chapters = parse_chapters(src, smart_chapters=True)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    out = fitz.open(extract_chapter(src, chapters[1], src.get_toc(), out_dir))
    assert out.get_toc() == [[1, "Chapter 2: Loops", 1], [2, "Projects", 2]]
