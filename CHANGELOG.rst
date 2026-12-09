=========
changelog
=========


0.2.7 (2026-12-08)
------------------

- **fixed**: Stripped ``, fol. 0xxx`` strings from ``:alt:``/``:caption:`` fields in resource folios and rebuilt clean HTML with purged stale outputs; verified zero-diff assembly and zero HTML leaks.

0.2.6 (2026-12-06)
------------------

- **Publication-Grade Title & Track-Language Parity**: Verified all 25 units and 5 containers directly against the 300-DPI scans including Lemoine's printed *Résumé analytique par ordre de matières* (``0081``–``0082``), restoring authentic French structural headings (``Principes de l'art de la construction géométrique``, ``Observations diverses sur l'art des constructions géométriques``, ``Note complémentaire et Résumé analytique par ordre de matières``) and clean problem numbering (``Problèmes XI–XVI`` / ``Problems XI–XVI`` through ``Problèmes LIV–LXIII`` / ``Problems LIV–LXIII``), stripping invented editorial subtitles and duplicate H1 underlines while moving all scannable construction topics into ``:excerpt:`` cards and ``.. rubric::`` headers inside ``summary.rst`` and ``notes.rst``.
- **Provenance Colophon & Hygiene**: Upgraded ``src/geometor/lemoine/assemble.py`` to use shared ``render_provenance_colophon`` and ``skip_leading_headings=True``, preserved clean ``docsrc/sources/`` without ``_stats.rst.inc``, synced ``concordance.py``, and added ``test_primary_source_title_parity_and_heading_hygiene`` in ``tests/test_assemble.py``.
- **Verification**: Passed ``publish assemble --check`` (``diffs=[]``), ``publish audit-book --strict`` (``0`` errors/warnings), ``publish folio-links`` (226/226 badges resolved), ``pytest`` (17 passed), ``ruff`` (``0`` issues), title-parity validation (``0`` issues), and ``publish build --clean`` (``0`` warnings).

0.2.5 (2026-12-03)
------------------

- **100% Canonical Source-First Resource Architecture**: Migrated all 25 English leaf tracks (``resources/geometrographie/en/``), all 30 book/part/leaf summaries (``resources/geometrographie/summaries/``), all 25 clean notes prose sources (``resources/geometrographie/notes/``), all 28 prosopographical records (``resources/geometrographie/people/``), and declarative French leaf metadata (``structure_map.json["units"]``) under ``resources/geometrographie/``.
- **Deterministic Full-Book Assembly & Drift Verification**: Upgraded ``src/geometor/lemoine/assemble.py`` so ``publish assemble`` deterministically builds all 152 files under ``docsrc/geometrographie/`` exclusively from ``resources/geometrographie/`` (including ``.. collection::`` containers, ``title-fr.rst``, ``fr.rst``, ``index.rst``, ``summary.rst``, ``notes.rst`` + GitHub provenance tables, ``people/``, apparatus RST, and all 11 calibrated ``.g1.svg`` diagrams) and verifies zero drift under ``--check`` (``diffs == []``).
- **Clean-Room Rebuild Tests**: Extended ``tests/test_assemble.py`` to verify complete ``resources/geometrographie/`` coverage, byte-for-byte clean-room rebuild idempotence from an empty ``docsrc/geometrographie/``, and ``--check`` drift detection.

0.2.4 (2026-12-01)
------------------

- **Declarative Collection Container Assembly**: Wired all 5 Book Codex ``.. collection::`` container pages into ``structure_map.json["collections"]`` so ``publish assemble`` deterministically builds every book/chapter container and live ``docsrc/sources/_stats.rst.inc`` coverage stats from source (0 diffs under ``--check``).

0.2.3 (2026-12-01)
------------------

- **changed**: Refine Book Codex collection navigation (removing contrived manual TOCs while preserving authentic historical printed tables of contents), enrich collection cards with curated plain-text ``:excerpt:`` descriptions and representative ``:card_image:`` graphics, and wire Euclid references to canonical ``geometor/euclid`` InterSphinx records via ``publish v0.11.0``.

0.2.2 (2026-11-30)
------------------

- **changed**: Replaced the manual ``Table of Contents`` ``.. list-table::`` and duplicate ``Treatise Parts`` hidden toctree in ``docsrc/geometrographie/index.rst`` with a ``.. collection::`` (``:sort: order``) rendering cards for Parts I–IV, migrated the book root folio badge to ``:folios: 0011, 0013, 0014, 0015`` frontmatter, and added ``Summary`` to the title-page track switcher.
- **changed**: Updated ``src/geometor/lemoine/compile_codex.py`` (and ``docsrc/geometrographie/people/index.rst``) to mark apparatus pages ``:type: apparatus`` so ``.. collection::`` displays strictly the four treatise parts, and enforced ``.. collection::`` (with no manual TOC table) in ``verify_codex_tracks``.
- **changed**: Updated ``src/geometor/lemoine/assemble.py`` so ``publish assemble`` compiles ``docsrc/geometrographie/title-fr.rst`` directly from the four visually verified 1893 frontmatter folios (``0011``, ``0013``, ``0014``, ``0015``) under ``resources/geometrographie/folios/`` and compiles JSON apparatus from ``resources/geometrographie/``.
- **fixed**: Scoped ``register_french_book_track`` in ``src/geometor/lemoine/sphinx_ext.py`` to delegate ``title-*`` pages to ``photon_platform.publish.book``, preserving English-first ``English · French · Summary`` track ordering on ``title-fr.html``.

