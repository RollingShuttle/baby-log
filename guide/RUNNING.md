# Running it — the PC app and the phone app

Written for someone who does not want to think about the technical details. `SETUP.md` covers the
one-time setup; this covers everything after that.

> **Since 30 Nov 2026 everything lives in one shared iCloud Drive folder** (`app data/baby-log`):
> the iPhone app reads and writes it directly, the PC reaches it through iCloud for Windows, and
> there is no Microsoft account, sign-in or OneDrive any more (the OneDrive copy was moved over
> byte for byte, then cleared). **On every phone, set that folder to Keep Downloaded**: in the
> Files app press and hold it → *Keep Downloaded* (iOS 18 and later). On the PC it is
> *Always keep on this device* (right-click in File Explorer). Without it iCloud may move files
> off the device to save space, and new entries wait for a download. The app reminds you with a
> card on Today. Where this guide still talks about the phone's sign-in, sync pill or OneDrive,
> it describes the old web app (`docs/`, frozen) — the iPhone app works as described in
> `guide/MAC.md`.

---

## The idea in one picture

There are two halves and they never talk to each other directly.

```
   THE IPHONES                       ONEDRIVE                        YOUR PC
   ───────────                       ────────                        ───────
   a web app on each          <──>   one shared folder        <──>   the app you run
   home screen, labelled             Apps\Baby Log                   on your own machine
   Dad and Mom
                                     one small file per              reads that folder,
   log feeds, diapers,               feed, diaper, sleep…            writes Baby Log.xlsx
   sleeps, weights, notes;           never edited, only              and the day sheets
   works with no signal              added to                        into Yisen File
```

Every entry is one small file. A correction is a *new* file that says "revision 2 of that
entry"; a deletion is a new file that says "deleted". Nothing is ever overwritten, which is why
two phones and a PC can all write at once and never damage each other's work, and why anything
deleted can be brought back.

The phones reach the folder through iCloud Drive, shared between the two Apple accounts. The PC
reaches it through iCloud for Windows, the same way it reaches any other file. Neither half
needs the other to be running. (The picture above shows the original OneDrive design; the
shape is the same with iCloud in the middle.)

---

## Part 1 — The PC app

### Starting it

**Double-click the Baby Log icon** on the Desktop or in the Start menu. It opens in its own
window — no address bar, no tabs, and no black console window behind it.

- **Closing the window does not stop it.** The app keeps running in the notification area (the
  arrow at the right-hand end of the taskbar, next to the clock), so the next window opens at
  once and the phones' entries keep being turned into `Baby Log.xlsx` meanwhile. To bring the
  window back, double-click the Desktop icon again, or double-click the small icon by the clock.
- **To actually quit**, right-click that small icon → **Quit**.
- Baby Log runs once, like any program. Double-clicking the icon again does not open a second
  copy or a second window; it brings the existing window to the front (in English or Chinese).
- The window has its own button on the taskbar with the Baby Log icon, apart from the whiskey
  apps' windows (since 25 Dec 2026; they used to share one button). If the old shared button was
  pinned, unpin it and pin the new one.
  If the app is opened anywhere else as well — a browser tab at `http://127.0.0.1:8766`, an old
  window — only one page works: the others are covered with *Baby Log is open in another
  window* (宝宝日志已经在另一个窗口打开) and stop refreshing. **Use this window** (改用这个窗口)
  moves the app to that page, and the other one is covered instead. When the working window is
  closed, a covered one takes over by itself within a few seconds.
  A window left showing *The app has been closed* (after an update or Quit) is closed by
  itself the next time Baby Log starts.
- If it fails to start it says so: a message box, and the same text in `error.log` in the
  project folder.

If you ever want a plain console and an address you open in a browser yourself, run
`python launch.py --no-window`, or `python app.py`, in the project folder. The address is
`http://127.0.0.1:8766` — "this computer, door 8766"; nothing outside the PC can reach it.
The whiskey app has door 8765; both can run at the same time.

### What the screens do

The top bar shows Yisen's name and age, a pill like `212 entries · newest 19:04` (how much is
in the journal and when the last file arrived — from either phone or this PC), and this PC's
label. The **Settings** tab carries a small number while anything is under Needs check.

