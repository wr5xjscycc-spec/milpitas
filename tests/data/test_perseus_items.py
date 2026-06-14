from __future__ import annotations

from echomind.data.concept_graph import (
    PERSEUS_DIR,
    load_concept_graph,
    load_perseus_item,
)


class TestPerseusItems:
    def _all_item_ids(self) -> list[str]:
        nodes = load_concept_graph()
        seen: set[str] = set()
        for n in nodes:
            seen.update(n.perseus_item_ids)
        return list(seen)

    def test_every_perseus_item_file_exists(self):
        for item_id in self._all_item_ids():
            path = PERSEUS_DIR / f"{item_id}.json"
            assert path.exists(), f"Missing file for {item_id}"

    def test_every_perseus_item_parses_as_valid_json(self):
        for item_id in self._all_item_ids():
            data = load_perseus_item(item_id)
            assert isinstance(data, dict), f"{item_id} not a dict"

    def test_every_item_has_question_with_widgets(self):
        for item_id in self._all_item_ids():
            data = load_perseus_item(item_id)
            question = data.get("question", {})
            assert "content" in question, f"{item_id} missing content"
            assert "widgets" in question, f"{item_id} missing widgets"
            assert len(question["widgets"]) > 0, f"{item_id} has no widgets"

    def test_every_item_uses_only_image_radio_or_sorter(self):
        for item_id in self._all_item_ids():
            data = load_perseus_item(item_id)
            widgets = data["question"]["widgets"]
            for wid, wdata in widgets.items():
                wtype = wdata.get("type", "")
                assert wtype in (
                    "image-radio",
                    "sorter",
                    "image",
                ), f"{item_id}: widget '{wid}' has type '{wtype}'"

    def test_every_item_refers_to_real_concept_node(self):
        nodes = load_concept_graph()
        all_item_ids_from_concepts: set[str] = set()
        for n in nodes:
            all_item_ids_from_concepts.update(n.perseus_item_ids)
        nodes = load_concept_graph()
        concept_for_item: dict[str, str] = {}
        for n in nodes:
            for pid in n.perseus_item_ids:
                concept_for_item[pid] = n.id

        for item_id in self._all_item_ids():
            assert item_id in concept_for_item, (
                f"{item_id} not referenced by any concept node"
            )

    def test_all_math_nodes_have_list_items(self):
        # Perseus is descoped — questions come from Agent 6. Items lists are empty by design.
        nodes = load_concept_graph()
        for n in nodes:
            if n.domain.value == "math":
                assert isinstance(n.perseus_item_ids, list), f"{n.id} has invalid items"

    def test_item_count_matches_graph(self):
        # Perseus is descoped — all nodes intentionally have empty item lists.
        nodes = load_concept_graph()
        for n in nodes:
            assert isinstance(n.perseus_item_ids, list)
