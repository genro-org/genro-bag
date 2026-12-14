# Built-in Resolvers

## BagCbResolver (Sync Callback)

Execute a **sync** Python callable on demand. For coroutine callbacks
use :class:`BagAsyncCbResolver` (see below).

```{doctest}
>>> from genro_bag import Bag
>>> from genro_bag.resolvers import BagCbResolver

>>> def compute():
...     return 42 * 2

>>> bag = Bag()
>>> bag['result'] = BagCbResolver(compute)
>>> bag['result']
84
```

Passing a coroutine function raises `TypeError` at construction — the
error message points at `BagAsyncCbResolver`.

### With Arguments

```python
def fetch_user(user_id):
    return database.get_user(user_id)

bag['user'] = BagCbResolver(fetch_user, 'u123')
```

### With Caching

```python
call_count = 0
def expensive():
    global call_count
    call_count += 1
    return {'result': 42, 'calls': call_count}

# Cache for 60 seconds
bag['data'] = BagCbResolver(expensive, cache_time=60)

bag['data']  # {'result': 42, 'calls': 1}
bag['data']  # {'result': 42, 'calls': 1} - cached
```

## BagAsyncCbResolver (removed behavior)

Construction raises `TypeError`. Use `BagCbResolver` with a synchronous
callback. Async work belongs outside the Bag.

## UrlResolver

Fetch content from HTTP URLs.

```python
from genro_bag import Bag
from genro_bag.resolvers import UrlResolver

bag = Bag()
bag['api'] = UrlResolver('https://api.example.com/data')

# Access triggers HTTP request
data = bag['api']  # Returns bytes
```

### Parse as Bag

```python
# Auto-parse JSON/XML response
bag['users'] = UrlResolver(
    'https://api.example.com/users',
    as_bag=True,
    cache_time=300
)

users = bag['users']  # Returns Bag
```

### HTTP Methods

```python
# GET with query parameters
bag['search'] = UrlResolver(
    'https://api.example.com/search',
    qs={'query': 'test', 'limit': 10}
)

# POST with body
body = Bag({'name': 'Alice', 'email': 'alice@example.com'})
bag['create'] = UrlResolver(
    'https://api.example.com/users',
    method='post',
    body=body,
    as_bag=True
)
```

### Default Cache

UrlResolver defaults to `cache_time=300` (5 minutes).

## DirectoryResolver

Load a directory structure as a Bag hierarchy.

```python
from genro_bag import Bag
from genro_bag.resolvers import DirectoryResolver

bag = Bag()
bag['config'] = DirectoryResolver('/path/to/config/')

# Directory structure becomes Bag:
# /path/to/config/
#   database.xml    -> bag['config.database']
#   logging.json    -> bag['config.logging']
#   subdir/         -> bag['config.subdir'] (recursive)
```

### Supported Files

- `.xml` - Parsed as XML
- `.bag.json` - Parsed as TYTX JSON
- `.bag.mp` - Parsed as TYTX MessagePack

### Default Cache

DirectoryResolver defaults to `cache_time=0` (rescan on each access).

## OpenApiResolver

Navigate OpenAPI specifications in JSON or YAML. The resolver recognizes
YAML media types and URLs ending in `.yaml` or `.yml`, even when served as
`text/plain`. Each operation uses the first server declared on the operation,
then falls back to the path and finally the document. Relative server URLs
are resolved against the specification URL.

```python
from genro_bag import Bag
from genro_bag.resolvers import OpenApiResolver

bag = Bag()
bag['api'] = OpenApiResolver('https://petstore3.swagger.io/api/v3/openapi.json')

# Access triggers fetch and parse
api = bag['api']

# Structure organized by tags
api['info']                    # API description
api['api']['pet'].keys()       # ['addPet', 'updatePet', ...]
api['api']['store'].keys()     # ['getInventory', 'placeOrder', ...]

# Access operation details
op = api['api']['pet']['findPetsByStatus']
op['summary']                  # 'Finds Pets by status'
op['method']                   # 'get'
op['path']                     # '/pet/findByStatus'
```

