# Copyright 2026 Softwell S.r.l. - SPDX-License-Identifier: Apache-2.0
"""Cases and class registrations of the ``.tytxl`` parity fixtures.

The fixtures live in ``tests/fixtures/tytxl/`` and are the contract shared
with genro-bag-js and genro-bag-rs (see the README there). This module
holds the registrations the fixtures name and the Bags they are made from.

Write the fixture files again (only when the contract changes)::

    python -m tests.tytxl_fixtures

Then read every changed file before you commit it.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from datetime import time as dtime
from decimal import Decimal
from pathlib import Path

import genro_toolbox.signing as signing
from genro_tytx import get_subtype_dict, register_type, set_subtype_dict, to_tytx_iter

from genro_bag import Bag
from genro_bag.resolvers import UuidResolver

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "tytxl"
FIXTURE_HASH = Path(__file__).parent / "fixtures" / "tytxl.sha256"


class FixtureSource(Bag):
    """X subclass, registered as "FixtureSource"."""


class FixturePage(FixtureSource):
    """X subclass of FixtureSource, registered as "FixturePage"."""


class FixtureTyped(Bag):
    """Bag type of its own TYTX suffix "FIXTYPED"."""

    __tytx_suffix__ = "FIXTYPED"


class FixtureTypedPage(FixtureTyped):
    """FIXTYPED subclass, registered as "FixtureTypedPage"."""


register_type(
    FixtureTyped,
    "FIXTYPED",
    lambda bag: bag._to_tytx_payload(),
    FixtureTyped._from_tytx_payload,
)


@contextmanager
def fixture_registrations() -> Iterator[None]:
    """Register the fixture classes in the subtype dictionaries, then restore them."""
    before_x = get_subtype_dict("X")
    before_typed = get_subtype_dict("FIXTYPED")
    set_subtype_dict("X", {**before_x, "FixtureSource": FixtureSource, "FixturePage": FixturePage})
    set_subtype_dict(
        "FIXTYPED",
        {**before_typed, "FixtureTyped": FixtureTyped, "FixtureTypedPage": FixtureTypedPage},
    )
    try:
        yield
    finally:
        set_subtype_dict("X", before_x)
        set_subtype_dict("FIXTYPED", before_typed)


class _FixedClock:
    """Stands in for the time module of genro_toolbox.signing."""

    def __init__(self, now: float) -> None:
        self.now = now

    def time(self) -> float:
        return self.now


@contextmanager
def fixed_clock(now: float) -> Iterator[None]:
    """Make genro_toolbox.signing read a fixed Unix time."""
    before = signing.time
    signing.time = _FixedClock(now)  # type: ignore[assignment]
    try:
        yield
    finally:
        signing.time = before


# ==================== Bags of the byte-parity cases ====================


def bag_plain() -> Bag:
    bag = Bag()
    bag.set_item("name", "Alice", _attributes={"role": "admin"}, node_tag="field")
    bag["count"] = 42
    bag["config.debug"] = True
    bag["config.port"] = 8080
    bag.set_item("config.host", "localhost", _attributes={"secure": False})
    return bag


def bag_subclass_root() -> Bag:
    bag = FixtureSource()
    bag["title"] = "Home"
    return bag


def bag_branch_subclasses() -> Bag:
    bag = FixtureSource()
    bag.set_item("page", FixturePage(), node_tag="page")
    bag["page.text"] = "hello"
    bag["page.inner"] = FixtureSource()
    bag["page.inner.leaf"] = 1
    bag["sibling"] = FixtureSource()
    return bag


def bag_suffix_branches() -> Bag:
    bag = Bag()
    bag["typed"] = FixtureTyped()
    bag["typed.page"] = FixtureTypedPage()
    bag["typed.page.data"] = Bag()
    bag["typed.page.data.value"] = 7
    bag["typed.label"] = "x"
    bag["last"] = 9
    return bag


def bag_plain_under_subclass() -> Bag:
    bag = FixtureSource()
    bag["data"] = Bag()
    bag["data.a"] = 1
    bag["data.deep"] = Bag()
    bag["data.deep.b"] = 2
    bag["data.back"] = FixtureSource()
    return bag


def bag_literal_colons() -> Bag:
    bag = Bag()
    bag.set_item("a::b", "c::d", _attributes={"k::x": "v::N"}, node_tag="t::T")
    bag._append_literal("x::X", Bag({"leaf::N": "::D"}))
    bag["plain"] = "::X"
    return bag


def bag_dotted_labels() -> Bag:
    return Bag({"a.b": {"c.d": 1}, "e.f": "g"})


def bag_nested_containers() -> Bag:
    bag = Bag()
    bag["list"] = [1, "two", Decimal("3.5"), [date(2026, 1, 15)]]
    bag["dict"] = {"a": 1, "b": {"c": "d::e"}}
    bag["bag_in_dict"] = {"inner": Bag({"x": 1})}
    bag.set_item("attr_list", "v", _attributes={"items": [1, 2, {"k": Decimal("0.5")}]})
    return bag


def bag_null() -> Bag:
    bag = Bag()
    bag["empty"] = None
    bag.set_item("attr", "v", _attributes={"missing": None}, _remove_null_attributes=False)
    bag["list"] = [None, 1]
    return bag


def bag_all_types() -> Bag:
    bag = Bag()
    bag["int"] = 42
    bag["negative"] = -7
    bag["float"] = 3.25
    bag["decimal"] = Decimal("12.5")
    bag["true"] = True
    bag["false"] = False
    bag["text"] = "hello"
    bag["date"] = date(2026, 1, 15)
    bag["datetime"] = datetime(2026, 1, 15, 9, 30, 15, 123000, tzinfo=UTC)
    bag["time"] = dtime(9, 30, 15, 500000)
    bag["bytes"] = b"\x00\x01hi"
    bag.set_item(
        "typed_attrs",
        "v",
        _attributes={"d": date(2026, 1, 15), "n": Decimal("0.5"), "i": 3, "b": True},
    )
    return bag


def bag_unicode() -> Bag:
    bag = Bag()
    bag["città"] = "perché"
    bag["cjk"] = "漢字"
    bag["emoji"] = "😀"
    bag["separators"] = "a\u2028b\u2029c"
    bag["controls"] = 'tab\tnl\ncr\r"quote"\\back\x01'
    bag.set_item("attr", "v", _attributes={"città": "ü"})
    return bag


def bag_resolvers() -> Bag:
    bag = Bag()
    bag["id"] = UuidResolver("uuid4")
    bag.set_item("doc", "text", _attributes={"author": UuidResolver("uuid4")})
    return bag


def bag_meta() -> Bag:
    return Bag({"a": 1})


def bag_second_block() -> Bag:
    bag = Bag()
    bag["total"] = Decimal("10.5")
    return bag


# ==================== Bags of the decode-parity cases ====================


def bag_integral_float() -> Bag:
    bag = Bag()
    bag.set_item("one", 1.0, _attributes={"weight": 2.0})
    bag.set_item("list", [3.0])
    return bag


def bag_negative_zero() -> Bag:
    return Bag({"zero": -0.0})


def bag_integer_keys() -> Bag:
    bag = Bag()
    bag.set_item("node", "v", _attributes={"b": 1, "2": 2, "1": 3})
    return bag


def bag_float_exponent() -> Bag:
    return Bag({"big": 1e16, "small": 1e-7})


def bag_decimal_trailing_zero() -> Bag:
    return Bag({"price": Decimal("12.50")})


def bag_datetime_midnight() -> Bag:
    return Bag({"at": datetime(2026, 1, 15, tzinfo=UTC), "midnight": dtime(0, 0)})


# ==================== Cases ====================

SIGNING = {"key": "tytxl-fixture-key", "now": 1767225600, "expires_in": 3600}

BYTE_CASES = [
    {"name": "plain", "blocks": [(bag_plain, None)]},
    {"name": "empty", "blocks": [(Bag, None)]},
    {"name": "subclass-root", "blocks": [(bag_subclass_root, None)]},
    {"name": "branch-subclasses", "blocks": [(bag_branch_subclasses, None)]},
    {"name": "suffix-branches", "blocks": [(bag_suffix_branches, None)]},
    {"name": "plain-under-subclass", "blocks": [(bag_plain_under_subclass, None)]},
    {"name": "literal-colons", "blocks": [(bag_literal_colons, None)]},
    {"name": "dotted-labels", "blocks": [(bag_dotted_labels, None)]},
    {"name": "nested-containers", "blocks": [(bag_nested_containers, None)]},
    {"name": "null", "blocks": [(bag_null, None)]},
    {"name": "all-types", "blocks": [(bag_all_types, None)]},
    {"name": "unicode", "blocks": [(bag_unicode, None)]},
    {"name": "resolvers", "blocks": [(bag_resolvers, None)]},
    {
        "name": "meta",
        "blocks": [(bag_meta, {"role": "source", "at": date(2026, 1, 15), "n": Decimal("1.5")})],
    },
    {
        "name": "two-blocks",
        "blocks": [(bag_plain, {"role": "source"}), (bag_second_block, {"role": "data"})],
    },
]

DECODE_CASES = [
    {"name": "integral-float", "bag": bag_integral_float},
    {"name": "negative-zero", "bag": bag_negative_zero},
    {"name": "integer-keys", "bag": bag_integer_keys},
    {"name": "float-exponent", "bag": bag_float_exponent},
    {"name": "decimal-trailing-zero", "bag": bag_decimal_trailing_zero},
    {"name": "datetime-midnight", "bag": bag_datetime_midnight},
    {"name": "resolvers-signed", "bag": bag_resolvers, "signed": True},
]

# Reading variants: the lines of a byte case written another way.
FRAMING_CASES = [
    {"name": "crlf", "from": "plain", "edit": "crlf"},
    {"name": "no-final-lf", "from": "plain", "edit": "no-final-lf"},
    {"name": "blank-lines", "from": "plain", "edit": "blank-lines"},
]

ERROR_CASES = [
    {
        "name": "empty-input",
        "reader": "from_tytxl",
        "text": "",
        "message": "line 1: truncated input: end of input before a block header",
    },
    {
        "name": "only-blank-lines",
        "reader": "from_tytxl",
        "text": "\n  \n\t\n",
        "message": "line 4: truncated input: end of input before a block header",
    },
    {
        "name": "missing-header",
        "reader": "from_tytxl",
        "text": '[[],"a",null,1,{}]\n{"__totalrows":1}\n',
        "message": 'line 1: missing block header: expected an object with "__cls"',
    },
    {
        "name": "header-without-cls",
        "reader": "from_tytxl",
        "text": '{"__meta":{}}\n{"__totalrows":0}\n',
        "message": 'line 1: missing block header: expected an object with "__cls"',
    },
    {
        "name": "unknown-class",
        "reader": "from_tytxl",
        "text": '\n{"__cls":"Nope"}\n{"__totalrows":0}\n',
        "message": 'line 2: unknown Bag class "Nope"',
    },
    {
        "name": "invalid-json",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n[[],"a",null,1,{}\n{"__totalrows":1}\n',
        "message": "line 2: invalid JSON",
    },
    {
        "name": "row-four-items",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n[[],"a",null,1]\n{"__totalrows":1}\n',
        "message": "line 2: row is not an array of 5 items",
    },
    {
        "name": "row-object",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n{"a":1}\n{"__totalrows":1}\n',
        "message": "line 2: row is not an array of 5 items",
    },
    {
        "name": "unknown-parent",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n\n[["missing"],"a",null,1,{}]\n{"__totalrows":1}\n',
        "message": 'line 3: unknown parent ["missing"]',
    },
    {
        "name": "parent-not-array",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n["","a",null,1,{}]\n{"__totalrows":1}\n',
        "message": 'line 2: unknown parent ""',
    },
    {
        "name": "header-inside-block",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n[[],"a",null,1,{}]\n{"__cls":"Bag"}\n{"__totalrows":0}\n',
        "message": "line 3: header inside a block",
    },
    {
        "name": "wrong-totalrows",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\r\n[[],"a",null,1,{}]\r\n{"__totalrows":2}\r\n',
        "message": 'line 3: "__totalrows" is 2, rows read: 1',
    },
    {
        "name": "missing-totalrows",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n[[],"a",null,1,{}]\n',
        "message": 'line 3: truncated input: end of input before "__totalrows"',
    },
    {
        "name": "truncated",
        "reader": "from_tytxl",
        "text": '{"__cls":"Bag"}\n[[],"a",null,"::X",{}]\n[["a"],"b",null,1,{}]',
        "message": 'line 4: truncated input: end of input before "__totalrows"',
    },
    {
        "name": "blocks-trailing-row",
        "reader": "read_tytxl_blocks",
        "text": '{"__cls":"Bag"}\n{"__totalrows":0}\n[[],"a",null,1,{}]\n',
        "message": 'line 3: missing block header: expected an object with "__cls"',
    },
    {
        "name": "blocks-count-missing-block",
        "reader": "read_tytxl_blocks",
        "count": 2,
        "text": '{"__cls":"Bag"}\n{"__totalrows":0}\n',
        "message": "line 3: truncated input: end of input before a block header",
    },
]


# ==================== Writing the fixture files ====================


def tytxl_text(bag: Bag, meta: object = None, signed: bool = False) -> str:
    """Return the .tytxl text of one block, signed with the fixture key when asked."""
    if not signed:
        return "".join(bag.to_tytxl(meta=meta))
    with fixed_clock(SIGNING["now"]):
        return "".join(
            bag.to_tytxl(meta=meta, sign_key=SIGNING["key"], expires_in=SIGNING["expires_in"])
        )


def tytx_text(bag: Bag, signed: bool = False) -> str:
    """Return the to_tytx text of a Bag, signed with the fixture key when asked."""
    if not signed:
        return bag.to_tytx()  # type: ignore[return-value]
    with fixed_clock(SIGNING["now"]):
        return bag.to_tytx(sign_key=SIGNING["key"], expires_in=SIGNING["expires_in"])  # type: ignore[return-value]


def framing_edit(text: str, edit: str) -> str:
    """Return the lines of text written another way, with the same content."""
    if edit == "crlf":
        return text.replace("\n", "\r\n")
    if edit == "no-final-lf":
        return text[:-1]
    lines = text.split("\n")
    return "\n \n".join(lines[:2]) + "\n\t\n\n" + "\n".join(lines[2:])


def write_fixtures() -> None:
    """Write every fixture file and cases.json."""
    index: dict[str, object] = {"signing": SIGNING, "byte": [], "decode": [], "errors": []}
    expected_texts = {}
    with fixture_registrations():
        for case in BYTE_CASES:
            name = case["name"]
            signed = case.get("signed", False)
            blocks = []
            expected = ""
            for position, (factory, meta) in enumerate(case["blocks"], 1):
                bag = factory()
                suffix = "" if len(case["blocks"]) == 1 else f".{position}"
                input_name = f"byte/{name}{suffix}.tytx"
                _write_bytes(input_name, tytx_text(bag, signed))
                block = {"input": input_name}
                if meta is not None:
                    block["meta"] = next(iter(to_tytx_iter([meta])))
                blocks.append(block)
                expected += tytxl_text(bag, meta, signed)
            expected_name = f"byte/{name}.tytxl"
            _write_bytes(expected_name, expected)
            expected_texts[name] = expected
            index["byte"].append(  # type: ignore[union-attr]
                {"name": name, "blocks": blocks, "expected": expected_name, "signed": signed}
            )
        for case in DECODE_CASES:
            name = case["name"]
            signed = case.get("signed", False)
            bag = case["bag"]()
            input_name = f"decode/{name}.tytx"
            expected_name = f"decode/{name}.tytxl"
            _write_bytes(input_name, tytx_text(bag, signed))
            _write_bytes(expected_name, tytxl_text(bag, None, signed))
            index["decode"].append(  # type: ignore[union-attr]
                {
                    "name": name,
                    "blocks": [{"input": input_name}],
                    "expected": expected_name,
                    "signed": signed,
                }
            )
        for case in FRAMING_CASES:
            name = case["name"]
            expected_name = f"decode/{name}.tytxl"
            _write_bytes(expected_name, framing_edit(expected_texts[case["from"]], case["edit"]))
            source = next(c for c in index["byte"] if c["name"] == case["from"])  # type: ignore[union-attr]
            index["decode"].append(  # type: ignore[union-attr]
                {"name": name, "blocks": source["blocks"], "expected": expected_name}
            )
    for case in ERROR_CASES:
        name = case["name"]
        input_name = f"errors/{name}.tytxl"
        _write_bytes(input_name, case["text"])
        entry = {"name": name, "input": input_name, "reader": case["reader"]}
        if "count" in case:
            entry["count"] = case["count"]
        entry["message"] = case["message"]
        index["errors"].append(entry)  # type: ignore[union-attr]
    (FIXTURE_DIR / "cases.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def folder_hash() -> str:
    """Return the SHA-256 of the fixture folder, as the fixture README defines it."""
    files = sorted(
        (path.relative_to(FIXTURE_DIR).as_posix().encode("utf-8"), path)
        for path in FIXTURE_DIR.rglob("*")
        if path.is_file()
    )
    digest = hashlib.sha256()
    for relative, path in files:
        content = path.read_bytes()
        digest.update(relative + b"\n" + str(len(content)).encode("ascii") + b"\n" + content)
    return digest.hexdigest()


def _write_bytes(name: str, text: str) -> None:
    """Write text as UTF-8 bytes, line ends unchanged."""
    (FIXTURE_DIR / name).write_bytes(text.encode("utf-8"))


if __name__ == "__main__":
    for group in ("byte", "decode", "errors"):
        (FIXTURE_DIR / group).mkdir(parents=True, exist_ok=True)
    write_fixtures()
    FIXTURE_HASH.write_text(folder_hash() + "\n", encoding="ascii")
    print(f"fixtures written in {FIXTURE_DIR} at {time.strftime('%Y-%m-%d %H:%M:%S')}")
