"""Auditable folio-to-codex assembly pipeline for GEOMETOR Lemoine.

Compiles the 70 visually verified 1893 French folio transcriptions under
``resources/geometrographie/folios/`` into the 25 Book Codex ``fr.rst`` leaves
under ``docsrc/geometrographie/``, synchronizes all 11 paired archival plates
(``.g1.png`` + ``.g1.svg``), and injects live GitHub scholar-audit provenance
tables into every leaf's ``notes.rst``.

Usage::

    python -m geometor.lemoine.assemble --check
    python -m geometor.lemoine.assemble
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

try:
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        assemble_unit_folios,
        audit_edition_structure,
        load_structure_map,
        migrate_inline_folios_to_frontmatter,
        parse_folio_rst,
        render_provenance_table,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )
except ModuleNotFoundError:  # Fallback to sibling photon-platform/publish checkout in monorepo
    _publish_src = Path(__file__).resolve().parents[5] / "photon-platform" / "publish" / "src"
    if _publish_src.is_dir() and str(_publish_src) not in sys.path:
        sys.path.insert(0, str(_publish_src))
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        assemble_unit_folios,
        audit_edition_structure,
        load_structure_map,
        migrate_inline_folios_to_frontmatter,
        parse_folio_rst,
        render_provenance_table,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )

_repo_src = Path(__file__).resolve().parents[2]
if _repo_src.is_dir() and str(_repo_src) not in sys.path:
    sys.path.insert(0, str(_repo_src))

from geometor.lemoine.compile_codex import compile_apparatus_rst
from geometor.lemoine.concordance import CODEX_LEAVES, default_repo_root

EDITION_SLUG = "geometrographie"
PROVENANCE_BEGIN = ".. BEGIN_FOLIO_PROVENANCE"
PROVENANCE_END = ".. END_FOLIO_PROVENANCE"
_UNIT_BREAK_RE = re.compile(r"^\.\.\s+unit-break::\s*(\S+)\s*$")
_FN_DEF_RE = re.compile(r"^\.\.\s+\[(#[^\]]+)\]")


def _split_folio_on_unit_breaks(rec: FolioRecord) -> list[tuple[str, FolioRecord]]:
    """Split a multi-unit folio on ``.. unit-break:: <unit_id>`` markers, routing graphics & footnotes."""
    current_unit = rec.unit
    segments: list[tuple[str, list[str]]] = []
    buf: list[str] = []

    for blk in rec.body_blocks:
        m = _UNIT_BREAK_RE.match(blk.strip())
        if m:
            if buf or current_unit:
                segments.append((current_unit, buf))
            current_unit = m.group(1).strip()
            buf = []
        else:
            buf.append(blk)
    segments.append((current_unit, buf))

    if len(segments) == 1:
        return [(segments[0][0], rec)]

    out: list[tuple[str, FolioRecord]] = []
    for seg_unit, seg_blocks in segments:
        if not seg_unit or not seg_blocks:
            continue
        seg_text = "\n\n".join(seg_blocks)
        seg_graphics = [
            g for g in rec.graphics
            if g.file in seg_text or (g.svg_file and g.svg_file in seg_text)
        ]
        seg_footnotes: list[str] = []
        for fn in rec.footnote_blocks:
            m_fn = _FN_DEF_RE.match(fn.strip())
            if m_fn and f"[{m_fn.group(1)}]_" in seg_text:
                seg_footnotes.append(fn)
        seg_rec = FolioRecord(
            folio_id=rec.folio_id,
            rst_path=rec.rst_path,
            png_path=rec.png_path,
            notes_path=rec.notes_path,
            json_path=rec.json_path,
            page=rec.page,
            book=rec.book,
            section=rec.section,
            title=rec.title,
            language=rec.language,
            status=rec.status,
            unit=seg_unit,
            kind=rec.kind,
            signature=rec.signature,
            frontmatter=rec.frontmatter,
            body_blocks=seg_blocks,
            footnote_blocks=seg_footnotes,
            graphics=seg_graphics,
        )
        out.append((seg_unit, seg_rec))
    return out


def collect_frontmatter_folios(repo_root: Path) -> list[FolioRecord]:
    """Load all transcribed frontmatter folios (half-titles, imprint, 1893 title page)."""
    edition_dir = repo_root / "resources" / EDITION_SLUG
    smap = load_structure_map(edition_dir)
    mapped = smap.get("folios", {}) if isinstance(smap, dict) else {}
    fdir = edition_dir / "folios"

    frontmatter: list[FolioRecord] = []
    for rst_path in sorted(fdir.glob("[0-9][0-9][0-9][0-9].rst")):
        if rst_path.name.endswith(".notes.rst"):
            continue
        fid = rst_path.stem
        rec = parse_folio_rst(rst_path, structure_entry=mapped.get(fid))
        if rec.kind == "frontmatter":
            frontmatter.append(rec)
    return frontmatter


def collect_edition_folios(repo_root: Path) -> dict[str, list[FolioRecord]]:
    """Load all transcribed body folios and group them by canonical unit ID."""
    edition_dir = repo_root / "resources" / EDITION_SLUG
    smap = load_structure_map(edition_dir)
    mapped = smap.get("folios", {}) if isinstance(smap, dict) else {}
    fdir = edition_dir / "folios"

    grouped: dict[str, list[FolioRecord]] = {}
    for rst_path in sorted(fdir.glob("[0-9][0-9][0-9][0-9].rst")):
        if rst_path.name.endswith(".notes.rst"):
            continue
        fid = rst_path.stem
        rec = parse_folio_rst(rst_path, structure_entry=mapped.get(fid))
        if rec.kind != "body":
            continue
        for seg_unit, seg_rec in _split_folio_on_unit_breaks(rec):
            if seg_unit:
                grouped.setdefault(seg_unit, []).append(seg_rec)
    return grouped


def _extract_existing_leaf_preamble(fr_path: Path) -> tuple[dict[str, str], list[str], str]:
    """Read existing frontmatter fields, ALL Sphinx anchors, and level-1 heading from ``fr.rst``."""
    txt = fr_path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    for line in txt.splitlines():
        if not line.strip():
            break
        m = re.match(r"^:([a-zA-Z0-9_-]+):\s*(.*)$", line)
        if m:
            meta[m.group(1)] = m.group(2).strip()
    anchors = re.findall(r"(?m)^\.\.\s+_([^:]+):", txt)
    m_head = re.search(r"(?m)^([^\n]+)\n={3,}$", txt)
    heading = m_head.group(1).strip() if m_head else fr_path.parent.name
    return meta, anchors, heading


def inject_provenance_into_notes(
    notes_path: Path,
    folios: list[FolioRecord],
    *,
    repo_root: Path,
    unit_rel_docsrc: str,
    write: bool = True,
) -> str:
    """Insert or refresh the GitHub scholar-audit provenance table in ``notes_path``."""
    table_rst = render_provenance_table(
        folios,
        repo_root=repo_root,
        gh_org="geometor",
        gh_repo="lemoine",
        gh_branch="main",
        unit_rel_docsrc=unit_rel_docsrc,
    ).strip()
    block = f"{PROVENANCE_BEGIN}\n\n{table_rst}\n\n{PROVENANCE_END}\n"
    existing = notes_path.read_text(encoding="utf-8") if notes_path.is_file() else ""
    if PROVENANCE_BEGIN in existing and PROVENANCE_END in existing:
        pattern = re.compile(
            re.escape(PROVENANCE_BEGIN) + r".*?" + re.escape(PROVENANCE_END) + r"\n?",
            re.DOTALL,
        )
        updated = pattern.sub(block, existing, count=1)
    else:
        sep = "\n\n----\n\n" if existing.strip() else ""
        updated = existing.rstrip() + sep + block
    if write:
        notes_path.write_text(updated, encoding="utf-8")
    return updated


def compile_title_fr_rst(frontmatter_folios: list[FolioRecord]) -> str:
    """Compile ``docsrc/geometrographie/title-fr.rst`` from vetted 1893 French frontmatter folios."""
    heading = "La Géométrographie"
    compiled = assemble_unit_folios(
        frontmatter_folios,
        edition_slug="",
        heading=heading,
        canonical_id="",
        order=None,
        track_type="book_title",
        rst_class="",
        anchor="geometrographie-title-fr",
        skip_leading_headings=False,
    )
    head_meta, rest = compiled.split("\n\n", 1)
    folio_ids = [r.folio_id for r in frontmatter_folios]
    primary_folio = "0015" if "0015" in folio_ids else folio_ids[-1]
    meta_lines = [
        line
        for line in head_meta.splitlines()
        if not line.startswith((":type:", ":folio:", ":folios:"))
    ]
    header_block = "\n".join(
        [
            ":type: book_title",
            *meta_lines,
            f":folio: {primary_folio}",
            f":folios: {', '.join(folio_ids)}",
            ":title: La Géométrographie",
            ":book_title: La Géométrographie",
            ":book_subtitle: Ou Art des constructions géométriques — Émile Lemoine (Pau 1892 / Paris 1893 & Scientia 1902)",
            ":author: Émile Lemoine",
            ":toc_label: Table des matières",
            ":persons_label: Index des personnes",
            ":bibliography_label: Bibliographie",
            ":glossary_label: Glossaire",
            ":tracks: English: index | French: title-fr | Summary: summary",
        ]
    )
    return f"{header_block}\n\n{rest}"


def assemble_edition(repo_root: Path | None = None, *, write: bool = True) -> dict[str, Any]:
    """Audit and compile frontmatter, apparatus, and all 25 French leaves of *La Géométrographie* (1893)."""
    root = (repo_root or default_repo_root()).resolve()
    edition_dir = root / "resources" / EDITION_SLUG
    book_dir = root / "docsrc" / EDITION_SLUG
    audit = audit_edition_structure(edition_dir)
    frontmatter_folios = collect_frontmatter_folios(root)
    grouped = collect_edition_folios(root)

    if write and frontmatter_folios:
        (book_dir / "title-fr.rst").write_text(
            compile_title_fr_rst(frontmatter_folios),
            encoding="utf-8",
        )
        book_index = book_dir / "index.rst"
        if book_index.is_file():
            idx_orig = book_index.read_text(encoding="utf-8")
            if ".. folio::" in idx_orig:
                idx_clean = migrate_inline_folios_to_frontmatter(
                    idx_orig,
                    explicit_folios=[r.folio_id for r in frontmatter_folios],
                )
                if idx_clean != idx_orig:
                    book_index.write_text(idx_clean, encoding="utf-8")
        compile_apparatus_rst(root)

    units_report: list[dict[str, Any]] = []
    for part_id, leaf_id, _start_folio, _title in CODEX_LEAVES:
        unit_id = f"{EDITION_SLUG}/{part_id}/{leaf_id}"
        unit_dir = root / "docsrc" / unit_id
        fr_path = unit_dir / "fr.rst"
        notes_path = unit_dir / "notes.rst"
        folios = grouped.get(unit_id, [])
        if not folios:
            raise ValueError(f"No transcribed folios found for unit {unit_id}")

        meta, anchors, heading = _extract_existing_leaf_preamble(fr_path)
        order_val = int(meta["order"]) if meta.get("order", "").isdigit() else None
        canonical_id = meta.get("canonical_id", "")

        compiled = assemble_unit_folios(
            folios,
            edition_slug="",
            heading=heading,
            canonical_id=canonical_id,
            order=order_val,
            track_type="fr",
            rst_class="",
            anchor="",
            skip_leading_headings=False,
        )

        # Preserve all existing Sphinx anchors cleanly right above the level-1 heading
        if anchors:
            anchor_block = "\n".join(f".. _{a}:" for a in anchors)
            underline = "=" * max(3, len(heading))
            target_head = f"{heading}\n{underline}"
            compiled = compiled.replace(target_head, f"{anchor_block}\n\n{target_head}", 1)

        if write:
            fr_path.write_text(compiled, encoding="utf-8")
            folio_ids = [r.folio_id for r in folios]
            en_path = unit_dir / "index.rst"
            if en_path.is_file():
                en_orig = en_path.read_text(encoding="utf-8")
                en_clean = migrate_inline_folios_to_frontmatter(
                    strip_superseded_png_pictures(en_orig, folios),
                    explicit_folios=folio_ids,
                )
                if en_clean != en_orig:
                    en_path.write_text(en_clean, encoding="utf-8")

        synced = (
            sync_unit_graphics(folios, unit_dir, invert_art_pngs=True, prune_superseded_pngs=True)
            if write
            else {"copied": [], "inverted_png": [], "pruned_png": [], "missing_png": [], "missing_svg": []}
        )
        inject_provenance_into_notes(
            notes_path,
            folios,
            repo_root=root,
            unit_rel_docsrc=unit_id,
            write=write,
        )
        units_report.append(
            {
                "unit_id": unit_id,
                "folios": [r.folio_id for r in folios],
                "synced_graphics": synced["copied"],
            }
        )

    return {"edition": EDITION_SLUG, "audit": audit, "units": units_report}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GEOMETOR Lemoine auditable folio-to-codex assembler")
    parser.add_argument("--repo", type=Path, default=default_repo_root(), help="Path to lemoine repository root")
    parser.add_argument("--check", action="store_true", help="Dry-run audit and assembly without writing files")
    args = parser.parse_args(argv)

    report = assemble_edition(args.repo, write=not args.check)
    audit = report["audit"]
    mode = "DRY-RUN" if args.check else "ASSEMBLED"
    print(
        f"[{mode}] {report['edition']}: {audit['content_folios']}/{audit['total_scans']} content folios, "
        f"graphics={audit['total_graphics']}, audit_ok={audit['ok']}"
    )
    for unit in report["units"]:
        print(
            f"  - {unit['unit_id']} ({','.join(unit['folios'])}) "
            f"[synced {len(unit['synced_graphics'])} graphic files]"
        )
    return 0 if audit["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
