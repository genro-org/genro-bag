# Copyright 2026 Softwell S.r.l. - SPDX-License-Identifier: Apache-2.0
"""Contract: ``Bag.to_tytxl``, ``Bag.from_tytxl``, ``Bag.read_tytxl_blocks``.

The format is in docs/bag/tytxl.md; the parity cases shared with the other
languages are in test_tytxl_fixtures.py.

Scale
1. Writing         iterator of LF lines, header, __meta, __totalrows, root class
2. Canonical text  no spaces, UTF-8, float text
3. Reading         one block, nothing more read, count, end of input
4. Async input     awaitable and async iterator, same rules
5. Signatures      signed round trip; missing, forged, expired; every block
6. Errors          line numbers beyond the fixture cases
7. to_tytx         no compact mode; resolver payload JSON without spaces
"""

from __future__ import annotations

import asyncio
import io
from collections.abc import Iterator
from decimal import Decimal

import pytest
from genro_toolbox import SignatureError, SignatureExpired
from genro_tytx import get_subtype_dict, set_subtype_dict

from genro_bag import Bag, BagSerializationError
from genro_bag.resolvers import UuidResolver
from tests.tytxl_fixtures import FixtureSource, FixtureTyped, fixed_clock

KEY = "server-key"
NOW = 1767225600


@pytest.fixture
def source_registered():
    before = get_subtype_dict("X")
    set_subtype_dict("X", {**before, "FixtureSource": FixtureSource})
    yield
    set_subtype_dict("X", before)


def sample() -> Bag:
    bag = Bag()
    bag["a.b"] = Decimal("1.5")
    bag.set_item("c", "text", _attributes={"k": 1}, node_tag="field")
    return bag


def text_of(bag: Bag, **kwargs) -> str:
    return "".join(bag.to_tytxl(**kwargs))


class Lines:
    """An iterator of lines that records how many lines were taken."""

    def __init__(self, text: str) -> None:
        self.lines = io.StringIO(text).readlines()
        self.taken = 0

    def __iter__(self) -> Iterator[str]:
        return self

    def __next__(self) -> str:
        if self.taken == len(self.lines):
            raise StopIteration
        self.taken += 1
        return self.lines[self.taken - 1]


class AsyncLines:
    """Async form of Lines."""

    def __init__(self, text: str) -> None:
        self.lines = io.StringIO(text).readlines()
        self.taken = 0

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        await asyncio.sleep(0)
        if self.taken == len(self.lines):
            raise StopAsyncIteration
        self.taken += 1
        return self.lines[self.taken - 1]


# =============================================================================
# 1. Writing
# =============================================================================


class TestWriting:
    def test_lines_end_with_lf(self):
        lines = list(sample().to_tytxl())
        assert lines == [
            '{"__cls":"Bag"}\n',
            '[[],"a",null,"::X",{}]\n',
            '[["a"],"b",null,"1.5::N",{}]\n',
            '[[],"c","field","text",{"k":1}]\n',
            '{"__totalrows":3}\n',
        ]

    def test_iterator_not_list(self):
        lines = sample().to_tytxl()
        assert next(lines) == '{"__cls":"Bag"}\n'

    def test_empty_bag(self):
        assert text_of(Bag()) == '{"__cls":"Bag"}\n{"__totalrows":0}\n'

    def test_meta_only_when_given(self):
        assert '"__meta"' not in text_of(Bag())
        assert text_of(Bag(), meta={}).startswith('{"__cls":"Bag","__meta":{}}\n')

    def test_meta_values_are_typed(self):
        header = text_of(Bag(), meta={"n": Decimal("2.5"), "role": "data"}).split("\n")[0]
        assert header == '{"__cls":"Bag","__meta":{"n":"2.5::N","role":"data"}}'

    @pytest.mark.usefixtures("source_registered")
    def test_subclass_root(self):
        assert text_of(FixtureSource()).startswith('{"__cls":"FixtureSource"}\n')

    def test_root_of_other_suffix_refused(self):
        with pytest.raises(BagSerializationError, match="suffix 'FIXTYPED'"):
            list(FixtureTyped().to_tytxl())

    def test_unregistered_root_refused(self):
        with pytest.raises(BagSerializationError, match="not in the TYTX subtype dictionary"):
            list(FixtureSource().to_tytxl())


