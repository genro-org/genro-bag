# `.tytxl` parity fixtures

These files are the contract of the `.tytxl` format (see `docs/bag/tytxl.md`)
for every Bag library. Copy the folder byte for byte to genro-bag-js and
genro-bag-rs. Do not edit a copy: change the files here, then copy them again.
A test in each library compares the hash of the folder.

genro-bag writes the files with `python -m tests.tytxl_fixtures`.

## Files

- `cases.json`: the index of all cases.
- `byte/`: byte-parity cases.
- `decode/`: decode-parity cases.
- `errors/`: inputs that a reader must refuse.

All files are UTF-8. A `.tytx` file holds the text of `to_tytx()` (JSON
transport, non-compact rows), with no line end after it. A `.tytxl` file holds
`.tytxl` lines exactly as written, line ends included.

## Classes to register

The cases name these classes. Register them before the tests and remove them
after the tests.

| Name | Base class | TYTX suffix | Subtype dictionary |
|------|------------|-------------|--------------------|
| `FixtureSource` | `Bag` | `X` | `X` |
| `FixturePage` | `FixtureSource` | `X` | `X` |
| `FixtureTyped` | `Bag` | `FIXTYPED` | `FIXTYPED` |
| `FixtureTypedPage` | `FixtureTyped` | `FIXTYPED` | `FIXTYPED` |

`FixtureTyped` is also a TYTX type of suffix `FIXTYPED`, with the same Bag
payload hooks as `Bag`.

## `cases.json`

```json
{
  "signing": {"key": "...", "now": 1767225600, "expires_in": 3600},
  "byte": [{"name": "...", "blocks": [{"input": "byte/x.tytx", "meta": {}}],
            "expected": "byte/x.tytxl", "signed": false}],
  "decode": [{"name": "...", "blocks": [{"input": "..."}], "expected": "decode/x.tytxl",
              "signed": false}],
  "errors": [{"name": "...", "input": "errors/x.tytxl", "reader": "from_tytxl",
              "count": 2, "message": "line 3: ..."}]
}
```

- `signing`: the key, the fixed Unix time of the clock and the lifetime in
  seconds of the signed cases.
- `blocks`: one item for each block of the expected file, in order.
  - `input`: the Bag of the block, as `to_tytx` text.
  - `meta`: the metadata of the block, as TYTX-typed JSON (typed values are
    `"value::CODE"` strings). No `meta` key means no metadata.
- `signed`: true when the case writes and reads with the signing key.
- `reader`: `from_tytxl` or `read_tytxl_blocks`; `count` is the `count`
  argument of `read_tytxl_blocks`, and no `count` key means none.
- `message`: the full text of the error, line number included.

## Tests that each library runs

### Byte parity (`byte`)

1. Read each block `input` with `from_tytx`.
2. Write each Bag with `to_tytxl`, with its `meta` decoded from TYTX.
3. Join the lines of all blocks. The result must equal the `expected` bytes.
4. Read `expected` with `read_tytxl_blocks`. Each block must give the same
   Bag and the same metadata as step 1.

### Decode parity (`decode`)

Read `expected` with `read_tytxl_blocks`. Each block must give the same Bag as
its `input` read with `from_tytx`. Do not compare bytes: these values have no
text that is equal in all languages (see "Canonical writing" in
`docs/bag/tytxl.md`). In a signed case, read with the signing key and with
the clock at `signing.now`. A library without signing (genro-bag-js,
genro-bag-rs) reads it without the key and keeps the tokens unchanged. The
cases `crlf`, `no-final-lf` and `blank-lines` are
the lines of `byte/plain.tytxl` written another way.

### Errors (`errors`)

Read `input` with `reader`. The reader must raise `BagSerializationError`
with the text `message`.

## Lines

Split a file on LF only. Do not use a split function that also splits on
U+2028, U+2029 or other characters (for example Python `str.splitlines`):
`byte/unicode.tytxl` has U+2028 and U+2029 inside a string value.

## Signed cases

The signed token holds zlib data. Its bytes depend on the zlib library of the
Python build that writes it. For this reason `resolvers-signed` is a
decode-parity case. Its files were written with the zlib of CPython 3.12 on
macOS.

## Folder hash

`tests/fixtures/tytxl.sha256` holds the SHA-256 of this folder, in hex. The
hash input is, for each file in the order of its path:

1. the path relative to this folder, with `/` separators, in UTF-8;
2. LF;
3. the byte length of the file, in decimal digits;
4. LF;
5. the bytes of the file.

Sort the paths by their UTF-8 bytes. The folder has no other kind of entry.
