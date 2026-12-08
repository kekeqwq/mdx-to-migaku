import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from convert import glosses, main, read_entries, resolve, write_zip
from profiles import PROFILES

FIXTURE = Path(__file__).parent / "fixtures" / "demo.mdx.txt"


class ConverterTest(unittest.TestCase):
    def test_fixture_package(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "demo.zip"
            main(["-i", str(FIXTURE), "-o", str(output), "--revision", "test"])
            with ZipFile(output) as archive:
                self.assertEqual(archive.namelist(), ["index.json", "term_bank_1.json"])
                index = json.loads(archive.read("index.json"))
                self.assertEqual((index["format"], index["revision"]), (3, "test"))
                rows = json.loads(archive.read("term_bank_1.json"))
        self.assertEqual(len(rows), 7)
        self.assertEqual(len({row[6] for row in rows}), len(rows))
        definitions = {}
        for term, reading, tags, rules, score, gloss, sequence, term_tags in rows:
            self.assertEqual((reading, tags, rules, term_tags), ("", "", "", ""))
            self.assertEqual(len(gloss), 1)
            self.assertEqual(gloss[0].splitlines(), gloss)
            definitions.setdefault(term, []).append(gloss[0])
        self.assertEqual(definitions, {
            "science": ["牛津 · n. 科学；自然科学", "牛津 · n. 学科；科学门类"],
            "art": ["牛津 · n. 艺术", "牛津 · v. （即 you are，对一人讲话时用）"],
            **{term: ["牛津 · n. 计算机科学"] for term in (
                "computer science", "computer-science", "computing science",
            )},
        })

    def test_oald_labels_stay_with_the_correct_sense(self):
        markup = '''<div class="entry"><div class="webtop"><span class="pos">noun</span></div><ul>
          <li class="sense"><deft>当地人</deft><span class="grammar">usually plural</span></li>
          <li class="sense"><span class="sensetop"><span class="labels">(British English, informal<labelx><chn>英式英语，非正式用语</chn></labelx>)</span></span><deft>住处附近的酒吧</deft></li>
          <li class="sense"><deft>地方分会</deft><div class="unbox"><span class="labels">formal</span></div></li>
        </ul></div>'''
        records = [("local", markup), ("locals", "@@@LINK=local")]
        direct, redirects = read_entries(records, PROFILES["oald10"])
        self.assertEqual(resolve("locals", direct, redirects),
                         ("n. 当地人", "n.〔英式·非正式〕 住处附近的酒吧", "n. 地方分会"))

    def test_branching_redirect_with_local_content(self):
        direct = {"alias": {"原释义": None}, "root": {"目标释义": None}}
        redirects = {"alias": {"missing": None, "middle": None},
                     "middle": {"alias": None, "root": None}}
        self.assertEqual(resolve("alias", direct, redirects), ("原释义", "目标释义"))

    def test_ldoce_fields_and_nested_senses(self):
        markup = '''<div class="ldoceEntry Entry">
          <span class="Head"><a class="PronCodes">/aaa $ bbb/</a>
            <span class="lm5pp_POS"><span class="landscape">adjective</span><span class="portrait">adj</span></span>
          </span>
          <div class="Sense"><span class="REGISTERLAB">technical</span><span class="DEF">bright</span><span class="DEF"><span class="cn_txt">明亮的</span></span>
            <div class="EXAMPLE"><span class="cn_txt">例句</span></div>
          </div>
          <div class="Sense"><span class="lm5pp_POS">phrasal verb</span><span class="GEO"><span class="landscape">American English</span><span class="portrait">AmE</span></span>
            <div class="Subsense"><span class="DEF"><span class="cn_txt">解释</span></span></div>
            <div class="Sense cross_sense"><span class="DEF"><span class="cn_txt">说明</span></span></div>
          </div>
          <div class="Sense"><span class="REFHWD merge_sense">different phrase</span><span class="DEF"><span class="cn_txt">其他短语</span></span></div>
          <div class="Sense"><span class="DEF">no Chinese definition</span><div class="EXAMPLE"><span class="cn_txt">不应收录</span></div></div>
        </div>'''
        profile = PROFILES["ldoce5"]
        entries = profile.entries(markup)
        self.assertEqual([gloss for entry in entries for gloss in glosses(entry)],
                         ["adj.〔专业〕 明亮的", "phr. v.〔美式〕 解释", "phr. v.〔美式〕 说明"])
        records = [("headword", markup), ("alias", "@@@LINK=headword"),
                   ("headword", "@@@LINK=wrong"), ("wrong", markup.replace("明亮的", "不应混入"))]
        direct, redirects = read_entries(records, profile)
        self.assertNotIn("headword", redirects)
        self.assertEqual(resolve("alias", direct, redirects), resolve("headword", direct, redirects))
        self.assertFalse(any("不应混入" in gloss for gloss in resolve("alias", direct, redirects)))

    def test_empty_build_does_not_replace_output(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "existing.zip"
            output.write_bytes(b"keep")
            with self.assertRaises(ValueError):
                write_zip(output, [], "test", "Empty test")
            self.assertEqual(output.read_bytes(), b"keep")
            self.assertEqual(list(Path(directory).iterdir()), [output])
