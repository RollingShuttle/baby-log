"""static/intake.js — the milk forecast on Trends. The shared fixture is checked against the
Python reference below and, under Node, against static/intake.js; the iPhone's
AppModel.intakeForecast follows the same rule (no Swift here to run it). Standalone or under
discovery."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _node  # noqa: E402

INTAKE_JS = ROOT / "static" / "intake.js"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "intake_cases.json"


def points(feeds):
    """A day's [[hour, ml], ...] as the apps chart it: (0, 0), the running totals, (24, total)."""
    pts = [(0.0, 0.0)]
    run = 0.0
    for h, ml in sorted(feeds, key=lambda f: f[0]):
        run += ml
        pts.append((h, run))
    pts.append((24.0, run))
    return run, pts


def curve(pts, h):
    """Cumulative ml at h, each feed spread evenly over the gap before it (the reference)."""
    v = 0.0
    for (h0, v0), (h1, v1) in zip(pts, pts[1:]):
        rise = v1 - v0
        if not rise > 0:
            continue
        if h1 > h0:
            v += rise * min(1.0, max(0.0, (h - h0) / (h1 - h0)))
        elif h >= h1:
            v += rise
    return v


def forecast(past_feeds, today_feeds, now):
    days = [points(f) for f in past_feeds]
    days = [(t, p) for t, p in days if t > 0]
    if not days:
        return None
    n = len(days)
    total = sum(t for t, _ in days)
    feeds = sum(1 for _, p in days for a, b in zip(p, p[1:]) if b[1] > a[1])
    fed = [h for h, _ in today_feeds if h <= now]
    last = max(fed) if fed else 0.0
    after = sum(t - curve(p, now) for t, p in days) / n
    after_last = sum(t - curve(p, last) for t, p in days) / n
    feed_size = total / feeds if feeds else 0.0
    due = min(max(0.0, after_last - after), feed_size)
    so_far = sum(ml for _, ml in today_feeds)
    return {"days": n, "soFar": so_far, "average": total / n, "after": after, "due": due,
            "last": last if fed else None, "total": so_far + due + after}


FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
KEYS = ("days", "soFar", "average", "after", "due", "last", "total")


class TestReference(unittest.TestCase):
    def test_the_fixture_matches_the_reference(self):
        for c in FIXTURE["curve"]:
            self.assertAlmostEqual(curve(points(c["feeds"])[1], c["h"]), c["want"], places=9, msg=c["name"])
        for c in FIXTURE["forecast"]:
            got = forecast(c["past"], c["today"], c["now"])
            if c["want"] is None:
                self.assertIsNone(got, c["name"])
                continue
            for k in KEYS:
                if c["want"][k] is None:
                    self.assertIsNone(got[k], (c["name"], k))
                else:
                    self.assertAlmostEqual(got[k], c["want"][k], places=9, msg=(c["name"], k))

    def test_behind_the_usual_pace_is_due_a_bottle_not_a_small_day(self):
        # The case that started this (6 Dec 2026): two bottles by 09:23 where the past days had
        # three or four; the old rule read that as a 615 ml day.
        c = next(x for x in FIXTURE["forecast"] if x["name"].startswith("behind"))
        f = forecast(c["past"], c["today"], c["now"])
        self.assertGreater(f["due"], 0)
        self.assertGreater(f["total"], 0.85 * f["average"])

    def test_the_forecast_holds_still_between_feeds(self):
        # The past days' feeds a few minutes either side of now move it by a little, never by a bottle.
        c = next(x for x in FIXTURE["forecast"] if x["name"].startswith("behind"))
        seq = [forecast(c["past"], c["today"], 8 + i / 60)["total"] for i in range(0, 121, 5)]
        self.assertLess(max(abs(a - b) for a, b in zip(seq, seq[1:])), 15)

    def test_due_is_at_most_one_typical_feed(self):
        c = next(x for x in FIXTURE["forecast"] if x["name"].startswith("due is capped"))
        f = forecast(c["past"], c["today"], c["now"])
        days = [points(p) for p in c["past"]]
        feeds = sum(1 for _, p in days for a, b in zip(p, p[1:]) if b[1] > a[1])
        self.assertAlmostEqual(f["due"], sum(t for t, _ in days) / feeds)

    def test_at_midnight_with_nothing_drunk_it_is_the_average(self):
        c = next(x for x in FIXTURE["forecast"] if x["name"].startswith("before"))
        f = forecast(c["past"], [], 0.0)
        self.assertAlmostEqual(f["total"], f["average"])


NODE_SCRIPT = r"""
const Intake = require(%(js)s);
const fx = require(%(fixture)s);
const pts = (feeds) => {
  const p = [{ h: 0, ml: 0 }];
  let run = 0;
  for (const [h, ml] of feeds.slice().sort((a, b) => a[0] - b[0])) { run += ml; p.push({ h, ml: run }); }
  p.push({ h: 24, ml: run });
  return { total: run, pts: p };
};
console.log(JSON.stringify({
  curve: fx.curve.map((c) => Intake.curve(pts(c.feeds).pts, c.h)),
  forecast: fx.forecast.map((c) => Intake.forecast(c.past.map(pts),
    { total: c.today.reduce((a, f) => a + f[1], 0), feeds: c.today.map((f) => f[0]) }, c.now)),
}));
"""


class TestIntakeJs(unittest.TestCase):
    def test_exists_and_is_loaded(self):
        self.assertTrue(INTAKE_JS.exists())
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertLess(html.index("/static/intake.js"), html.index("/static/app.js"))

    def test_nothing_node_16_cannot_run(self):
        src = INTAKE_JS.read_text(encoding="utf-8")
        for bad in ("??", ".at(", "||=", "&&="):
            self.assertNotIn(bad, src)

    def test_matches_the_fixture_under_node(self):
        if not _node.NODE:
            self.skipTest("no Node binary found (set BABY_LOG_NODE or install node)")
        rc, out, err = _node.run_js(NODE_SCRIPT % {
            "js": json.dumps(str(INTAKE_JS)), "fixture": json.dumps(str(FIXTURE_PATH))})
        self.assertEqual(rc, 0, err)
        got = json.loads(out.strip().splitlines()[-1])
        for c, v in zip(FIXTURE["curve"], got["curve"]):
            self.assertAlmostEqual(v, c["want"], places=9, msg=c["name"])
        self.assertEqual(len(got["forecast"]), len(FIXTURE["forecast"]))
        for c, v in zip(FIXTURE["forecast"], got["forecast"]):
            if c["want"] is None:
                self.assertIsNone(v, c["name"])
                continue
            for k in KEYS:
                if c["want"][k] is None:
                    self.assertIsNone(v[k], (c["name"], k))
                else:
                    self.assertAlmostEqual(v[k], c["want"][k], places=9, msg=(c["name"], k))

    def test_parses_under_node_check(self):
        if not _node.NODE:
            self.skipTest("no Node binary found")
        proc = subprocess.run([_node.NODE, "--check", str(INTAKE_JS)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
