"""Read raw MDX records or the equivalent UTF-8 text export."""

from collections.abc import Iterable, Iterator
from pathlib import Path
from struct import error as StructError
from zlib import error as ZlibError


def text_records(lines: Iterable[str]) -> Iterator[tuple[str, str]]:
    record = []
    for line in lines:
        line = line.rstrip("\r\n")
        if line.strip() == "</>":
            if len(record) > 1:
                yield record[0], "\n".join(record[1:]).strip()
            record.clear()
        elif record or line.strip():
            record.append(line)
    if len(record) > 1:
        yield record[0], "\n".join(record[1:]).strip()


def read_records(path: Path) -> Iterator[tuple[str, str]]:
    if path.suffix.casefold() == ".txt":
        with path.open(encoding="utf-8-sig") as lines:
            yield from text_records(lines)
        return
    from readmdict import MDX

    try:
        source = MDX(str(path))
        for key, body in source.items():
            yield key.decode("utf-8-sig"), body.decode("utf-8-sig").strip()
    except (AssertionError, KeyError, StructError, ZlibError) as exc:
        raise ValueError(f"无法读取 MDX：{path}（文件可能损坏或格式暂不支持）") from exc
