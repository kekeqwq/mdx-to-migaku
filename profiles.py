"""Extract short Chinese senses, part of speech, and selected usage labels."""

from dataclasses import dataclass
import re
from typing import Protocol

from lxml import etree, html

_INVISIBLE = str.maketrans("", "", "\u00ad\u200b\u200e\u200f\u2060\ufeff")


def clean(text: str) -> str:
    return " ".join(text.translate(_INVISIBLE).split())


@dataclass(frozen=True)
class Entry:
    pos: str
    definitions: tuple[str, ...]
    labels: tuple[str, ...] = ()


class Profile(Protocol):
    title: str
    filename: str
    source_label: str
    prefer_direct: bool

    def keys(self, key: str) -> list[str]: ...
    def entries(self, body: str) -> list[Entry]: ...


def has_class(name: str) -> str:
    return f"contains(concat(' ', normalize-space(@class), ' '), ' {name} ')"


def select(tag: str, css: str) -> str:
    return f".//{tag}[{has_class(css)}]"


ENTRIES = etree.XPath(select("div", "entry"))
IDIOMS = etree.XPath(select("span", "idm-g"))
SENSES = etree.XPath(select("li", "sense"))
DEFINITIONS = etree.XPath(".//deft")
HEADERS = tuple(etree.XPath(f"({select('div', css)})[1]") for css in ("top-g", "webtop"))
OALD_POS = etree.XPath(select("span", "pos"))
OALD_LABELS = etree.XPath(select("span", "labels"))
OALD_LABEL_TEXT = etree.XPath(".//text()[not(ancestor::labelx or ancestor::chn)]")
EXTRAS = {"unbox", "un", "examples"}
OALD_LABEL_EXTRAS = EXTRAS | {"variants", "v-g"}
LABELS = {
    "british english": "英式", "bre": "英式",
    "north american english": "北美", "american english": "美式", "ame": "美式",
    "australian english": "澳式", "canadian english": "加拿大", "scottish english": "苏格兰",
    "irish english": "爱尔兰", "indian english": "印度", "new zealand english": "新西兰",
    "informal": "非正式", "formal": "正式", "technical": "专业",
    "slang": "俚语", "taboo": "禁忌", "offensive": "冒犯",
    "old-fashioned": "旧式", "old use": "旧用法", "literary": "文学", "dialect": "方言",
}


def usage_labels(raw_labels) -> tuple[str, ...]:
    tags = (LABELS.get(fragment.strip(" ()[]"))
            for raw in raw_labels
            for fragment in re.split(r"[,;，；]|\s+(?:and|or)\s+", clean(raw).casefold()))
    return tuple(dict.fromkeys(tag for tag in tags if tag))


def merge_labels(*groups) -> tuple[str, ...]:
    return tuple(dict.fromkeys(tag for group in groups for tag in group))


def oald_labels(root) -> tuple[str, ...]:
    def belongs(node):
        for parent in node.iterancestors():
            if parent is root:
                return True
            if "sense" in parent.classes or OALD_LABEL_EXTRAS.intersection(parent.classes):
                return False
        return False

    return usage_labels("".join(OALD_LABEL_TEXT(node)) for node in OALD_LABELS(root) if belongs(node))


def first_field(header, query) -> str:
    for node in query(header):
        if not any(EXTRAS.intersection(parent.classes) for parent in node.iterancestors()):
            text = clean(node.text_content())
            if text:
                return text
    return ""


