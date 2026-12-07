"""Verification tests for the GEOMETOR Lemoine source-first folio assembly pipeline."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from geometor.lemoine.assemble import (
    PROVENANCE_BEGIN,
    PROVENANCE_END,
    assemble_edition,
)
from geometor.lemoine.concordance import CODEX_LEAVES, CODEX_UNITS

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_lemoine_structure_audit_and_dry_run_assembly() -> None:
    report = assemble_edition(PROJECT_ROOT, write=False)
    audit = report["audit"]

    assert audit["has_structure_map"] is True
    assert audit["total_scans"] == 90
    assert audit["content_folios"] == 70
    assert audit["non_content_folios"] == 20
    assert audit["unmapped_scans"] == []
    assert audit["missing_scans"] == []
    assert audit["missing_rst"] == []
    assert audit["missing_notes"] == []
    assert audit["total_graphics"] == 11
    assert audit["missing_crops"] == []
    assert audit["missing_svgs"] == []
    assert audit["ok"] is True

    assert report["ok"] is True
    assert report["diffs"] == []
    assert report["collections_count"] == 5
    assert len(report["units"]) == 25
    assert len(report["compiled_files"]) == 152


def test_source_first_resources_completeness() -> None:
    res_dir = PROJECT_ROOT / "resources" / "geometrographie"
    book_dir = PROJECT_ROOT / "docsrc" / "geometrographie"

    expected_leaf_slugs = {f"{leaf_id}.rst" for _part, leaf_id, _folio, _title in CODEX_LEAVES}
    expected_summary_files = (
        {"book_root.rst"}
        | {f"{part_id}.rst" for part_id, _title in CODEX_UNITS}
        | expected_leaf_slugs
    )

    en_files = {p.name for p in (res_dir / "en").glob("*.rst")}
    summary_files = {p.name for p in (res_dir / "summaries").glob("*.rst")}
    notes_files = {p.name for p in (res_dir / "notes").glob("*.rst")}
    people_files = {p.name for p in (res_dir / "people").glob("*.rst")}

    assert en_files == expected_leaf_slugs
    assert summary_files == expected_summary_files
    assert notes_files == expected_leaf_slugs
    assert "index.rst" in people_files and len(people_files) == 28

    for notes_src in sorted((res_dir / "notes").glob("*.rst")):
        txt = notes_src.read_text(encoding="utf-8")
        assert PROVENANCE_BEGIN not in txt, f"Generated provenance marker leaked into {notes_src}"
        assert PROVENANCE_END not in txt, f"Generated provenance marker leaked into {notes_src}"
        assert "provenance-colophon" not in txt
        assert "Primary-Source Folio Traceability" not in txt

    smap = json.loads((res_dir / "structure_map.json").read_text(encoding="utf-8"))
    assert len(smap.get("collections", [])) == 5
    expected_unit_ids = {
        f"geometrographie/{part_id}/{leaf_id}" for part_id, leaf_id, _f, _t in CODEX_LEAVES
    }
    assert set(smap.get("units", {}).keys()) == expected_unit_ids

    # Every file on disk under docsrc/geometrographie/ must be compiled by assemble_edition
    report = assemble_edition(PROJECT_ROOT, write=False)
    actual_book_files = sorted(
        p.relative_to(PROJECT_ROOT).as_posix() for p in book_dir.rglob("*") if p.is_file()
    )
    assert report["compiled_files"] == actual_book_files


def test_clean_room_source_first_rebuild_idempotence(tmp_path: Path) -> None:
    """Deleting docsrc/geometrographie/ and rebuilding from resources/ reproduces every byte identically."""
    shutil.copytree(PROJECT_ROOT / "resources", tmp_path / "resources")
    bib_idx = tmp_path / "docsrc" / "bibliography" / "index.rst"
    bib_idx.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PROJECT_ROOT / "docsrc" / "bibliography" / "index.rst", bib_idx)

    # Full rebuild into an empty docsrc/geometrographie/
    first = assemble_edition(tmp_path, write=True)
    assert first["ok"] is True
    assert first["diffs"] == []

    # Immediate --check must report zero diffs
    check = assemble_edition(tmp_path, write=False)
    assert check["ok"] is True
    assert check["diffs"] == []

    # Every single compiled file must match the committed docsrc/geometrographie/ byte-for-byte
    src_book = PROJECT_ROOT / "docsrc" / "geometrographie"
    rebuilt_book = tmp_path / "docsrc" / "geometrographie"
    expected_rels = sorted(
        p.relative_to(src_book).as_posix() for p in src_book.rglob("*") if p.is_file()
    )
    rebuilt_rels = sorted(
        p.relative_to(rebuilt_book).as_posix() for p in rebuilt_book.rglob("*") if p.is_file()
    )
    assert rebuilt_rels == expected_rels
    for rel in expected_rels:
        assert (rebuilt_book / rel).read_bytes() == (src_book / rel).read_bytes(), (
            f"Rebuilt file drifted from committed docsrc: {rel}"
        )

    # Drift detection: mutating a compiled leaf must fail --check and report the exact path
    mutated = rebuilt_book / "part_01_operations" / "01_introduction" / "index.rst"
    mutated.write_text(mutated.read_text(encoding="utf-8") + "\n.. drift\n", encoding="utf-8")
    drifted = assemble_edition(tmp_path, write=False)
    assert drifted["ok"] is False
    assert "docsrc/geometrographie/part_01_operations/01_introduction/index.rst" in drifted["diffs"]


def test_lemoine_compiled_tracks_purity_and_provenance() -> None:
    book_dir = PROJECT_ROOT / "docsrc" / "geometrographie"
    for container in (
        book_dir,
        book_dir / "part_01_operations",
        book_dir / "part_02_fundamental_constructions",
        book_dir / "part_03_circles_and_tangency",
        book_dir / "part_04_triangle_and_reflections",
    ):
        assert (container / "summary.rst").is_file(), f"Missing container summary: {container}"

    report = assemble_edition(PROJECT_ROOT, write=False)
    split_word_re = re.compile(r"[A-Za-zÀ-ÿ]-\s*\n+\s*\.\.\s+folio::")

    for unit in report["units"]:
        unit_dir = PROJECT_ROOT / "docsrc" / unit["unit_id"]
        for fname in ("index.rst", "fr.rst"):
            txt = (unit_dir / fname).read_text(encoding="utf-8")
            assert not split_word_re.search(txt), (
                f"Split word across folio break in {unit['unit_id']}/{fname}"
            )
            assert "/_static/figures/" not in txt, (
                f"Modern explanatory diagram should live in summary.rst, not {unit['unit_id']}/{fname}"
            )
            assert ".. py_file::" not in txt

        notes_txt = (unit_dir / "notes.rst").read_text(encoding="utf-8")
        assert PROVENANCE_BEGIN in notes_txt and PROVENANCE_END in notes_txt
        assert ".. container:: provenance-colophon" in notes_txt
        assert "**Archival Provenance:**" in notes_txt
        assert "Primary-Source Folio Traceability" not in notes_txt


def _extract_headings(rst_text: str) -> list[tuple[str, str, int]]:
    """Return ``(adornment_char, heading_text, underline_len)`` for all underlined headings."""
    lines = rst_text.splitlines()
    out: list[tuple[str, str, int]] = []
    for i in range(len(lines) - 1):
        ul = lines[i + 1]
        h = lines[i]
        if (
            len(ul) >= 3
            and len(set(ul)) == 1
            and ul[0] in "=-~^\"*+#"
            and h.strip()
            and not h.lstrip().startswith("..")
        ):
            out.append((ul[0], h, len(ul)))
    return out


def test_primary_source_title_parity_and_heading_hygiene() -> None:
    """Enforce 1893/1902 primary-source title parity, clean EN/FR/Summary/Notes tracks, and zero ALL-CAPS headings."""
    book_dir = PROJECT_ROOT / "docsrc" / "geometrographie"
    smap = json.loads(
        (PROJECT_ROOT / "resources" / "geometrographie" / "structure_map.json").read_text(
            encoding="utf-8"
        )
    )
    units_meta = smap["units"]

    forbidden_fr_words = re.compile(
        r"\b(Problem|Problems|Various|Complementary|Principles|French|English|Summary|Notes)\b"
    )
    forbidden_gloss_re = re.compile(
        r"(:math:|Français|—\s*French|\(189[23]\)|\(1902\))"
    )

    # Preserve docsrc/sources/ hygiene (no generated _stats.rst.inc)
    assert not (PROJECT_ROOT / "docsrc" / "sources" / "_stats.rst.inc").exists()
    sources_idx = (PROJECT_ROOT / "docsrc" / "sources" / "index.rst").read_text(encoding="utf-8")
    assert "_stats.rst.inc" not in sources_idx

    # Check every RST file under docsrc/geometrographie/ for valid underline lengths & zero ALL-CAPS headings
    for rst_path in sorted(book_dir.rglob("*.rst")):
        text = rst_path.read_text(encoding="utf-8")
        headings = _extract_headings(text)
        eq_headings = [h for ch, h, _ul in headings if ch == "="]
        assert len(eq_headings) == 1, f"Expected exactly 1 H1 in {rst_path}, got {eq_headings}"
        for _ch, h, ul_len in headings:
            assert ul_len >= len(h), f"Short RST underline ({ul_len} < {len(h)}) for {h!r} in {rst_path}"
            alpha_only = re.sub(r"[^A-Za-zÀ-ÿ]+", "", h)
            # Exclude pure Roman numerals
            if alpha_only and not re.fullmatch(r"[IVXLCDM]+", alpha_only):
                assert not h.isupper(), f"Legacy ALL-CAPS heading {h!r} in {rst_path}"

    # Verify all 25 atomic leaves across fr.rst, index.rst, summary.rst, and notes.rst
    for part_id, leaf_id, _folio, expected_en_h1 in CODEX_LEAVES:
        unit_id = f"geometrographie/{part_id}/{leaf_id}"
        unit_dir = book_dir / part_id / leaf_id
        expected_fr_h1 = units_meta[unit_id]["heading_fr"]

        fr_txt = (unit_dir / "fr.rst").read_text(encoding="utf-8")
        en_txt = (unit_dir / "index.rst").read_text(encoding="utf-8")
        sum_txt = (unit_dir / "summary.rst").read_text(encoding="utf-8")
        notes_txt = (unit_dir / "notes.rst").read_text(encoding="utf-8")

        fr_h1 = next(h for ch, h, _ in _extract_headings(fr_txt) if ch == "=")
        en_h1 = next(h for ch, h, _ in _extract_headings(en_txt) if ch == "=")
        sum_h1 = next(h for ch, h, _ in _extract_headings(sum_txt) if ch == "=")
        notes_h1 = next(h for ch, h, _ in _extract_headings(notes_txt) if ch == "=")

        assert fr_h1 == expected_fr_h1
        assert en_h1 == expected_en_h1
        assert sum_h1 == f"{expected_en_h1} — Summary"
        assert notes_h1 == f"{expected_en_h1} — Notes"

        # No invented editorial topic subtitles bolted onto primary H1s
        assert ":" not in fr_h1, f"Editorial subtitle colon in FR H1: {fr_h1!r}"
        assert ":" not in en_h1, f"Editorial subtitle colon in EN H1: {en_h1!r}"
        assert not forbidden_fr_words.search(fr_h1), f"English token in FR H1: {fr_h1!r}"
        assert not forbidden_gloss_re.search(fr_h1), f"Forbidden gloss in FR H1: {fr_h1!r}"
        assert not forbidden_gloss_re.search(en_h1), f"Forbidden gloss in EN H1: {en_h1!r}"
        assert "(" not in en_h1 and ")" not in en_h1, f"Parenthetical gloss in EN H1: {en_h1!r}"

        # No editorial English Translation rubric banner on primary English track
        assert "(English Translation," not in en_txt, f"Editorial rubric banner still in {unit_id}/index.rst"
        assert re.search(r"^:excerpt:\s+\S+", en_txt, re.MULTILINE), f"Missing :excerpt: in {unit_id}/index.rst"
        assert ".. rubric::" in sum_txt, f"Missing scannable topic rubric in {unit_id}/summary.rst"
        assert ".. rubric::" in notes_txt, f"Missing scannable topic rubric in {unit_id}/notes.rst"
