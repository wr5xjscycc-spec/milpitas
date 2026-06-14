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

    def test_perseus_item_ids_are_lists(self):
        nodes = load_concept_graph()
        for n in nodes:
            assert isinstance(n.perseus_item_ids, list), f"{n.id} has invalid perseus_item_ids"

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
        # fractions_equivalence has no prerequisites
        assert prerequisites_met("fractions_equivalence", {})

    def test_returns_true_when_prereq_mastered(self):
        mastery = {"fractions_equivalence": MasteryStatus.mastered}
        assert prerequisites_met("decimal_place_value", mastery)

    def test_returns_false_when_prereq_not_mastered(self):
        mastery = {"fractions_equivalence": MasteryStatus.progressing}
        assert not prerequisites_met("decimal_place_value", mastery)

    def test_returns_false_when_prereq_not_started(self):
        mastery = {}
        assert not prerequisites_met("decimal_place_value", mastery)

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
        mastery = {"fractions_equivalence": MasteryStatus.mastered}
        avail = available_nodes(mastery)
        assert "fractions_equivalence" not in avail

    def test_chain_node_appears_when_prereq_met(self):
        mastery = {"fractions_equivalence": MasteryStatus.mastered}
        avail = available_nodes(mastery)
        assert "decimal_place_value" in avail

    def test_chain_node_excluded_when_prereq_not_met(self):
        mastery = {}
        avail = available_nodes(mastery)
        assert "decimal_place_value" not in avail

    def test_deep_chain_requires_all_prereqs(self):
        # vocabulary_context_clues → figurative_language
        mastery = {"vocabulary_context_clues": MasteryStatus.mastered}
        avail = available_nodes(mastery)
        assert "figurative_language" in avail
        # opinion_writing requires text_evidence (not yet mastered)
        assert "opinion_writing" not in avail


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
        mastery = {"fractions_equivalence": MasteryStatus.mastered}
        zpd = select_zpd(mastery, k=10)
        assert "fractions_equivalence" not in zpd
        assert "decimal_place_value" in zpd

    def test_default_k_is_3(self):
        zpd = select_zpd({})
        assert len(zpd) <= 3


class TestTopologicalOrder:
    def test_math_fraction_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["fractions_equivalence"] < positions["decimal_place_value"]
        assert positions["fractions_equivalence"] < positions["data_and_measurement"]

    def test_math_operations_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["multi_digit_operations"] < positions["expressions_and_patterns"]

    def test_ela_reading_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["main_idea_and_details"] < positions["text_evidence"]
        assert positions["main_idea_and_details"] < positions["text_structure"]
        assert positions["text_evidence"] < positions["opinion_writing"]

    def test_ela_vocabulary_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["vocabulary_context_clues"] < positions["figurative_language"]

    def test_science_ecosystem_chain_correct(self):
        order = topological_order()
        positions = {nid: i for i, nid in enumerate(order)}
        assert positions["ecosystems_food_webs"] < positions["earth_systems"]
        assert positions["ecosystems_food_webs"] < positions["life_cycles_and_traits"]
        assert positions["force_and_motion"] < positions["energy_transfer"]