class Oald10:
    """OALDPEX markup: headword metadata and <deft> inside a lexical sense."""

    title = "OALD10 Migaku 精简英汉"
    filename = "OALD10-Migaku.zip"
    source_label = "牛津"
    prefer_direct = False

    def keys(self, key: str) -> list[str]:
        keys = map(clean, key.split("|"))
        return list(dict.fromkeys(k for k in keys if k and not k.casefold().startswith("oalecd_ref_")))

    def entries(self, body: str) -> list[Entry]:
        if "<deft" not in body.lower():
            return []
        try:
            document = html.fragment_fromstring(body, create_parent="div")
        except etree.ParserError:
            return []
        result = []
        for block in ENTRIES(document) or IDIOMS(document):
            header = next((found[0] for query in HEADERS if (found := query(block))), None)
            pos = first_field(header if header is not None else block, OALD_POS)
            head_labels = oald_labels(header) if header is not None else ()
            for sense in SENSES(block):
                owner = next((parent for parent in sense.iterancestors()
                              if "entry" in parent.classes or "idm-g" in parent.classes), None)
                if owner is not block:
                    continue  # Embedded idioms do not define the parent headword.
                for definition in DEFINITIONS(sense):
                    for parent in definition.iterancestors():
                        if parent is sense:
                            break
                        if "sense" in parent.classes or EXTRAS.intersection(parent.classes):
                            break
                    if parent is sense and (zh := clean(definition.text_content())):
                        labels = merge_labels(head_labels, oald_labels(sense))
                        result.append(Entry(pos, (zh,), labels))
                        break
        return result


LDOCE_ENTRIES = etree.XPath(select("div", "ldoceEntry"))
LDOCE_HEAD = etree.XPath(f"./*[{has_class('Head')}][1]")
LDOCE_POS = etree.XPath(f"./*[{has_class('lm5pp_POS')}]")
LDOCE_LABELS = etree.XPath(f"./*[{has_class('GEO')} or {has_class('REGISTERLAB')}]")
LDOCE_VISIBLE_TEXT = etree.XPath(f".//text()[not(ancestor::*[{has_class('portrait')}])]")
LDOCE_SENSE = etree.XPath(f"./*[{has_class('Sense')} or {has_class('Subsense')}]")
LDOCE_ZH = etree.XPath(f"./*[{has_class('DEF')}]/*[{has_class('cn_txt')}]")
LDOCE_PHRASE = etree.XPath(f"./*[{has_class('merge_sense')} or {has_class('LEXUNIT')}]")


def ldoce_pos(node) -> str:
    # The desktop and narrow layouts sometimes duplicate the label (adjective + adj).
    return clean(",".join("".join(LDOCE_VISIBLE_TEXT(label)).strip(" ,") for label in LDOCE_POS(node)))


def ldoce_labels(node) -> tuple[str, ...]:
    return usage_labels("".join(LDOCE_VISIBLE_TEXT(label)) for label in LDOCE_LABELS(node))


class Ldoce5:
    """LDOCE5++ V2.15 bilingual senses, including subsenses in phrasal verbs."""

    title = "LDOCE5++ Migaku 精简英汉"
    filename = "LDOCE5-Migaku.zip"
    source_label = "朗文"
    prefer_direct = True

    def keys(self, key: str) -> list[str]:
        # Some actual headwords contain punctuation, including slashes and commas.
        key = clean(key)
        return [key] if key else []

    def entries(self, body: str) -> list[Entry]:
        if "ldoceEntry" not in body or "cn_txt" not in body:
            return []
        try:
            document = html.fragment_fromstring(body, create_parent="div")
        except etree.ParserError:
            return []
        result = []

        def collect(node, pos, inherited_labels):
            if LDOCE_PHRASE(node):
                return  # Standalone phrase records have their own headword lookup.
            pos = ldoce_pos(node) or pos
            labels = merge_labels(inherited_labels, ldoce_labels(node))
            definitions = tuple(text for n in LDOCE_ZH(node) if (text := clean(n.text_content())))
            if definitions:
                result.append(Entry(pos, definitions, labels))
            for sense in LDOCE_SENSE(node):
                collect(sense, pos, labels)

        for block in LDOCE_ENTRIES(document):
            heads = LDOCE_HEAD(block)
            pos = ldoce_pos(heads[0]) if heads else ""
            labels = ldoce_labels(heads[0]) if heads else ()
            for sense in LDOCE_SENSE(block):
                collect(sense, pos, labels)
        return result


PROFILES: dict[str, Profile] = {"oald10": Oald10(), "ldoce5": Ldoce5()}
