# Copyright 2026 Softwell S.r.l. - SPDX-License-Identifier: Apache-2.0
"""Contract: the ``.tytxl`` parity fixtures of tests/fixtures/tytxl.

The README of the fixture folder describes each group. Every Bag library runs
the same three groups on its own copy of the folder.
"""

from __future__ import annotations

import io
import json
from contextlib import nullcontext

import pytest
from genro_tytx import from_tytx_iter

from genro_bag import Bag, BagSerializationError
from genro_bag._resolver_wire import is_resolver
from tests.tytxl_fixtures import (
    FIXTURE_DIR,
    FIXTURE_HASH,
    fixed_clock,
    fixture_registrations,
    folder_hash,
)

CASES = json.loads((FIXTURE_DIR / "cases.json").read_text(encoding="utf-8"))
SIGNING = CASES["signing"]


@pytest.fixture(autouse=True)
def registrations():
    with fixture_registrations():
        yield


def read_text(name: str) -> str:
    return (FIXTURE_DIR / name).read_bytes().decode("utf-8")


def value_shape(value):
    """Return a comparable form of a value: type and repr of scalars, nested Bags expanded."""
    if isinstance(value, Bag):
        return bag_shape(value)
    if isinstance(value, dict):
        return {key: value_shape(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [value_shape(item) for item in value]
    if is_resolver(value):
        return ("resolver", value.serialize())
    return (type(value).__name__, repr(value))


def bag_shape(bag: Bag):
    """Return class, labels, tags, attributes, resolvers and values of a Bag, recursively."""
    nodes = []
    for node in bag:
        resolver = node.resolver.serialize() if node.resolver is not None else None
        nodes.append(
            [
                node.label,
                node.node_tag,
                value_shape(dict(node.attr)),
                resolver,
                value_shape(node.get_value(static=True)),
            ]
        )
    return [type(bag).__name__, nodes]


def case_key(case: dict) -> str | None:
    return SIGNING["key"] if case.get("signed") else None


def case_clock(case: dict):
    return fixed_clock(SIGNING["now"]) if case.get("signed") else nullcontext()


def expected_blocks(case: dict) -> list:
    """Return (meta, bag) of each block of a case, read from its to_tytx inputs."""
    blocks = []
    for block in case["blocks"]:
        bag = Bag.from_tytx(read_text(block["input"]), sign_key=case_key(case))
        meta = next(iter(from_tytx_iter([block["meta"]]))) if "meta" in block else None
        blocks.append((meta, bag))
    return blocks


def test_folder_hash():
    assert folder_hash() == FIXTURE_HASH.read_text(encoding="ascii").strip()


@pytest.mark.parametrize("case", CASES["byte"], ids=lambda case: case["name"])
def test_byte_parity(case):
    with case_clock(case):
        blocks = expected_blocks(case)
        written = "".join(
            line
            for meta, bag in blocks
            for line in bag.to_tytxl(
                meta=meta,
                sign_key=case_key(case),
                expires_in=SIGNING["expires_in"] if case.get("signed") else None,
            )
        )
        assert written.encode("utf-8") == (FIXTURE_DIR / case["expected"]).read_bytes()
        read = list(
            Bag.read_tytxl_blocks(io.StringIO(read_text(case["expected"])), sign_key=case_key(case))
        )
    assert [(meta, bag_shape(bag)) for meta, bag in read] == [
        (meta, bag_shape(bag)) for meta, bag in blocks
    ]


@pytest.mark.parametrize("case", CASES["decode"], ids=lambda case: case["name"])
def test_decode_parity(case):
    with case_clock(case):
        blocks = expected_blocks(case)
        read = list(
            Bag.read_tytxl_blocks(io.StringIO(read_text(case["expected"])), sign_key=case_key(case))
        )
    assert [(meta, bag_shape(bag)) for meta, bag in read] == [
        (meta, bag_shape(bag)) for meta, bag in blocks
    ]


@pytest.mark.parametrize("case", CASES["errors"], ids=lambda case: case["name"])
def test_errors(case):
    lines = io.StringIO(read_text(case["input"]))
    with pytest.raises(BagSerializationError) as error:
        if case["reader"] == "from_tytxl":
            Bag.from_tytxl(lines)
        else:
            list(Bag.read_tytxl_blocks(lines, count=case.get("count")))
    assert str(error.value) == case["message"]
