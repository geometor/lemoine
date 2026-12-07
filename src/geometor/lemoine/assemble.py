"""Auditable 100% source-first folio-to-codex assembly pipeline for GEOMETOR Lemoine.

Deterministically compiles EVERY file under ``docsrc/geometrographie/`` exclusively
from canonical sources under ``resources/geometrographie/``:

- ``structure_map.json["collections"]`` -> 5 ``.. collection::`` container ``index.rst`` pages
- ``folios/{0011,0013,0014,0015}.rst`` -> ``title-fr.rst``
- ``folios/<NNNN>.rst`` + ``structure_map.json["units"]`` -> 25 French ``fr.rst`` leaves
- ``en/<slug>.rst`` -> 25 English ``index.rst`` leaves (folio-normalized)
- ``summaries/{book_root,<part>,<slug>}.rst`` -> 30 container & leaf ``summary.rst`` tracks
- ``notes/<slug>.rst`` + GitHub archival provenance colophons -> 25 ``notes.rst`` leaves
- ``folios/<NNNN>.g1.svg`` -> 11 calibrated ``.euclid-graphic`` diagrams
- ``people/*.rst`` -> 28 prosopographical directory records
- ``{concordance,glossary,persons,citations}.json`` -> ``concordance.rst``, ``glossary.rst``,
  and mirrored ``resources/*.json``

Usage::

    python -m geometor.lemoine.assemble --check
    python -m geometor.lemoine.assemble
"""

from __future__ import annotations

import argparse
import importlib
import re
import sys
from pathlib import Path
from typing import Any

try:
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        assemble_collection_containers,
        assemble_unit_folios,
        audit_edition_structure,
        load_structure_map,
        migrate_inline_folios_to_frontmatter,
        parse_folio_rst,
        render_provenance_colophon,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )
except ModuleNotFoundError:  # Fallback to sibling photon-platform/publish checkout in monorepo
    _publish_src = Path(__file__).resolve().parents[5] / "photon-platform" / "publish" / "src"
    if _publish_src.is_dir() and str(_publish_src) not in sys.path:
        sys.path.insert(0, str(_publish_src))
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        assemble_collection_containers,
        assemble_unit_folios,
        audit_edition_structure,
        load_structure_map,
        migrate_inline_folios_to_frontmatter,
        parse_folio_rst,
        render_provenance_colophon,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )

_repo_src = Path(__file__).resolve().parents[2]
if _repo_src.is_dir() and str(_repo_src) not in sys.path:
    sys.path.insert(0, str(_repo_src))

if "photon_platform.publish.mcp_server" in sys.modules:
    for _mod_name in ("geometor.lemoine.concordance", "geometor.lemoine.compile_codex"):
        if _mod_name in sys.modules:
            importlib.reload(sys.modules[_mod_name])

from geometor.lemoine.compile_codex import (
    render_bibliography_rst,
    render_concordance_rst,
    render_glossary_rst,
)
from geometor.lemoine.concordance import (
    CODEX_LEAVES,
    CODEX_UNITS,
    default_repo_root,
    load_apparatus,
)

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


def compose_unit_notes(
    prose_rst: str,
    folios: list[FolioRecord],
    *,
    repo_root: Path,
    unit_rel_docsrc: str,
) -> str:
    """Combine canonical notes prose with the generated archival provenance colophon."""
    colophon_rst = render_provenance_colophon(
        folios,
        repo_root=repo_root,
        gh_org="geometor",
        gh_repo="lemoine",
        gh_branch="main",
        unit_rel_docsrc=unit_rel_docsrc,
    ).strip()
    block = f"{PROVENANCE_BEGIN}\n\n{colophon_rst}\n\n{PROVENANCE_END}\n"
    if PROVENANCE_BEGIN in prose_rst and PROVENANCE_END in prose_rst:
        pattern = re.compile(
            re.escape(PROVENANCE_BEGIN) + r".*?" + re.escape(PROVENANCE_END) + r"\n?",
            re.DOTALL,
        )
        return pattern.sub(block, prose_rst, count=1)
    sep = "\n\n----\n\n" if prose_rst.strip() else ""
    return prose_rst.rstrip() + sep + block


