from __future__ import annotations

import pytest

from echomind.data.concept_graph import (
    available_nodes,
    load_concept_graph,
    prerequisites_met,
    select_zpd,
    topological_order,
)
from echomind.schemas import MasteryStatus


class TestLoadAndValidate:
    def test_loads_18_nodes(self):
        nodes = load_concept_graph()
        assert len(nodes) == 18

    def test_all_prereq_ids_exist(self):
        nodes = load_concept_graph()
        ids = {n.id for n in nodes}
        for n in nodes:
            for prereq in n.prerequisites:
                assert prereq in ids, f"{n.id} has unknown prereq {prereq}"

    def test_all_perseus_item_ids_exist(self):
        nodes = load_concept_graph()
        for n in nodes:
            assert len(n.perseus_item_ids) >= 2, f"{n.id} has fewer than 2 items"

    def test_topological_order_has_all_nodes(self):
        order = topological_order()
        nodes = load_concept_graph()
        assert len(order) == len(nodes)
        assert set(order) == {n.id for n in nodes}

    def test_topological_order_respects_prereqs(self):
        order = topological_order()
        nodes_map = {n.id: n for n in load_concept_graph()}
        positions = {nid: i for i, nid in enumerate(order)}
        for nid, pos in positions.items():
            for prereq in nodes_map[nid].prerequisites:
                assert positions[prereq] < pos, (
                    f"prereq {prereq} not before {nid} in topo order"
                )


class TestPrerequisitesMet:
    def test_returns_true_for_no_prereqs(self):
        assert prerequisites_met("counting_1_5", {})

    def test_returns_true_when_prereq_mastered(self):
        mastery = {"counting_1_5": MasteryStatus.mastered}
        assert prerequisites_met("counting_6_10", mastery)

    def test_returns_false_when_prereq_not_mastered(self):
        mastery = {"counting_1_5": MasteryStatus.progressing}
        assert not prerequisites_met("counting_6_10", mastery)

    def test_returns_false_when_prereq_not_started(self):
        mastery = {}
        assert not prerequisites_met("counting_6_10", mastery)

    def test_raises_for_unknown_concept(self):
        with pytest.raises(ValueError, match="Unknown concept"):
            prerequisites_met("nonexistent", {})


class TestAvailableNodes:
    def test_all_noprereq_nodes_available_with_empty_mastery(self):
        avail = available_nodes({})
        nodes = load_concept_graph()
        no_prereq = {n.id for n in nodes if not n.prerequisites}
        assert set(avail) == no_prereq

    def test_mastered_nodes_excluded(self):
        mastery = {"counting_1_5": MasteryStatus.mastered}
        avail = available_nodes(mastery)
        assert "counting_1_5" not in avail

    def test_chain_node_appears_when_prereq_met(self):
        mastery = {"counting_1_5": MasteryStatus.mastered}
        avail = available_nodes(mastery)
        assert "counting_6_10" in avail

    def test_chain_node_excluded_when_prereq_not_met(self):
        mastery = {}
        avail = available_nodes(mastery)
        assert "counting_6_10" not in avail

    def test_deep_chain_requires_all_prereqs(self):
        mastery = {"shape_recognition": MasteryStatus.mastered}
        avail = available_nodes(mastery)
        assert "pattern_recognition_ab" in avail
        assert "pattern_recognition_abc" not in avail


class TestSelectZpd:
    def test_returns_empty_for_all_mastered(self):
        nodes = load_concept_graph()
        all_mastered = {n.id: MasteryStatus.mastered for n in nodes}
        assert select_zpd(all_mastered) == []

    def test_returns_at_most_k(self):
        zpd = select_zpd({}, k=2)
        assert len(zpd) <= 2

    def test_returns_topologically_earliest(self):
        zpd = select_zpd({}, k=3)
        no_prereq_ids = {n.id for n in load_concept_graph() if not n.prerequisites}
        assert set(zpd).issubset(no_prereq_ids)

    def test_excludes_nodes_with_unmet_prereqs(self):
        mastery = {"counting_1_5": MasteryStatus.mastered}
        zpd = select_zpd(mastery, k=10)
        assert "counting_1_5" not in zpd
        assert "counting_6_10" in zpd

    def test_default_k_is_3(self):
        zpd = select_zpd({})
        assert len(zpd) <= 3


class TestTopologicalOrder:
    def test_counting_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["counting_1_5"] < positions["counting_6_10"]

    def test_pattern_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["shape_recognition"] < positions["pattern_recognition_ab"]
        assert (
            positions["pattern_recognition_ab"] < positions["pattern_recognition_abc"]
        )

    def test_vocabulary_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert (
            positions["vocabulary_animal_names"] < positions["vocabulary_action_words"]
        )

    def test_cause_effect_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["cause_effect_physical"] < positions["cause_effect_social"]
        assert (
            positions["cause_effect_physical"]
            < positions["sequence_understanding_first_then_last"]
        )
