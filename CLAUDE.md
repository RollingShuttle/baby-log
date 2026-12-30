# Baby Log — project context

Read `guide/SPEC.md` before changing anything. It is the build spec (v2, after the adversarial
review) and it is current; where it pins a name, shape, route or rule, follow it exactly.
`guide/SETUP.md` is the owner's one-time setup (Entra, GitHub Pages, the PC, both phones) and
`guide/RUNNING.md` the plain-language guide to using it — keep both accurate when behaviour
changes, and quote real button and pill texts from the code, not the spec, when they differ.

This project is built on `E:\Claude Code\whiskey-tasting` (the Whiskey Tasting Book): same
shape, same working style, same file-naming and iOS rules. Read that project's `CLAUDE.md`,
`launch.py`, `store.py`, `docs/graph.js` and `docs/store.js` before touching the matching part
here. Nothing about the whiskey *collection workbook* carries over — there is no master
workbook, nothing is read-only, no surgical zip write.

## Where things are

The app modules, the `.bat` files and `config.yaml` stay at the root: the exe reads `config.yaml`
and `data/` from the folder it sits in. Everything else has a folder — `tests/`, `tools/`
(scripts run by hand), `guide/`, `static/` (the PC front end, bundled into the exe) and `docs/`
(the phone client — GitHub Pages serves only `/` or `/docs`, so that name is fixed).

`docs/core.js` is **shared**: the PC page loads it at `/core.js`, served straight from `docs/`
(and from `<sys._MEIPASS>/docs/core.js` in the exe, which is why `build_exe.bat` and
`tools/update.py` both pass `--add-data "%~dp0docs\core.js;docs"` as well as the `static` one).
`rollup.py` carries the Python port of the same arithmetic, function for function.

The journal is the shared iCloud Drive folder `iCloudDrive/app data/baby-log/` since 30 Nov 2026
(copied from `OneDrive/Apps/Baby Log/` by `tools/move_journal.py`, idempotent, byte-checked; the
Excel output is its `Yisen File/` subfolder) (`config.yaml: paths.app_folder`, env
`BABY_LOG_APP_FOLDER` overrides). The readable files go to `OneDrive/文档/Yisen File/`
(`paths.output_folder`, `BABY_LOG_OUTPUT_FOLDER`). Port **8766**; the whiskey app holds 8765 and
both may run at once.

## Non-negotiable

1. **Journal files are immutable.** A correction is a new revision file, a deletion is a
   tombstone revision, a restore is another revision. `write_event(revision=1)` on an id already
   on file raises `FileExistsError` — the paper import relies on that guard; leave it.
2. **One filename rule:** `<id>-r<n>-<w>.json`, parsed by exactly one regex in `store.NAME_RE`
   and `Core.parseName`, with a fresh 4-hex `<w>` on *every* write. Sub-second uniqueness is the
   bug the whiskey project hit three times, always silently. The day folder is the UTC date of
   the *write*, never the event's date.
3. **Both validators run against `tests/fixtures/data_cases.json`.** `store.validate_data` and
   `Core.validate` must accept and reject the same cases and report the same defaults. A new
   field or enum goes into the fixture first, then into both writers.
4. **Resolution is one rule** (SPEC §3.4): highest revision; then for feed/sleep/pump an `end`
   beats a null `end`; then `created_at`; then `device`; then `<w>`. Implemented in
   `store.resolve` and `Core.resolve`; nothing else decides a winner.
5. **Bump `VERSION` in `docs/sw.js` on any change to `docs/`**, or an installed phone serves the
   old shell for ever. `tests/test_sync.py` checks the shell list matches the folder.
6. **No personal data in the tree.** `config.yaml`, `data/` and every `.xlsx` are gitignored;
   fixtures are synthetic; the only real thing committed is the child's first name and birth
   date in `tools/paper_sheet.json`. The repo may be public for Pages, so commits use the
   repo-local noreply identity (`RollingShuttle`) — never a personal email.
