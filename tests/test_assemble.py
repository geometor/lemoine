"""Verification tests for the GEOMETOR Lemoine auditable folio pipeline."""

from __future__ import annotations

import re
from pathlib import Path

from geometor.lemoine.assemble import (
    PROVENANCE_BEGIN,
    PROVENANCE_END,
    assemble_edition,
)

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

    assert len(report["units"]) == 25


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
            assert not split_word_re.search(txt), f"Split word across folio break in {unit['unit_id']}/{fname}"
            assert "/_static/figures/" not in txt, (
                f"Modern explanatory diagram should live in summary.rst, not {unit['unit_id']}/{fname}"
            )
            assert ".. py_file::" not in txt

        notes_txt = (unit_dir / "notes.rst").read_text(encoding="utf-8")
        assert PROVENANCE_BEGIN in notes_txt and PROVENANCE_END in notes_txt
        assert "Primary-Source Folio Traceability" in notes_txt