# =============================================================================
# 2. Canonical text
# =============================================================================


class TestCanonicalText:
    def test_no_spaces_and_utf8(self):
        bag = Bag()
        bag.set_item("città", "a b", _attributes={"x": [1, 2]})
        assert text_of(bag).split("\n")[1] == '[[],"città",null,"a b",{"x":[1,2]}]'

    def test_float_shortest_text(self):
        bag = Bag({"a": 0.1, "b": 2.5})
        assert '"a",null,0.1,' in text_of(bag)
        assert '"b",null,2.5,' in text_of(bag)

    def test_control_characters_escaped(self):
        bag = Bag({"a": "\x01\n"})
        assert '"\\u0001\\n"' in text_of(bag)


# =============================================================================
# 3. Reading
# =============================================================================


class TestReading:
    def test_round_trip(self):
        meta, bag = Bag.from_tytxl(sample().to_tytxl(meta={"role": "x"}))
        assert meta == {"role": "x"}
        assert bag["a.b"] == Decimal("1.5")
        assert bag.get_node("c").node_tag == "field"
        assert bag.get_attr("c", "k") == 1

    def test_meta_none_when_absent(self):
        meta, bag = Bag.from_tytxl(Bag().to_tytxl())
        assert meta is None
        assert type(bag) is Bag and len(bag) == 0

    @pytest.mark.usefixtures("source_registered")
    def test_class_from_header(self):
        _, bag = Bag.from_tytxl(FixtureSource({"a": 1}).to_tytxl())
        assert type(bag) is FixtureSource

    def test_reads_nothing_after_totalrows(self):
        lines = Lines(text_of(sample()) + "not json\n")
        Bag.from_tytxl(lines)
        assert lines.taken == 5
        assert next(lines) == "not json\n"

    def test_count_stops_after_last_block(self):
        lines = Lines(text_of(sample()) + text_of(Bag()) + "rest\n")
        blocks = list(Bag.read_tytxl_blocks(lines, count=2))
        assert len(blocks) == 2
        assert next(lines) == "rest\n"

    def test_count_zero_reads_nothing(self):
        lines = Lines(text_of(Bag()))
        assert list(Bag.read_tytxl_blocks(lines, count=0)) == []
        assert lines.taken == 0

    def test_count_none_reads_to_end(self):
        text = text_of(sample(), meta={"n": 1}) + "\n\n" + text_of(Bag(), meta={"n": 2}) + " \n"
        blocks = list(Bag.read_tytxl_blocks(io.StringIO(text)))
        assert [meta for meta, _ in blocks] == [{"n": 1}, {"n": 2}]

    def test_count_none_on_empty_input(self):
        assert list(Bag.read_tytxl_blocks([])) == []

    def test_blocks_are_lazy(self):
        lines = Lines(text_of(Bag()) + text_of(Bag()))
        blocks = Bag.read_tytxl_blocks(lines)
        next(blocks)
        assert lines.taken == 2

    def test_line_separators_inside_strings(self):
        bag = Bag({"a": "x y\u0085z"})
        _, back = Bag.from_tytxl(io.StringIO(text_of(bag)))
        assert back["a"] == "x y\u0085z"


# =============================================================================
# 4. Async input
# =============================================================================


