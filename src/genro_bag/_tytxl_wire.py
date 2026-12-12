# Copyright 2026 Softwell S.r.l. - SPDX-License-Identifier: Apache-2.0
"""Line framing of ``.tytxl``, shared by ``Bag.to_tytxl`` and the ``.tytxl`` readers.

A ``.tytxl`` block is JSON Lines: a header ``{"__cls":...}``, one row per
node, a closing ``{"__totalrows":N}``. The specification is in
``docs/bag/tytxl.md``.

Writing
    One JSON value per line, without spaces, non-ASCII as UTF-8, object keys
    in insertion order, every line closed by LF. A float is the shortest text
    that reads back to the same value (Python ``repr``).

Reading
    A reader accepts LF, CRLF and a last line without LF. A line that holds
    only JSON whitespace (space, tab, CR, LF) is ignored. Line numbers count
    from line 1 of the document, ignored lines included. A caller that read the
    first lines itself gives the number of the first line it passes. At the end
    of the input the reader gets ``END_OF_INPUT``, numbered as the line after
    the last one.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterable, AsyncIterator, Iterable, Iterator
from typing import Any

from genro_bag.bag._exceptions import BagSerializationError

META_KEY = "__meta"
TOTALROWS_KEY = "__totalrows"
JSON_WHITESPACE = " \t\r\n"

END_OF_INPUT = object()


def encode_tytxl_line(record: Any) -> str:
    """Return one record as a canonical ``.tytxl`` line, LF included."""
    return json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"


def decode_tytxl_line(line_number: int, line: str) -> Any:
    """Return the JSON value of one line.

    Raises:
        BagSerializationError: If the line is not one JSON value.
    """
    try:
        return json.loads(line)
    except ValueError as err:
        raise BagSerializationError(f"line {line_number}: invalid JSON") from err


def numbered_records(lines: Iterable[str], start_line: int = 1) -> Iterator[tuple[int, Any]]:
    """Yield (line number, JSON value) for each line that is not ignored, then END_OF_INPUT.

    The first line has the number start_line. The source is read one line at a
    time: nothing after the line in use is read.
    """
    line_number = start_line - 1
    for line in lines:
        line_number += 1
        if line.strip(JSON_WHITESPACE):
            yield line_number, decode_tytxl_line(line_number, line)
    yield line_number + 1, END_OF_INPUT


async def numbered_records_async(
    lines: AsyncIterable[str], start_line: int = 1
) -> AsyncIterator[tuple[int, Any]]:
    """Async form of numbered_records."""
    line_number = start_line - 1
    async for line in lines:
        line_number += 1
        if line.strip(JSON_WHITESPACE):
            yield line_number, decode_tytxl_line(line_number, line)
    yield line_number + 1, END_OF_INPUT
