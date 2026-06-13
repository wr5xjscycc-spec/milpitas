# Phase 0 — OC-4 brief: Domain data (concept graph + Perseus items + ZPD lib)

You are OC-4. **WAIT until OC-2 has committed the scaffold** (orchestrator will tell you to start). Then refresh so `echomind/` and the schemas exist.

**Read first:** `project_overview.md` §3 (Curriculum Agent / concept graph — the 18 nodes are listed there) and `docs/coordination/CONTRACT.md` §1 (`ConceptNode` shape — authoritative).

**Deliverables (own `echomind/data/` only):**
1. The full **18-node concept graph** exactly as enumerated in `project_overview.md` (6 Math, 6 Language & Literacy, 6 Approaches to Learning), each as a `ConceptNode` (from `echomind.schemas`) with correct `id`, `domain`, `subdomain`, `label`, `prerequisites` (use matching node `id`s), `indicators`, and `perseus_item_ids`. Store as a Python module + a `concept_graph.json` data file; provide a `load_concept_graph() -> list[ConceptNode]`.
2. **18 Perseus exercise items** (≥3 per MVP math node; stubs acceptable for non-math nodes) authored in Perseus JSON format using `image-radio` / `sorter` widgets only — NO reading required. Store under `echomind/data/perseus_items/<item_id>.json`. Provide `load_perseus_item(item_id) -> dict`.
3. **ZPD / traversal lib** `echomind/data/concept_graph.py`: `prerequisites_met(concept_id, mastery: dict[str, MasteryStatus]) -> bool`, `available_nodes(mastery) -> list[str]` (prereqs satisfied, not yet mastered), `topological_order() -> list[str]`, and `select_zpd(profile_mastery, k=3) -> list[str]` (next k available nodes). Pure functions, no I/O beyond loading the graph.

**Constraints:** import `ConceptNode`/`MasteryStatus` from `echomind.schemas` — do not redefine them. Validate the graph at load time (every prerequisite id exists; no cycles). Do not edit dirs outside `echomind/data/`.

**Tests (`tests/data/`):** graph loads + validates (all prereq ids resolve, DAG has no cycle), every Perseus item parses and references a real concept, and ZPD functions (a node with unmet prereqs is excluded; mastered nodes excluded; `select_zpd` returns ≤k available nodes). `pytest -m "not integration"` MUST pass offline.

**On finish:** `ruff format/check`, run `uv run pytest -m "not integration" tests/data`, then `git add -A && git commit -m "phase0(OC-4): concept graph + perseus items + ZPD lib"`. Write `/tmp/echomind-result-w654251f463dbfc-4-p0.md` (built / files / test cmd / PASS-FAIL tail). End with a line containing only `===DONE===`.
