# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Breaking changes of older versions are in [BREAKING_CHANGES.md](BREAKING_CHANGES.md).

## [Unreleased]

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

[Unreleased]: https://github.com/genro-org/genro-bag/compare/v0.31.0...HEAD
[0.31.0]: https://github.com/genro-org/genro-bag/compare/v0.30.0...v0.31.0