class TestAsyncInput:
    def test_from_tytxl_awaitable(self):
        lines = AsyncLines(text_of(sample(), meta={"role": "x"}) + "rest\n")

        async def run():
            result = await Bag.from_tytxl(lines)
            return result, await anext(lines)

        (meta, bag), rest = asyncio.run(run())
        assert meta == {"role": "x"}
        assert bag["a.b"] == Decimal("1.5")
        assert rest == "rest\n"

    def test_read_blocks_async_iterator(self):
        lines = AsyncLines(text_of(sample()) + "\n" + text_of(Bag(), meta={"n": 2}))

        async def run():
            return [block async for block in Bag.read_tytxl_blocks(lines)]

        blocks = asyncio.run(run())
        assert [meta for meta, _ in blocks] == [None, {"n": 2}]

    def test_read_blocks_async_count(self):
        lines = AsyncLines(text_of(Bag()) + text_of(Bag()) + "rest\n")

        async def run():
            blocks = [block async for block in Bag.read_tytxl_blocks(lines, count=2)]
            return blocks, await anext(lines)

        blocks, rest = asyncio.run(run())
        assert len(blocks) == 2
        assert rest == "rest\n"

    def test_async_errors_have_line_numbers(self):
        lines = AsyncLines('{"__cls":"Bag"}\n\n[[],"a",null,1]\n')
        with pytest.raises(BagSerializationError, match="^line 3: row is not an array of 5 items$"):
            asyncio.run(Bag.from_tytxl(lines))

    def test_async_truncated(self):
        lines = AsyncLines('{"__cls":"Bag"}\n')
        with pytest.raises(BagSerializationError, match="^line 2: truncated input"):
            asyncio.run(Bag.from_tytxl(lines))


# =============================================================================
# 5. Signatures
# =============================================================================


def resolver_bag() -> Bag:
    bag = Bag()
    bag["id"] = UuidResolver("uuid4")
    bag.set_item("doc", "text", _attributes={"author": UuidResolver("uuid4")})
    return bag


class TestSignatures:
    def test_signed_round_trip(self):
        text = text_of(resolver_bag(), sign_key=KEY, expires_in=60)
        _, bag = Bag.from_tytxl(io.StringIO(text), sign_key=KEY)
        assert isinstance(bag.get_resolver("id"), UuidResolver)
        assert isinstance(bag.get_attr("doc", "author"), UuidResolver)

    def test_signed_payload_is_not_plain_json(self):
        assert "resolver_module" not in text_of(resolver_bag(), sign_key=KEY)

    def test_missing_signature(self):
        text = text_of(resolver_bag())
        with pytest.raises(SignatureError, match="^line 2: "):
            Bag.from_tytxl(io.StringIO(text), sign_key=KEY)

    def test_missing_signature_in_attribute(self):
        bag = Bag()
        bag.set_item("doc", "text", _attributes={"author": UuidResolver("uuid4")})
        with pytest.raises(SignatureError, match="^line 2: "):
            Bag.from_tytxl(io.StringIO(text_of(bag)), sign_key=KEY)

    def test_forged_signature(self):
        text = text_of(resolver_bag(), sign_key="other-key")
        with pytest.raises(SignatureError, match="^line 2: Signature does not match"):
            Bag.from_tytxl(io.StringIO(text), sign_key=KEY)

    def test_expired_signature(self):
        with fixed_clock(NOW):
            text = text_of(resolver_bag(), sign_key=KEY, expires_in=60)
        with fixed_clock(NOW + 61), pytest.raises(SignatureExpired, match="^line 2: "):
            Bag.from_tytxl(io.StringIO(text), sign_key=KEY)

    def test_valid_before_expiry(self):
        with fixed_clock(NOW):
            text = text_of(resolver_bag(), sign_key=KEY, expires_in=60)
        with fixed_clock(NOW + 59):
            _, bag = Bag.from_tytxl(io.StringIO(text), sign_key=KEY)
        assert isinstance(bag.get_resolver("id"), UuidResolver)

    def test_key_reaches_every_block(self):
        text = text_of(resolver_bag(), sign_key=KEY) + text_of(resolver_bag(), sign_key="other")
        blocks = Bag.read_tytxl_blocks(io.StringIO(text), sign_key=KEY)
        next(blocks)
        with pytest.raises(SignatureError, match="^line 6: "):
            next(blocks)

    def test_nested_resolver_refused_with_key(self):
        inner = Bag()
        inner["id"] = UuidResolver("uuid4")
        bag = Bag()
        bag["holder"] = {"inner": inner}
        text = text_of(bag)
        with pytest.raises(SignatureError, match="^line 2: "):
            Bag.from_tytxl(io.StringIO(text), sign_key=KEY)
        with pytest.raises(BagSerializationError, match="cannot be signed"):
            text_of(bag, sign_key=KEY)


# =============================================================================
# 6. Errors
# =============================================================================


