# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Breaking changes of older versions are in [BREAKING_CHANGES.md](BREAKING_CHANGES.md).

## [Unreleased]

## [0.34.0] - 2026-12-22

### Added

- `Bag._node_flattener` accepts an optional synchronous `condition` predicate
  (#86). A rejected node and its descendants are skipped before encoding.
  Without a predicate, traversal and the wire format stay unchanged.

## [0.33.0] - 2026-12-14

### Added

- `Bag.from_yaml` safely reads YAML mappings and sequences. `OpenApiResolver`
  accepts YAML specifications and honors path and operation servers (#83).

## [0.32.0] - 2026-12-13

### Changed

- **Breaking:** `to_tytx` has no `compact` parameter, and `from_tytx` does not read the `paths` dictionary of compact payloads.
  Remove the `compact` argument. To make the text smaller, use compression (gzip).
- The unsigned resolver payload is JSON without spaces, with non-ASCII characters as UTF-8.
  The bytes are equal to genro-bag-js.
- The package requires `genro-tytx>=0.16.4`.

### Added

- The `.tytxl` format: a Bag as JSON lines (`docs/bag/tytxl.md`).
  A block is a header `{"__cls": ...}`, one row per node, and the end line `{"__totalrows": N}`.
- `Bag.to_tytxl(meta, sign_key, expires_in)` writes one block, one line at a time.
- `Bag.from_tytxl(lines, sign_key, start_line)` reads one block from sync or async lines.
  `Bag.read_tytxl_blocks` reads the blocks of a document. Errors give the line number.

## [0.31.0] - 2026-12-11

### Changed

- `encode_resolver` with a key compresses the resolver description with zlib before it signs it.
  `decode_resolver` with a key verifies the token and inflates it.
  Signed tokens of 0.30.0 are not accepted: sign them again with 0.31.0.
- The package requires `genro-toolbox>=0.21.0`.

### Added

- `sign_resolvers(key, expires_in=None)`: inside this context manager, `to_tytx` signs every resolver of a Bag.
  An empty key raises `ValueError`.
- New exports: `RESOLVER_MARKER`, `encode_resolver`, `decode_resolver`, `sign_resolvers`.

[Unreleased]: https://github.com/genro-org/genro-bag/compare/v0.33.0...HEAD
[0.33.0]: https://github.com/genro-org/genro-bag/compare/v0.32.0...v0.33.0
[0.32.0]: https://github.com/genro-org/genro-bag/compare/v0.31.0...v0.32.0
[0.31.0]: https://github.com/genro-org/genro-bag/compare/v0.30.0...v0.31.0