For example, Open-Meteo declares its server on the forecast path.

```python
url = 'https://raw.githubusercontent.com/open-meteo/open-meteo/main/openapi/forecast.yml'
spec = OpenApiResolver(url)()
forecast = spec['api']['Weather Forecast APIs']['v1_forecast_get']
forecast['url']                # 'https://api.open-meteo.com/v1/forecast'
forecast['qs.latitude'] = 45.4
forecast['qs.longitude'] = 9.2
weather = forecast['value']    # Fetch the JSON response as a Bag
```

### Default Cache

OpenApiResolver defaults to `cache_time=-1` (infinite).

## TxtDocResolver

Load file content as raw bytes.

```python
from genro_bag import Bag
from genro_bag.resolvers import TxtDocResolver

bag = Bag()
bag['readme'] = TxtDocResolver('/path/to/readme.txt')

content = bag['readme']  # Returns bytes
text = content.decode('utf-8')
```

## SerializedBagResolver

Load a serialized Bag file.

```python
from genro_bag import Bag
from genro_bag.resolvers import SerializedBagResolver

bag = Bag()
bag['config'] = SerializedBagResolver('/path/to/config.xml')
bag['data'] = SerializedBagResolver('/path/to/data.bag.json')

# Access triggers file read and parse
config = bag['config']  # Returns Bag
config['database.host']
```

### Supported Formats

- `.xml` - XML format
- `.bag.json` - TYTX JSON
- `.bag.mp` - TYTX MessagePack

## FileResolver

Lazily load a file with automatic format detection by extension.

```python
from genro_bag import Bag
from genro_bag.resolvers import FileResolver

bag = Bag()

# Text files — returned as string
bag['style'] = FileResolver('/path/to/style.css')
bag['readme'] = FileResolver('/path/to/readme.md')

# JSON — returned as dict/list (or Bag with as_bag=True)
bag['config'] = FileResolver('/path/to/config.json')
bag['data'] = FileResolver('/path/to/data.json', as_bag=True)

# CSV — returned as Bag of records
bag['contacts'] = FileResolver('/path/to/contacts.csv')

# Native Bag formats — returned as Bag
bag['settings'] = FileResolver('/path/to/settings.bag.json')
```

### Format Detection

| Extension | Returns | Notes |
| --- | --- | --- |
| `.txt`, `.css`, `.html`, `.md` | `str` | Text content |
| `.json` | `dict`/`list`/scalar | Bag if `as_bag=True` |
| `.csv` | `Bag` | Rows as nodes with column attributes |
| `.bag.json`, `.bag.mp`, `.xml` | `Bag` | Uses the internal source loader |
| (other) | `str` | Fallback to text |

### CSV Structure

Each row becomes a Bag node with column values as attributes:

```python
# contacts.csv:
# name,age,city
# Alice,30,NYC
# Bob,25,LA

bag['contacts'] = FileResolver('/path/to/contacts.csv')
contacts = bag['contacts']

node = contacts.get_node('r0')
node.attr['name']   # 'Alice'
node.attr['age']    # '30'
node.attr['city']   # 'NYC'
```

Without headers (`csv_has_header=False`), attributes are named `c0`, `c1`, `c2`, etc.

### Relative Paths

```python
# Resolve relative to a base directory
bag['style'] = FileResolver('static/style.css', base_path='/app')

# Without base_path, resolves relative to cwd
bag['style'] = FileResolver('style.css')
```

### Parameters

| Parameter | Default | Description |
| --- | --- | --- |
| `path` | (required) | File path (absolute or relative) |
| `base_path` | `None` | Base directory for relative paths (default: cwd) |
| `encoding` | `"utf-8"` | Text encoding |
| `csv_delimiter` | `","` | CSV column delimiter |
| `csv_has_header` | `True` | Whether first CSV row is headers |

FileResolver defaults to `cache_time=0` (re-read every time) and `read_only=True`.

## CLIResolver

Use a command from trusted server configuration to read a value on demand.
For example, configure the 1Password CLI for non-interactive access on the
server and give it a reference to a secret.