| Screen | What it is for |
|---|---|
| **Today** | The entry screen. At the top, the *Now* panel: **Last feed** and **Last diaper** tiles with "45 m ago", and a third tile for sleep: while a sleep runs — started here or on either phone — **Sleeping…** with a live clock, *Sleeping since 12:13 · Mom* and **End sleep**; otherwise **Awake** with the time since the last sleep ended, that sleep (*10:15–11:16 · Sleep 1 h 1 m*) and **Start sleep**. Clicking the tile opens that sleep to change its start, end or where. Then the usual gap ("Usually every 2 h 40 m · next around 14:20"): the gap that usually follows a feed at this time of day over the past week — longer after the late-evening feed, shorter by day — so the guess follows his nights as they lengthen, and today's totals against the pediatrician's targets when you have set them. Below it the day sheet in the hospital's layout — **Feeding** on the left, **Diapers** on the right, **Other** underneath for sleeps, pumps, weights, tummy time, sun time, spit-ups, health and notes — with **‹ prev** / **next ›** to walk through the days. Then the log buttons: **Feed**, **Wet** / **Dirty** / **Both**, **Sleep**, **Pump**, **Weight**, **More ▾** (Sleep, start–end, Tummy time, Sun time, Spit-up, Health, Note), and **Catch up** for a paper slip. |
| **Trends** | **Milk through the day** draws each of the last 7 days' bottles adding up hour by hour (today in blue, a dashed line at the time now) and says under it: *Today so far*, *Due since the last feed at 07:30, at the usual pace* (the milk the last days drank in that stretch, at most one bottle — he is usually just due a feed, not having a small day), and in bold *Today should end near …*: today so far, plus that, plus what the last days drank after this time of day. Then **Average day …** for comparison. Above the table, **Sleep per day**: a bar for each of the last 14 days with the hours on top
(*13.5 hr* · *13.5小时*); a sleep counts whole on the day it began, so a night from 21:00 to 06:00
is nine hours on the first day, and a running one counts up to now — the same numbers as the
table's Sleep column and the workbook's Daily `sleep_min`. The iPhone's Trends → Feeding has the
same chart, and the day's sleeps under each row of its day table. Then **Tummy time & sun per day**: a bar for each of the last 14 days, tummy time at the bottom in teal and sun time stacked on it in gold (the legend under the chart says which is which), with the day's total in minutes on top. Then **Spit-up per day**: the estimated ml of each day's spit-ups, the amount on top (`2×` when two were logged with no amount). **Last 14 days**: one row per day with feeds, bottle, breast minutes, wet, dirty, sleeps, pumps, tummy minutes, sun minutes, spit-ups and their estimated amount; a number under its target is marked. Clicking a row opens that day on Today. Below it the **24-hour rhythm** chart, **Last 7 days** or **Last 14 days** (the switch beside its title; this PC remembers the choice), the oldest day at the top and today at the bottom: feeds as bars by start time (longer bar, longer breast feed), sleep as a thin indigo bar under them from falling asleep to waking (a night's sleep runs to the end of its row and goes on at the start of the next; one still going is paler and ends at now; click a bar to open that sleep), wet and dirty as dots, the night hours shaded, and a dashed line at the time now down every row, so what usually comes next is just to its right. **Show sleep** beside the title takes the sleep bars away or brings them back; this PC remembers it. The iPhone's rhythm (Trends → Feeding) has the same order and line and follows the 7/14-day switch at the top of that page; its switch above the chart picks **Feed**, **Wet**, **Dirty**, **Sleep** (the same bars) or **All**, and the phone remembers the choice. |
| **Growth** | **Weight for age** on top: the child's weights on China's growth curves (see *The weight-for-age chart* below). Under it every weight, length and head measurement, with the change from birth weight and since the last one, the age (months and days, and the days alone beside them: *2 mo 28 d (89 days)* · *2个月28天（89天）*), and each weight's percentile and rating. The age under the child's name at the top of every screen shows the days the same way from two weeks on (*3 months (95 days)* · *3个月（95天）*), and so do the iPhone's header and its weight-for-age chart. **Add weight** at the top right. Birth weight and sex come from Settings → Child. |
| **Health** | Medicines and temperatures. Each medicine shows *last given 5 h ago*, which is the question you actually have at 2 a.m. Vitamin D is a medicine named `Vitamin D`. |
| **Reports** | **Print day sheet** for a chosen day, **Save day sheet** (writes it into the output folder — Yisen File on the PC), **Print daily totals** for a date range, and **Rebuild Baby Log.xlsx**. It also shows where the journal and the output folder are. |
| **Settings** | This PC's label, units (ml or oz), **Bottle made in** (ml or oz, for the Made amount only), the −/+ step, the quick amounts (a range, the last ten feeds, or your own list), night hours; Yisen's record (name, born, time of birth, birth weight, and the targets the pediatrician gave you); **Needs check**; **Deleted**. |

