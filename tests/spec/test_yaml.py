"""YAML ingestion and offline OpenAPI discovery and invocation."""

import json
from functools import partial

import httpx
import pytest

from genro_bag import Bag
from genro_bag.resolvers import OpenApiResolver


def test_yaml_literal_keys_and_scalar_types():
    bag = Bag.from_yaml(b"""
a.b: [true, false, 1, 2.5, null, '1', '12::L']
'#0': {on: yes, off: no}
'?attr': null
""")
    assert bag.keys() == ["a.b", "#0", "?attr"]
    values, switches, missing = bag.values()
    assert values.values() == [True, False, 1, 2.5, None, "1", "12::L"]
    assert [type(v) for v in values.values()] == [bool, bool, int, float, type(None), str, str]
    assert switches.items() == [("on", "yes"), ("off", "no")]
    assert missing is None


def test_yaml_sequence_root_and_shallow_loading():
    source = "- {a: [1, null]}\n- {}\n- []"
    expected = [{"a": [1, None]}, {}, []]
    assert Bag.from_yaml(source) == Bag(expected)
    assert Bag.from_yaml(source, recursive=False).values() == expected


@pytest.mark.parametrize("source", ["", "null", "42", "just text"])
def test_yaml_rejects_non_container_roots(source):
    with pytest.raises(TypeError, match="YAML mapping or sequence"):
        Bag.from_yaml(source)


def test_yaml_rejects_python_constructors():
    with pytest.raises(ValueError, match="Invalid YAML"):
        Bag.from_yaml("value: !!python/object/apply:builtins.str [42]")


FORECAST_YAML = """\
openapi: '3.1.0'
info: {title: Open-Meteo Weather Forecast API, version: '1.0'}
paths:
  /v1/forecast:
    servers:
      - url: https://api.open-meteo.com
    get:
      tags: [Weather Forecast APIs]
      parameters:
        - {name: latitude, in: query, required: true, schema: {type: number}}
        - {name: longitude, in: query, required: true, schema: {type: number}}
      responses:
        '200': {description: OK}
"""

FORECAST_JSON = json.dumps(
    {
        "openapi": "3.1.0",
        "info": {"title": "Open-Meteo Weather Forecast API", "version": "1.0"},
        "paths": {
            "/v1/forecast": {
                "servers": [{"url": "https://api.open-meteo.com"}],
                "get": {
                    "tags": ["Weather Forecast APIs"],
                    "parameters": [
                        {
                            "name": name,
                            "in": "query",
                            "required": True,
                            "schema": {"type": "number"},
                        }
                        for name in ("latitude", "longitude")
                    ],
                    "responses": {"200": {"description": "OK"}},
                },
            }
        },
    }
)


def test_yaml_matches_json_structure():
    assert Bag.from_yaml(FORECAST_YAML) == Bag.from_tytx(FORECAST_JSON)


@pytest.mark.parametrize(
    ("filename", "media_type", "source"),
    [
        ("forecast.yml?raw=1", "text/plain; charset=utf-8", FORECAST_YAML),
        ("forecast.yaml", "text/plain", FORECAST_YAML),
        ("spec", "application/yaml; charset=utf-8", FORECAST_YAML),
        ("spec", "application/vnd.oai.openapi+yaml", FORECAST_YAML),
        ("forecast.json", "application/json", FORECAST_JSON),
    ],
)
def test_openapi_forecast(monkeypatch, filename, media_type, source):
    spec_url = f"https://example.org/openapi/{filename}"
    endpoint = "https://api.open-meteo.com/v1/forecast"

    def handle(request):
        if str(request.url) == spec_url:
            return httpx.Response(200, text=source, headers={"Content-Type": media_type})
        assert str(request.url) == endpoint + "?latitude=45.4&longitude=9.2"
        return httpx.Response(200, json={"current": {"temperature": 18.5}})

    monkeypatch.setattr(
        httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(handle))
    )
    result = OpenApiResolver(spec_url)()
    op = result["api.Weather Forecast APIs.v1_forecast_get"]
    assert op["url"] == endpoint
    assert op["responses.200.description"] == "OK"
    assert op["qs"].keys() == ["latitude", "longitude"]
    op["qs.latitude"] = 45.4
    op["qs.longitude"] = 9.2
    assert op["value"]["current.temperature"] == 18.5


def test_openapi_server_precedence_and_relative_urls():
    resolver = OpenApiResolver("https://example.org/specs/api.yaml")
    spec = Bag.from_yaml("""
servers: [{url: /default/}]
paths:
  /one:
    servers: [{url: ./local/}]
    get: {operationId: local}
    post: {operationId: override, servers: [{url: https://other.example/}]}
  /two:
    get: {operationId: fallback}
""")
    operations = resolver._build_bag(spec)["api.untagged"]
    assert operations["local.url"] == "https://example.org/specs/local/one"
    assert operations["override.url"] == "https://other.example/one"
    assert operations["fallback.url"] == "https://example.org/default/two"


def test_openapi_malformed_yaml(monkeypatch):
    def get(client, url, **kwargs):
        return httpx.Response(200, text="paths: [", request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", get)
    with pytest.raises(ValueError, match="Invalid YAML"):
        OpenApiResolver("https://example.org/forecast.yml")()
