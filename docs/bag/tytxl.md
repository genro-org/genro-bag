# `.tytxl`: Bag blocks as TYTX Lines

`.tytxl` writes a Bag as JSON Lines: one header line, one line for each node,
and one closing line. A reader can process the lines one at a time. The format
is the same in genro-bag, genro-bag-js and genro-bag-rs. The parity fixtures
in `tests/fixtures/tytxl/` are the contract for all three.

Every key of the format starts with `__`.

## Base: TYTX Lines

- genro-tytx gives `to_tytx_iter` / `from_tytx_iter` (JS `toTytxIter` /
  `fromTytxIter`).
- A record is plain JSON on one line. A typed value is a `"value::CODE"`
  string. A line has no `::JS` marker.
- `.tytxl` is the name of a complete file. A single line is TYTX.

## Framing

- The text is UTF-8. Every line ends with LF, the last line too.
- A reader accepts LF, CRLF and a last line without LF.
- A reader ignores a line that holds only JSON whitespace (space, tab, CR, LF).
  An empty line is ignored too.
- A line holds one JSON value. A string never continues on the next line.
- Error line numbers count from line 1 of the document. Ignored lines are
  counted. At the end of the input, the line number is the number of the last
  line plus 1.

Split a text on LF only. Python `str.splitlines` also splits on U+2028, U+0085
and other characters. A string value can hold these characters, because the
writer does not escape them. Use `io.StringIO(text)` or `text.split("\n")`.

### Canonical writing

- JSON has no spaces (separators `,` and `:`).
- Non-ASCII characters are written as UTF-8, with no `\u` escapes. JSON escapes
  only `"`, `\` and the control characters.
- Object keys are in insertion order.
- An integer is written as decimal digits. A float is the shortest text that
  reads back to the same value (Python `repr`, JS `String(n)`).
- Byte parity holds for every value that all languages represent in the same
  way. For the cases below, parity is the same decoded Bag. The fixtures put
  them in the "decode parity" group. All other fixtures are byte-parity
  fixtures.
  - Integral floats: Python `1.0`, JS `1`.
  - Negative zero: Python `-0.0`, JS `0`.
  - Integer-like object keys: JS puts them first.
  - Floats written with an exponent: Python `1e+16` and `1e-07`, JS
    `10000000000000000` and `1e-7`.
  - TYTX values that JS decodes to another type: a Decimal with trailing zeros
    (`12.50::N`), a datetime at midnight UTC (`::DHZ`, JS writes `::D`), the
    time `00:00:00.000::H` (JS writes `::DHZ`).
  - Signed resolver tokens: the token holds zlib data, and its bytes depend on
    the zlib library of the build.
- Signatures in byte fixtures use a fixed key and a fixed expiry, given by the
  test.

## A Bag block

1. Header: `{"__cls":"<name>"}`, plus `"__meta":{…}` only when the caller
   gives metadata. `__meta` values are TYTX-typed.
   - `__cls` is always present, `"Bag"` too.
   - `__cls` names a class in the subtype dictionary of suffix `X`. A root
     whose class has another TYTX suffix cannot be written as a block: the
     writer raises `BagSerializationError`. A root class that is not in the
     dictionary also raises `BagSerializationError`.
2. Rows: `[parentPath, label, tag, value, attr]`, depth first, the parent
   before its children. This is the row of `to_tytx`.
   - `parentPath` is an array of labels, `[]` at the root.
   - The value `"::<suffix>"` marks a branch. A branch whose class is not the
     inherited class has `__cls` in `attr`. The name is looked up in the
     dictionary of that suffix, as in `to_tytx`.
   - Encoding sequence: the flattener quotes value and attr. Then
     `_wire_value` quotes parentPath, label and tag. Then the row gets one
     JSON encoding. There is no second quoting pass.
3. Closing line: `{"__totalrows":N}`, where N is the number of rows. An empty
   Bag is the header and `{"__totalrows":0}`.

Example:

```
{"__cls":"Bag","__meta":{"role":"source"}}
[[],"name","field","Alice",{"role":"admin"}]
[[],"config",null,"::X",{}]
[["config"],"port",null,8080,{}]
{"__totalrows":3}
```

`to_tytx` has no compact mode. Use compression (gzip) to make the text smaller.
`to_tytx` keeps the msgpack transport.

## Bag API

| Python | JS | Result |
|---|---|---|
| `bag.to_tytxl(meta=None, sign_key=None, expires_in=None)` | `bag.toTytxl({meta, signKey, expiresIn})` | sync iterator of lines, each line ends with LF |
| `Bag.from_tytxl(lines, sign_key=None, start_line=1)` | `Bag.fromTytxl(lines, {startLine})` | reads ONE block, returns `(meta, bag)`; meta is `None`/`null` when absent |
| `Bag.read_tytxl_blocks(lines, count=None, sign_key=None, start_line=1)` | `Bag.readTytxlBlocks(lines, {count, startLine})` | iterator of `(meta, bag)` |

- `lines` is an iterable of text lines, or an async iterable. Sync input gives
  a sync result. Async input gives an awaitable (`from_tytxl`) or an async
  iterator (`read_tytxl_blocks`). This is the rule of TYTX Lines.
- `from_tytxl` reads the lines up to and including `__totalrows`. It reads
  nothing more.
- `read_tytxl_blocks(count=N)` reads exactly N blocks and stops. The caller
  reads the lines that follow. `count=None` reads blocks until the end of the
  input. There, a line that is not a header is an error.
- `start_line` is the number of the first line of `lines` in the document.
  A reader that reads the first lines of a document itself (for example an
  envelope line) gives the number of the next line, so that error line
  numbers count from line 1 of the document.
- `sign_key` goes to every block. JS takes the same key as `signKey`; without
  it, a signed resolver token stays opaque. Rust has no signing.
- The JS helper `linesFromStream(readableStream)` splits UTF-8 bytes into
  lines. It handles a character split across chunks, and CRLF.

```python
from genro_bag import Bag