### Logging on the PC

- **Wet**, **Dirty** or **Both** is one click: the diaper is saved at the current time and a
  small notice appears for six seconds — `Wet + dirty · 03:12` with **Undo** and **Edit**. Undo
  removes it (it goes to Deleted, so even that is recoverable); Edit opens it to add colour,
  texture, rash and so on. Click the same button again inside two minutes and instead of a
  second diaper the first one opens with the line *Same as the 03:12 one? Save adds to it ·
  Log another adds a new one* — because it usually is the same diaper.
- **Feed** opens the feed editor: a bottle, nothing else (breast feeding was taken out on
  27 Sep 2026; the paper rows that had breast minutes still show them as a grey line). Tap an
  amount chip or type one, pick the formula, Save. The chips are **Same as last · 70 ml** and then
  the range — **50 · 60 · 70 · 80 · 90 · 100** to begin with — and the small **range** control
  right beside them (from / to / step) moves the whole row up the week his feeds grow; it is saved
  the moment you change it, on that device. **Another portion** adds a second bottle; **Made** /
  **leftover** — fill in those two and the amount fills itself in. If the formula machine or the
  ready-to-feed bottle counts in ounces, set Settings → **Bottle made in** to **oz**: Made is then
  typed in oz (−/+ steps half an ounce; 4 oz is kept as 118 ml), while **leftover** and the amount
  drunk stay in ml, as the bottle's scale reads. The day sheet then shows *4 oz / 40 ml*. If an
  amount is more than twice his biggest recent feed, Save asks once — **Save anyway** — in case a
  zero slipped in.
- **The formula is remembered.** Under each portion are chips for the formulas you have used,
  newest first (**Similac** and **Enfamil** until you have logged one), with the last one already
  chosen — so a feed is two taps, and switching to plan B is one more. **Other…** takes a new
  name, which becomes the first chip from then on. The name goes into the entry and into the
  `formula` column of `Baby Log.xlsx`.
- **Sleep** starts a sleep clock at once (with the same Undo / Edit notice); the button then
  reads **Sleeping…** and opens it so you can **Stop now**. The sleep tile on the Now panel does
  the same with **Start sleep** and **End sleep**, and shows a sleep either phone started within
  half a minute of its file arriving through iCloud. A sleep nobody stopped is *not*
  stopped for you: after six hours the tile says *forgot to stop it?* with **Set end time**.
  A sleep that is already over goes in through **More ▾ → Sleep, start–end** (睡觉（填起止时间）):
  **Start** and **End**, and a blank End keeps it running. The iPhone does the same: **Start
  sleep · 开始睡觉** on Today, **End sleep · 结束睡觉** when he wakes, or *… → Sleep* with
  **Start – end** for one typed in afterwards. A sleep timer started on either is stopped on
  either.