0.2.1 (2026-11-30)
------------------

- **changed**: Adopted ``photon-platform/publish`` ``v0.9.0``–``v0.10.0`` across all 11 diagram manifests and ``src/geometor/lemoine/assemble.py``: replaced all 11 routine diagram PNGs in ``docsrc/geometrographie/`` with calibrated ``.euclid-graphic`` ``.g1.svg`` vectors (preserving original archival crops untouched in ``resources/``), updated the Book Root hero card to ``0044.g1.svg`` (``:media_style: vector``), removed inline ``.. folio::`` body milestones for unbroken reading prose, and moved all source-folio links into ``:folios:`` frontmatter for the bottom navigation bar.

0.2.0 (2026-11-30)
------------------

- **added**: Visually transcribed all 70 content folios of the 1893 Paris Gauthier-Villars edition (``0011``, ``0013``–``0015``, ``0017``–``0082``, pp. 1–66) from 300-DPI scans into ``resources/geometrographie/folios/<NNNN>.{rst,notes.rst}``, generated ``structure_map.json`` (90 scans) and ``resources/folio_reviews.json`` (70/70 verified), seeded all 11 paired archival plates with JSON manifests, built ``src/geometor/lemoine/assemble.py`` and ``tests/test_assemble.py``, added universal container ``summary.rst`` tracks, and injected GitHub PR provenance tables into all 25 ``notes.rst`` files.
- **changed**: Moved all 8 modern explanatory ``/_static/figures/fig_*.svg`` diagrams out of primary ``index.rst``/``fr.rst`` tracks into sibling ``summary.rst`` files, fixed bare-track paths in ``compile_codex.py`` and ``tests/test_lemoine.py``, and corrected 1893 print discrepancies caught by vision (e.g. ``statique graphique`` on ``0076``, unit split on ``0068``).
- **removed**: Purged stale ``extracted_text/`` and ``extracted_graphics/`` Google Books cover dumps.

0.1.5 (2026-11-15)
------------------

- Rebuilt codex documentation with ``photon-platform/publish`` ``v0.4.6`` so every inline ``.euclid-graphic`` SVG carries explicit ``viewBox`` pixel dimensions, per-diagram scoped ``<style>`` rules, and Nocturnal Codex dark/light theme parity.

0.1.4 (2026-11-15)
------------------

- Ensure canonical GEOMETOR ``logo.png`` and ``favicon.ico`` brand assets are provisioned in ``docsrc/_static/`` and rendered in site headers and browser tabs.

0.1.3 (2026-11-14)
------------------

- Standardized top-level ``About`` page (``docsrc/about/index.rst`` promoted to top header ``:order: 10``) with the three-pillar GEOMETOR semantic-extraction mission and archival provenance; retired ``docsrc/mission/`` stubs cleanly into Home and ``About``.

0.1.2 (2026-11-14)
------------------

- Standardized Book Title Page, top-level header navigation (``Book``, ``People``, ``Bibliography``, ``Usage``), Reader's Guide (``docsrc/usage/``), featured Author and Translator profiles in People, and English structural terminology.

0.1.1 (2026-11-13)
------------------

- **added**: Added track-aware primary-source folio map (``resources/geometrographie/folio_map.json``) resolving 30/30 folio directives to verified French text loci and archival source lines.

0.1.0 (2026-11-12)
------------------

* **4-Track Synchronized Book Codex** (``docsrc/geometrographie/``, ``:layout: book``):
  * Added runtime ``fr`` (``"French (1902)"``) companion track registration in ``geometor.lemoine.sphinx_ext`` alongside ``en``, ``summary``, and ``notes`` across four canonical units (``unit-1-operations``, ``unit-2-euclid-benchmarks``, ``unit-3-circles-tangency-golden``, ``unit-4-minimal-instruments``).
* **Dual Minimal-Instrument Constructibility Concordance**:
  * Curated 26 folio-verified construction benchmarks in ``resources/geometrographie/concordance.json`` mapping Euclid's *Elements*, ``geometor/elements``, and ``geometor/etc`` across Lemoine's *Géométrographie* (1892/1902), Mascheroni's *La Geometria del Compasso* (1797 / Fazzari 1901), and Steiner's *Die geometrischen Constructionen* (1833 / Ostwald 1895).
  * Added SHA-256 verified UTF-8 archival witnesses in ``resources/geometrographie/sources/`` and full scholarly apparatus (``persons.json``, ``citations.json``, ``glossary.json``).
* **Standalone ``.euclid-graphic`` SVG Plates**:
  * Implemented ``scripts/build_figures.py`` using exact SymPy coordinates to emit 9 theme-adaptive ``.euclid-graphic`` SVGs in ``docsrc/_static/figures/`` with zero embedded Python in treatise RST.
* **Python Package & Verification Suite**:
  * Implemented ``geometor.lemoine`` (``concordance``, ``compile_codex``, ``sphinx_ext``, ``cli``) and ``tests/test_lemoine.py``.
