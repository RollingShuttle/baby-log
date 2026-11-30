# Baby Log on the Mac — building and installing the iPhone app

The iPhone app lives in `ios/` (an Xcode project, Swift, no packages to download). It was
written on the PC, where nothing can compile Swift, so the first build in Xcode is the first
compile: expect a few red lines, paste them into a Claude Code session and have them fixed.
After that, every update is *pull, then Run*.

## Once, on the Mac

1. **Your own macOS user** (System Settings → Users & Groups → Add User), so your Apple ID,
   Xcode and the repository stay separate from the Mac owner's. Sign in to that user for all
   of this.
2. **Xcode** from the App Store, opened once (it installs its tools). Xcode → Settings →
   Accounts → add the Apple ID that is enrolled in the Developer Program.
3. **The code**: Xcode's welcome window → *Clone Git Repository…* →
   `https://github.com/RollingShuttle/baby-log.git` → choose a folder such as
   `~/Developer/baby-log`. (Or in Terminal: `git clone https://github.com/RollingShuttle/baby-log.git`.)
4. **Your Team ID, once**: in Terminal, with the ten-character ID from Xcode → Settings →
   Accounts (or the brackets after the team name in Signing & Capabilities):

   ```
   printf 'DEVELOPMENT_TEAM = ABCDE12345\n' > ~/Documents/baby-log/ios/Local.xcconfig
   ```

   The file is ignored by git and both app targets read it, so nothing about your account
   ever enters the project file or the repository.
5. **Open `ios/BabyLog.xcodeproj`.** Select the *BabyLog* target → *Signing & Capabilities*;
   *Automatically manage signing* should be ticked and the team already shown. The bundle ID is
   `com.rollingshuttle.babylog`; if Apple says it is taken, change it there **and** in
   `ios/BabyLog/Config.swift` (`bundleId`, `callbackScheme`, `redirectUri`) **and** in the Entra
   step below — the three must match.
6. **Entra, the iOS platform** (once, on any computer): portal.azure.com → *App registrations*
   → *Baby Log* → *Authentication* → *Add a platform* → *iOS / macOS* → Bundle ID
   `com.rollingshuttle.babylog` → *Configure*. That registers the redirect
   `msauth.com.rollingshuttle.babylog://auth` the app signs in through. The existing web
   platform stays; nothing else changes (same client ID, same one scope).

## Putting it on a phone

6. On the iPhone: *Settings → Privacy & Security → Developer Mode* → on (it restarts).
7. Plug the phone into the Mac (or have both on the same Wi-Fi after the first cable run),
   choose it in Xcode's run destination (top bar, next to *BabyLog*), press **Run** (⌘R).
   The first time, the phone asks you to trust the developer: *Settings → General → VPN &
   Device Management* → your team → *Trust*.
8. In the app: tap the sync pill → *Sign in with Microsoft* → the same Microsoft account the PC
   and the web app use. The first sync pulls the whole journal (a few pages of listing, then
   six downloads at a time: seconds, not minutes). Then *Settings* (gear) → *Who is holding
   this phone?* → **Dad** or **Mom**.
9. The other phone: the same steps 6–7 with that phone plugged in, or, once Stage 3 is built,
   TestFlight. A build from a paid team runs for a year before it needs another Run.

## Putting it on both phones for good

Two ways; the first works today, the second is for the other phone and for updates without a
cable.

**A. Straight from Xcode (a development build).** Steps 6–8 above, with each phone plugged in
in turn. A build signed by a paid team runs for a year; after that, plug in and Run again.
Updates are *pull, then Run* with the phone connected.

**B. TestFlight (over the air).** Builds expire after 90 days, so re-upload about every two
months; the phones update themselves through the TestFlight app.

1. **An app icon** is required for any upload: `Assets.xcassets/AppIcon.appiconset/AppIcon.png`
   (a blue square with a white drop, made by a script on the PC). Replace it with any
   1024×1024 PNG without transparency whenever you like.
2. **The app record**, once: appstoreconnect.apple.com → *My Apps* → **+** → *New App*:
   platform iOS, a name (App Store names are unique across all developers, so plain
   *Baby Log* is probably taken; try *Baby Log RS* or any name you like — it only shows in
   TestFlight), primary language, Bundle ID `com.rollingshuttle.babylog` from the list (it
   appears there after the first run on a real phone registered the App ID), SKU `babylog`.
3. **Upload** from Xcode: run destination *Any iOS Device (arm64)* → menu *Product → Archive*
   → in the Organizer window that opens, *Distribute App* → *TestFlight & App Store* (or
   *App Store Connect*) → *Upload*, defaults all the way. Takes a few minutes; Apple then
   processes the build (an email arrives).
