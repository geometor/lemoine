:type: log
:date: 26.334-034300
:author: phi ARCHITECT
:tags: scriptorium, folio-audit, release

Auditable 70-Folio 1893 Vision Pipeline & Pure Primary Tracks (v0.2.0)
======================================================================

.. summary::

   ``geometor-lemoine`` v0.2.0 brings Émile Lemoine's *La Géométrographie*
   (Paris: Gauthier-Villars, 1893) onto the auditable ``src/`` folio-to-codex
   pipeline—70/70 content folios visually transcribed and verified, all 11
   archival plates seeded, modern diagrams moved into sibling summaries, and
   zero strict audit issues or Sphinx warnings.

Summary of Changes
------------------

- **100% Multimodal Scan Transcription**: Inspected all 70 content folios
  (``0011``, ``0013``–``0015``, ``0017``–``0082``) directly via vision, writing
  140 per-folio ``.rst`` and ``.notes.rst`` witnesses and documenting 1893
  printer slips and reading corrections (including ``statique graphique`` on
  p. 60 and deduplicating the ``0068`` transition).
- **Deterministic ``src/`` Assembly & Track Purity**: Added
  ``src/geometor/lemoine/assemble.py``, universal container ``summary.rst``
  tracks across the root book and Parts I–IV, GitHub provenance tables in all
  25 ``notes.rst`` files, and moved all 8 modern ``/_static/figures/`` diagrams
  into sibling ``summary.rst`` files.
- **Verification**: ``pytest`` **14/14 passed**, ``ruff check`` clean,
  ``publish folio-links`` 90/90 tracked (216/216 directives, 106/106 badges),
  ``publish audit-book --strict`` exit 0, and ``publish build --clean`` **0 warnings**.
