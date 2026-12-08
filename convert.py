#!/usr/bin/env python3
"""Build a compact bilingual term dictionary for importing into Migaku."""

import argparse
from collections.abc import Iterable, Iterator
from itertools import islice
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from profiles import Entry, PROFILES, Profile, clean
from sources import read_records

POS = {
    "noun": "n.", "verb": "v.", "adjective": "adj.", "adverb": "adv.",
    "pronoun": "pron.", "preposition": "prep.", "conjunction": "conj.",
    "determiner": "det.", "exclamation": "interj.", "interjection": "interj.",
    "auxiliary verb": "aux.", "modal verb": "modal v.",
    "ordinal number": "ordinal", "number": "num.", "article": "art.",
    "definite article": "def. art.", "indefinite article": "indef. art.",
    "infinitive marker": "inf. marker", "phrasal verb": "phr. v.",
}


def glosses(entry: Entry) -> Iterator[str]:
    parts = [clean(part) for part in entry.pos.split(",")]
    pos = "/".join(dict.fromkeys(POS.get(part.casefold(), part) for part in parts if part))
    label = f"〔{'·'.join(entry.labels)}〕" if entry.labels else ""
    for zh in entry.definitions:
        yield f"{pos}{label} {zh}".strip()


def read_entries(records: Iterable[tuple[str, str]], profile: Profile):
    direct, redirects = {}, {}
    for key, payload in records:
        keys = profile.keys(key)
        if not keys:
            continue
        if payload.startswith("@@@LINK="):
            targets = profile.keys(payload.removeprefix("@@@LINK="))
            for key in keys:
                for target in targets:
                    if key != target:
                        redirects.setdefault(key, {}).setdefault(target, None)
            continue
        for entry in profile.entries(payload):
            definitions = tuple(glosses(entry))
            if definitions:
                for key in keys:
                    direct.setdefault(key, {}).update(dict.fromkeys(definitions))
    if profile.prefer_direct:
        # LDOCE may pair a normal entry with a redirect to an unrelated spelling (local → lo-cal).
        for key in direct.keys() & redirects.keys():
            del redirects[key]
    return direct, redirects


def resolve(word: str, direct: dict, redirects: dict) -> tuple[str, ...]:
    """Keep local definitions plus reachable targets, even on branching chains."""
    visited, result = set(), {}
    stack = [word]
    while stack:
        key = stack.pop()
        if key in visited:
            continue
        visited.add(key)
        result.update(direct.get(key, {}))
        stack.extend(reversed(redirects.get(key, {})))
    return tuple(result)


def write_zip(output: Path, definitions: Iterable[tuple[str, str]], revision: str, title: str) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = ([word, "", "", "", 0, [gloss], i, ""]
            for i, (word, gloss) in enumerate(definitions, start=1))
    count = 0
    with NamedTemporaryFile(dir=output.parent, suffix=".zip", delete=False) as temp:
        path = Path(temp.name)
    try:
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
            def write_json(name, data):
                archive.writestr(name, json.dumps(data, ensure_ascii=False, separators=(",", ":")))

            write_json("index.json", {
                "title": title, "format": 3, "revision": revision,
                "sourceLanguage": "en", "targetLanguage": "zh",
            })
            index = 1
            while bank := list(islice(rows, 10000)):
                write_json(f"term_bank_{index}.json", bank)
                count += len(bank)
                index += 1
        if not count:
            raise ValueError("没有可输出的中文释义；请核对源文件或 --word 的拼写。")
        os.replace(path, output)
    finally:
        path.unlink(missing_ok=True)
    return count


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-i", "--input", required=True, type=Path, help="原始 .mdx 或提取后的 .mdx.txt")
    parser.add_argument("-o", "--output", type=Path, help="输出 ZIP（默认以词典名称命名）")
    parser.add_argument("--profile", choices=PROFILES, default="oald10", help="源词典的字段提取规则")
    parser.add_argument("--word", action="append", help="只打包这个查询词；可重复指定，包括别名")
    parser.add_argument("--revision", default="2")
    args = parser.parse_args(argv)
    source = args.input.expanduser().resolve()
    profile = PROFILES[args.profile]
    output = (args.output or Path(profile.filename)).expanduser().resolve()
    revision = args.revision.strip()
    if not revision:
        parser.error("--revision 不能为空。")
    if output.suffix.casefold() != ".zip" or output == source:
        parser.error("--output 必须是与输入文件不同的 .zip 文件。")
    if source.suffix.casefold() not in {".mdx", ".txt"}:
        parser.error("请输入原始 .mdx 或已提取的 .mdx.txt，不是 Yomitan ZIP。")
    try:
        direct, redirects = read_entries(read_records(source), profile)
        words = dict.fromkeys(args.word) if args.word else direct.keys() | redirects.keys()
        resolved_words = 0
        missing = []

        def entries():
            nonlocal resolved_words
            for word in sorted(words):
                glosses = resolve(word, direct, redirects)
                if not glosses:
                    missing.append(word)
                    continue
                resolved_words += 1
                for gloss in glosses:
                    yield word, f"{profile.source_label} · {gloss}"

        count = write_zip(output, entries(), revision, profile.title)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"转换失败：{exc}\n")
    print(f"{output}: {resolved_words} 个查询词，{count} 条释义。")
    if missing:
        print(f"无可用中文释义，跳过 {len(missing)} 个查询词（例如：{'、'.join(missing[:5])}）。", file=sys.stderr)


if __name__ == "__main__":
    main()