4. **Export compliance**: the build shows a *Missing Compliance* badge in TestFlight. Click
   *Manage* → *None of the algorithms mentioned above* (the app only uses HTTPS) → Save.
   (Or answer the same once in *App Information → App Encryption Documentation*.)
5. **Testers**: App Store Connect → *Users and Access* → **+** → invite your wife's Apple ID
   with the *Customer Support* role (the smallest). Then *TestFlight* → *Internal Testing* →
   **+** group → add both of you. Each phone: install **TestFlight** from the App Store, open
   the invitation email, *Install*. Internal testing needs no Apple review.
6. **Each update**: pull on the Mac, bump nothing (TestFlight accepts the same version with a
   higher build number — Xcode's Organizer does that when you tick *Manage Version and Build
   Number*, the default), *Product → Archive → Distribute → Upload*; the phones get a
   TestFlight notification within the hour.

## Siri

The phrases are App Shortcuts: "Log a feed in Baby Log", "Log a wet diaper in Baby Log"
(Chinese: 在Baby Log记一次喂奶 / 尿湿 / 便便). `Info.plist` adds alternative app names for Siri,
so 在宝宝日志记一次喂奶 and 在宝宝记录记一次尿湿 work too. They register when the app is first
opened after an install; the Shortcuts app shows a *Baby Log* tile with every phrase, which is
the quickest check. If Siri says it cannot find the app: iPhone Settings → Siri (or *Apps →
Baby Log → Siri*) → make sure the app's shortcuts are allowed, and that Siri's language matches
the phrase's language.

## The Apple Watch app

`ios/BabyLogWatch` is a second target, embedded in the iPhone app: four big buttons (Wet,
Dirty, Both, Feed with the quick amounts), the last feed and diaper, and the same Siri phrases.
It keeps no journal and needs no sign-in: a tap goes to the phone over WatchConnectivity, the
phone writes and syncs and sends the summary back; with the phone out of reach the tap waits
on the watch and is delivered, with its original time, when the phone is near.

- **Signing**: the watch target reads the same `ios/Local.xcconfig`, nothing to set.
- **Installing**: it rides inside the iPhone build. From Xcode, Run the *BabyLog* scheme on the
  phone; through TestFlight, install the iPhone build, then on the iPhone open the **Watch**
  app → *Baby Log* → *Install* (or turn on *Show App on Apple Watch*). Siri on the watch learns
  the phrases after the watch app has been opened once.
- **The complication** (`ios/BabyLogWatchWidgets`, a widget extension inside the watch app):
  on the iPhone's Watch app → a face → a slot → *Baby Log*. It shows the drop and the time since
  the last feed, counting; a tap opens the watch app. It reads the last feed from the App Group
  `group.com.rollingshuttle.babylog`, which both the watch app and the extension carry in their
  entitlements; automatic signing registers the group on the first build. If Xcode complains
  about it, select the *BabyLogWatch* target → Signing & Capabilities → *+ Capability* →
  *App Groups* → tick that group, and the same on *BabyLogWatchWidgets*.