def inject_provenance_into_notes(
    notes_path: Path,
    folios: list[FolioRecord],
    *,
    repo_root: Path,
    unit_rel_docsrc: str,
    write: bool = True,
) -> str:
    """Insert or refresh the archival provenance colophon in ``notes_path``."""
    existing = notes_path.read_text(encoding="utf-8") if notes_path.is_file() else ""
    updated = compose_unit_notes(
        existing,
        folios,
        repo_root=repo_root,
        unit_rel_docsrc=unit_rel_docsrc,
    )
    if write:
        notes_path.parent.mkdir(parents=True, exist_ok=True)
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


def _sync_text_file(
    target_path: Path,
    rendered: str,
    *,
    repo_root: Path,
    write: bool,
    diffs: list[str],
    compiled: list[str] | None = None,
) -> bool:
    """Compare ``rendered`` against ``target_path``; write if ``write``, else record drift in ``diffs``."""
    rel = target_path.resolve().relative_to(repo_root).as_posix()
    if compiled is not None:
        compiled.append(rel)
    existing = target_path.read_text(encoding="utf-8") if target_path.is_file() else None
    changed = existing != rendered
    if changed:
        if write:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(rendered, encoding="utf-8")
        else:
            diffs.append(rel)
    return changed


def _check_unit_graphics(
    folios: list[FolioRecord],
    unit_dir: Path,
    *,
    repo_root: Path,
    diffs: list[str],
    compiled: list[str],
) -> dict[str, list[str]]:
    """Verify unit graphics parity against ``resources/`` without writing to disk."""
    checked: list[str] = []
    missing_png: list[str] = []
    missing_svg: list[str] = []
    for rec in folios:
        if not rec.json_path:
            continue
        src_dir = rec.json_path.parent
        for gfx in rec.graphics:
            src_svg = src_dir / gfx.svg_file
            if gfx.svg_file and src_svg.is_file():
                dst_svg = unit_dir / gfx.svg_file
                rel = dst_svg.resolve().relative_to(repo_root).as_posix()
                compiled.append(rel)
                checked.append(gfx.svg_file)
                if not dst_svg.is_file() or dst_svg.read_bytes() != src_svg.read_bytes():
                    diffs.append(rel)
            elif gfx.kind in ("diagram", "geometric"):
                missing_svg.append(f"{rec.folio_id}:{gfx.svg_file}")

            dst_png = unit_dir / gfx.file
            if gfx.publish_png:
                rel_png = dst_png.resolve().relative_to(repo_root).as_posix()
                compiled.append(rel_png)
                if not dst_png.is_file():
                    diffs.append(rel_png)
                    missing_png.append(f"{rec.folio_id}:{gfx.file}")
            elif dst_png.is_file():
                diffs.append(dst_png.resolve().relative_to(repo_root).as_posix())
    return {
        "copied": checked,
        "inverted_png": [],
        "pruned_png": [],
        "missing_png": missing_png,
        "missing_svg": missing_svg,
    }