7. **The phone creates a child only when its journal has none** — the first-run setup (owner's
   decision, 30 Nov 2026; it used to be PC-only). The iPhone reaches only the iCloud folder the
   user picked, and writes nothing there but `children/` and `events/` files (no outbox, no
   state, no cache — its index cache lives in the app's own storage). The PC never calls Graph;
   the frozen web app in `docs/` is the only Graph client left (`Files.ReadWrite.AppFolder`,
   the one scope — never widen it).
8. Every file read and write says `encoding="utf-8"`; paths and notes carry CJK. LF endings, no
   BOM. Plain browser globals in JS, no build step, and every JS file must also parse under
   Node 16 (no top-level await outside a function, no `??=`, no `.at()`).

## Working style

Save each step as it is finished and run its tests before starting the next. Every module has a
matching `tests/test_<module>.py` that runs standalone as well as under discovery; tests use
temp folders, never the real OneDrive folders, and `test_app.py` asserts nothing is written
outside its temp dir. Comments explain *why*, not what; short docstrings; standard library plus
the pinned requirements only.

```
pip install -r requirements.txt
python tests/test_store.py               # one module; python -m unittest discover -s tests for all
python paper.py --dry-run                # the import plan, writes nothing
python store.py                          # journal status, writes nothing
python launch.py                         # the app in its own window; python app.py for a console
```

Node is not on PATH; `tests/_node.py` finds Adobe's bundled Node 16 (`BABY_LOG_NODE` overrides)
and the JS tests skip with a message without it. The suite must never depend on Node.

## State as of 24 Sep 2026

**Built and committed, 601 tests passing** (`python -m unittest discover -s tests`): `store.py` (the journal, defensive
reader, index keyed by path/size/mtime), `docs/core.js` (shared logic; `test_core.py` runs the
whole fixture under Node), `app.py` (every §6.1 route, the debounced `Rollup` worker: startup,
20 s after an API write, and a 60 s scan for files the phones dropped through OneDrive),
`rollup.py` (`Baby Log.xlsx` with sheets Feeds · Diapers · Sleep · Pumping · Growth · Health ·
Notes · Daily · About, microsecond-stamped backups, refused while `~$Baby Log.xlsx` exists; the
one day-sheet renderer behind `/print/day/<date>` and `/api/daysheet/<date>`; `/print/range`),
`paper.py` (idempotent import of `tools/paper_sheet.json`: 18 feeds, 19 diapers, 8 `Check:`
notes; creates Yisen only when the journal has no child), `docs/{config,graph,store,sync,sw}.js`
+ `manifest.webmanifest`, and the PC screens `static/{index.html,style.css,app.js,print.css}`.

The PC front end is one page: Today (Now panel, the two-column day sheet, `‹ prev` / `next ›`,
log buttons **Feed · Wet · Dirty · Both · Sleep · Pump · Weight · More ▾**), Trends, Growth,
Health, Reports, Settings, and one editor dialog for every type. Things worth knowing that the
spec does not spell out: a feed typed in after the fact with no timer gets its `end` computed
from its breast seconds on Save (so `Core.isRunning` does not read it as running); a sleep saved
with no end keeps `timer: {running: true}`; the 2-minute same-diaper rule survives a reload via
`localStorage["bl.pc.last_diaper"]`; the editor's **History** shows `edited_by` per revision;
`knownLabels()` drops `paper` from the Who chips but keeps an entry's own label. Reports has no
"open the folder" button — it shows the paths instead.

Phone transport: `Graph.token()` never redirects (throws `SignedOutError`, sets
`meta.signed_out`); only `signIn()` and the pill/Settings tap may leave the page. 429/503 park
every Graph call until `backoff_until`. `Sync.pull` lists day folders from `last_sync_at − 1 day`
(cap 120, else a catch-up over `events/`), skips zero-byte listings, and marks its own uploads
seen. Pill texts live in `Sync.statusText`.

Also built: the phone screens `docs/{index.html,style.css,app.js}` + `tests/test_phone.py`
(which also runs the bundle under Node on a fake DOM and IndexedDB); `launch.py`, `run.bat`,
`update.bat`, `build_exe.bat`, `push.bat` + `tools/push.py` (the owner's no-command-line push:
bumps `docs/sw.js` when docs/ changed, runs the suite, commits under the noreply identity,
pushes), `tools/{setup_machine,make_shortcut,update}.py` and their tests
(ported from whiskey with the names changed: title `Baby Log`, exe `Baby Log.exe`, mutex
`Local\BabyLog.%d`, Edge profile `BabyLog\window` (now `BabyLog\BabyLog`, see 25 Dec 2026), tray `baby_log`, launcher console
`Baby Log launcher`, clone URL `https://github.com/RollingShuttle/baby-log.git` as a placeholder
until the repository exists).

**Running means a timer is going.** `Core.isRunning` and `rollup.is_running` require
`end === null` *and* `data.timer`; "no end" alone is a feed typed in after the fact or a paper
row, which is over. The first browser test of the PC app showed every imported feed as a
60-hour timer before this was tightened. Two other lessons from that session: every stylesheet
needs `[hidden] { display: none !important; }` above its `display: flex` classes (an empty
dialog overlay was swallowing every click), and `replaceChildren(null)` prints the word "null".

**Reviewed 24–26 Sep 2026.** An adversarial review (five finders, a skeptic each) produced 21
findings; every one is fixed and ticked in `guide/REVIEW.md`, which also keeps the refuted ones
with the skeptic's reason. Lessons that changed the code: the journal needs a lock under Flask's
threads; rounding is half-up everywhere (`rollup._round_half_up`, never `round()`); the rollup
scan keys on `Journal.fingerprint()`, not `created_at`; the phone looks back three day folders,
marks a folder done only after a clean pass, names a collision instead of hiding it, and renders
before MSAL loads; `run.bat` must not forward `%*`; and `tools/setup_machine.py` must never let
the school OneDrive (listed first, with its own 文档 folder) win — Yisen File decides.

**Done on the owner's PC (26 Sep 2026):** `config.yaml` written by `setup_machine.py`
(journal `C:/Users/mikey/OneDrive/Apps/Baby Log`, output `…/OneDrive/文档/Yisen File`), the paper
sheet imported for real (37 entries + Yisen; a second run skips 37), `Baby Log.exe` built and
launched once, Desktop and Start-menu shortcuts made, and `Baby Log.xlsx` written into Yisen File
by the startup rollup.

**v3, 27 Sep 2026 — on branch `v3-bottle-only-feeds`, awaiting the owner's PR review/merge:**
feeds are bottle only (breast fields kept for the paper rows, shown read-only; no side timers
anywhere), every bottle portion carries `formula` (the fixture leads; both validators and
`rollup` follow — Feeds sheet column `formula`), quick amounts default to a **range**
(`quick_mode` range/recent/custom with `quick_from`/`quick_to`/`quick_step`, the control sits
beside the chips and saves on change), the formula chips come from the most recent portions
with the last preselected (`Core.formulaChoices`, starters Similac/Enfamil), **Catch up** logs a
paper slip one tap per entry on both PC and phone, and the phone's pill is a sync button that
reports its phases (`sync.js` emits `progress`). Pages deploys from `main`, so the phones see it
only after the merge; `push.bat` assumes `main` — after merging, `git checkout main` here first.

**3 Nov 2026 — PC bulk entry.** The Catch up screen has a **Bulk entry · 批量录入** panel:
`static/bulk.js` (global `Bulk`, Node-testable, `tests/test_bulk.py` with 140 JS cases) parses one
shorthand entry per line (date headers `11/02` / `11月2日`; `0130 70` feed, `w`/`尿` wet, `d`/`屎`
dirty, `wd`/`尿屎` both, `# note`); `POST /api/events/bulk` writes the batch, skipping same-minute
duplicates, one rollup after. The textarea mirrors to `localStorage["bl.pc.bulk"]`. The web app under
`docs/` is frozen (owner's decision 2 Nov 2026); new features go to the PC app or the planned iOS
app (`guide/IOS-APP-PLAN.md`); UI strings for the iOS app live in `i18n/strings.json`.

**Deployed 26 Sep 2026:** the repository is https://github.com/RollingShuttle/baby-log (public,
branch `main`), the Entra registration `Baby Log` exists and its client ID is in `docs/config.js`
(`test_sync.py` and `test_phone.py` now check it is a GUID), with
`https://rollingshuttle.github.io/baby-log/` as the SPA redirect URI. **Still the owner's:** turning
on GitHub Pages for `/docs` on `main` if not yet done, and the phones' first sign-in. Until then the PC app runs from `python launch.py` against whatever
`config.yaml` points at, and the phone app logs but cannot upload.

**6 Nov 2026 — the iPhone app, Stage 1, written on the PC.** `ios/BabyLog.xcodeproj` (Xcode 16+
format: one synchronized folder group, no packages) and `ios/BabyLog/` — Swift 5 language mode,
iOS 17, SwiftUI: `Core/Names.swift` (ids, the one filename regex, isoLocal/nowIso),
`Core/Record.swift` (the §3.4 resolve rule, `live`, `formulaChoices`), `Journal/Journal.swift`
(a mirror of the app folder plus an outbox), `Sync/Auth.swift` (authorization code + PKCE
against `/consumers`, no MSAL — nothing to resolve on the first build; refresh token in the
keychain), `Sync/Graph.swift` + `Sync/SyncEngine.swift` (**delta** walk of the app folder, then
missing files six at a time through download URLs — the web app's 20-minute pull is seconds),
`Model/AppModel.swift`, `Model/L10n.swift` (reads the bundled copy of `i18n/strings.json`;
`S("key")`), and the screens Today / entry sheet / Settings. Nothing here has been compiled: the
PC has no Swift; the owner builds it in Xcode on the MacBook per `guide/MAC.md` and reports the
errors. `tests/test_ios.py` checks what can be checked without a compiler: UTF-8/LF, the strings
copy is byte-identical to `i18n/strings.json`, every `S("…")` key exists, the regexes equal
core.js's, the client ID equals `docs/config.js`, the pbxproj's ids resolve, no personal data.
The Entra registration needs the *iOS / macOS* platform (bundle `com.rollingshuttle.babylog`)
before the first sign-in. `docs/` stays frozen; the PC syncs through the OneDrive client as before.

**6 Nov 2026, evening — on the phones.** Compiled in Xcode 27 on the MacBook (two warnings, one
missing `import Combine`), run in the simulator, signed in, synced the whole journal in seconds.
Added the same day: Undo on one-tap diapers, the Trends screen (Swift Charts: bottle per day,
feeds, diapers, milk-through-the-day with a forecast, 24-hour rhythm with a kind switch), the
app icon. Distributed through **TestFlight internal testing** (App Store Connect app name
`BabyLogRS`, bundle `com.rollingshuttle.babylog`, group *Family*); installed and working on the
owner's phone. Updates: pull on the Mac, Product > Archive, Distribute App > App Store Connect,
answer the export-compliance question; builds expire after 90 days. The team ID lives in the
untracked `ios/Local.xcconfig` (both targets' base configuration; `ios/Local.xcconfig.example`
shows the shape), so the pull on the Mac is `git checkout -- ios && git pull`: Xcode's local edits
to the project file and the string catalogs are thrown away, nothing personal is in the tree.

**7 Nov 2026 — round 3 and the Watch.** Performance (cached formatters, instants parsed once, the
index built off the main thread, `AppModel.shared`), the feed sheet shows the previous feed with
made/leftover and takes typed amounts, weight/length/head entries, Siri App Intents on the phone
(`Intents/BabyLogIntents.swift`, phrases localised in `AppShortcuts.xcstrings`), and a watchOS
companion target `ios/BabyLogWatch` (no journal, no sign-in: WatchConnectivity to the phone, the
phone pushes a summary; `Sync/WatchBridge.swift` + `AppModel.handleWatch`). Each round was checked
by a three-agent Workflow of verifiers before pushing; their findings are fixed. Version and build
number live at project level so the two apps always match.

**13 Nov 2026 — PC language and Update button.** `static/i18n.js` (global `I18n`, Node-testable,
`tests/test_i18n_pc.py`) translates the PC page into Chinese by swapping any text that matches
`i18n/strings.json` (exact or `{placeholder}` templates) through a MutationObserver, so app.js
stays English; the choice is `localStorage["bl.pc.lang"]`. The table is served at
`/i18n/strings.json` and bundled into the exe (a third `--add-data` in `build_exe.bat` and
`tools/update.py`). Settings → *This app* runs `GET /api/update/check` (git fetch, commits behind)
and **Update now** → `POST /api/update/run`, which starts `tools/update.py --relaunch` in its own
console: pull, close the app, rebuild, reopen. The check also reports `stale` and the updater
rebuilds when the exe is older than any file it is built from (`bundle.is_stale`, 5 Dec 2026): on
this PC, where the code is written, nothing is ever behind GitHub, so the app had kept its 29 Nov
build after the growth disclaimer was committed — rebuild here after committing PC changes. iOS work no longer gets verifier workflows: the
owner's Xcode build is the check (owner's request, 7 Nov 2026).

**15 Nov 2026 — weight-for-age chart.** The owner chose China's national standard WS/T 423—2022
(2015 nine-city data, Shanghai and Guangzhou included; no current Shanghai- or Guangzhou-only
infant curve exists). `static/growth_wfa.json` holds tables A.1/A.2/B.1/B.2 (boys and girls,
0–81 months) and is the copy of record; `ios/BabyLog/Resources/growth_wfa.json` is byte-identical.
`tools/growth_standard.py` rebuilds it from the PDF's text and is the reference arithmetic:
age = days / 30.4375, linear between rows, z from the SD columns (extrapolated past ±3 along the
outer step), percentile = Φ(z), rating per the standard's Table 1 on the exact percentile, and
the label **truncates** (24.99 → "24") so it never sits in another band. `static/growth.js`
(global `Growth`) and `ios/BabyLog/Core/Growth.swift` follow it against
`tests/fixtures/growth_cases.json` (`tests/test_growth_standard.py`). The chart is on the PC's
Growth screen and at the top of the iPhone's Trends (`Views/WeightForAgeSection.swift`).

**16 Nov 2026 — diaper `washed`** (bool, default false): fixture first, then `store.py`,
`docs/core.js` (a validator change, so `docs/sw.js` went to v10 although docs/ is otherwise
frozen), the Diapers sheet column, the PC editor's **Bottom washed** toggle, and on the iPhone a
toggle in the diaper sheet plus a 洗屁股 button in the one-tap toast (`AppModel.markWashed`, a
revision of the diaper just logged). The PC exe must be rebuilt before a phone writes the field,
or the old validator rejects those files. An iPhone diaper edit now keeps the entry's other data.

**19 Nov 2026 — one window, one page.** `launch.find_app_window` matches every title the page
can have (`app_titles()`: "Baby Log" and the table's Chinese 宝宝日志) — in Chinese mode it
found nothing and every launch opened another window. Pages beat with their own id and
`launch.page_owner` lets one hold the app (claim to take over; goodbye or 75 s of silence frees
it); the others show a cover and skip the poll. A page showing "closed" never beats again, so
after an update it cannot win the app from the fresh window.

**23 Nov 2026 — tummy time (抬头).** A new type `tummy`, data `{"minutes": number|null}`: fixture
first, `store.py`, `docs/core.js` (`docs/sw.js` v11), describe "Tummy time 15 min" in all three.
Workbook sheet **Tummy** (after Growth) and Daily `tummy_min` (`rollup.tummy_minutes`, beside
`totals()`, which stays Core's shape). PC: More ▾ → Tummy time (minutes + 5–30 chips), the
Trends card *Tummy time per day* and a *Tummy min* column. iPhone: … → 抬头, `AppModel.logTummy`,
`DayStat.tummyMin`, a bar chart on Trends → Feeding. The PC exe must be rebuilt before a phone
logs one, as for `washed`.

**28 Nov 2026 — sun time (晒太阳)** is the same `tummy` type with `activity: "sun"` (enum
`activity` tummy|sun, null = tummy, the old entries; new writes are explicit). Describe "Sun time
20 min"; Tummy sheet `activity` column, Daily `sun_min`; the PC's More ▾ → Sun time and a
Tummy/Sun switch in the editor; the iPhone's … → 晒太阳 and a 抬头/晒太阳 picker; Trends shows
stacked tummy + sun bars per day. `docs/sw.js` v12.

**30 Nov 2026 — iCloud folder storage (iPhone, step 1 of the move off Microsoft).** The journal
can live in an iCloud Drive folder the user picks in the Files picker and shares with the
partner (friends will use the app with their own folder). `Sync/FolderStore.swift` keeps a
security-scoped bookmark (`bl.folder_bookmark`), lists `children/` and `events/<day>/` (iCloud
placeholders mapped to real names), and reads/writes through `NSFileCoordinator`.
`AppModel.storage` is `onedrive` | `folder` | `""` (`bl.storage`; existing installs migrate to
`onedrive` and keep working); `journal` is computed from the mirror or the folder journal;
the folder is re-read at launch, on becoming active, every minute and from the pill. A fresh
install shows `OnboardingView` (choose folder → found child, or `ChildForm` → `createChild`,
the PC's `write_child` shape). Settings → Storage switches either way during the transition.
Next: copy the OneDrive journal into the iCloud folder, point the PC (journal and Excel
output) at it through iCloud for Windows, then retire Graph/Auth.

**30 Nov 2026, later — iCloud only.** Both phones moved to the shared folder, the journal was
copied over and verified (`tools/move_journal.py`), and OneDrive was cleared (the old app folder
and the old `文档/Yisen File/Baby Log.xlsx` went to the Recycle Bin; OneDrive's own recycle bin
keeps them 30 days). The iPhone app lost its OneDrive mode: `Config.swift`, `Sync/Auth.swift`,
`Graph.swift` and `SyncEngine.swift` are deleted, `Journal` is folder-only, and
`Journal.retireMirror` (once, after a whole read that found the child) writes any of the child's
events the old mirror has and the folder lacks into the folder, then deletes the mirror and the
keychain sign-in. Reading is faster: `Journal/FolderCache.swift` keeps the index in Application
Support keyed by the folder's path (files are immutable, so a name read once is never read
again), `FolderStore.readMany` reads new local files 200 per coordination, `FolderWatcher` (an
`NSFilePresenter`, registered only while the app is in front) triggers a read 1.5 s after a
change, a read asked for during a read runs after it, and a minute with nothing new does not
re-resolve. The *Keep Downloaded* advice is on the first run, in Settings → Storage and as a
Today card (`bl.keep_downloaded_seen`) that returns when a read finds files of earlier days still
in iCloud (`AppModel.oldInCloud`). `tests/test_ios.py` checks no Microsoft sign-in is left.

**1 Dec 2026 — App Store groundwork and upload status.** Every target has a
`PrivacyInfo.xcprivacy` (no tracking, nothing collected; UserDefaults with reason CA92.1 on the
phone, 1C8F.1 — the app group — on the watch app and its complications), both Info.plists say
`ITSAppUsesNonExemptEncryption = false`, the weight-for-age chart carries `growth.disclaimer`
(PC and iPhone); `test_ios.test_app_store_declarations` holds all of it. The privacy policy and
help page (EN + 中文) for the App Store listing live in their own public repository,
`RollingShuttle/babylog-support` (Pages: `https://rollingshuttle.github.io/babylog-support/` and
`…/privacy`), so the listing never points at this repo and the child's details in it; update
that repo's `privacy.md` whenever what the app keeps or shares changes. On the wife's phone (the folder's
invited participant) iOS often held uploads back until the folder was opened in the Files app:
after every read the phone now checks its own events of the last two days with
`FolderStore.uploadState` (`ubiquitousItemIsUploaded`, `ubiquitousItemUploadingError`), the pill
says `storage.waitingUpload` and Settings shows `storage.uploadHint` and any iCloud error. No API
lets an app push iCloud to upload; this only makes the delay visible.

**6 Dec 2026 — Catch up logs the extras.** The strip has **Bottom washed** (applies to the next
diaper tap, then clears), **Tummy time · Sun time** with optional minutes, **Growth** (kg —
30 or more reads as grams — length, head; `Bulk.checkGrowth` is the plausibility rule) and a
**Note**. `static/bulk.js` reads `90-20` / `90剩20` (made − leftover, the phone's shape),
`w 洗`, `抬头 15` / `t 15`, `晒 20` / `s 20`, time ranges (`2200-0130 睡` is a sleep with an end;
a range on tummy/sun gives the minutes; on anything else it is refused), growth in any order
(`体重 5.2`, `5.2kg`, `5200g`, `10.4斤`, `身长`/`len`, `头围`/`head`/`hc`) and `0900 # text` as a
note of its own. Every form has a short English spelling and the legend, placeholder and
RUNNING.md lead with it (owner: typing `130 w` beats switching input methods): `w+`/`wd+` for
washed, `t 15`, `s 20`, `2200-130 z`, `wt 5.2 l 59.7 h 39.3`; the legend's descriptions are
`bulk.legend*` strings, so Chinese mode translates them and leaves the codes. Rows carry `end` (sleep only) and the bulk save sends it; the preview uses
`Core.describe` for every kind but the feed.

**6 Dec 2026 — spit-up (溢奶).** A new type `spitup`, data `{"ml": number|null}` — the estimated
amount, a guess, null when none was made — an entry of its own and never part of a feed (owner:
"不应该和喂奶在一起"); it is not taken off `bottle_ml`. Fixture first, `store.py`, `docs/core.js`
(`docs/sw.js` v13), describe "Spit-up ~10 ml" / "Spit-up" in all three. Workbook sheet
**Spit-up** (after Tummy) and Daily `spitups` + `spitup_ml` (`rollup.spitup_totals`). PC: More ▾ →
Spit-up (5–30 ml chips, ¼–1 oz in oz), a Catch up group, bulk `sp 10` / `溢奶 10` / bare `sp`,
the Trends card *Spit-up per day* and *Spit-ups* / *Spit-up* columns. iPhone: … → 溢奶,
`AppModel.logSpitup`, `DayStat.spitups`/`spitupMl`, a bar chart on Trends → Feeding. The PC exe
must be rebuilt before a phone logs one, as for `washed`.

**6 Dec 2026, later — the milk forecast.** The owner doubted the iPhone's "today ends near 615 ml"
at 09:23 (every day that week was 858–1097). The arithmetic was right; the rule was not:
`so far / mean share drunk by now` divided one step function by another, was further off than the
plain average and leapt ~32 ml every quarter hour. A backtest over the journal (59 days, 05:00–
22:00 every 15 min, read-only export) chose `so far + due + after` on curves with each feed spread
over the gap before it (SPEC.md, *The milk forecast*): mean error 71 ml vs 105, 876 ml for that
morning. `static/intake.js` (global `Intake`, loaded before app.js) is the PC's copy,
`AppModel.intakeForecast` the iPhone's, `tests/test_intake.py` holds a Python reference and the
synthetic `tests/fixtures/intake_cases.json`. The smoothed `after` is not shown on its own: it
reads lower than the chart's steps.

**6 Dec 2026, evening — Chinese mode, the leftovers.** The owner saw 溢奶 in English: that was
the iPhone's TestFlight build, which predates the type and prints the raw `spitup` (the new build
names it); the PC was already Chinese. A sweep of every PC screen in Chinese mode found other
English, now fixed: `I18n.make` also translates a list joined with ", " (a diaper's colour,
texture, washed — the Chinese joins with 、) or " + " (a paper row's "15 min + 20 ml formula"),
but only when every word has a translation, so a typed note with a comma stays as typed; new
entries `now.bottleWord`, `who.paper`, `bulk.saveAll`/`ctrlEnter`/`emptyPreview`/`onePerLine`/
`previewLive`, `catchup.minPlaceholder`; Reports' "Save writes … into Yisen File." is one text
again so its existing template matches. Checked by translating all 665 texts the screens show in
English mode with the old and new translator: 30 changed, every one English → Chinese. The print
and saved day sheets (`rollup.day_sheet_html`) are still English throughout.

**8 Dec 2026 — the stall on opening.** The owner saw the PC app hang a few seconds on opening.
Measured: the exe answers in ~1.7 s (0.34 s unpacking, 0.67 s imports — openpyxl 0.37, Flask
0.21), the page boots in ~0.2 s, but every start re-read the whole journal because the index was
in memory only — 0.5 s warm, 5.4 s for 2,121 files Windows no longer had cached, under the lock
the page's first requests wait on, and ~35 more files a day. `store.Journal(cache_path=...)` now
keeps the index in `data/journal-index.json` (the app passes it; `store.py` and `paper.py` still
write nothing): 0.05 s and no file opened on a start with nothing new. `launch.py` imports `app`
on first use (`_app()`), so the second copy a Desktop click starts while the app sits in the tray
only asks for the window: `import launch` 0.08 s instead of 0.67.

**14 Dec 2026 — the laptop.** The owner wants the PC app on a Windows laptop too, running on its
own against the shared iCloud folder (owner's choice over opening the PC's app across the home
network). `install.bat` → `tools/install.py` does it in one go after Python, Git and iCloud for
Windows are installed by hand (RUNNING.md, Part 5): config.yaml first (so a missing folder stops
before the library download), libraries, the build when stale, icons, open. `setup_machine.py`
now finds `iCloudDrive/app data/baby-log` (or a folder within three levels), but only once it has
`events/` and a child's file in `children/` — iCloud lists folders before files, and a half-synced
set-up would offer a rival child. A brand-new empty journal is passed as the path argument. A
journal that has a child gets its own workbook in `<Documents>/Baby Log` (one writer per file
in iCloud, owner's choice); the shared `Yisen File` is only for a brand-new journal or
`--shared-workbook`. Deciding by "is Baby Log.xlsx there yet" was a race the review caught.
Setup writes nothing into the journal. **Each computer has its own `device`**
(`config.yaml`, `pc-<4hex>`; the first PC's config has none and stays `pc`): with both signing
`pc`, the PC page's `movedElsewhere` took the laptop's newer revision for its own and saved over
it. `/api/config` serves it, `whose()` says "another computer". The journal is pinned with
`attrib +P <journal>` + `attrib +P /S /D <journal>\*` (`/S /D <journal>` alone pins only folders
of that name under the parent). `make_shortcut.py` and the Documents lookup ask the
shell (`SHGetFolderPathW`), because OneDrive's folder backup moves both on many laptops.
Rehearsed on this PC in a sandbox (fake `USERPROFILE`, a copy of the journal, a placeholder
workbook): the install built the exe, which served all 2,175 files headless and wrote its
workbook to the sandbox's Documents, leaving the shared one alone. Reviewed by a six-agent
workflow (three finders, a skeptic each); its confirmed findings are the fixes above.

**25 Dec 2026 — its own taskbar button.** Windows groups Edge `--app` windows by
`MSEdge.<host>_<path>.<profile folder name>.Default`; the port is not in it, so this app and the
whiskey apps, all at 127.0.0.1 with a profile folder called `window`, shared one button.
`launch.PROFILE_NAME = "BabyLog"` (ASCII, at most twelve characters, no other app's: the whiskey
book is `TastingBook`, the monitor `WhiskeyMon`), so the folder is `%LOCALAPPDATA%\BabyLog\BabyLog`;
`carry_profile` renames the old `window` folder on the first start (it holds the window's place
and the page's `localStorage` — language, Bulk entry draft, last diaper), uses it as it stands if
Edge still holds it, and never deletes it. `profile_path()` has no side effects. The running log of
these Edge-window changes is `E:\Claude Code\work-time-keeping\EDGE-WINDOW-CHANGES.md`.

**25 Dec 2026, later — the age in days.** Every age in weeks or months also shows the whole days,
from two weeks on: "3 months (95 days)" under the name, "2 mo 28 d (89 days)" on the Growth
screen and its chart (owner's request; Chinese 3个月（95天）). One template `age.withDays`
"{age} ({n} days)" → "{age}（{n}天）", so the PC's translator handles the age inside it, alone and
in the dotted "Latest weight · {date} · {age}". `Growth.ageDays` (growth.js, new; Growth.swift
already had it) is the count, calendar days as `ageMonths` uses; `Core.ageText` is unchanged
(docs/ stays frozen) — app.js's `withDays` adds the days. The iPhone's header now counts its days
with `Growth.ageDays` too, not seconds / 86400.

**27 Dec 2026 — sleep on the iPhone, sleep per day.** No new field: a sleep is SPEC's
`{where, timer}` with `end`, and running is `end == nil && timer` (`Record.isRunning`, Core's
rule). iPhone: a sleep row on Today's Now panel — **Start sleep** (one tap, `AppModel.startSleep`,
undoable) and, while one runs (any device's), its clock and **End sleep** (`endSleep`, which
ignores a tap within 3 s of the start: the End button takes the Start button's place, so a
double tap would end it at once); … → Sleep opens the sheet with a **Timer** / **Start – end**
switch (`logSleep(start:end:place:)`, end nil = running; `write(setsEnd:)` says the end
outright). `DayStat.sleeps`/`sleepMin` follow `Core.totals` — whole span on the start day, a
sleep with no end to now — so the phone, the PC's Sleep column and the workbook agree; Trends →
Feeding has *Sleep per day* and the day table a sleep line. PC: More ▾ → *Sleep, start–end*
(the editor for a new sleep), and the Trends card *Sleep per day* (`sleepChart`). Hours are
`amount.hours` "{n} hr": i18n.js skips a template with fewer than two Latin letters, so
"{h} h" never matched. The PC's "New sleep" / "New pump" / "New note" titles were English in
Chinese mode; the lower-case type words are now in strings.json (`type.*Lower`).

**29 Dec 2026 — the PC's sleep tile.** The owner looked at the PC for the sleep Mom had just
started on her phone and saw nothing: the file arrived ~20 s later (the app read it within its
30 s poll), but the PC only showed a sleep while one ran, as a card, so there was no telling.
The Now panel now has a third tile, `sleepTile(now)` in app.js, beside Last feed / Last diaper:
the running sleep of any device (live clock, *Sleeping since*, **End sleep** → `stopNowFor`), or
**Awake** with the time since `Core.lastOf(state.events, "sleep")` ended and **Start sleep**
(`sleepButton`); a div, since it holds a button; it opens that sleep's editor and carries the
six-hour stale warning. Running cards are for feeds only now. The same screenshot showed English
in Chinese mode, fixed: `i18n.js` takes a one-letter template when every placeholder is a whole
number (`WHOLE` = m h d w, `(\d+)`), so "45 m" → 45分 and "Sleep 38 m" → 睡了 38分; the singular
ages (`age.monthsWeek` "{m} months {w} week" etc.); `now.sleepsWord` for the totals' "3 sleeps".

**30 Dec 2026 — the reopened app ran from the old copy's folder.** Twice (29 and 30 Dec) Update
now rebuilt the exe correctly and the window still showed the old page. The app starts the
updater, which inherits PyInstaller's notes to the app's onefile child (`_PYI_ARCHIVE_FILE`,
`_PYI_APPLICATION_HOME_DIR`); `taskkill /F` leaves the old copy's `_MEI…` folder behind; the
reopened exe finds `_PYI_ARCHIVE_FILE` naming its own path, takes itself for that child, skips
unpacking and runs from the old folder — new Python from its own archive, old `static/`. Shown by
the running process's DLLs (all from the 08:11 folder) and by a probe exe in a sandbox.
`bundle.fresh_env()` drops `_PYI_*`: `app._spawn_updater` passes it, and `update.main` clears
them from its own environment first (an app built earlier still passes them on). I first blamed a
build reading the code mid-edit; `bundle.mark_built` (the exe dated by its build's start) came of
that and stays, as the gap is real if narrow. Check the exe's contents
(`PyInstaller.archive.readers.CArchiveReader`) before concluding a build is stale.

**30 Dec 2026, later — sleep in the 24-hour rhythm.** The owner wanted a sleep trend that can be
shown or not, and chose the rhythm over a switch on *Sleep per day*. A sleep is a thin indigo bar
where its hours fell (not Core.totals' start-day rule): split at midnight, one with no end runs to
now. PC: `sleepSpans(days, now)` in app.js, a lane between the feed bars and the dots (rows grow
40 → 48 px), **Show sleep** beside the title (`localStorage["bl.pc.rhythm_sleep"]`, on unless
"0"), a bar opens its sleep; `test_app.TestRhythmSleepSpans` runs the function out of app.js
under Node. iPhone: `DayStat.sleepSpans`, a **Sleep** choice in the rhythm switch (BarMark
xStart/xEnd under the dots; *All* includes it), the choice kept in `@AppStorage("bl.rhythm_kind")`.

**30 Dec 2026, later — the feeding predictions re-checked.** The owner asked whether the next-feed
guess and the milk forecast hold up, allowing for shifts of pattern that last days. Replayed over
the journal (scripts in the session scratchpad, read-only): the Now panel's "next around" was off
by 59 min on average and getting worse as the nights lengthened (81 in late December), because
the last five gaps mix night into day. `rollup.feed_gap_ms` — the median gap after feeds within
±2 h of the last one's clock time over 7 days, the old rule under three — is off by 47 (63),
better in 13 of 14 weeks; `/api/now` uses it, `Core.usualGapMs` stays as the frozen web app's.
The milk forecast was sound (66 ml off, no lean, 3–6 past days alike); only the iPhone's 14-day
view looked back 13 days, so it now passes the last 7 days as the PC does.
