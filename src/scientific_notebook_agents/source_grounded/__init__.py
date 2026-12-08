"""Source-grounded scientific seed extraction (POSEIDON-inspired route).

This package holds curator-reviewed, source-derived reference programs and
independent oracles for Zenodo notebook computations whose scientific
dependency closure cannot be expressed by the flat templated-metric DSL used
by the rich-plan route (:mod:`scripts.zenodo_rich_plans_v2`).

Each seed is extracted from the *original notebook code* at a pinned commit:
it preserves the source's formulas, filtering, grouping, missing-value policy,
units and row/column ordering. The reference program is re-expressed in the
Python standard library only, because the pinned Docker reference image carries
no third-party packages (no pandas/numpy/scipy/openpyxl). An independent oracle
computed by a *different* implementation (pandas/scipy here, off the host) is
checked byte-for-byte against the stdlib reference before any task is emitted,
so acceptance never rests on oracle sensitivity alone.

The emitted artifacts feed the existing factory ``reviewed_program`` template
unchanged (:func:`scripts.zenodo_factory_recipes.synthesize`).
"""

from __future__ import annotations

__all__ = ["SEEDS"]

# Registry of curator-reviewed source seeds keyed by notebook id. Populated by
# scripts/zenodo_source_grounded.py at import time to avoid a heavy dependency
# here; kept as a module attribute so tests can introspect it.
SEEDS: dict[int, object] = {}