class TestErrors:
    def test_unknown_branch_class(self):
        text = '{"__cls":"Bag"}\n[[],"a",null,"::X",{"__cls":"Nope"}]\n{"__totalrows":1}\n'
        with pytest.raises(BagSerializationError, match="^line 2: Unknown Bag class 'Nope'"):
            Bag.from_tytxl(io.StringIO(text))

    def test_cls_on_a_scalar(self):
        text = '{"__cls":"Bag"}\n[[],"a",null,1,{"__cls":"Bag"}]\n{"__totalrows":1}\n'
        with pytest.raises(BagSerializationError, match="^line 2: node"):
            Bag.from_tytxl(io.StringIO(text))

    def test_child_of_a_leaf_is_unknown_parent(self):
        text = '{"__cls":"Bag"}\n[[],"a",null,1,{}]\n[["a"],"b",null,1,{}]\n{"__totalrows":2}\n'
        with pytest.raises(BagSerializationError, match=r'^line 3: unknown parent \["a"\]$'):
            Bag.from_tytxl(io.StringIO(text))

    def test_totalrows_true_is_not_one(self):
        text = '{"__cls":"Bag"}\n[[],"a",null,1,{}]\n{"__totalrows":true}\n'
        with pytest.raises(
            BagSerializationError, match='^line 3: "__totalrows" is true, rows read: 1$'
        ):
            Bag.from_tytxl(io.StringIO(text))

    def test_invalid_nested_bag_payload(self):
        text = '{"__cls":"Bag"}\n[[],"a",null,{"x":"{\\"bad\\":1}::X"},{}]\n{"__totalrows":1}\n'
        with pytest.raises(
            BagSerializationError, match="^line 2: Invalid TYTX Bag: expected rows$"
        ):
            Bag.from_tytxl(io.StringIO(text))

    def test_start_line(self):
        lines = io.StringIO('{"__envelope":{}}\n{"__cls":"Bag"}\n[[],"a",null,1]\n')
        next(lines)
        with pytest.raises(BagSerializationError, match="^line 3: row is not an array"):
            Bag.from_tytxl(lines, start_line=2)

    def test_start_line_at_end_of_input(self):
        with pytest.raises(BagSerializationError, match="^line 5: truncated input"):
            list(Bag.read_tytxl_blocks(["\n", "\n"], count=1, start_line=3))

    def test_start_line_async(self):
        lines = AsyncLines('{"__cls":"Bag"}\n{"__totalrows":1}\n')
        with pytest.raises(BagSerializationError, match='^line 11: "__totalrows" is 1'):
            asyncio.run(Bag.from_tytxl(lines, start_line=10))

    def test_start_line_async_blocks(self):
        lines = AsyncLines('{"__cls":"Bag"}\n{"__totalrows":0}\nx\n')

        async def run():
            return [block async for block in Bag.read_tytxl_blocks(lines, start_line=7)]

        with pytest.raises(BagSerializationError, match="^line 9: invalid JSON$"):
            asyncio.run(run())

    def test_header_class_must_be_text(self):
        with pytest.raises(BagSerializationError, match="^line 1: unknown Bag class 1$"):
            Bag.from_tytxl(['{"__cls":1}\n', '{"__totalrows":0}\n'])


# =============================================================================
# 7. to_tytx
# =============================================================================


class TestToTytx:
    def test_no_compact_parameter(self):
        with pytest.raises(TypeError):
            Bag().to_tytx(compact=True)  # type: ignore[call-arg]

    def test_compact_payload_not_read(self):
        wire = '{"rows":[[null,"a",null,"::X",{}],[0,"b",null,1,{}]],"paths":{"0":"a"}}::X'
        with pytest.raises(BagSerializationError, match="Invalid TYTX parent path"):
            Bag.from_tytx(wire)

    def test_resolver_payload_without_spaces(self):
        bag = Bag()
        bag["id"] = UuidResolver("uuid4")
        wire = bag.to_tytx()
        assert '\\"args\\":[\\"uuid4\\"]' in wire
        assert ", " not in wire and ": " not in wire

    def test_msgpack_still_round_trips(self):
        back = Bag.from_tytx(sample().to_tytx("msgpack"), "msgpack")
        assert back["a.b"] == Decimal("1.5")