- **Versions**: both apps take their version and build number from the project level, so one
  bump (Xcode's *Manage Version and Build Number* in the Distribute dialog does it) covers
  both; App Store Connect refuses an upload where they differ.

## Updating

Double-click **`update-mac.command`** in the `baby-log` folder in Finder (drag it to the right
side of the Dock to keep it handy; the first time, right-click → *Open* if macOS asks). It is
the same as typing in Terminal:

```
cd ~/Documents/baby-log && git checkout -- ios && git pull
```

Xcode's own *Integrate → Pull* also works as long as Xcode has not changed anything locally;
string extraction on build is turned off (`SWIFT_EMIT_LOC_STRINGS = NO`) so that it usually
has not. If it ever complains about local changes, use the double-click file.

The `checkout -- ios` throws away what Xcode wrote into the project file and the string
catalogs during builds (it rewrites them on the next build anyway); your team ID lives in
`ios/Local.xcconfig`, which git never touches. Then Archive and upload as above, or **Run**
with the phone connected. Nothing on the phone needs to be removed first; the journal mirror
and the sign-in stay.

## What is in this first version (Stage 1 of guide/IOS-APP-PLAN.md)

Today: the Now panel (child and age, last feed, last diaper, today's totals), the day list with
*‹ ›* days, **Feed** (amount chips from the range in Settings, formula chips from the latest
portions, note) and one-tap **Wet · Dirty · Both**, a **Note**, tap a row to edit, swipe to
delete. Settings: sign-in, sync, who, the quick-amount range, language (follow the phone,
English, 简体中文). Sync runs when the app opens, two seconds after every save, and on
pull-to-refresh or a tap on the pill.

Added since: Undo on one-tap diapers, and a **Bottom washed · 洗屁股** button beside it (also a
toggle in the diaper sheet, which now also has the PC's stool details for a dirty diaper: colour,
texture, amount, rash, blowout); weight, length and head entries; **Tummy time · 抬头** and
**Sun time · 晒太阳** in the *…* menu (minutes, with 5–30 chips; a switch at the top of the sheet
moves an entry between the two) and their minutes-per-day chart on Trends, stacked; the previous feed and
typed amounts in the feed sheet, with **Made** and **leftover** (both typed fills the amount
drunk; a new amount moves the leftover; Made can be typed in **oz** for a formula machine, with
the ml/oz switch on its row or in Settings, while leftover and the amount drunk stay ml); a tab
bar along the bottom (**Today · Trends · Settings**); **Trends** with a switch at the top:
*Feeding* (the default: bottle per day, milk through the day with a forecast, feeds, diapers,
the 24-hour rhythm) or *Weight* (the weight-for-age chart on China's growth standard); Siri;
the Apple Watch app and its complication; TestFlight.

Not yet: sleep and pump timers, health, the bath type, photos, the outing checklist, reminders.
The plan's Stages 2–5 list them in order.

## Storage: an iCloud folder

The app can keep the journal in an **iCloud Drive folder you choose** instead of OneDrive. The
files are exactly the same (`children/` and `events/<day>/`, one small JSON file per entry), so
nothing about the journal changes; there is no Microsoft sign-in and no sync step — the phone
reads and writes the folder, and iCloud carries the files to the other phone (and, later, the PC).
Nothing to do in Xcode for this: a folder picked in the Files picker carries its own permission,
so the app needs no iCloud capability or entitlement.

**Make the folder and share it (once, on the phone that has iCloud Drive on):**

1. *Files* app → *Browse* → *iCloud Drive* → press and hold an empty spot → *New Folder* → name
   it, for example `Baby Log`.
2. Press and hold the new folder → *Share*. If the sheet offers *Collaborate* and *Send Copy*,
   keep **Collaborate**; tap the line under it for the share options and make sure the
   permission is **Can make changes** (access: only invited people). Then send the invitation
   (Messages, Mail, or a link). On the other phone, tap the invitation; the folder appears in
   its iCloud Drive. (Apple words these screens a little differently between iOS versions.) The
   app's Settings repeats this as a hint under the folder name.

**Copy the journal in first.** A phone that finds the folder empty offers to start a new log —
the family's log would then be split in two. Before the first phone switches, copy the
`children` and `events` folders from `OneDrive\Apps\Baby Log` into the new iCloud folder (on
the PC with iCloud for Windows, or on the Mac in Finder). A plain copy is all it takes: the
files never change once written, and the phone reads them like any other.

**Each phone chooses it:** *Settings → Storage → **Switch to an iCloud folder*** (设置 → 存储位置 →
改用 iCloud 文件夹) → pick the shared folder → *Open*. The app reads it (*Reading the folder…*,
then *Getting n files from iCloud…* for files not on that phone yet) and shows
*iCloud · n entries* in the pill. A phone installed fresh shows the same choice as its first
screen (*Choose an iCloud folder*), with *Use OneDrive instead* below it for the transition;
when the chosen folder is empty, that screen asks *Who is this log for?* and starts a new log —
this is how a friend with their own folder begins.

**OneDrive stays until both phones are switched.** A phone already signed in to Microsoft keeps
working exactly as before until its Settings switches it, and *Switch back to OneDrive* undoes
the switch. While one phone is on iCloud and the other on OneDrive their entries do not meet,
so switch both the same day, right after the copy. The PC app still reads
`OneDrive\Apps\Baby Log`; pointing it at the same iCloud folder through iCloud for Windows is
the next step.

In iCloud mode the app reads the folder when it opens, when it comes back to the front, once a
minute while it is open, on pull-to-refresh, and on a tap of the pill (or *Read the folder
again* in Settings). Its own entries are written straight into the folder.

## How sync works now (and why it is fast)

The phone keeps a mirror of the OneDrive app folder (the same `children/` and
`events/<day>/` files) and an outbox. A sync uploads the outbox, then asks Graph for the
folder's **delta** — everything that changed since the last sync, in pages of a few hundred —
and downloads only the files it does not have, six at a time through pre-authorised download
links that do not count against Graph's request budget. The first sync of a thousand files is
seconds; a later sync usually finds a handful. The web app listed day folders one by one and
fetched files one by one, which is why 200 entries took twenty minutes there.

The PC has no sync of its own and needs none: the OneDrive desktop client keeps
`OneDrive\Apps\Baby Log` on disk, and the app scans that folder every 60 seconds (guide/RUNNING.md).
What the phones upload appears on the PC as soon as the OneDrive client has fetched it,
usually within a minute.
