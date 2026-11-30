:type: log
:date: 26.334-100700
:author: phi ARCHITECT
:tags: scriptorium, collection, release

Release v0.2.2 — Book Root Collection & Resource-Assembled Frontmatter
======================================================================

.. summary::

   ``geometor-lemoine`` v0.2.2 replaces the manual Table of Contents at the
   opening of *Geometrography* with a canonical ``.. collection::`` of Parts
   I–IV, marks all compiled apparatus pages ``:type: apparatus``, and assembles
   ``title-fr.rst`` directly from the four visually verified 1893 frontmatter
   folios in ``resources/geometrographie/folios/``.

Summary of Changes
------------------

- **Book Root Collection (``docsrc/geometrographie/index.rst``)**: Replaced the
  hand-written ``Table of Contents`` ``.. list-table::`` and duplicate
  ``Treatise Parts`` hidden toctree with ``.. collection::`` (``:sort: order``)
  under **The Four Parts**, migrated inline ``.. folio:: 0015`` to
  ``:folios: 0011, 0013, 0014, 0015`` frontmatter, and added ``Summary`` to the
  title-page track bar.
- **Resource-Driven Apparatus & Frontmatter**: Updated ``compile_codex.py`` and
  ``people/index.rst`` to emit ``:type: apparatus`` so apparatus documents stay
  cleanly separated from the Parts collection, extended ``assemble.py`` to
  compile ``title-fr.rst`` from frontmatter folios ``0011``, ``0013``,
  ``0014``, and ``0015`` plus JSON apparatus from ``resources/geometrographie/``,
  and delegated ``title-*`` track detection in ``sphinx_ext.py`` to
  ``photon_platform.publish.book``.
- **Verification**: ``publish assemble`` clean (70/70 content folios, 25/25
  units), ``pytest`` **14/14 passed**, ``ruff check`` clean,
  ``publish folio-links`` 90/90 tracked (50/50 directives, 226/226 badges),
  ``publish audit-book --strict`` **0 issues / 0 advisories**, and
  ``publish build`` **0 warnings**.
