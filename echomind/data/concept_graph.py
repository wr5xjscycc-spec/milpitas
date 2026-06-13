from __future__ import annotations

import json
from pathlib import Path

from echomind.schemas import ConceptNode, MasteryStatus

DATA_DIR = Path(__file__).resolve().parent
GRAPH_PATH = DATA_DIR / "concept_graph.json"
PERSEUS_DIR = DATA_DIR / "perseus_items"


def load_perseus_item(item_id: str) -> dict:
    path = PERSEUS_DIR / f"{item_id}.json"
    with open(path) as f:
        return json.load(f)


def load_concept_graph() -> list[ConceptNode]:
    with open(GRAPH_PATH) as f:
        raw = json.load(f)
    nodes = [ConceptNode.model_validate(n) for n in raw]
    _validate_graph(nodes)
    return nodes


def _validate_graph(nodes: list[ConceptNode]) -> None:
    ids = {n.id for n in nodes}
    for n in nodes:
        for prereq in n.prerequisites:
            if prereq not in ids:
                raise ValueError(
                    f"Concept '{n.id}' references unknown prerequisite '{prereq}'"
                )
    adjacency = {n.id: n.prerequisites for n in nodes}
    _detect_cycles(adjacency)


def _detect_cycles(adjacency: dict[str, list[str]]) -> None:
    white, gray, black = 0, 1, 2
    color: dict[str, int] = {v: white for v in adjacency}

    def dfs(v: str) -> None:
        color[v] = gray
        for u in adjacency.get(v, []):
            if u not in color:
                continue
            if color[u] == gray:
                raise ValueError(f"Cycle detected involving node '{v}' -> '{u}'")
            if color[u] == white:
                dfs(u)
        color[v] = black

    for v in adjacency:
        if color[v] == white:
            dfs(v)


def prerequisites_met(concept_id: str, mastery: dict[str, MasteryStatus]) -> bool:
    nodes = load_concept_graph()
    node_map = {n.id: n for n in nodes}
    node = node_map.get(concept_id)
    if node is None:
        raise ValueError(f"Unknown concept: '{concept_id}'")
    for prereq in node.prerequisites:
        status = mastery.get(prereq, MasteryStatus.not_started)
        if status != MasteryStatus.mastered:
            return False
    return True


def available_nodes(mastery: dict[str, MasteryStatus]) -> list[str]:
    nodes = load_concept_graph()
    result: list[str] = []
    for n in nodes:
        current_status = mastery.get(n.id, MasteryStatus.not_started)
        if current_status == MasteryStatus.mastered:
            continue
        if prerequisites_met(n.id, mastery):
            result.append(n.id)
    return result


def topological_order() -> list[str]:
    nodes = load_concept_graph()
    adjacency = {n.id: n.prerequisites for n in nodes}
    visited: set[str] = set()
    result: list[str] = []

    def dfs(v: str) -> None:
        if v in visited:
            return
        visited.add(v)
        for u in adjacency.get(v, []):
            dfs(u)
        result.append(v)

    for n in nodes:
        dfs(n.id)
    return result


def select_zpd(profile_mastery: dict[str, MasteryStatus], k: int = 3) -> list[str]:
    available = available_nodes(profile_mastery)
    topo = topological_order()
    ordered = [n for n in topo if n in available]
    return ordered[:k]
