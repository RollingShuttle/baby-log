"""static/i18n.js — the PC page's English/Chinese switch. Its translate() runs under Node against
the real i18n/strings.json; the rest is checked statically. Standalone or under discovery."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _node  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "static" / "i18n.js"
TABLE = json.loads((ROOT / "i18n" / "strings.json").read_text(encoding="utf-8"))["strings"]


def zh(key):
    return TABLE[key]["zh-Hans"]


class TestStatic(unittest.TestCase):
    def test_loaded_before_the_app(self):
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertLess(html.index("/static/i18n.js"), html.index("/static/app.js"))

    def test_nothing_node_16_cannot_run(self):
        src = I18N.read_text(encoding="utf-8")
        for bad in ("??=", ".at(", "||=", "&&="):
            self.assertNotIn(bad, src)

    def test_growth_texts_are_the_tables_english(self):
        # i18n.js swaps whole text nodes, so a hyphen typed for an en dash would stay English.
        src = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        keys = [k for k in TABLE if k.startswith("growth.")]
        self.assertGreater(len(keys), 30)
        for key in keys:
            for piece in re.split(r"\{[a-zA-Z]+\}", TABLE[key]["en"]):
                if piece.strip():
                    self.assertIn(piece, src, key)

    def test_sleep_tile_texts_are_the_tables_english(self):
        # The Now panel's sleep tile (29 Dec 2026): a running sleep from any device, its End
        # sleep, or Awake and Start sleep. Every text it shows must be a table entry, quoted the
        # same in app.js, or the tile stays English in Chinese mode.
        src = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("sleepTile(now)", src)
        self.assertIn('const runs = running("feed");', src)   # the sleep is in its tile, once
        english = {v["en"] for v in TABLE.values() if isinstance(v.get("en"), str)}
        for text in ("Sleeping…", "Awake", "Last sleep", "End sleep", "Start sleep", "No sleep yet",
                     "Running for over six hours — forgot to stop it?", "Set end time", "sleeps"):
            self.assertIn(text, english)
            self.assertIn(f'"{text}"', src)

    def test_rhythm_sleep_texts_are_the_tables_english(self):
        # The rhythm's sleep bars (30 Dec 2026): the switch, the sub heading either way and the
        # legend word, quoted in app.js exactly as the table has them.
        src = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        for key in ("trends.rhythmShowSleep", "trends.rhythmSub", "trends.rhythmSubSleep", "type.sleepLower"):
            self.assertIn(f'"{TABLE[key]["en"]}"', src, key)
        self.assertIn('"bl.pc.rhythm_sleep"', src)

    def test_bundled_into_the_exe(self):
        for f in ("build_exe.bat", "tools/update.py"):
            self.assertIn("strings.json", (ROOT / f).read_text(encoding="utf-8"), f)


SCRIPT = r"""
const I18n = require(%(path)s);
const table = require(%(table)s).strings;
const t = I18n.make(table);
const out = {
  exact: t("Save settings"),
  spaced: t("  Save settings\n"),
  template: t("3 wet"),
  nested: t("Feed saved · 3:00 PM"),
  name: t("Yisen"),
  date: t("2026-11-13 10:20"),
  zhSystem: I18n.resolved("zh-CN"),
  zhDay: I18n.zhDay("2026-11-01"),
  zhDayTime: (function () { const C = { fmtTime: () => "21:02" }; I18n.chineseDates(C); return C.fmtDateTime("2026-11-13T21:02:00-08:00"); })(),
  enSystem: I18n.resolved("en-US"),
  growthLine: t("Weight 5.2 kg · Length 59.7 cm · Head 39.3 cm"),
  counts: t("2 feeds · 1 wet · 0 dirty · 1 both · 1 tummy · 1 sun · 2 sleeps · 1 growth · 1 note · 0 errors · 1 day"),
  washed: t("Wet · bottom washed"),
  madeLeft: t("made 90 ml, left 20 ml"),
  named: t("Feed · Enfamil"),
  unknownPiece: t("one line per entry · 一行一条 · the preview updates as you type"),
  diaperList: t("15:20 · Wet + dirty · yellow, seedy, bottom washed"),
  paperRow: t("15 min + 20 ml formula"),
  typedComma: t("spat up, fussy"),
  halfList: t("yellow, spat up"),
  byPaper: t("by paper"),
  bottleWord: t(" bottle"),
  heading: t("Bulk entry · 批量录入"),
  wordNotCount: t("Bulk entry"),
  percentile: t("percentile <1"),
  decimal: t("2.5 oz"),
  englishDate: t("Mon 23 Nov · 0 ml"),
  feedLine: t("70 ml formula · Enfamil · made 90 ml, left 20 ml"),
  intake: [t("Due since the last feed at 07:30, at the usual pace: about 105 ml"),
    t("Today should end near 876 ml: about 626 ml more")],
  withDays: [t("2 mo 28 d (89 days)"), t("2 months 3 weeks (95 days)"), t("3 weeks 2 days (23 days)"),
    t("Latest weight · 2026年12月19日 周六 · 2 mo 28 d (89 days)"),
    t("2026年12月19日 周六 · 2 mo 28 d (89 days) · 6.50 kg")],
  sleep: [t("Sleep per day"), t("Last 14 days · a sleep counts on the day it began"), t("13.5 hr"), t("0 hr"),
    t("3 sleeps"), t("1 sleep"), t("5 h 20 m"), t("Sleep, start–end"),
    t("New sleep"), t("New pump"), t("New note"), t("Delete diaper 14:05?")],
  clock: [t("45 m"), t("45 m ago"), t("Sleep 38 m"), t("2 d"), t("3 h"), t("4.5 m"), t("m"), t("45 min"),
    t("3 months 1 week (99 days)"), t("1 month 2 weeks"), t("1 month 1 week"), t("2 weeks 1 day")],
  sleepTile: [t("Sleeping…"), t("Awake"), t("Last sleep"), t("Sleeping since 12:13"), t("End sleep"),
    t("Start sleep"), t("No sleep yet"), t(" sleeps"), t("Running for over six hours — forgot to stop it?")],
  gapLine: [t("Usually every 2 h 21 m · next around 09:49"), t("Usually every 2 h 21 m · next around 09:49 (past)")],
};
console.log(JSON.stringify(out));
"""


class TestUnderNode(unittest.TestCase):
    def test_translate(self):
        if not _node.NODE:
            self.skipTest("no Node binary found (set BABY_LOG_NODE or install node)")
        rc, out, err = _node.run_js(SCRIPT % {"path": json.dumps(str(I18N)),
                                              "table": json.dumps(str(ROOT / "i18n" / "strings.json"))})
        self.assertEqual(rc, 0, err)
        got = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(got["exact"], zh("settings.saveSettings"))
        self.assertEqual(got["spaced"], "  " + zh("settings.saveSettings") + "\n")
        self.assertEqual(got["template"], zh("now.wetTotal").replace("{n}", "3"))
        self.assertNotIn("saved", got["nested"])
        self.assertIn("3:00 PM", got["nested"])
        self.assertEqual(got["name"], "Yisen")
        self.assertEqual(got["date"], "2026-11-13 10:20")
        # Chinese by default, whatever Windows says, until English is chosen.
        self.assertEqual((got["zhSystem"], got["enSystem"]), ("zh-Hans", "zh-Hans"))
        self.assertEqual(got["zhDay"], "2026年11月1日 周日")
        self.assertEqual(got["zhDayTime"], "2026年11月13日 周五 21:02")
        # Texts joined with " · " (6 Dec 2026): piece by piece, not one placeholder to the end.
        kg, cm = zh("amount.kg"), zh("amount.cm")
        # An age with its whole days beside it (25 Dec 2026): the age inside is translated too,
        # alone, in the growth line's dotted template, and in the chart's tooltip.
        self.assertEqual(got["withDays"], ["2个月28天（89天）", "2个月3周（95天）", "3周2天（23天）",
                                           "最近一次体重 · 2026年12月19日 周六 · 2个月28天（89天）",
                                           "2026年12月19日 周六 · 2个月28天（89天） · 6.50 千克"])
        # The sleep chart and its menu entry (27 Dec 2026): title, dotted sub, bar labels, tooltip.
        self.assertEqual(got["sleep"], ["每天睡眠时间", "最近 14 天 · 跨夜的睡眠算在入睡那天", "13.5小时", "0小时",
                                        "3 次睡觉", "1 次睡觉", "5小时20分", "睡觉（填起止时间）",
                                        "新建睡觉", "新建吸奶", "新建备注", zh("editor.confirmDelete")
                                        .replace("{type}", "尿布").replace("{time}", "14:05")])
        # A clock unit of one letter after a whole number (29 Dec 2026): "45 m" is 45分, but a
        # decimal, a bare letter or a longer word is left alone.
        self.assertEqual(got["clock"], ["45分", "45分前", "睡了 38分", "2天", "3小时", "4.5 m", "m",
                                        zh("describe.minutes").replace("{n}", "45"),
                                        "3个月1周（99天）", "1个月2周", "1个月1周", "2周1天"])
        self.assertEqual(got["sleepTile"], ["睡觉中…", "醒着", "上次睡觉", "12:13 开始睡觉", "结束睡觉",
                                            "开始睡觉", "还没有睡觉记录", " 次睡觉", zh("running.staleSleep")])
        # The guess once its time has gone by was "下次约 09:49 (past)" (30 Dec 2026).
        self.assertEqual(got["gapLine"], ["通常每 2小时21分 一次 · 下次约 09:49",
                                          "通常每 2小时21分 一次 · 下次约 09:49（已过）"])
        self.assertEqual(got["growthLine"], " · ".join([
            zh("describe.weight").replace("{weight}", kg.replace("{n}", "5.2")),
            zh("describe.length").replace("{length}", cm.replace("{n}", "59.7")),
            zh("describe.head").replace("{head}", cm.replace("{n}", "39.3"))]))
        self.assertNotRegex(got["counts"], "[A-Za-z]")
        self.assertEqual(got["counts"].count(" · "), 10)
        self.assertEqual(got["washed"], zh("describe.diaperWashed").replace("{what}", zh("log.wet")))
        self.assertEqual(got["madeLeft"], zh("bulk.madeLeft").replace("{made}", "90 毫升").replace("{left}", "20 毫升"))
        self.assertEqual(got["named"], zh("catchup.feedWithFormula").replace("{formula}", "Enfamil"))
        self.assertEqual(got["unknownPiece"], "one line per entry · 一行一条 · " + zh("bulk.previewLive"))
        # A ", " or " + " list goes word by word, but only when every word has a translation:
        # a note typed with a comma stays as it was typed, never half Chinese.
        self.assertEqual(got["diaperList"], "15:20 · " + zh("describe.wetDirty") + " · " + "、".join(
            [zh("colour.yellow"), zh("texture.seedy"), zh("describe.washed")]))
        self.assertEqual(got["paperRow"], zh("describe.minutes").replace("{n}", "15") + " + "
                         + zh("describe.formulaAmount").replace("{amount}", zh("amount.ml").replace("{n}", "20")))
        self.assertEqual((got["typedComma"], got["halfList"]), ("spat up, fussy", "yellow, spat up"))
        self.assertEqual(got["byPaper"], zh("deleted.by").replace("{who}", zh("who.paper")))
        self.assertEqual(got["bottleWord"], " " + zh("now.bottleWord"))
        # {n} is a number only: a word in its place is not a count.
        self.assertEqual((got["heading"], got["wordNotCount"]), ("Bulk entry · 批量录入", "Bulk entry"))
        self.assertEqual(got["percentile"], zh("growth.percentile").replace("{n}", "<1"))
        self.assertEqual(got["decimal"], zh("amount.oz").replace("{n}", "2.5"))
        # A piece with no translation (a date, a formula's name) does not stop the others.
        ml = zh("amount.ml")
        self.assertEqual(got["englishDate"], "Mon 23 Nov · " + ml.replace("{n}", "0"))
        # The milk forecast's lines (6 Dec 2026), the amounts inside them translated too.
        self.assertEqual(got["intake"], [
            zh("trends.intakeDue").replace("{time}", "07:30").replace("{ml}", ml.replace("{n}", "105")),
            zh("trends.intakeExpect").replace("{total}", ml.replace("{n}", "876")).replace("{left}", ml.replace("{n}", "626"))])
        self.assertEqual(got["feedLine"], " · ".join([
            zh("describe.formulaAmount").replace("{amount}", ml.replace("{n}", "70")), "Enfamil",
            zh("bulk.madeLeft").replace("{made}", ml.replace("{n}", "90")).replace("{left}", ml.replace("{n}", "20"))]))

    def test_parses_under_node_check(self):
        if not _node.NODE:
            self.skipTest("no Node binary found")
        proc = subprocess.run([_node.NODE, "--check", str(I18N)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
