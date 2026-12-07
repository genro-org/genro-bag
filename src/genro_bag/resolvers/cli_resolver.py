# Copyright 2025 Softwell S.r.l. - SPDX-License-Identifier: Apache-2.0
"""Local commands from trusted server or deployment configuration."""

from __future__ import annotations

import json
import math
import subprocess
from collections.abc import Callable
from typing import Any, Literal, NoReturn, Self

from ..bag import Bag
from ..resolver import BagSyncResolver


class CLIResolver(BagSyncResolver):
    """Run a fixed argv synchronously and cache only successfully parsed stdout.

    Decode strict UTF-8 and remove one final LF or CRLF. The timeout is in
    seconds. Keep results in the resolver's private cache, outside node data.
    """

    # Legacy writers may materialize the value instead of storing its definition.
    _allow_legacy_serialization = False
    class_args = ["command"]
    class_kwargs = {
        "cache_time": 0,
        "read_only": True,
        "timeout": 10,
        "parser": None,
        "as_bag": False,
    }
    internal_params = BagSyncResolver.internal_params | {"command", "timeout", "parser"}

    def __init__(
        self,
        executable: str,
        *args: str,
        cache_time: int | float = 0,
        timeout: int | float = 10,
        parser: Literal["json"] | Callable[[str], Any] | None = None,
        as_bag: bool = False,
    ) -> None:
        command = (executable, *args)
        if not all(isinstance(part, str) for part in command):
            raise TypeError("CLIResolver requires a string executable and string arguments")
        if not executable or any("\0" in part for part in command):
            raise ValueError("Invalid CLIResolver command")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (float, int))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("CLIResolver timeout must be finite and positive")
        if parser is not None and parser != "json" and not callable(parser):
            raise TypeError("CLIResolver parser must be 'json' or a synchronous callable")
        super().__init__(
            command, cache_time=cache_time, timeout=timeout, parser=parser, as_bag=as_bag
        )

    @property
    def readOnly(self) -> bool:
        """Keep the legacy mutable alias from switching cache storage."""
        return self.read_only

    def _command_options(self) -> dict[str, Any]:
        return {
            "cache_time": self.cache_time,
            "timeout": self.timeout,
            "parser": self.parser,
            "as_bag": self.as_bag,
        }

    def __deepcopy__(self, memo: dict[int, Any]) -> Self:
        """Keep the local parser and rebuild without the parent node or cache."""
        return type(self)(*self.command, **self._command_options())

    def serialize(self) -> dict[str, Any]:
        """Persist trusted argv and options, never a cached result or Python code."""
        if callable(self.parser):
            raise TypeError("CLIResolver callable parsers cannot be serialized")
        definition = super().serialize()
        definition["args"] = list(self.command)
        definition["kwargs"] = self._command_options()
        return definition

    def __call__(self, static: bool = False, **call_kwargs: Any) -> Any:
        if call_kwargs:
            raise TypeError("CLIResolver does not accept read-time overrides")
        return super().__call__(static=static)

    def load(self) -> Any:
        """Run without a shell. Never chain subprocess or parser exceptions."""
        try:
            process = subprocess.run(
                self.command,
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=self.timeout,
            )
        except FileNotFoundError:
            failure = "executable not found"
        except subprocess.TimeoutExpired:
            failure = "command timed out"
        except (OSError, ValueError, OverflowError, subprocess.SubprocessError):
            failure = "could not run command"
        else:
            if not process.returncode:
                return self._parse_stdout(process.stdout)
            failure = f"command exited with status {process.returncode}"
        # Raise outside the handler: even __context__ must not hold argv or output.
        raise RuntimeError(f"CLIResolver: {failure}")

    def _parse_stdout(self, stdout: bytes) -> Any:
        try:
            text = stdout.decode("utf-8")
            text = text.removesuffix("\r\n" if text.endswith("\r\n") else "\n")
            if self.parser is None:
                return text
            parser = json.loads if self.parser == "json" else self.parser
            result = parser(text)
            if self.as_bag and isinstance(result, (dict, list)):
                return Bag(result)
            return result
        except Exception:
            # A user parser may include the entire input in its exception.
            pass
        raise RuntimeError("CLIResolver: could not decode or parse stdout")

    def _prepare_result(self, result: Any) -> Any:
        # Never interpret a scalar (especially a secret) as a file path or wire data.
        self._require_sync_result(result)
        result = self.on_loaded(result)
        self._require_sync_result(result)
        return result

    def __getstate__(self) -> NoReturn:
        raise TypeError("CLIResolver cannot be pickled")
