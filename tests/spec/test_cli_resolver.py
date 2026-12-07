"""Trusted local commands, passive caching and data boundaries."""

import json
import pickle
import subprocess
import sys
import traceback
from datetime import timedelta
from unittest.mock import Mock

import pytest
from contrib.genropy_wrapper.replacement._legacy_json import LegacyJsonParser

from genro_bag import Bag, BagSerializationError
from genro_bag.resolver import BagResolver
from genro_bag.resolvers import CLIResolver


@pytest.fixture
def run(monkeypatch):
    mock = Mock(return_value=subprocess.CompletedProcess([], 0, b"private-output\n"))
    monkeypatch.setattr(subprocess, "run", mock)
    return mock


@pytest.mark.asyncio
async def test_literal_arguments_and_closed_stdin_in_event_loop():
    args = ["", "  spaces  ", "$(echo unexpected)", "a;b", "a|b", "*", "è"]
    script = "import sys,json; print(json.dumps([sys.stdin.read(), *sys.argv[1:]]))"
    bag = Bag()
    bag["test"] = CLIResolver(sys.executable, "-c", script, *args)
    assert json.loads(bag["test"]) == ["", *args]


@pytest.mark.parametrize("suffix", ["\n", "\r\n", ""])
def test_text_preserves_whitespace_and_unicode(run, suffix):
    text = "  caffè\r\n雪  \t"
    run.return_value.stdout = (text + suffix).encode()
    resolver = CLIResolver("tool", "two words", timeout=3)
    assert resolver() == text
    run.assert_called_once_with(
        ("tool", "two words"),
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
    run.return_value.stdout = b"first\n\n"
    assert resolver() == "first\n"


def test_passive_independent_caches_and_reset(run):
    parser = Mock(side_effect=lambda text: {"counter": int(text)})
    run.return_value.stdout = b"42\n"
    memory = CLIResolver("memory", parser=parser, cache_time=5, as_bag=True)
    disk = CLIResolver("disk", cache_time=60)
    host = CLIResolver("hostname", cache_time=-1)
    bag = Bag({"memory": memory, "disk": disk, "host": host})
    assert bag.get_item("memory", static=True) is None
    run.assert_not_called()
    assert bag["memory.counter"] == bag["memory.counter"] == 42
    parser.assert_called_once_with("42")
    assert bag["disk"] == bag["host"] == "42"
    for resolver in (memory, disk, host):
        resolver._cache_last_update -= timedelta(seconds=10)
    run.return_value.stdout = b"43"
    assert run.call_count == 3
    assert bag["memory.counter"] == 43
    assert parser.call_count == 2
    assert bag["disk"] == bag["host"] == "42"
    host.reset()
    assert bag["host"] == "43"
    assert run.call_count == 5


@pytest.mark.parametrize("data", [{"v": [1, 2]}, [{"v": 3}], [], {}])
def test_json_as_native_data_or_bag(run, data):
    run.return_value.stdout = json.dumps(data).encode()
    assert CLIResolver("tool")() == json.dumps(data)
    assert CLIResolver("tool", parser="json")() == data
    bag = Bag({"result": CLIResolver("tool", parser="json", as_bag=True)})
    assert isinstance(bag["result"], Bag)
    if data:
        if isinstance(data, list):
            assert bag["result.#0.v"] == 3
        else:
            assert bag["result.v.#1"] == 2
    else:
        assert not bag["result"]


def test_scalar_is_never_opened_as_a_file(run, tmp_path):
    path = tmp_path / "input.xml"
    path.write_text("<value>hidden</value>")
    run.return_value.stdout = json.dumps(str(path)).encode()
    bag = Bag({"x": CLIResolver("tool", parser="json", as_bag=True)})
    assert bag["x"] == str(path)


@pytest.mark.parametrize("timeout", [0, -1, True, None, float("inf"), float("nan")])
def test_bounded_timeout(timeout):
    with pytest.raises(ValueError):
        CLIResolver("tool", timeout=timeout)


def test_real_timeout():
    with pytest.raises(RuntimeError, match="timed out"):
        CLIResolver(sys.executable, "-c", "import time; time.sleep(5)", timeout=0.05)()


@pytest.mark.parametrize("args", [(["tool"],), ("tool", 1), ("",), ("tool", "a\0b")])
def test_invalid_command(args):
    with pytest.raises((TypeError, ValueError)):
        CLIResolver(*args)


@pytest.mark.parametrize(
    "failure, message",
    [
        (FileNotFoundError("private-path"), "not found"),
        (PermissionError("private-path"), "could not run"),
        (subprocess.TimeoutExpired("private-arg", 1, b"private-output"), "timed out"),
        (subprocess.CompletedProcess([], 7, b"private-output", b"private-error"), "status 7"),
        (subprocess.CompletedProcess([], 0, b"private-output\xff"), "decode"),
        (subprocess.CompletedProcess([], 0, b"private-output"), "parse"),
    ],
)
def test_errors_are_redacted_and_retried(run, failure, message, caplog):
    run.side_effect = [failure, subprocess.CompletedProcess([], 0, b'{"ok":true}')]
    resolver = CLIResolver("private-path", "private-arg", parser="json", cache_time=-1)
    bag = Bag({"secret": resolver})
    with pytest.raises(RuntimeError, match=message) as caught:
        bag["secret"]
    assert caught.value.__context__ is None
    assert "private-" not in "".join(traceback.format_exception(caught.value))
    assert "private-" not in repr(resolver) + repr(caught.value) + caplog.text
    assert resolver.expired
    assert bag["secret"] == bag["secret"] == {"ok": True}
    assert run.call_count == 2


def test_callable_error_is_redacted_and_not_cached(run):
    parser = Mock(side_effect=[ValueError("private-output"), 4])
    resolver = CLIResolver("tool", parser=parser, cache_time=-1)
    with pytest.raises(RuntimeError, match="parse") as caught:
        resolver()
    assert caught.value.__context__ is None
    assert "private-output" not in str(caught.value)
    assert resolver() == resolver() == 4
    assert parser.call_count == run.call_count == 2


def test_configuration_is_fixed(run):
    resolver = CLIResolver("trusted")
    bag = Bag()
    bag.set_item("x", resolver, command=("other",), parser="json", timeout=0)
    with pytest.raises(TypeError):
        bag.get_item("x", command=("other",))
    assert bag["x"] == "private-output"
    assert run.call_args.args[0] == ("trusted",)
    assert run.call_args.kwargs["timeout"] == 10


class JsonBag(LegacyJsonParser, Bag):
    """Use the node JSON reader, as in test_serialization_resolvers."""


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("format", ["xml", "tytx", "json"])
@pytest.mark.parametrize("parser", [None, "json"])
def test_definition_round_trip(run, cached, format, parser):
    run.return_value.stdout = b'{"key":"private-output"}'
    command = ("tool", "", "a & b", "è", "op://example-vault/example-item/field")
    resolver = CLIResolver(*command, cache_time=-1, timeout=4, parser=parser, as_bag=True)
    bag = Bag({"secret": resolver})
    bag.set_item("doc", "text", token=CLIResolver("tool", cache_time=10))
    if cached:
        assert "private-output" in str(bag["secret"])
        assert "private-output" in bag["doc?token"]
    assert bag.get_item("secret", static=True) is None
    assert "private-output" not in str(bag) + repr(resolver) + bag.to_string()
    payload = getattr(Bag({"root": bag}), f"to_{format}")()
    assert "private-output" not in payload
    reader = JsonBag.from_json if format == "json" else getattr(Bag, f"from_{format}")
    restored = reader(payload)["root"]
    new = restored.get_resolver("secret")
    assert isinstance(new, CLIResolver)
    assert new.read_only and new.expired and new.cached_value is None
    assert new.serialize() == resolver.serialize()
    assert run.call_count == 2 * int(cached)
    run.return_value.stdout = b'{"key":"fresh"}'
    if parser:
        assert restored["secret.key"] == "fresh"
    else:
        assert restored["secret"] == '{"key":"fresh"}'
    assert run.call_args.args[0] == command
    assert run.call_args.kwargs["timeout"] == 4
    assert restored["doc?token"] == '{"key":"fresh"}'
    assert run.call_count == 2 * int(cached) + 2


def test_callable_parser_stays_local(run):
    resolver = CLIResolver("tool", parser=str.upper, cache_time=-1)
    bag = Bag({"secret": resolver})
    assert bag["secret"] == "PRIVATE-OUTPUT"
    for write in (bag.to_xml, bag.to_json, bag.to_tytx):
        with pytest.raises(BagSerializationError, match="callable parsers") as caught:
            write()
        assert "PRIVATE-OUTPUT" not in str(caught.value)
    run.assert_called_once()


def test_fixed_read_only_and_parser_validation(run):
    resolver = CLIResolver("tool")
    assert resolver.readOnly is True
    with pytest.raises(AttributeError):
        resolver.readOnly = False
    for extra in ({"parser": "some.module.parse"}, {"read_only": False}):
        payload = resolver.serialize()
        payload["kwargs"].update(extra)
        with pytest.raises(TypeError):
            BagResolver.deserialize(payload)
    run.assert_not_called()


@pytest.mark.parametrize("cached", [False, True])
def test_legacy_writers_and_pickle_do_not_export_output(run, cached):
    resolver = CLIResolver("private-path", "private-arg", cache_time=-1)
    bag = Bag({"secret": resolver})
    if cached:
        assert bag["secret"] == "private-output"
    for write in (
        lambda: bag.to_xml(legacy_mode=True, catalog=object()),
        lambda: bag.to_xml(legacy_mode=True, catalog=object(), unresolved=True),
        lambda: bag.to_json(legacy_mode=True, catalog=object()),
    ):
        with pytest.raises(BagSerializationError) as caught:
            write()
        assert "private-" not in str(caught.value)
    for write in (resolver.resolverSerialize, lambda: pickle.dumps(bag)):
        with pytest.raises(TypeError):
            write()
    assert run.call_count == int(cached)


def test_no_parser_imports_or_invalid_bag_data(run):
    with pytest.raises(TypeError, match="parser"):
        CLIResolver("tool", parser="some.module.parse")
    resolver = CLIResolver("tool", parser=lambda text: {1: text}, as_bag=True, cache_time=-1)
    with pytest.raises(RuntimeError, match="parse") as caught:
        resolver()
    assert caught.value.__context__ is None
    assert resolver.expired


def test_legacy_attribute_never_exported(run):
    bag = Bag()
    bag.set_item("item", "value", token=CLIResolver("private-path", cache_time=-1))
    with pytest.raises(BagSerializationError):
        bag.to_xml(legacy_mode=True, catalog=object())
    run.assert_not_called()


@pytest.mark.parametrize(
    "operation", ["bag_replace", "node_replace", "nested_copy", "callable_copy"]
)
def test_copy_rebuilds_resolver_without_cached_output(run, operation):
    parser = json.loads if operation == "callable_copy" else "json"
    resolver = CLIResolver("tool", "two words", timeout=3, parser=parser, as_bag=True)
    resolver.cacheTime = -1
    source = Bag({"key": resolver})
    run.return_value.stdout = b'{"value":"original"}'
    assert source["key.value"] == "original"

    if operation == "bag_replace":
        target = Bag().replace(source)
    elif operation == "node_replace":
        target = Bag({"key": "old"})
        target.get_node("key").replace(source.get_node("key"))
    elif operation == "nested_copy":
        target = Bag({"nested": source}).deepcopy()["nested"]
    else:
        target = source.deepcopy()

    clone = target.get_resolver("key")
    assert isinstance(clone, CLIResolver) and clone is not resolver
    assert clone.parent_node is target.get_node("key")
    assert resolver.parent_node is source.get_node("key")
    assert clone.expired and clone.cached_value is None
    assert clone.parser is parser and clone.cache_time == -1
    run.assert_called_once()
    run.return_value.stdout = b'{"value":"fresh"}'
    assert target["key.value"] == target["key.value"] == "fresh"
    assert source["key.value"] == "original"
    assert run.call_count == 2
    assert run.call_args.args[0] == ("tool", "two words")
    assert run.call_args.kwargs["timeout"] == 3