```python
from genro_bag import Bag
from genro_bag.resolvers import CLIResolver

config = Bag()
config["api_key"] = CLIResolver(
    "op", "read", "op://example-vault/example-item/api_key",
    cache_time=600, timeout=10,
)
# The first config["api_key"] read runs op. Do not log the result.
```

Pass the executable and each argument as separate strings. The command
runs directly without a shell, with stdin closed to input and stderr
discarded. Use a trusted PATH or an absolute executable path. Other
processes may see command arguments, so pass references instead of secret
values. The resolver writes no output to disk.

The default result is strict UTF-8 text with **one** final LF or CRLF
removed. Spaces, tabs, internal line endings and additional blank lines
are preserved. The timeout must be positive and finite (default 10 seconds).
Reads block the calling thread, including inside an event loop. A missing
executable, timeout, unsuccessful exit, decoding error or parser failure
raises a redacted `RuntimeError`. The next read retries.

### Different refresh intervals

A dashboard can poll each node at its own pace. On macOS, parse the page
size reported by `vm_stat` and use it to convert page counts to bytes.

```python
import re

def parse_memory(text):
    header, *rows = text.splitlines()
    page_size = int(re.search(r"page size of (\d+) bytes", header).group(1))
    counters = {"page_size": page_size}
    for row in rows:
        name, _, count = row.partition(":")
        if name in {"Pages free", "Pages active", "Pages inactive", "Pages wired down"}:
            key = name.removeprefix("Pages ").replace(" ", "_")
            pages = int(count.strip().removesuffix("."))
            counters[key] = {"pages": pages, "bytes": pages * page_size}
    return counters

system = Bag()
system["memory"] = CLIResolver("vm_stat", parser=parse_memory, as_bag=True, cache_time=5)
system["disk"] = CLIResolver("df", "-h", "/", cache_time=60)
system["uptime"] = CLIResolver("uptime", cache_time=10)
system["hostname"] = CLIResolver("hostname", cache_time=-1)
system["container"] = CLIResolver(
    "docker", "inspect", "my_container", parser="json", as_bag=True, cache_time=10,
)
# Read system["memory.free.bytes"] or system["container.#0.State.Status"].
```

Free pages alone do not measure available memory. Document the definition
if your application estimates availability.

A synchronous callable receives the decoded text. Use only trusted parsers
that keep the output private. With `parser="json"`, objects and arrays
become Python dictionaries and lists. Set `as_bag=True` to traverse
those containers as a Bag. Scalar strings stay literal.

The cache holds the parsed result. Zero (the default) runs the command on
every read. A positive TTL refreshes on the first read after expiry.
A negative TTL keeps the result until `system.get_resolver("hostname").reset()`.
Use a timer or another application event to drive dashboard updates.

### Saving a deployment configuration

Treat a Bag containing commands like a deployment script. Only load it from
a source you trust. Anyone who can edit the definition can choose which
program runs with the server's permissions. Node attributes cannot change
the command or parser, and the resolver rejects read-time overrides.

```python
# On the deployment side, save a reference without running op.
payload = config.to_tytx()

# On the server, load the trusted definition with an empty cache.
restored = Bag.from_tytx(payload)
api_key = restored["api_key"]  # runs op on the server
```

The resolver always uses `read_only=True`. XML, TYTX and node JSON store
the executable, arguments and options even after a read. The cached output
stays in the resolver. Use TYTX for a round trip with the core Python API.
Python callable parsers cannot be serialized. Use text or `parser="json"`
in a saved configuration. Pickle and the legacy XML and JSON writers
are unsupported because they can include runtime state or resolve values.

Once your application reads a value, it controls where that value goes.
For example, `config.as_dict()` can expose the secret. Keep it out of logs.

## EnvResolver

Read an environment variable on demand, with optional caching.

```python
from genro_bag import Bag
from genro_bag.resolvers import EnvResolver

bag = Bag()
bag['db_host'] = EnvResolver('DATABASE_HOST', default='localhost')
bag['db_port'] = EnvResolver('DATABASE_PORT', default='5432')

bag['db_host']  # reads os.environ['DATABASE_HOST'] or 'localhost'
```