- **Weight**, **Pump**, **More ▾ → Health / Note** open the plain editor for that type.
- **More ▾ → Tummy time** (抬头) logs tummy time: **Start** is when it happened, **Minutes** how
  long — type it or tap **5 min · 10 min · 15 min · 20 min · 30 min**. **More ▾ → Sun time**
  (晒太阳) logs sun time the same way, in the same editor: the switch at its top, **Tummy time** |
  **Sun time**, says which one it is, so a sun entry typed as tummy time is put right with one
  tap. Both show under **Other** on the day sheet, named by what they are; Trends draws
  **Tummy time & sun per day** (each day's entries added up, last 14 days, sun stacked on tummy)
  and has **Tummy min** and **Sun min** columns, and `Baby Log.xlsx` has a **Tummy** sheet (its
  `activity` column says `tummy` or `sun`) and `tummy_min` and `sun_min` columns on **Daily**.
  Every tummy-time entry from before sun time existed counts as tummy time.
- **More ▾ → Spit-up** (溢奶) logs a spit-up as an entry of its own, never inside a feed: **Start**
  is when it happened, **Estimated amount** a guess — tap **5 ml · 10 ml · 15 ml · 20 ml · 30 ml**
  or type it, or leave it empty (it is still a spit-up). A teaspoon is about 5 ml, a tablespoon
  about 15 ml. The amount is not taken off the feed: the bottle total stays what he drank.
  Spit-ups show under **Other** (`Spit-up ~10 ml`), on Trends, and in `Baby Log.xlsx` on their
  own **Spit-up** sheet and as `spitups` / `spitup_ml` on **Daily**.
- **Catch up** (beside the log buttons) is for the paper slips written when no phone was to hand.
  Pick the date, then work down the slip: type a time, tap an amount (a feed) or **Wet · Dirty ·
  Both** (a diaper; tick **Bottom washed** first if it was) — each tap saves that entry straight
  away and lists it underneath, and only the time clears, ready for the next line. The same strip
  logs **Tummy time · Sun time** (with the minutes, or none), **Spit-up** (the estimated amount,
  or none — **Add**), **Growth** (weight in kg, length, head) and a **Note**. The date stays until you change it. Every entry
  saved this way is an ordinary entry: tap it in the list to correct it.
- **Bulk entry · 批量录入** (the panel under Catch up) is for a whole backlog — weeks of slips,
  twenty lines a day. Type one entry per line in shorthand and watch the preview on the right
  fill in; **Save all** (or Ctrl+Enter) writes them in one go, skipping any line that duplicates
  an entry already on file (same kind, same minute). Everything has a short English
  form — the quickest to type, with no Chinese input method — and the Chinese words in brackets
  work as well. The shorthand:

  ```
  11/02              a date line (also 11-02, 2026-11-02, 11月2日, or just 2日)
  130 70             01:30, a 70 ml feed — the formula is the last one used
  245 w              wet            (also "wet", 尿)
  410 d              dirty          (also "dirty", "p", 屎, 便)
  505 wd             wet + dirty    (also "both", 尿屎)
  630 80 enfamil     a feed with the formula named; it then carries to the lines below
  700 90-20          a bottle of 90 made, 20 left: 70 drunk (also 90剩20, 冲90剩20)
  800 70 # spat up   anything after # is the note
  815 wd+            a diaper with the bottom washed (also wd wash, wd 洗, wd 洗屁股)
  1000 t 15          tummy time, 15 min (also tummy 15, 抬头 15); 1000-1015 t gives the minutes
  1100 s 20          sun time, 20 min (also sun 20, 晒 20, 晒太阳 20)
  1015 sp 10         a spit-up of about 10 ml, an entry of its own (also spit 10, 溢奶 10,
                     吐奶 10; sp alone when no amount was guessed)
  2200-130 z         a sleep, ending the next day here (also sleep, nap, 睡)
  900 wt 5.2 l 59.7 h 39.3   growth, any of the three (also 5.2kg, 5200g, 59.7cm, hc,
                             体重, 10.4斤, 身长, 头围)
  930 # shots        a time and only a note is a note of its own
  ```

  Times take 130, 0130, 1:30, 13:30, "1:30 pm", 凌晨1:30, 下午1:30. A line it cannot read turns
  red with the reason and nothing is saved until it is fixed. What you have typed stays in the
  box if the window is closed, until it is saved.

---

## Part 2 — The phone app

### Logging on the phone

The tabs are **Now · Day · Trends · Settings**. The log buttons on Now are **Feed**,
**Wet · Dirty · Both**, then **Sleep · Pump · Weight · More**; health and notes are under **More**.

- **Now** is the whole point: since the last feed and the last diaper, any running feed or
  sleep with its clock, the next-feed guess, today's counts, and the last ten entries. The one-tap
  diaper buttons and **Feed** are right there.
- **Diapers are one tap**, exactly as on the PC: a six-second `Wet · 03:12 · Undo · Edit` toast
  above the tab bar, and the same two-minute "same diaper?" check.
- **Feeds are the same two taps as on the PC**: an amount chip, the formula chip (the last one is
  already chosen), Save; the **range** control beside the chips moves the amounts up as he grows.
  **Catch up** is under **More** for entering a paper slip line by line.
- **Sync shows its work.** Tap the pill at the top to sync right now: it reads *Syncing… sending
  2 of 5*, then *Syncing… checking 4 days*, *Syncing… reading 12 new*, and for a few seconds
  afterwards *Synced · 5 sent · 12 new* (or *Synced · nothing new*), so you can see it was pressed
  and when it is done. The phone also syncs by itself every 45 seconds while it is open. If the
  other phone changed an entry you have open, the screen says *Updated from Mom's phone* and shows
  the new state before it lets you act — one of you can never silently undo the other.
- **Night mode** turns on by itself between 21:00 and 07:00 (Settings changes the hours) and
  the moon button forces it on or off until the next boundary. It is dim red on black, and Delete
  is a plain outlined word, never an icon, so a half-asleep thumb cannot hit it by accident.
- The phone shows the last **120 days**; the PC shows everything. Older entries are still in
  OneDrive and in `Baby Log.xlsx`; the phone simply stops carrying them around.
- **Signed out never blocks logging; entries queue and upload after the next sign-in.** Every
  entry is saved on the phone before the app says Saved. The pill at the top says what is going
  on: `Synced 1 min ago` · `Syncing…` · `Offline · 2 waiting` · `Signed out · 3 waiting · tap to
  sign in` · `Signed out · showing data from 14:02` (nothing waiting, just not refreshed). It
  turns amber when something has waited more than a day, which usually means nobody has tapped
  it — tap it.
- **Drafts.** iOS closes a home-screen app whenever it feels like it. If that happens with an
  editor open, the app reopens it with everything you had typed and a *Draft restored* line.

### Settings on the phone

Your label, units, step and quick amounts, night hours; Yisen's record (the phone can change it
but not create it — that is the PC's job); **Sign in** / **Sign out** with *Signed in as …*; the
sync details (last sync, how many entries are waiting, **Sync now** — which re-reads every day
folder of the last 120 days, the thing to press if an entry from the PC seems missing —
*Changed on two devices*, which lists entries both a phone and the PC changed at once so you can
look at the one that won, anything OneDrive refused with **Retry** /
**Discard**, storage used); **Deleted**; **Needs check (n)**.

**Swiping a row.** On the phone, any entry in the Now list, the Day sheet's Other section or
Needs check slides sideways: drag it **left** to reveal **Delete** (no question asked — the
toast offers **Undo** for six seconds, and Settings → Deleted has Restore after that). A row still
carrying a `Check:` question from the paper sheet also slides **right** to reveal **Looks
right**, which keeps the entry as read and drops the question, so it leaves Needs check without
opening anything. Tapping a row still opens its editor.

---

## Part 3 — Changing or deleting an entry

The rule you asked for: **every entry can be changed or deleted from every device, and it is
obvious how.** Anything that shows an entry opens it.

**On the PC**, click any of these and the entry opens in its editor: the **Last feed** / **Last
diaper** tiles, the sleep tile (the running sleep, or the last one), a running feed card, any cell of the day sheet (feeding or diapers side,
the By column, the note), any row under **Other**, a row in **Growth** or **Health**, a bar or dot
in the rhythm chart, a row under Settings → **Needs check** or **Deleted**, and **Edit** on the
notice that follows a one-click diaper.

**On the phone**, tap any of these: the since-last tiles, a running card, an entry in Now's
recent list, any cell of the Day sheet, any row of its Other section, the Deleted and Needs check
lists in Settings, and **Edit** on the toast.

**The editor** is the same on both, one dialog for every type. Every field is there and can be
changed: **Start** (a date-and-time box, plus `−5 · −15 · −30 min` chips that shift it, with the
result shown beside them — for "he actually started fifteen minutes ago"), **End** where it
applies, **Who** (chips for every label the journal has seen, plus **Other…**), the type's own
fields, the note, and **Change type…** (a feed logged as a diaper by mistake becomes a diaper,
keeping its time, note and who). The PC's editor also shows the entry's **History** — every
revision, when, and by whom.

**Save** writes a new revision. Save refuses a few things and says so in the dialog rather than
in a pop-up: a start before Yisen was born, a start more than ten minutes in the future, an end
before its start, made less than leftover.

**Delete** is at the foot of the editor for an existing entry. It asks once, in the dialog —
`Delete feed 02:10?` with **Keep** / **Delete** — then shows `Deleted · Undo` for six seconds.
Undo puts it straight back.

**Deleted** (Settings, on both) lists everything that has ever been deleted, newest first, with
who deleted it and why (an Undo says `undo`; merging two running feeds says `merged into …`),
and a **Restore** button. Restore brings the entry back exactly as it last was. Nothing is ever
really gone.

**Needs check** (Settings, on both; the count sits on the PC's Settings tab) is the eight
readings from the hospital sheet that were hard to make out on the photo — an amount written
over another number, a `>=10 ml`, a time that might be 15:00. Each carries a note beginning
`Check:` saying what was unclear. Open it, put the right value in, delete the `Check:` part of
the note, Save, and it drops off the list. When the list is empty the count disappears.

A change made on one phone reaches the other as soon as iCloud has carried the file (the app
notices within seconds while it is open, and reads the folder every minute anyway), and the PC
on iCloud for Windows' next sync (`Baby Log.xlsx` follows a minute or so later).

---

## Part 4 — Where the data goes

- **The journal** → the shared iCloud Drive folder, on the PC `C:\Users\<you>\iCloudDrive\app data\baby-log\`
  (through iCloud for Windows; until 30 Nov 2026 it was `OneDrive\Apps\Baby Log\`, copied over
  byte for byte by `tools/move_journal.py` and then cleared). One small file per entry, under
  `events\<date>\` (the date is the day the file was *written*, not the day of the entry, so
  a correction to last week lands in today's folder — that is deliberate) and `children\`.
  Never edited, only added to. Leave it alone; there is nothing in it to read by hand.
- **The readable spreadsheet** → `…\iCloudDrive\app data\baby-log\Yisen File\Baby Log.xlsx` (inside the
  shared folder, so a phone can open it in the Files app), rebuilt
  from the journal by the PC: sheets **Feeds**, **Diapers**, **Sleep**, **Pumping**, **Growth**,
  **Tummy**, **Spit-up**, **Health**, **Notes**, **Daily** (one row per day, every day from the first entry to today)
  and **About**. The PC rebuilds it when it starts, twenty seconds after anything you change on
  the PC, and within a minute of a phone's entries arriving through iCloud.

  **Do not type into `Baby Log.xlsx`.** It is regenerated whole, and your typing would be lost
  the next time. Correct entries in the app instead. The last thirty versions are kept in
  `data\backups\` in the project folder. If the file is open in Excel the rebuild waits and says
  so in the log; close Excel and it catches up.
- **Day sheets** → `Yisen File\Day sheets\<date>.html` when you press **Save day sheet**: a
  printable copy of one day in the hospital's layout. Open it in any browser, from any device
  that can see the folder. (A laptop saves its day sheets beside its own workbook, on the
  laptop — Part 5.)
- **Settings** → `data\settings.json` in the project folder (the PC's label, units and so on).
  The phones keep theirs on the phone. Beside it, `data\journal-index.json` is the app's memory
  of the journal, so it opens without reading every file again; deleting it loses nothing — the
  next start reads the folder once and writes it anew.

### Printing a day sheet

Reports → pick the day → **Print day sheet**. It opens in a new window laid out for Letter
paper, black on white, feeding on the left and diapers on the right with a totals line at the
foot (`8 feeds · 135 ml bottle · 57 min breast · 6 wet · 4 dirty`, with the targets beside the
counts when set). Print it from that window. **Print daily totals** does the same for a date
range — one row per day — which is the thing to take to the pediatrician.

---

### Sync now on the PC

The PC has no sign-in of its own: iCloud for Windows downloads what the phones write, and
Baby Log reads that folder every minute. **Sync now**, beside the entries pill at the top
right, reads it at once and says *Synced · N new* or *Synced · nothing new*. If a phone's entry
is still missing, iCloud for Windows has not downloaded it yet: open iCloud for Windows from
the taskbar to see whether iCloud Drive is syncing, and keep the `baby-log` folder on
*Always keep on this device*.

### The weight-for-age chart

Growth (PC) and the top of Trends (iPhone) draw the child's weights on the curves of China's
national standard **WS/T 423—2022 *7岁以下儿童生长标准*** (National Health Commission, in force
since 1 March 2023; its data are 83,628 healthy children measured in 2015 in nine cities,
Shanghai and Guangzhou among them). The grey lines are the 3rd, 10th, 25th, 50th (bold), 75th,
90th and 97th percentiles for the child's sex; the shaded band is the middle half. The switch
above the chart picks *0–6 months*, *0–12 months*, *0–24 months* or *0–7 years*; it starts on
the smallest that holds the latest weight.

The line above the chart reads the latest weight, e.g. *5.60 kg · percentile 54*, with the
standard's own rating: **Upper** (≥P97), **Above average** (P75–P97), **Average** (P25–P75),
**Below average** (P3–P25), **Lower** (<P3). Anything from P3 to P97 is in the normal range; a
weight outside it says *worth showing the doctor*. The percentile comes from the standard's SD
table, in between its monthly rows by straight lines, and drops its decimals (54.9 reads 54) so
the number never sits in a different band from the rating. Other calculators that use the older
2009 reference may show a few points more. Without the child's sex (Settings → Child) there is
no chart, and the standard stops at 6 years 9 months.

The numbers live in `static/growth_wfa.json` (the iPhone carries the same file);
`tools/growth_standard.py` rebuilds it from the text of the official PDF if it is ever revised.

### Language and updates on the PC

Settings → **This app**: **Language** is *简体中文* (the default) or *English*; the page reloads in
that language. The choice is kept by the app itself (in its settings, beside the journal
settings), so every window, a browser tab and the app after an update or a reinstall all open
in it. Anything not yet in the string table stays in English.

The same card checks GitHub each time Settings is first opened and says *Up to date* or
*N update(s) available*, or *This app is older than the code on this PC* when the code was
changed on this PC itself after the app was built. **Update now** opens a small window that downloads the new code and
rebuilds the app; Baby Log closes and opens again by itself in about a minute. Nothing is
lost: every saved entry is already a file. (`update.bat` still does the same by hand.)

## Part 5 — A second computer (the laptop)

The app is not tied to one machine. A Windows laptop runs the same app against the same shared
iCloud folder, the way the phones do: whatever is logged on the laptop shows up on the PC and the
phones within a minute or so, and the other way round. It works on its own — the PC may be off,
and the laptop may be away from home, as long as it is online.

On the laptop, once:

1. **Python and Git.** In PowerShell:

   ```
   winget install -e --id Python.Python.3.12
   winget install -e --id Git.Git
   ```

   (or from https://www.python.org/downloads/ — tick *Add python.exe to PATH* — and
   https://git-scm.com). Close PowerShell afterwards so the next window finds them.
2. **iCloud for Windows** from the Microsoft Store. Sign in with the Apple ID that holds the
   `baby-log` folder and turn on **iCloud Drive**. When File Explorer shows
   `iCloud Drive\app data\baby-log` with a file inside its `children` folder, it is ready.
   Until then `install.bat` stops and says the folder is not on this computer yet — wait a few
   minutes and run it again.
3. **The app.** In a new PowerShell window:

   ```
   git clone https://github.com/RollingShuttle/baby-log.git "$env:USERPROFILE\baby-log"
   & "$env:USERPROFILE\baby-log\install.bat"
   ```

   `install.bat` does the rest and says what it is doing in five steps: it finds the shared
   folder and writes this laptop's `config.yaml`, installs the libraries, builds `Baby Log.exe`
   (about twenty seconds), puts **Baby Log** on the Desktop and in the Start menu, and opens it.
   It also marks the folder *Always keep on this device*, so iCloud downloads every entry once
   and the app never waits on a file still in the cloud. If it stops, the last lines say why;
   running it again is safe. It writes nothing into the shared folder.
4. In the app, **Settings → Label (who logs from here)** → whoever uses the laptop →
   **Save settings**.

Do **not** run `python paper.py` on the laptop, and do not add the child there — the child and
the paper entries are already in the shared folder.

**`Baby Log.xlsx` has one writer.** The PC keeps writing the shared one in
`iCloud Drive\app data\baby-log\Yisen File`, which every device can open. The laptop keeps its
own copy in `Documents\Baby Log` instead (Reports shows the path), and so do the day sheets it
saves — those stay on the laptop, they are not in iCloud: two computers rebuilding one file in
iCloud would leave conflicting copies. If the PC is ever retired, open the laptop's
`config.yaml` in Notepad and set `output_folder` to the journal's `Yisen File` folder, ending in
`/app data/baby-log/Yisen File` (or delete `config.yaml` and run
`python tools\setup_machine.py --shared-workbook` in the project folder).

Each computer signs its entries with its own name (`device` in `config.yaml`, `pc-` and four
letters or digits, chosen by `install.bat`). That is how the PC knows an entry was just changed
on the laptop: if both have the same entry open and the laptop saves first, the PC's **Save**
stops with *Updated from another computer — look again* instead of writing over it.

**Keeping a machine up to date:** Settings → *This app* → **Update now**, or double-click
`update.bat` in the project folder. It fetches the latest version, reinstalls anything new,
closes the app if it is running, rebuilds it and refreshes the icon. If there is nothing new it
says so and stops. The laptop gets every change this way; nothing is copied between computers
by hand.

**Sending a change out (no command line):** double-click `push.bat`. It asks in one line what
changed (or just press Enter), runs the tests, and puts the change on GitHub — which is where
the phones and the other computers get it from. It refuses to push while any test fails, bumps
the phone app's version by itself when anything under `docs/` changed, and says so when there is
nothing to push. The phones pick a change up on their own within a minute or two; other PCs get
it with `update.bat`.

---

## Part 6 — Things that are normal, not faults

- **After a push, the phone says *New version ready* with a Reload button** — within about ten
  minutes of the push (GitHub keeps files that long), the next time the app is opened. Tap Reload
  when you are not in the middle of an entry. Settings → Sync shows *Phone app vN* so you can
  tell which version is running.

- **The app is still by the clock after you close its window.** Deliberate. It is what keeps
  `Baby Log.xlsx` current while you are not looking. Quit it from that icon if you want it gone.
- **The phone asks you to sign in about once a day.** Microsoft's limit, not adjustable. It
  never stops you logging — only uploading. Tap the pill, tap Continue.
- **A phone shows `Signed out · showing data from 14:02`.** It is telling you the truth: nothing
  is waiting to go up, and what it shows is as of the last refresh. Log normally.
- **An entry from one phone takes a minute to show on the other.** The phone looks every 45
  seconds while it is open, and immediately when you open it. Open the app and it is there.
- **`Baby Log.xlsx` lags the app by a minute.** The PC checks the folder once a minute and
  rebuilds when something new has arrived.
- **A feed shows as running on the sheet with a `▸`.** Someone started the clock and nobody
  stopped it. After an hour the card offers **Set end time**.
- **The paper entries say "paper" in the By column.** They came from the hospital sheet, not
  from either of you. Editing one changes the By to whoever fixes it only if you change the Who
  chip; otherwise it stays "paper" and the history records who edited it.
- **The phone's Day view stops at 120 days back.** By design; the PC and the spreadsheet have
  everything.
- **`OneDrive\Apps\Baby Log` has hundreds of tiny files.** One per entry and per correction.
  That is the whole design, and OneDrive is fine with it.

---

## Part 7 — If something looks wrong

| What you see | What to do |
|---|---|
| The PC window closes at once, or never appears | Read `error.log` in the project folder. |
| A window saying *The app has been closed* | A leftover window from a copy you quit. Close it and open the app again. |
| The top-bar pill says `journal?` or is amber | The app cannot read the journal folder, or some files in it are unreadable. Check OneDrive is signed in and not paused; hover the pill for the count. Files mid-download are skipped and retried on their own. |
| Today shows *Who is this log for?* | The app cannot see the child's file. On a second computer (the laptop) that means iCloud has not brought the folder down yet: wait, and never add the child or run `paper.py` there — that would make a second child. On the first PC with a brand-new, genuinely empty folder: run `python paper.py` (SETUP Part 3) or add the child in that card. |
| *Rebuild Baby Log.xlsx* says the workbook is open in Excel | Close `Baby Log.xlsx` in Excel and press it again. Writing while Excel holds it would make OneDrive keep two copies. |
| Phone pill: `Sync failed · 19:03 · tap for details` | Tap it. A network blip clears itself on the next try. `accessDenied` / `serviceReadOnly` on a new setup is the Microsoft provisioning problem in SETUP's troubleshooting. Anything else, tell me the code it shows. |
| Phone pill: `1 stuck · tap` | OneDrive refused one upload for good (not a signal problem). Settings shows it with **Retry** and **Discard**. Retry first. |
| Phone pill amber for a day or more | Something has been waiting to upload for over 24 hours — almost always "nobody has tapped sign in". Tap it. |
| Phone says *Not saved — storage full* | The phone would not let the app write. Free some space on the phone and press Save again; what you typed is still in the editor. |
| Phone: *Updated on Dad's phone — look again* | You tried to switch or stop a feed the other phone had just changed. The screen now shows the current state; do it again. |
| Two feeds are running at once | Both were started, one on each device, and both are real. Today's Now panel offers **Merge into one** (keeps the earlier start, adds the sides together, the later one goes to Deleted). |
| Sign-in fails on the phone | Personal account, not work; and the address in SETUP Part 2 step C must match exactly, trailing slash included. |
| An entry looks wrong and you do not know who changed it | Open it on the PC; **History** at the foot lists every revision with the device label. |

---

## Next — not in version 1

These were set aside so version 1 could be finished. None of them is started.

- Sleep pattern charts beyond the PC's rhythm chart and the sleep-per-day bars
- The milk stash (pumped bottles in the fridge and freezer, with dates)
- WHO growth percentile charts
- Vaccines
- Solids
- Milestones with photos
- Monthly archive bundles, so a phone's first catch-up after a long absence is faster
- A read-only view for grandparents and the pediatrician
- Microsoft's "delta" sync, which would let the phone ask OneDrive "what changed?" instead of
  listing folders
