# Copyright 2026 Softwell S.r.l. - SPDX-License-Identifier: Apache-2.0
"""Contract: the optional ``condition`` predicate of ``_node_flattener``.

- ``condition(node)`` runs on the original BagNode, once per visited
  occurrence, before the row is yielded, encoded or descended.
- ``False`` drops the node and its whole subtree; later siblings stay;
  the filter applies at every nesting level.
- Resolvers are never evaluated and the Bag is never mutated.
- ``condition=None`` leaves the output unchanged, signatures and
  registered subclasses included.
"""

import pytest
from genro_tytx import register_type

from genro_bag import Bag, BagSerializationError
from genro_bag._subtype_wire import CLS_ATTRIBUTE
from genro_bag.bagnode import BagNode
from genro_bag.resolver import BagSyncResolver

KEY = "condition-secret"


class CountingResolver(BagSyncResolver):
    class_kwargs = {"cache_time": 0, "read_only": False, "tag": None}
    calls = 0

    def load(self):
        type(self).calls += 1
        return Bag({"loaded": 1})


class ConditionBranch(Bag):
    __tytx_suffix__ = "TESTCONDBRANCH"


register_type(
    ConditionBranch,
    ConditionBranch.__tytx_suffix__,
    lambda bag: bag._to_tytx_payload(),
    ConditionBranch._from_tytx_payload,
)


def build_tree():
    tree = Bag()
    tree.set_item("a", 1)
    tree.set_item("secret.x", 2)
    tree.set_item("secret.deep.y", 3)
    tree.set_item("pub.keep", 4)
    tree.set_item("pub.hide", 5, hidden=True)
    tree.set_item("pub.inner.hide", 6, hidden=True)
    tree.set_item("pub.inner.keep", 7)
    tree.set_item("z", 8)
    return tree


def rows(bag, condition=None, *args):
    return list(bag._node_flattener(*args, condition=condition))


def paths(rows_):
    return [".".join([*parent, label]) for parent, label, _tag, _value, _attr in rows_]


class TestNodeFlattenerCondition:
    def test_false_skips_node_and_subtree_keeps_later_siblings(self):
        result = paths(rows(build_tree(), lambda node: node.label != "secret"))
        assert result == ["a", "pub", "pub.keep", "pub.hide", "pub.inner",
                          "pub.inner.hide", "pub.inner.keep", "z"]

    def test_filter_applies_at_every_level(self):
        result = paths(rows(build_tree(), lambda node: not node.attr.get("hidden")))
        assert result == ["a", "secret", "secret.x", "secret.deep", "secret.deep.y",
                          "pub", "pub.keep", "pub.inner", "pub.inner.keep", "z"]

    def test_called_once_per_visited_node_on_original_bagnode(self):
        tree = build_tree()
        seen = []

        def condition(node):
            seen.append(node)
            return node.label != "secret"

        rows(tree, condition)
        # Children of the skipped "secret" are never visited.
        expected = [tree.get_node(p) for p in (
            "a", "secret", "pub", "pub.keep", "pub.hide", "pub.inner",
            "pub.inner.hide", "pub.inner.keep", "z")]
        assert len(seen) == len(expected)
        for got, want in zip(seen, expected):
            assert isinstance(got, BagNode)
            assert got is want

    def test_condition_runs_before_yield(self):
        tree = build_tree()
        events = []

        def condition(node):
            events.append(("condition", node.label))
            return True

        for _parent, label, *_rest in tree._node_flattener(condition=condition):
            events.append(("row", label))
        assert events[:4] == [("condition", "a"), ("row", "a"),
                              ("condition", "secret"), ("row", "secret")]

    def test_skipped_node_is_not_encoded(self):
        tree = Bag()
        tree.set_item("bad", 1, _attributes={CLS_ATTRIBUTE: "reserved"})
        tree.set_item("ok", 1)
        with pytest.raises(BagSerializationError):
            rows(tree)
        # Encoding would raise on the reserved attribute: a skipped node is never encoded.
        result = rows(tree, lambda node: node.label != "bad")
        assert paths(result) == ["ok"]

    def test_resolvers_not_evaluated(self, monkeypatch):
        monkeypatch.setattr(CountingResolver, "calls", 0)
        tree = Bag()
        tree.set_item("lazy", CountingResolver(tag="v"))
        tree.set_item("attr", "v", who=CountingResolver(tag="a"))
        tree.set_item("skip", CountingResolver(tag="s"))
        result = rows(tree, lambda node: node.label != "skip")
        assert paths(result) == ["lazy", "attr"]
        assert CountingResolver.calls == 0

    def test_bag_not_mutated(self):
        tree = build_tree()
        before = tree.to_tytx()
        rows(tree, lambda node: not node.attr.get("hidden") and node.label != "secret")
        assert tree.to_tytx() == before
        assert tree["secret.deep.y"] == 3
        assert tree["pub.inner.hide"] == 6

    def test_none_output_unchanged(self):
        tree = build_tree()
        assert rows(tree, None) == list(tree._node_flattener())
        assert rows(tree, None) == rows(tree, lambda node: True)

    def test_none_signed_output_unchanged(self, monkeypatch):
        monkeypatch.setattr("genro_toolbox.signing.time.time", lambda: 1000)
        tree = Bag()
        tree.set_item("lazy", CountingResolver(tag="v"))
        tree.set_item("attr", "v", who=CountingResolver(tag="a"))
        baseline = list(tree._node_flattener(KEY, 60))
        assert list(tree._node_flattener(KEY, 60, None)) == baseline
        assert list(tree._node_flattener(KEY, 60, lambda node: True)) == baseline

    def test_none_subclass_output_unchanged(self):
        tree = ConditionBranch()
        tree.set_item("branch", ConditionBranch())
        tree.set_item("branch.plain", Bag())
        tree.set_item("branch.plain.nested", ConditionBranch())
        tree.set_item("other", ConditionBranch())
        baseline = list(tree._node_flattener())
        assert rows(tree, None) == baseline
        filtered = rows(tree, lambda node: node.label != "branch")
        assert filtered == [row for row in baseline if row[1] == "other"]
