"""The iOS project under ios/: the files Xcode will see are well-formed and agree with the other
two implementations (the filename and time regexes, the client ID, the string table). Nothing
here compiles Swift; Xcode on the Mac does that. Reads only; runs standalone and under
discovery."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IOS = ROOT / "ios"
SWIFT = (sorted((IOS / "BabyLog").rglob("*.swift")) + sorted((IOS / "BabyLogWatch").rglob("*.swift"))
         + sorted((IOS / "BabyLogWatchWidgets").rglob("*.swift")))
HEX24 = re.compile(r"\b[0-9A-F]{24}\b")
TEXT_SUFFIXES = (".swift", ".json", ".pbxproj", ".xcworkspacedata", ".xcstrings", ".plist", ".entitlements",
                 ".xcprivacy")


class TestIOS(unittest.TestCase):
    def test_text_files_are_utf8_lf_without_bom(self):
        checked = 0
        for p in IOS.rglob("*"):
            if p.is_file() and p.suffix in TEXT_SUFFIXES:
                raw = p.read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), p)
                self.assertNotIn(b"\r", raw, p)
                raw.decode("utf-8")
                checked += 1
        self.assertGreater(checked, 15)

    def test_strings_copy_matches_i18n(self):
        copy = IOS / "BabyLog" / "Resources" / "strings.json"
        self.assertEqual(copy.read_bytes(), (ROOT / "i18n" / "strings.json").read_bytes(),
                         "copy i18n/strings.json to ios/BabyLog/Resources/strings.json")

    def test_growth_standard_is_bundled(self):
        swift = (IOS / "BabyLog" / "Core" / "Growth.swift").read_text(encoding="utf-8")
        self.assertIn("30.4375", swift)
        self.assertIn('"growth_wfa"', swift)
        # The label truncates like tools/growth_standard.pct_label, so it never leaves its band.
        label = swift[swift.index("static func pctLabel"):]
        label = label[:label.index("\n    }\n")]
        self.assertIn("String(Int(floor(pc)))", label)
        self.assertNotIn("+ 0.5", label)
        self.assertEqual((IOS / "BabyLog" / "Resources" / "growth_wfa.json").read_bytes(),
                         (ROOT / "static" / "growth_wfa.json").read_bytes(),
                         "copy static/growth_wfa.json to ios/BabyLog/Resources/growth_wfa.json")

    def test_watch_catalogs_are_copies_of_the_phone_ones(self):
        for name in ("AppShortcuts.xcstrings", "Localizable.xcstrings"):
            self.assertEqual((IOS / "BabyLogWatch" / name).read_bytes(), (IOS / "BabyLog" / name).read_bytes(), name)
        self.assertEqual((IOS / "BabyLogWatch" / "Assets.xcassets" / "AppIcon.appiconset" / "AppIcon.png").read_bytes(),
                         (IOS / "BabyLog" / "Assets.xcassets" / "AppIcon.appiconset" / "AppIcon.png").read_bytes())

    def test_every_string_key_used_exists(self):
        table = json.loads((ROOT / "i18n" / "strings.json").read_text(encoding="utf-8"))["strings"]
        used, plural = set(), set()
        for p in SWIFT:
            src = p.read_text(encoding="utf-8")
            used.update(re.findall(r'\bS\("([^"]+)"', src))
            plural.update(re.findall(r'\bSP\("([^"]+)"', src))
        self.assertTrue(used)
        missing = sorted(k for k in used if k not in table)
        missing += sorted(k + s for k in plural for s in (".one", ".other") if k + s not in table)
        self.assertEqual(missing, [])

    def test_filename_and_time_patterns_match_core_js(self):
        core = (ROOT / "docs" / "core.js").read_text(encoding="utf-8")
        names = (IOS / "BabyLog" / "Core" / "Names.swift").read_text(encoding="utf-8")
        for js_name, swift_name in (("NAME_RE", "namePattern"), ("ISO_RE", "isoPattern")):
            js = re.search(r"const %s = /(.*)/;" % js_name, core).group(1)
            swift = re.search(r'static let %s = "(.*)"' % swift_name, names).group(1).replace("\\\\", "\\")
            self.assertEqual(swift, js, js_name)

    def test_no_microsoft_sign_in_any_more(self):
        """Since 30 Nov 2026 the iPhone reads and writes only the iCloud folder: no Graph, no
        sign-in. Journal.retireMirror clears what the OneDrive version left on the phone."""
        for gone in ("Config.swift", "Sync/Auth.swift", "Sync/Graph.swift", "Sync/SyncEngine.swift"):
            self.assertFalse((IOS / "BabyLog" / gone).exists(), gone)
        for p in SWIFT:
            src = p.read_text(encoding="utf-8")
            for word in ("graph.microsoft.com", "login.microsoftonline.com", "ASWebAuthenticationSession"):
                self.assertNotIn(word, src, p)

    def test_folder_cache_and_watcher(self):
        """The index cache lives in the app's own storage, never in the shared folder, and the
        folder watcher is a presenter only while the app is in front."""
        cache = (IOS / "BabyLog" / "Journal" / "FolderCache.swift").read_text(encoding="utf-8")
        self.assertIn(".applicationSupportDirectory", cache)
        model = (IOS / "BabyLog" / "Model" / "AppModel.swift").read_text(encoding="utf-8")
        self.assertIn("watcher?.stop()", model[model.index("func wentToBackground"):])
        app = (IOS / "BabyLog" / "BabyLogApp.swift").read_text(encoding="utf-8")
        self.assertIn("model.wentToBackground()", app)

    def test_sleep_in_the_rhythm(self):
        # Trends' 24-hour rhythm can show sleep (30 Dec 2026): a Sleep choice beside feed, wet
        # and dirty, bars from falling asleep to waking split at midnight as the PC's sleepSpans
        # does, and the choice kept between visits.
        model = (IOS / "BabyLog" / "Model" / "AppModel.swift").read_text(encoding="utf-8")
        self.assertIn("let sleepSpans: [SleepSpan]", model)
        self.assertIn("struct SleepSpan: Identifiable", model)
        self.assertIn("let to = s.ed == day ? s.eh : 24", model)
        view = (IOS / "BabyLog" / "Views" / "TrendsView.swift").read_text(encoding="utf-8")
        self.assertIn('Text(S("log.sleep")).tag("sleep")', view)
        self.assertIn('@AppStorage("bl.rhythm_kind") private var rhythmKind = "feed"', view)
        self.assertIn('BarMark(xStart: .value("from", s.from), xEnd: .value("to", s.to)', view)
        self.assertIn('S("log.sleep"): Color.indigo', view)
        self.assertIn('rhythmKind == "sleep" || rhythmKind == "all"', view)

    def test_the_milk_forecast_looks_back_six_days_in_either_span(self):
        view = (IOS / "BabyLog" / "Views" / "TrendsView.swift").read_text(encoding="utf-8")
        self.assertIn("model.intakeForecast(Array(stats.suffix(7)))", view)

    def test_sleep_timer_and_daily_sleep(self):
        # A sleep is started now and ended later, or typed in with its end (27 Dec 2026); the
        # running rule is Core.isRunning's (no end *and* a timer), the daily sum Core.totals'.
        rec = (IOS / "BabyLog" / "Core" / "Record.swift").read_text(encoding="utf-8")
        self.assertIn('end == nil && (type == "feed" || type == "sleep") && data["timer"] is [String: Any]', rec)
        model = (IOS / "BabyLog" / "Model" / "AppModel.swift").read_text(encoding="utf-8")
        for name in ("func logSleep(", "func startSleep(", "func endSleep(", "var runningSleep",
                     "func sleepSeconds(", "let sleepMin: Int"):
            self.assertIn(name, model)
        # Written with the fixture's sleep defaults, and the end said outright.
        fixture = json.loads((ROOT / "tests" / "fixtures" / "data_cases.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(fixture["defaults"]["sleep"]), ["timer", "where"])
        self.assertIn('return ["where": NSNull(), "timer": NSNull()]', model)
        self.assertIn('if let end = end { body["end"] = Names.isoLocal(end) } else { body["end"] = NSNull() }', model)
        today = (IOS / "BabyLog" / "Views" / "TodayView.swift").read_text(encoding="utf-8")
        self.assertIn("model.startSleep()", today)
        self.assertIn("model.endSleep(run)", today)
        sheet = (IOS / "BabyLog" / "Views" / "EntrySheet.swift").read_text(encoding="utf-8")
        self.assertIn('case "sleep":', sheet)
        self.assertIn('d.sleepMode == "range" ? d.end : nil', sheet)
        trends = (IOS / "BabyLog" / "Views" / "TrendsView.swift").read_text(encoding="utf-8")
        self.assertIn('S("trends.sleepPerDay")', trends)

    def test_pbxproj_references_resolve(self):
        text = (IOS / "BabyLog.xcodeproj" / "project.pbxproj").read_text(encoding="utf-8")
        self.assertIn("objectVersion = 77;", text)
        defined = set(re.findall(r"^\s+([0-9A-F]{24}) (?:/\*.*?\*/ )?= \{", text, re.M))
        self.assertEqual(HEX24.findall(text) and set(HEX24.findall(text)) - defined, set())
        self.assertIn("path = BabyLog;", text)
        self.assertTrue((IOS / "BabyLog" / "BabyLogApp.swift").is_file())

    def test_icloud_folder_storage_is_there(self):
        """The iCloud folder store and the first-run screen. Only children/ and events/ files
        ever go into the user's folder: the store names no outbox or sync state."""
        for rel in ("Sync/FolderStore.swift", "Views/OnboardingView.swift", "Views/ChildForm.swift"):
            self.assertTrue((IOS / "BabyLog" / rel).is_file(), rel)
        folder = (IOS / "BabyLog" / "Sync" / "FolderStore.swift").read_text(encoding="utf-8")
        for word in ("outbox", "sync.json"):
            self.assertNotIn(word, folder)
        self.assertIn("NSFileCoordinator", folder)
        self.assertNotIn(".withSecurityScope", folder)      # macOS only; iOS has no such option

    def test_frameworks_are_imported_where_used(self):
        """No compiler on the PC: the missing imports Xcode has reported before are caught here."""
        for p in SWIFT:
            src = p.read_text(encoding="utf-8")
            if "allowedContentTypes" in src or "UTType" in src:
                self.assertIn("import UniformTypeIdentifiers", src, p)
            if ".sink" in src or "AnyCancellable" in src:
                self.assertIn("import Combine", src, p)

    def test_app_store_declarations(self):
        """What App Store review requires of every target: a privacy manifest (nothing tracked or
        collected, UserDefaults with its reason), and no non-exempt encryption declared once."""
        import plistlib
        reasons = {"BabyLog": "CA92.1", "BabyLogWatch": "1C8F.1", "BabyLogWatchWidgets": "1C8F.1"}
        for target, reason in reasons.items():
            with open(IOS / target / "PrivacyInfo.xcprivacy", "rb") as f:
                m = plistlib.load(f)
            self.assertIs(m["NSPrivacyTracking"], False, target)
            self.assertEqual(m["NSPrivacyCollectedDataTypes"], [], target)
            api = {a["NSPrivacyAccessedAPIType"]: a["NSPrivacyAccessedAPITypeReasons"] for a in m["NSPrivacyAccessedAPITypes"]}
            self.assertEqual(api, {"NSPrivacyAccessedAPICategoryUserDefaults": [reason]}, target)
        for target in ("BabyLog", "BabyLogWatch"):
            with open(IOS / target / "Info.plist", "rb") as f:
                self.assertIs(plistlib.load(f)["ITSAppUsesNonExemptEncryption"], False, target)
        # 5.1.1: the privacy policy is also reachable inside the app (Settings → About).
        settings = (IOS / "BabyLog" / "Views" / "SettingsView.swift").read_text(encoding="utf-8")
        self.assertIn("https://rollingshuttle.github.io/babylog-support/privacy", settings)

    def test_no_personal_data(self):
        for p in SWIFT + [IOS / "BabyLog.xcodeproj" / "project.pbxproj"]:
            low = p.read_text(encoding="utf-8").lower()
            for word in ("mikey", "@gmail", "yisen"):
                self.assertNotIn(word, low, p)


if __name__ == "__main__":
    unittest.main()