def assemble_edition(repo_root: Path | None = None, *, write: bool = True) -> dict[str, Any]:
    """Audit and deterministically compile 100% of ``docsrc/geometrographie/`` from ``resources/geometrographie/``."""
    root = (repo_root or default_repo_root()).resolve()
    edition_dir = root / "resources" / EDITION_SLUG
    book_dir = root / "docsrc" / EDITION_SLUG
    audit = audit_edition_structure(edition_dir)
    smap = load_structure_map(edition_dir)
    units_meta = smap.get("units", {}) if isinstance(smap, dict) else {}
    frontmatter_folios = collect_frontmatter_folios(root)
    grouped = collect_edition_folios(root)

    diffs: list[str] = []
    compiled_files: list[str] = []

    # 1. Declarative Book Root & Part ``.. collection::`` containers
    collections_report = assemble_collection_containers(edition_dir, book_dir, write=write)
    for entry in collections_report:
        rel = Path(entry["target"]).resolve().relative_to(root).as_posix()
        compiled_files.append(rel)
        if not write and entry.get("changed"):
            diffs.append(rel)

    # 2. French Book Title Page from vetted 1893 frontmatter folios
    if frontmatter_folios:
        _sync_text_file(
            book_dir / "title-fr.rst",
            compile_title_fr_rst(frontmatter_folios),
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

    # 3. Container summaries (book_root + 4 Parts)
    summaries_dir = edition_dir / "summaries"
    container_summaries: list[tuple[Path, Path]] = [
        (summaries_dir / "book_root.rst", book_dir / "summary.rst"),
        *[
            (summaries_dir / f"{part_id}.rst", book_dir / part_id / "summary.rst")
            for part_id, _title in CODEX_UNITS
        ],
    ]
    for src_sum, dst_sum in container_summaries:
        if not src_sum.is_file():
            raise FileNotFoundError(f"Missing canonical container summary source: {src_sum}")
        _sync_text_file(
            dst_sum,
            src_sum.read_text(encoding="utf-8"),
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

    # 4. Prosopographical people directory (resources/geometrographie/people/*.rst -> docsrc/geometrographie/people/*.rst)
    people_src_dir = edition_dir / "people"
    people_dst_dir = book_dir / "people"
    if not people_src_dir.is_dir() or not (people_src_dir / "index.rst").is_file():
        raise FileNotFoundError(f"Missing canonical people directory source: {people_src_dir}")
    expected_people: set[str] = set()
    for src_person in sorted(people_src_dir.glob("*.rst")):
        expected_people.add(src_person.name)
        _sync_text_file(
            people_dst_dir / src_person.name,
            src_person.read_text(encoding="utf-8"),
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )
    if people_dst_dir.is_dir():
        for existing_person in sorted(people_dst_dir.glob("*.rst")):
            if existing_person.name not in expected_people:
                if write:
                    existing_person.unlink()
                else:
                    diffs.append(existing_person.resolve().relative_to(root).as_posix())

    # 5. JSON apparatus mirrors and compiled concordance / glossary RST
    for fname in ("persons.json", "citations.json", "glossary.json"):
        src_json = edition_dir / fname
        if src_json.is_file():
            _sync_text_file(
                root / "resources" / fname,
                src_json.read_text(encoding="utf-8"),
                repo_root=root,
                write=write,
                diffs=diffs,
                compiled=None,
            )

    app = load_apparatus(root)
    _sync_text_file(
        book_dir / "glossary.rst",
        render_glossary_rst(app),
        repo_root=root,
        write=write,
        diffs=diffs,
        compiled=compiled_files,
    )
    _sync_text_file(
        book_dir / "concordance.rst",
        render_concordance_rst(app),
        repo_root=root,
        write=write,
        diffs=diffs,
        compiled=compiled_files,
    )
    if not (root / "docsrc" / "bibliography" / "index.rst").is_file():
        _sync_text_file(
            book_dir / "bibliography.rst",
            render_bibliography_rst(app),
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

    # 6. All 25 atomic leaf units (fr.rst, index.rst, summary.rst, notes.rst, calibrated graphics)
    en_dir = edition_dir / "en"
    notes_dir = edition_dir / "notes"
    units_report: list[dict[str, Any]] = []
    for part_id, leaf_id, _start_folio, _title in CODEX_LEAVES:
        unit_id = f"{EDITION_SLUG}/{part_id}/{leaf_id}"
        unit_dir = root / "docsrc" / unit_id
        folios = grouped.get(unit_id, [])
        if not folios:
            raise ValueError(f"No transcribed folios found for unit {unit_id}")

        umeta = units_meta.get(unit_id)
        if umeta is None:
            raise ValueError(
                f"Missing declarative unit metadata in structure_map.json['units'] for {unit_id}"
            )
        if not isinstance(umeta, dict):
            raise TypeError(
                f"Invalid declarative unit metadata type for {unit_id}: expected dict"
            )
        order_val = int(umeta["order"]) if umeta.get("order") is not None else None
        canonical_id = str(umeta.get("canonical_id", ""))
        heading_fr = str(umeta["heading_fr"])
        anchors_fr = [str(a) for a in umeta.get("anchors_fr", [])]

        # 6a. French track from folios/
        compiled_fr = assemble_unit_folios(
            folios,
            edition_slug="",
            heading=heading_fr,
            canonical_id=canonical_id,
            order=order_val,
            track_type="fr",
            rst_class="",
            anchor="",
            skip_leading_headings=True,
        )
        if anchors_fr:
            anchor_block = "\n".join(f".. _{a}:" for a in anchors_fr)
            underline = "=" * max(3, len(heading_fr))
            target_head = f"{heading_fr}\n{underline}"
            compiled_fr = compiled_fr.replace(target_head, f"{anchor_block}\n\n{target_head}", 1)
        _sync_text_file(
            unit_dir / "fr.rst",
            compiled_fr,
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

        # 6b. English primary track from resources/geometrographie/en/<slug>.rst
        en_src = en_dir / f"{leaf_id}.rst"
        if not en_src.is_file():
            raise FileNotFoundError(f"Missing canonical English track source: {en_src}")
        folio_ids = [r.folio_id for r in folios]
        compiled_en = migrate_inline_folios_to_frontmatter(
            strip_superseded_png_pictures(en_src.read_text(encoding="utf-8"), folios),
            explicit_folios=folio_ids,
        )
        _sync_text_file(
            unit_dir / "index.rst",
            compiled_en,
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

        # 6c. Leaf summary from resources/geometrographie/summaries/<slug>.rst
        sum_src = summaries_dir / f"{leaf_id}.rst"
        if not sum_src.is_file():
            raise FileNotFoundError(f"Missing canonical leaf summary source: {sum_src}")
        _sync_text_file(
            unit_dir / "summary.rst",
            sum_src.read_text(encoding="utf-8"),
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

        # 6d. Leaf notes from resources/geometrographie/notes/<slug>.rst + GitHub provenance table
        notes_src = notes_dir / f"{leaf_id}.rst"
        if not notes_src.is_file():
            raise FileNotFoundError(f"Missing canonical notes prose source: {notes_src}")
        compiled_notes = compose_unit_notes(
            notes_src.read_text(encoding="utf-8"),
            folios,
            repo_root=root,
            unit_rel_docsrc=unit_id,
        )
        _sync_text_file(
            unit_dir / "notes.rst",
            compiled_notes,
            repo_root=root,
            write=write,
            diffs=diffs,
            compiled=compiled_files,
        )

        # 6e. Calibrated .euclid-graphic diagrams & plate pruning
        if write:
            synced = sync_unit_graphics(
                folios,
                unit_dir,
                invert_art_pngs=True,
                prune_superseded_pngs=True,
            )
            for gfx_name in synced["copied"]:
                compiled_files.append((unit_dir / gfx_name).resolve().relative_to(root).as_posix())
        else:
            synced = _check_unit_graphics(
                folios,
                unit_dir,
                repo_root=root,
                diffs=diffs,
                compiled=compiled_files,
            )

        units_report.append(
            {
                "unit_id": unit_id,
                "folios": folio_ids,
                "synced_graphics": synced["copied"],
            }
        )

    return {
        "edition": EDITION_SLUG,
        "ok": bool(audit["ok"]) and not diffs,
        "audit": audit,
        "diffs": diffs,
        "collections": collections_report,
        "collections_count": len(collections_report),
        "units": units_report,
        "compiled_files": sorted(compiled_files),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="GEOMETOR Lemoine auditable source-first folio-to-codex assembler"
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=default_repo_root(),
        help="Path to lemoine repository root",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Dry-run audit and drift check without writing files",
    )
    args = parser.parse_args(argv)

    report = assemble_edition(args.repo, write=not args.check)
    audit = report["audit"]
    diffs = report["diffs"]
    mode = "DRY-RUN" if args.check else "ASSEMBLED"
    print(
        f"[{mode}] {report['edition']}: {audit['content_folios']}/{audit['total_scans']} content folios, "
        f"graphics={audit['total_graphics']}, compiled={len(report['compiled_files'])}, "
        f"diffs={len(diffs)}, audit_ok={audit['ok']}"
    )
    for unit in report["units"]:
        print(
            f"  - {unit['unit_id']} ({','.join(unit['folios'])}) "
            f"[synced {len(unit['synced_graphics'])} graphic files]"
        )
    if diffs:
        print("DRIFT DETECTED:")
        for rel in diffs:
            print(f"  ! {rel}")
    return 0 if (audit["ok"] and not diffs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