### Live Updates

With `cache_time=0` (default), every access re-reads the variable:

```python
import os

bag['mode'] = EnvResolver('APP_MODE', default='development')
bag['mode']  # 'development'

os.environ['APP_MODE'] = 'production'
bag['mode']  # 'production' — picked up immediately
```

### Caching

With `cache_time=N`, the value is cached for N seconds:

```python
bag['secret'] = EnvResolver('API_KEY', cache_time=60)
bag['secret']  # reads from os.environ
bag['secret']  # cached for 60 seconds
```

EnvResolver defaults to `cache_time=0` (re-read every time).

## UuidResolver

Generate a UUID string on first access, cached forever by default.

```python
from genro_bag import Bag
from genro_bag.resolvers import UuidResolver

bag = Bag()
bag['session_id'] = UuidResolver()
bag['session_id']  # '550e8400-e29b-41d4-a716-446655440000'
bag['session_id']  # same UUID (cached with cache_time=-1)
```

### UUID Versions

```python
bag['random_id'] = UuidResolver()          # uuid4 (default, random)
bag['ts_id'] = UuidResolver('uuid1')       # uuid1 (timestamp-based)
```

### Regenerate

```python
node = bag.get_node('session_id')
node.value.reset()       # invalidate cache
bag['session_id']        # new UUID generated
```

UuidResolver defaults to `cache_time=-1` (infinite cache).

## Common Parameters

Resolvers generally support three independent parameters. CLIResolver fixes `read_only=True`.

| Parameter | Default | Description |
|-----------|---------|-------------|
| `cache_time` | varies | Cache: 0=none, >0=passive TTL (int or float seconds), <0=infinite; no background refresh |
| `read_only` | False | If True, value is NOT stored in `node._value` |
| `as_bag` | None | If True, convert result to Bag; if None, follows `read_only` |

### Parameter Behavior

The three parameters are **independent**:

- **`cache_time`**: Controls the resolver's internal cache (TTL-based)
- **`read_only`**: Controls whether the value is stored in the Bag node
- **`as_bag`**: Controls automatic conversion to Bag

### Truth Table

| cache_time | read_only | as_bag | Where stored | Converts to Bag |
|------------|-----------|--------|--------------|-----------------|
| 0 | True | [False] | nowhere | No |
| 0 | True | True | nowhere | Yes |
| 0 | True | False | nowhere | No |
| 0 | [False] | [True] | node | Yes |
| 0 | [False] | True | node | Yes |
| 0 | [False] | False | node | No |
| !=0 | True | [False] | cache | No |
| !=0 | True | True | cache | Yes |
| !=0 | True | False | cache | No |
| !=0 | [False] | [True] | node | Yes |
| !=0 | [False] | True | node | Yes |
| !=0 | [False] | False | node | No |

Where `[value]` indicates the computed default: `as_bag` defaults to `not read_only`.

### Practical Implications

- **`read_only=False`** (default): The resolved value becomes part of the Bag and can be navigated with dot notation. Default `as_bag=True` converts the result to Bag automatically.

- **`read_only=True`**: The resolver acts like a "virtual" node: the value is not stored in the Bag tree. Accesses use its internal cache according to `cache_time`. Default `as_bag=False` returns raw values.

- **`cache_time != 0`**: The resolver reuses the stored result. For a read-only resolver, that result lives in its internal `_cached_value`; a writable attached resolver uses `node._value`.

> **BUG FIX:** `read_only=True` now follows the cache contract already described
> above. A positive TTL reuses the internal value until expiry, a negative TTL
> keeps it until `reset()`, and zero continues to resolve on every access.

## Resolver Defaults

| Resolver | `cache_time` |
|----------|--------------|
| `BagCbResolver` | 0 |
| `CLIResolver` | 0 |
| `EnvResolver` | 0 |
| `FileResolver` | 0 |
| `UuidResolver` | False |
| `UrlResolver` | 300 |
| `DirectoryResolver` | 0 |
| `OpenApiResolver` | False |
| `TxtDocResolver` | 500 |
| `SerializedBagResolver` | 500 |