bag = Bag({"name": "Alice"})
with open("data.tytxl", "w", encoding="utf-8", newline="") as f:
    f.writelines(bag.to_tytxl(meta={"role": "data"}))

with open("data.tytxl", encoding="utf-8", newline="") as f:
    meta, bag = Bag.from_tytxl(f)
```

Open the file with `newline=""`: the writer gives LF, and the reader accepts
LF and CRLF.

### Errors

A reader raises `BagSerializationError`. The message starts with the line
number. The same input gives the same message in every language.

| Error | Message |
|---|---|
| Line that is not one JSON value | `line N: invalid JSON` |
| Missing header, or header without `__cls` | `line N: missing block header: expected an object with "__cls"` |
| Unknown class in the header | `line N: unknown Bag class "Name"` |
| Row that is not an array of 5 items | `line N: row is not an array of 5 items` |
| Unknown parent | `line N: unknown parent ["a","b"]` |
| Header inside a block | `line N: header inside a block` |
| `__totalrows` different from the rows read | `line N: "__totalrows" is 3, rows read: 2` |
| End of input inside a block | `line N: truncated input: end of input before "__totalrows"` |
| End of input where a block must start | `line N: truncated input: end of input before a block header` |

The class name, the parent and the value of `__totalrows` are written as
canonical JSON. Errors from a row (an unknown branch class, `__cls` on a
scalar) keep the message of `to_tytx`, after `line N:`. With `sign_key`, a
missing, forged or expired signature raises `SignatureError`
(`SignatureExpired` for the expiry), with `line N:` before the message.

## Parity fixtures

- The fixtures are in genro-bag `tests/fixtures/tytxl/`. They are copied byte
  for byte to genro-bag-js and genro-bag-rs. A test compares the hash of the
  folder with `tests/fixtures/tytxl.sha256`.
- Input: a TYTX document (the text of `to_tytx`, equal in Python and JS).
  Expected: `.tytxl` bytes. Groups: byte parity; decode parity (see
  Canonical writing); errors (expected message and line).
- Cases: plain Bag; empty Bag; subclass root; branch subclasses; `::<suffix>`
  branches; plain Bag children under a subclass; literal `::` in labels,
  values, attributes; dotted labels; nested containers; null; all TYTX types;
  Unicode; resolvers (unsigned; signed with a fixed key and expiry, in the
  decode-parity group);
  `__meta`; two blocks; reading variants (CRLF, no last LF, blank lines);
  errors (unknown class, wrong count, truncated input and the others above).
- The README of the folder gives the input schema and the test steps.
