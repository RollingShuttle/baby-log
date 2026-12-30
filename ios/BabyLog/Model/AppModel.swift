import Combine
import Foundation
import SwiftUI

/// One point of a day's cumulative bottle intake.
struct IntakePoint: Identifiable {
    let id: Int
    let hour: Double
    let ml: Int
}

/// One day of the Trends screen.
struct DayStat: Identifiable {
    let day: String           // YYYY-MM-DD
    let label: String         // "11/6"
    let isToday: Bool
    let feeds: Int
    let ml: Int
    let wet: Int
    let dirty: Int
    let feedHours: [Double]   // start times as hours since local midnight
    let wetHours: [Double]
    let dirtyHours: [Double]
    let intake: [IntakePoint] // cumulative ml through the day, (0, 0) first; a past day ends at 24
    let tummyMin: Int         // the day's tummy-time minutes, summed, half up (sun time not counted)
    let sunMin: Int           // the day's sun-time (晒太阳) minutes, summed, half up
    let spitups: Int          // the day's spit-ups (溢奶), with or without an amount
    let spitupMl: Int         // their estimated ml, summed, half up; never taken off the feeds
    let sleeps: Int           // the sleeps that began this day
    let sleepMin: Int         // their minutes, whole span on the start day, a running one to now (Core.totals)
    let sleepSpans: [SleepSpan] // where this day's hours of sleep fell, for the rhythm chart
    var id: String { day }
}

/// A stretch of sleep within one day, in hours since local midnight. A sleep across midnight is
/// two spans, one in each day's row; one with no end runs to now (the PC's sleepSpans).
struct SleepSpan: Identifiable {
    let id: Int
    let from: Double
    let to: Double
}

/// What the intake chart says about today (the rule and why: static/intake.js).
struct IntakeForecast {
    let soFar: Int
    let due: Int               // the milk due since today's last feed, at most one typical feed
    let lastFeed: Date?        // today's latest feed at or before now; nil before the first
    let projectedTotal: Int    // soFar + due + after
    let averageTotal: Int
    let pastDays: Int
}

/// Everything the screens read: the resolved journal of the iCloud folder the user chose, and
/// this phone's own settings (label, quick-amount range, language). Writes go through here so
/// every one is stamped the same way; iCloud carries the files, and the folder is read again
/// to find what the others wrote. (Until 30 Nov 2026 the journal could also be a mirror of a
/// OneDrive folder; `retireOneDrive` clears what that left on the phone.)
@MainActor
final class AppModel: ObservableObject {
    /// One instance for the app and its Siri intents, so both see the same index.
    static let shared = AppModel()

    let device: String

    @Published private(set) var events: [Record] = []
    @Published private(set) var child: Record? = nil
    @Published var lastMessage: String? = nil
    @Published var undoable: Record? = nil         // the last one-tap diaper, while its toast shows
    @Published var day = Names.dayOf(Date())
    @Published var label: String {
        didSet { UserDefaults.standard.set(label, forKey: "bl.label") }
    }
    @Published var language: String {
        didSet {
            UserDefaults.standard.set(language, forKey: "bl.language")
            L10n.override = language
        }
    }
    @Published var quickFrom: Int {
        didSet { UserDefaults.standard.set(quickFrom, forKey: "bl.quick_from") }
    }
    @Published var quickTo: Int {
        didSet { UserDefaults.standard.set(quickTo, forKey: "bl.quick_to") }
    }
    @Published var quickStep: Int {
        didSet { UserDefaults.standard.set(quickStep, forKey: "bl.quick_step") }
    }
    /// "ml" or "oz": the unit the bottle made is typed and shown in on this phone. Leftover and
    /// the amount drunk stay ml (the bottle's scale), and made_ml is stored in ml either way.
    @Published var madeUnit: String {
        didSet { UserDefaults.standard.set(madeUnit, forKey: "bl.made_unit") }
    }

    /// "folder" once an iCloud folder has been chosen in the Files picker, "" before the first
    /// run has chosen one (an install that was on OneDrive starts there too).
    @Published private(set) var storage: String {
        didSet { UserDefaults.standard.set(storage, forKey: "bl.storage") }
    }
    /// The chosen folder's journal; nil before one is chosen, or when it cannot be opened.
    @Published private(set) var folderJournal: Journal? = nil
    @Published private(set) var folderName = ""
    /// The current folder has been read to the end once (iCloud downloads included): only then
    /// does "no child" mean the folder has none.
    @Published private(set) var folderReady = false
    /// The folder could not be opened or listed; the pill says so.
    @Published private(set) var folderFailed = false
    @Published private(set) var rescanning = false
    /// Files of the current read still coming down from iCloud.
    @Published private(set) var downloading = 0
    @Published private(set) var lastFolderRead: Date? = nil
    /// Files of earlier days that a read found still in iCloud, not on this phone: the folder is
    /// not set to Keep Downloaded (or iCloud moved them off to save space). Kept for the session.
    @Published private(set) var oldInCloud = 0
    /// This phone's entries of the last two days that iCloud has not uploaded yet, and the error
    /// iCloud gives for them, if any; checked after every read of the folder. On an invited
    /// phone iOS sometimes holds uploads back until the folder is opened in the Files app.
    @Published private(set) var waitingUpload = 0
    @Published private(set) var uploadError: String? = nil
    /// The "keep the folder downloaded" card on Today was dismissed (or the first run showed
    /// the same advice). It comes back when a read finds old files off the phone.
    @Published var keepDownloadedSeen: Bool {
        didSet { UserDefaults.standard.set(keepDownloadedSeen, forKey: "bl.keep_downloaded_seen") }
    }

    @Published private(set) var loading = true
    /// formulaChoices for the current `events`, cleared where `events` is assigned: the feed
    /// sheet reads it on every redraw, twice per keystroke, and it walks every feed.
    private var formulaCache: [String]? = nil
    private var syncTask: Task<Void, Never>? = nil
    private var loadTask: Task<Void, Never>? = nil
    private var folderTask: Task<Void, Never>? = nil
    /// A read was asked for while one was running (the folder changed meanwhile): run another.
    private var rescanAgain = false
    /// How many records the cache on disk holds for the current folder.
    private var cachedCount = 0
    private var watcher: FolderWatcher? = nil
    private var inFront = false
    private var retired = false
    /// Stands in for the journal before a folder is chosen: empty, and never written to (every
    /// write checks `folderMissing` first).
    private let noJournal = Journal(folder: FileManager.default.temporaryDirectory)

    /// The journal every screen reads and every write goes to: the chosen folder.
    var journal: Journal { folderJournal ?? noJournal }
    var hasFolder: Bool { folderJournal != nil }
    /// No folder to read or write: writes are refused.
    private var folderMissing: Bool { folderJournal == nil }

    init() {
        let d = UserDefaults.standard
        label = d.string(forKey: "bl.label") ?? ""
        language = d.string(forKey: "bl.language") ?? ""
        quickFrom = d.object(forKey: "bl.quick_from") == nil ? 60 : d.integer(forKey: "bl.quick_from")
        quickTo = d.object(forKey: "bl.quick_to") == nil ? 120 : d.integer(forKey: "bl.quick_to")
        quickStep = d.object(forKey: "bl.quick_step") == nil ? 10 : d.integer(forKey: "bl.quick_step")
        madeUnit = d.string(forKey: "bl.made_unit") == "oz" ? "oz" : "ml"
        // The device id of this install, "d-xxxx" like the web app's: a resolve tie-break only.
        let dev = d.string(forKey: "bl.device") ?? ("d-" + Names.rand4())
        d.set(dev, forKey: "bl.device")
        device = dev
        keepDownloadedSeen = d.bool(forKey: "bl.keep_downloaded_seen")
        // Where the journal lives: the folder chosen on the first run. An install still on
        // OneDrive ("onedrive") goes back to the first run and chooses the folder.
        storage = d.string(forKey: "bl.storage") == "folder" ? "folder" : ""
        L10n.override = language
        folderName = FolderStore.name
        WatchBridge.shared.start()
        if storage == "folder" {
            if let url = FolderStore.resolve() {
                folderJournal = Journal(folder: url)
                watch(url)
            } else {
                folderFailed = true
            }
        }
        loadTask = Task { [weak self] in
            guard let self = self else { return }
            await self.firstLoad()
        }
    }

    /// The launch read: what this phone read before (the cache, on screen at once), then the
    /// folder's new files already on this phone; the ones still in iCloud follow in the
    /// background. The index is built off the main thread throughout.
    private func firstLoad() async {
        guard storage == "folder", let f = folderJournal else {
            loading = false
            refresh()
            return
        }
        rescanning = true
        let root = f.root
        let cached = await Task.detached(priority: .userInitiated) { FolderCache.load(root: root) }.value
        // Another folder chosen meanwhile has its own read.
        guard folderJournal === f else { return }
        if !cached.isEmpty {
            f.install(cached)
            cachedCount = f.records.count
            loading = false
            refresh()
        }
        let cloud = await readLocal(f)
        guard folderJournal === f else { return }
        folderTask = Task { [weak self] in
            guard let self = self else { return }
            await self.readCloud(f, cloud)
        }
    }

    /// Waits for the index; Siri intents call this before reading or writing.
    func ready() async {
        await loadTask?.value
    }

    func refresh() {
        if loading { return }
        if folderMissing {
            events = []
            child = nil
        } else {
            events = journal.events
            child = journal.child
        }
        formulaCache = nil
        pushWatchSummary()
    }
    func pushWatchSummary() {
        if loading { return }
        WatchBridge.shared.push(watchSummary())
    }
    /// What the watch shows: the last feed and diaper as instants and texts, today's totals,
    /// the quick amounts, and every label in this phone's language.
    func watchSummary() -> [String: Any] {
        var out: [String: Any] = [
            "child": child?.string("name") ?? "",
            "totals": todayTotals,
            "quick": quickAmounts,
            "lastMl": lastFeed.map { Int($0.bottleMl.rounded()) } ?? 0,
        ]
        if let feed = lastFeed, let at = feed.instant {
            out["lastFeedAt"] = at.timeIntervalSince1970
            out["lastFeedText"] = describe(feed)
        }
        if let diaper = lastDiaper, let at = diaper.instant {
            out["lastDiaperAt"] = at.timeIntervalSince1970
            out["lastDiaperText"] = describe(diaper)
        }
        out["labels"] = [
            "feed": S("log.feed"), "wet": S("log.wet"), "dirty": S("log.dirty"), "both": S("log.both"),
            "lastFeed": S("now.lastFeed"), "lastDiaper": S("now.lastDiaper"),
            "noFeed": S("now.noFeedYet"), "noDiaper": S("now.noDiaperYet"),
            "minutes": S("since.minutes"), "hoursMinutes": S("since.hoursMinutes"),
            "daysHours": S("since.daysHours"), "ago": S("since.ago"),
            "queued": S("watch.queued"), "noPhone": S("watch.noPhone"), "sent": S("watch.sent"),
        ] as [String: String]
        return out
    }
    /// A tap or a Siri phrase on the watch: a diaper or a feed, at the time it was made
    /// (a queued one arrives late). Returns the summary plus the text the watch shows or speaks.
    func handleWatch(_ message: [String: Any]) async -> [String: Any] {
        await ready()
        guard child != nil else { return ["ok": false, "text": S("siri.noChildYet")] }
        let at = (message["at"] as? Double).map { Date(timeIntervalSince1970: $0) } ?? Date()
        let type = (message["type"] as? String) ?? ""
        // The watch re-sends a tap through transferUserInfo when the answer to its message was
        // lost (usual while this app is cold-launched and still scanning): same tap, same time,
        // same device, so the second copy answers with the record already written.
        let timeString = Names.isoLocal(at)
        if let dup = events.last(where: { $0.type == type && $0.time == timeString && $0.device == device }) {
            var reply = watchSummary()
            reply["ok"] = true
            reply["text"] = type == "feed"
                ? S("siri.loggedFeed", ["amount": S("amount.ml", ["n": String(Int(dup.bottleMl.rounded()))]), "time": timeText(dup.instant)])
                : S("siri.loggedDiaper", ["description": describe(dup), "time": timeText(dup.instant)])
            return reply
        }
        var written: Record? = nil
        var text = ""
        switch type {
        case "diaper":
            written = logDiaper(wet: (message["wet"] as? Bool) ?? true, dirty: (message["dirty"] as? Bool) ?? false,
                                time: at, note: "")
            if let rec = written {
                text = S("siri.loggedDiaper", ["description": describe(rec), "time": timeText(rec.instant)])
            }
        case "feed":
            let ml = (message["ml"] as? Int) ?? 0
            guard ml > 0 else { return ["ok": false, "text": S("amount.ml", ["n": "0"])] }
            written = logFeed(ml: ml, formula: formulaChoices.first ?? "", made: nil, time: at, note: "")
            if let rec = written {
                text = S("siri.loggedFeed", ["amount": S("amount.ml", ["n": String(ml)]), "time": timeText(rec.instant)])
            }
        default:
            return ["ok": false, "text": "?"]
        }
        guard written != nil else { return ["ok": false, "text": S("error.notSavedStorageFull")] }
        var reply = watchSummary()
        reply["ok"] = true
        reply["text"] = text
        return reply
    }
    func becameActive() {
        inFront = true
        watcher?.start()
        if loading { return }
        refresh()
        requestSync(after: 0)
    }
    /// The folder watcher stops while the app is away (see FolderWatcher).
    func wentToBackground() {
        inFront = false
        watcher?.stop()
    }
    /// Once a minute: the "2 h ago" texts re-render, and the folder is read again; the
    /// watcher's notices are quicker, but a read is the guarantee.
    func tickMinute() {
        objectWillChange.send()
        if storage == "folder" && !loading { requestSync(after: 0) }
    }
    /// The watcher saw a change in the folder: read it once things settle (a download or the
    /// other phone's burst of files sends several notices).
    func folderDidChange() {
        if storage == "folder" && !loading { requestSync(after: 1.5) }
    }
    /// A read of the folder after a pause, so a burst of requests becomes one read (the pill,
    /// pull to refresh, coming back to the app, the minute, the watcher).
    func requestSync(after seconds: Double) {
        syncTask?.cancel()
        syncTask = Task { [weak self] in
            if seconds > 0 { try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000)) }
            if Task.isCancelled { return }
            guard let self = self, self.storage == "folder" else { return }
            if self.folderJournal == nil {
                self.reopenFolder()
            } else {
                self.rescanFolder()
            }
        }
    }
    /// Pull to refresh: a read of the folder; returns when it is done.
    func refreshNow() async {
        guard storage == "folder" else { return }
        if folderJournal == nil { reopenFolder() }
        rescanFolder()
        await folderTask?.value
    }
    var busy: Bool { rescanning }
    var statusText: String {
        if folderJournal == nil || folderFailed { return S("sync.folderUnavailable") }
        if downloading > 0 { return S("storage.downloading", ["n": String(downloading)]) }
        if !folderReady { return S("onboard.reading") }
        if waitingUpload > 0 { return S("storage.waitingUpload", ["n": String(waitingUpload)]) }
        return S("sync.folderStatus", ["n": String(events.count)])
    }
    /// The Today card and the first run's advice have been read.
    func dismissKeepDownloaded() {
        keepDownloadedSeen = true
    }

    // -- the iCloud folder

    /// The first-run screens instead of the tabs: nothing chosen yet, a folder that cannot be
    /// opened, or a folder read to the end with no child in it.
    var needsSetup: Bool {
        storage != "folder" || folderJournal == nil || (folderReady && child == nil)
    }
    /// The child form is offered only once the folder is known to have no child: after a
    /// whole read of it. A phone that has not yet seen its family's child must not start a
    /// second one.
    var canCreateChild: Bool {
        !loading && child == nil && storage == "folder" && folderJournal != nil && folderReady && !folderFailed
    }

    /// The folder picked in the Files picker: kept as a bookmark and read at once. False when
    /// it cannot be opened.
    @discardableResult
    func useFolder(_ url: URL) -> Bool {
        guard let root = FolderStore.save(url) else { return false }
        syncTask?.cancel()
        folderTask = nil
        rescanning = false
        downloading = 0
        folderReady = false
        folderFailed = false
        lastFolderRead = nil
        rescanAgain = false
        cachedCount = 0
        folderName = FolderStore.name
        folderJournal = Journal(folder: root)
        watch(root)
        storage = "folder"
        loading = false
        refresh()
        rescanFolder()
        return true
    }
    /// A watcher on `root` in place of the last one, running while the app is in front.
    private func watch(_ root: URL) {
        watcher?.stop()
        watcher = FolderWatcher(url: root) {
            Task { @MainActor in AppModel.shared.folderDidChange() }
        }
        if inFront { watcher?.start() }
    }
    /// Folder mode whose folder could not be opened (at launch, or since): try the bookmark again.
    private func reopenFolder() {
        guard storage == "folder", folderJournal == nil else { return }
        guard let root = FolderStore.resolve() else {
            folderFailed = true
            return
        }
        folderFailed = false
        folderReady = false
        rescanAgain = false
        cachedCount = 0
        folderJournal = Journal(folder: root)
        watch(root)
        loading = false
        refresh()
        rescanFolder()
    }
    /// Read what is new in the folder, in the background: list it, index the files already on
    /// this phone, then wait for the ones still in iCloud. Not after this phone's own writes:
    /// those are indexed as they are written.
    private func rescanFolder() {
        guard storage == "folder", let f = folderJournal else { return }
        if rescanning {
            rescanAgain = true
            return
        }
        rescanning = true
        folderTask = Task { [weak self] in
            guard let self = self else { return }
            let cloud = await self.readLocal(f)
            await self.readCloud(f, cloud)
        }
    }
    /// The first half of a read: the listing, and the new files already on this phone. Returns
    /// the paths still in iCloud only, or nil when the folder could not be listed.
    private func readLocal(_ f: Journal) async -> [String]? {
        let root = f.root
        let known = Set(f.records.keys)
        let listing = await Task.detached(priority: .userInitiated) {
            FolderStore.list(root: root, skipping: known)
        }.value
        guard folderJournal === f else { return nil }
        guard let found = listing else {
            folderFailed = true
            loading = false
            refresh()
            return nil
        }
        folderFailed = false
        let cutoff = Names.utcDate(Date().addingTimeInterval(-2 * 86400))
        let old = found.cloud.filter { FolderStore.isOld($0, before: cutoff) }.count
        if old > 0 {
            oldInCloud = max(oldInCloud, old)
            keepDownloadedSeen = false
        }
        if !found.local.isEmpty {
            let paths = found.local
            let read = await Task.detached(priority: .userInitiated) {
                Journal.readAll(root: root, paths: paths)
            }.value
            guard folderJournal === f else { return nil }
            f.install(read)
        }
        // Most minutes find nothing new: then nothing is resolved again or redrawn.
        if loading || !found.local.isEmpty {
            loading = false
            refresh()
        }
        return found.cloud
    }
    /// The second half: the files still in iCloud, downloaded and indexed. Then the read is done.
    private func readCloud(_ f: Journal, _ cloud: [String]?) async {
        if let paths = cloud, !paths.isEmpty, folderJournal === f {
            downloading = paths.count
            let root = f.root
            let read = await Task.detached(priority: .utility) {
                Journal.download(root: root, paths: paths)
            }.value
            if folderJournal === f {
                f.install(read)
                downloading = 0
                refresh()
            }
        }
        guard folderJournal === f else { return }
        if cloud != nil {
            lastFolderRead = Date()
            folderReady = true
            saveCache(f)
            retireOneDrive(f)
            checkUploads(f)
        }
        rescanning = false
        folderTask = nil
        if rescanAgain {
            rescanAgain = false
            rescanFolder()
        }
    }
    /// How many of this phone's recent files are still waiting for iCloud (FolderStore.uploadState).
    private func checkUploads(_ f: Journal) {
        let cutoff = Names.utcDate(Date().addingTimeInterval(-2 * 86400))
        let mine = f.records.filter { rel, rec in
            rec.device == device && rel.hasPrefix("events/") && !FolderStore.isOld(rel, before: cutoff)
        }.map { $0.key }
        let root = f.root
        Task { [weak self] in
            let state = await Task.detached(priority: .utility) {
                FolderStore.uploadState(root: root, paths: mine)
            }.value
            guard let self = self, self.folderJournal === f else { return }
            self.waitingUpload = state.waiting
            self.uploadError = state.error
        }
    }
    /// The index to disk when it has grown, off the main thread (FolderCache).
    private func saveCache(_ f: Journal) {
        guard f.records.count != cachedCount else { return }
        cachedCount = f.records.count
        let root = f.root
        let snapshot = f.records
        Task.detached(priority: .background) {
            FolderCache.save(root: root, records: snapshot)
        }
    }
    /// Once per launch, after a whole read that found the child: the OneDrive version's mirror
    /// goes (any of the child's entries in it that never reached the folder are written into
    /// it first), and so does its Microsoft sign-in. A failed copy keeps the mirror for the
    /// next launch.
    private func retireOneDrive(_ f: Journal) {
        guard !retired, let childId = child?.childId else { return }
        retired = true
        let root = f.root
        let known = Set(f.records.keys)
        Task { [weak self] in
            let carried = await Task.detached(priority: .utility) {
                Journal.retireMirror(into: root, known: known, childId: childId)
            }.value
            guard let self = self, let n = carried else { return }
            Journal.forgetMicrosoft()
            if n > 0 { self.requestSync(after: 0) }
        }
    }

    /// The child record, made on this phone when the folder has none: exactly the PC's shape
    /// (store.write_child), written like an event.
    @discardableResult
    func createChild(name: String, born: String, sex: String?, birthWeightG: Int?) -> Bool {
        guard child == nil else { return false }
        if folderMissing {
            lastMessage = S("sync.folderUnavailable")
            return false
        }
        var targets: [String: Any] = [:]
        targets["feeds_per_day"] = NSNull()
        targets["wet_per_day"] = NSNull()
        targets["dirty_per_day"] = NSNull()
        var body: [String: Any] = [:]
        body["child_id"] = Names.newId("C")
        body["revision"] = 1
        body["deleted"] = false
        body["reason"] = NSNull()
        body["name"] = name
        body["born"] = born
        body["born_time"] = NSNull()
        if let s = sex {
            body["sex"] = s
        } else {
            body["sex"] = NSNull()
        }
        if let g = birthWeightG {
            body["birth_weight_g"] = g
        } else {
            body["birth_weight_g"] = NSNull()
        }
        body["targets"] = targets
        body["device"] = device
        body["created_at"] = Names.nowIso()
        do {
            try journal.write(child: body)
        } catch {
            lastMessage = error.localizedDescription
            return false
        }
        refresh()
        lastMessage = S("toast.childCreated", ["name": name])
        return true
    }

    // -- what the screens show

    var dayEvents: [Record] { events.filter { $0.day == day } }
    var lastFeed: Record? { events.last(where: { $0.type == "feed" }) }
    var lastDiaper: Record? { events.last(where: { $0.type == "diaper" }) }
    /// The sleep whose timer is going, whichever phone or computer started it.
    var runningSleep: Record? { events.last(where: { $0.type == "sleep" && $0.isRunning }) }
    var lastSleep: Record? { events.last(where: { $0.type == "sleep" }) }
    /// A sleep's length: start to end, a sleep with no end to now — Core.totals' rule, so the
    /// phone's daily totals are the PC's and the workbook's.
    func sleepSeconds(_ rec: Record, now: Date = Date()) -> Double {
        guard let start = rec.instant else { return 0 }
        return max(0, (rec.endInstant ?? now).timeIntervalSince(start))
    }
    var formulaChoices: [String] {
        if let cached = formulaCache { return cached }
        let choices = Record.formulaChoices(events.filter { $0.type == "feed" }.reversed().compactMap { $0.formula })
        formulaCache = choices
        return choices
    }
    var quickAmounts: [Int] {
        guard quickStep > 0, quickTo >= quickFrom else { return [] }
        return Array(stride(from: quickFrom, through: quickTo, by: quickStep))
    }
    var todayTotals: String {
        let today = Names.dayOf(Date())
        let todays = events.filter { $0.day == today }
        let ml = Int(todays.filter { $0.type == "feed" }.reduce(0.0) { $0 + $1.bottleMl }.rounded())
        let wet = todays.filter { $0.type == "diaper" && $0.wet }.count
        let dirty = todays.filter { $0.type == "diaper" && $0.dirty }.count
        var parts = [S("now.bottleTotal", ["amount": S("amount.ml", ["n": String(ml)])]),
                     S("now.wetTotal", ["n": String(wet)]),
                     S("now.dirtyTotal", ["n": String(dirty)])]
        let sleeps = todays.filter { $0.type == "sleep" }
        if !sleeps.isEmpty {
            parts.append(sleepTotalText(count: sleeps.count,
                                        seconds: sleeps.reduce(0.0) { $0 + sleepSeconds($1) }))
        }
        return parts.joined(separator: " · ")
    }
    /// "3 sleeps · 5 h 20 m" (3 次睡觉 · 5小时20分).
    func sleepTotalText(count: Int, seconds: Double) -> String {
        S(count == 1 ? "now.sleepTotal.one" : "now.sleepTotal.other",
          ["n": String(count), "duration": durationText(seconds)])
    }
    /// The header's age; from two weeks on with the whole days beside it, "2个月3周（95天）"
    /// (owner's request, 25 Dec 2026). Days are counted on the calendar, as Growth.ageDays does
    /// for the chart, so a daylight-saving night cannot make the two disagree.
    var ageText: String {
        guard let born = child?.string("born"),
              let counted = Growth.ageDays(born: born, day: Names.dayOf(Date())) else { return "" }
        let days = max(0, counted)
        if days < 14 { return SP("age.daysOld", days) }
        let age = days < 91
            ? S("age.weeksDays", ["w": String(days / 7), "d": String(days % 7)])
            : S("age.monthsWeeks", ["m": String(days / 30), "w": String((days % 30) / 7)])
        return S("age.withDays", ["age": age, "n": String(days)])
    }

    /// The weight-for-age chart's points: the birth weight on the birth day, then every
    /// weighing by time, each rated against WS/T 423-2022 when the child's sex is set (a
    /// length- or head-only entry is not a point). Nil until the child has a birth date.
    func weightChart() -> WeightChart? {
        guard let c = child, let born = c.string("born"), Growth.ymd(born) != nil else { return nil }
        let rawSex = c.string("sex") ?? ""
        let sex: String? = (rawSex == "boy" || rawSex == "girl") ? rawSex : nil
        let std = Growth.standard
        var points: [WeightPoint] = []
        func add(day: String, grams: Double) {
            // Over a tonne is a typo, and would only stretch the axis past use.
            guard grams > 0, grams < 1_000_000, Growth.ymd(day) != nil else { return }
            let age = Growth.ageMonths(born: born, day: day)
            var z: Double? = nil
            var median: Double? = nil
            if let std = std, let age = age, let t = std.table(sex) {
                z = Growth.zScore(std, sex: sex, age: age, kg: grams / 1000)
                median = Growth.rowAt(t.p, t.ages, age)?[3]
            }
            let dayText = Names.dateOfDay(day).map { $0.formatted(.dateTime.year().month(.abbreviated).day()) } ?? day
            points.append(WeightPoint(id: points.count, day: day, dayText: dayText, grams: grams,
                                      ageMonths: age, ageText: growthAgeText(born: born, day: day),
                                      z: z, percentile: z.map { Growth.percentile($0) }, median: median))
        }
        let birthGrams: Double? = (c.body["birth_weight_g"] as? Double) ?? c.int("birth_weight_g").map { Double($0) }
        if let g = birthGrams { add(day: born, grams: g) }
        for rec in events where rec.type == "growth" {
            if let g = rec.number("weight_g") { add(day: rec.day, grams: g) }
        }
        return WeightChart(sex: sex, points: points)
    }
    /// "23 days old" in the first month, then "1 mo 23 d (54 days)": calendar months from the
    /// birth day, and the whole days beside them (the PC's growthAge).
    private func growthAgeText(born: String, day: String) -> String {
        guard let parts = Growth.ageParts(born: born, day: day) else { return "" }
        if parts.months == 0 { return SP("growth.ageDays", parts.days) }
        let age = S("growth.ageMonthsDays", ["m": String(parts.months), "d": String(parts.days)])
        guard let days = Growth.ageDays(born: born, day: day) else { return age }
        return S("age.withDays", ["age": age, "n": String(days)])
    }

    /// Hours since local midnight of a record's start, read off the time string itself (the
    /// writer's clock, never re-zoned).
    private func hourOf(_ rec: Record) -> Double? { hourOf(rec.time) }
    /// The wall clock written in the string, as the PC's hourOf reads it.
    private func hourOf(_ time: String?) -> Double? {
        guard let time = time, time.count >= 16,
              let h = Int(time.dropFirst(11).prefix(2)), let m = Int(time.dropFirst(14).prefix(2)) else { return nil }
        return Double(h) + Double(m) / 60
    }
    var hourNow: Double {
        let c = Calendar.current.dateComponents([.hour, .minute], from: Date())
        return Double(c.hour ?? 0) + Double(c.minute ?? 0) / 60
    }
    /// The last `n` local days, oldest first, for the Trends charts.
    func dailyStats(days n: Int) -> [DayStat] {
        let today = Names.dayOf(Date())
        let now = hourNow
        let nowDate = Date()
        // Every sleep that reaches into the window, by the days and hours its strings say.
        let first = Names.shiftDay(today, -(n - 1))
        var asleep: [(sd: String, sh: Double, ed: String, eh: Double)] = []
        for rec in events where rec.type == "sleep" {
            guard let sh = hourOf(rec) else { continue }
            let ed = rec.end.map { Names.localDate($0) } ?? today
            let eh: Double? = rec.end == nil ? now : hourOf(rec.end)
            guard let endHour = eh, ed >= first, rec.day <= today else { continue }
            asleep.append((sd: rec.day, sh: sh, ed: ed, eh: endHour))
        }
        var out: [DayStat] = []
        for back in stride(from: n - 1, through: 0, by: -1) {
            let day = Names.shiftDay(today, -back)
            let isToday = day == today
            let todays = events.filter { $0.day == day }
            let feeds = todays.filter { $0.type == "feed" }
            let diapers = todays.filter { $0.type == "diaper" }
            let timed = feeds.compactMap { rec -> (hour: Double, ml: Int)? in
                guard let h = hourOf(rec) else { return nil }
                return (hour: h, ml: Int(rec.bottleMl.rounded()))
            }.sorted { $0.hour < $1.hour }
            var intake = [IntakePoint(id: 0, hour: 0, ml: 0)]
            var running = 0
            for (i, feed) in timed.enumerated() {
                running += feed.ml
                intake.append(IntakePoint(id: i + 1, hour: feed.hour, ml: running))
            }
            let lastHour = intake.last?.hour ?? 0
            intake.append(IntakePoint(id: timed.count + 1, hour: isToday ? max(now, lastHour) : 24, ml: running))
            // No minutes counts 0. Capped before Int(), which traps on a huge double.
            var tummy = 0.0
            var sun = 0.0
            for rec in todays where rec.type == "tummy" {
                let m = max(0, rec.number("minutes") ?? 0)
                if rec.isSun { sun += m } else { tummy += m }
            }
            let spits = todays.filter { $0.type == "spitup" }
            let spitMl = spits.reduce(0.0) { $0 + max(0, $1.number("ml") ?? 0) }
            let sleeps = todays.filter { $0.type == "sleep" }
            let sleepSec = sleeps.reduce(0.0) { $0 + sleepSeconds($1, now: nowDate) }
            var spans: [SleepSpan] = []
            for s in asleep where s.sd <= day && day <= s.ed {
                let from = s.sd == day ? s.sh : 0
                let to = s.ed == day ? s.eh : 24
                if to > from { spans.append(SleepSpan(id: spans.count, from: from, to: to)) }
            }
            let parts = day.split(separator: "-")
            let label = parts.count == 3 ? "\(Int(parts[1]) ?? 0)/\(Int(parts[2]) ?? 0)" : day
            out.append(DayStat(day: day, label: label, isToday: isToday, feeds: feeds.count, ml: running,
                               wet: diapers.filter { $0.wet }.count, dirty: diapers.filter { $0.dirty }.count,
                               feedHours: timed.map { $0.hour },
                               wetHours: diapers.filter { $0.wet }.compactMap { hourOf($0) },
                               dirtyHours: diapers.filter { $0.dirty }.compactMap { hourOf($0) },
                               intake: intake,
                               tummyMin: Int(min(tummy, 1_000_000).rounded()),
                               sunMin: Int(min(sun, 1_000_000).rounded()),
                               spitups: spits.count,
                               spitupMl: Int(min(spitMl, 1_000_000).rounded()),
                               sleeps: sleeps.count,
                               sleepMin: Int(min(sleepSec / 60, 1_000_000).rounded()),
                               sleepSpans: spans))
        }
        return out
    }
    /// A day's cumulative ml at hour h, each feed's milk spread evenly over the gap before it
    /// (static/intake.js's curve(), case for case in tests/fixtures/intake_cases.json): a past
    /// day's feed a minute either side of now moves the forecast a little, not by a bottle.
    static func intakeCurve(_ pts: [IntakePoint], at h: Double) -> Double {
        var v = 0.0
        for (a, b) in zip(pts, pts.dropFirst()) {
            let rise = Double(b.ml - a.ml)
            if rise <= 0 { continue }
            if b.hour > a.hour {
                v += rise * min(1, max(0, (h - a.hour) / (b.hour - a.hour)))
            } else if h >= b.hour {
                v += rise
            }
        }
        return v
    }
    /// Where today's milk is heading: today so far, plus what the past days drank after this
    /// hour, plus the bottle due since today's last feed (at most one typical feed). The old
    /// soFar / usual-share rule read a late bottle as a small day (615 ml at 09:23 on 6 Dec,
    /// where every day that week was 858-1097). Nil until a past day has feeds.
    func intakeForecast(_ stats: [DayStat]) -> IntakeForecast? {
        guard let today = stats.last, today.isToday else { return nil }
        let past = stats.dropLast().filter { $0.ml > 0 }
        guard !past.isEmpty else { return nil }
        let now = hourNow
        let n = Double(past.count)
        let sum = Double(past.reduce(0) { $0 + $1.ml })
        var feeds = 0
        for d in past {
            for (a, b) in zip(d.intake, d.intake.dropFirst()) where b.ml > a.ml { feeds += 1 }
        }
        let fed = today.feedHours.filter { $0 <= now }
        let last = fed.max() ?? 0
        var after = 0.0
        var afterLast = 0.0
        for d in past {
            after += Double(d.ml) - AppModel.intakeCurve(d.intake, at: now)
            afterLast += Double(d.ml) - AppModel.intakeCurve(d.intake, at: last)
        }
        after /= n
        afterLast /= n
        let feedSize = feeds > 0 ? sum / Double(feeds) : 0
        let due = min(max(0, afterLast - after), feedSize)
        // Back from hours to a time today, for the line's locale-formatted "07:30".
        let minutes = Int((last * 60).rounded())
        let lastFeed = fed.isEmpty ? nil
            : Calendar.current.date(bySettingHour: minutes / 60, minute: minutes % 60, second: 0, of: Date())
        return IntakeForecast(soFar: today.ml, due: Int(due.rounded()),
                              lastFeed: lastFeed,
                              projectedTotal: Int((Double(today.ml) + due + after).rounded()),
                              averageTotal: Int((sum / n).rounded()), pastDays: past.count)
    }

    /// "made 120 ml / left 40 ml" for a feed that recorded its bottle, else nil; made in oz
    /// when this phone makes bottles in oz ("made 4 oz / left 40 ml").
    func madeLeftText(_ rec: Record) -> String? {
        guard let made = rec.madeMl, made > 0 else { return nil }
        let left = rec.leftoverMl ?? max(0, made - rec.bottleMl)
        let madeAmount = madeUnit == "oz" ? S("amount.oz", ["n": EntryDraft.ozText(made)])
                                          : S("amount.ml", ["n": String(Int(made.rounded()))])
        return S("day.madeLeft", ["made": madeAmount,
                                "left": S("amount.ml", ["n": String(Int(left.rounded()))])])
    }
    func typeName(_ type: String) -> String {
        switch type {
        case "feed": return S("log.feed")
        case "diaper": return S("type.diaper")
        case "note": return S("log.note")
        case "sleep": return S("log.sleep")
        case "pump": return S("log.pump")
        case "growth": return S("tab.growth")
        case "health": return S("tab.health")
        case "tummy": return S("type.tummy")
        case "spitup": return S("log.spitup")
        default: return type
        }
    }
    func timeText(_ date: Date?) -> String {
        date.map { $0.formatted(date: .omitted, time: .shortened) } ?? ""
    }
    func describe(_ rec: Record) -> String {
        switch rec.type {
        case "feed":
            let ml = Int(rec.bottleMl.rounded())
            var text = ml > 0 ? S("amount.ml", ["n": String(ml)]) : S("log.feed")
            if let f = rec.formula { text += " · " + f }
            return text
        case "diaper":
            let kind = rec.wet && rec.dirty ? S("describe.wetDirty") : (rec.dirty ? S("log.dirty") : S("log.wet"))
            var words = DiaperDetails(record: rec).words
            if rec.washed { words.append(S("describe.washed")) }
            return words.isEmpty ? kind : kind + " · " + words.joined(separator: DiaperDetails.separator)
        case "note":
            return rec.note.isEmpty ? S("log.note") : rec.note
        case "growth":
            var parts: [String] = []
            if let g = rec.number("weight_g"), g > 0 {
                parts.append(S("describe.weight", ["weight": S("amount.kg", ["n": String(format: "%.2f", (g / 10).rounded() / 100)])]))
            }
            if let l = rec.number("length_cm"), l > 0 { parts.append(S("describe.length", ["length": S("amount.cm", ["n": EntryDraft.trim(l)])])) }
            if let h = rec.number("head_cm"), h > 0 { parts.append(S("describe.head", ["head": S("amount.cm", ["n": EntryDraft.trim(h)])])) }
            return parts.isEmpty ? S("tab.growth") : parts.joined(separator: " · ")
        case "tummy":
            if let m = rec.number("minutes") {
                let n = EntryDraft.minutesString(m)
                return rec.isSun ? S("describe.sun", ["n": n]) : S("describe.tummy", ["n": n])
            }
            return rec.isSun ? S("tummy.sun") : S("type.tummy")
        case "spitup":
            if let ml = rec.number("ml") {
                return S("describe.spitup", ["amount": S("amount.ml", ["n": EntryDraft.minutesString(ml)])])
            }
            return S("log.spitup")
        case "sleep":
            let length = durationText(sleepSeconds(rec))
            var text = rec.isRunning ? S("describe.sleeping", ["duration": length])
                                     : S("describe.sleep", ["duration": length])
            if let place = rec.data["where"] as? String, !place.isEmpty { text += " · " + place }
            return text
        default:
            return typeName(rec.type)
        }
    }
    func sinceText(_ date: Date?) -> String {
        guard let date = date else { return "" }
        return S("since.ago", ["since": durationText(-date.timeIntervalSinceNow)])
    }
    /// "45 m", "1 h 20 m", "2 d 3 h" (45分 · 1小时20分 · 2天3小时), whole minutes cut down.
    func durationText(_ seconds: Double) -> String {
        let minutes = seconds.isFinite ? max(0, Int(min(seconds, 1e9) / 60)) : 0
        if minutes < 60 { return S("since.minutes", ["m": String(minutes)]) }
        if minutes < 1440 {
            return S("since.hoursMinutes", ["h": String(minutes / 60), "m": String(minutes % 60)])
        }
        return S("since.daysHours", ["d": String(minutes / 1440), "h": String((minutes % 1440) / 60)])
    }
    func icon(for rec: Record) -> String {
        switch rec.type {
        case "feed": return "drop.fill"
        case "diaper": return rec.dirty ? "cloud.fill" : "drop"
        case "note": return "note.text"
        case "sleep": return "moon.zzz.fill"
        case "pump": return "arrow.down.circle"
        case "growth": return "scalemass"
        case "tummy": return rec.isSun ? "sun.max.fill" : "figure.play"
        case "spitup": return "drop.triangle"
        default: return "cross.case"
        }
    }
    func color(for rec: Record) -> Color {
        switch rec.type {
        case "feed": return .blue
        case "diaper": return rec.dirty ? .brown : .teal
        case "sleep": return .indigo
        case "tummy": return rec.isSun ? .orange : .green
        case "spitup": return .purple
        default: return .secondary
        }
    }

    // -- writes: every one a new revision file, stamped alike (SPEC §3.1)

    /// `made` is the bottle prepared and `left` what was not drunk, both optional; a leftover not
    /// typed is worked out from the bottle and the amount drunk.
    @discardableResult
    func logFeed(ml: Int, formula: String, made: Int?, left: Int? = nil, time: Date, note: String, editing: Record? = nil) -> Record? {
        let portion: [String: Any] = ["kind": "formula", "ml": ml, "formula": orNull(formula)]
        var data: [String: Any] = ["bottles": [portion]]
        if let made = made, made > 0 {
            data["made_ml"] = made
            data["leftover_ml"] = left ?? max(0, made - ml)
        } else if let left = left, left > 0 {
            data["made_ml"] = NSNull()
            data["leftover_ml"] = left
        } else {
            data["made_ml"] = NSNull()
            data["leftover_ml"] = NSNull()
        }
        return write(type: "feed", time: time, data: data, note: note, editing: editing)
    }
    func logGrowth(weightG: Int?, lengthCm: Double?, headCm: Double?, time: Date, note: String, editing: Record? = nil) {
        let data: [String: Any] = ["weight_g": orNull(weightG.map { Double($0) }),
                                   "length_cm": orNull(lengthCm), "head_cm": orNull(headCm)]
        write(type: "growth", time: time, data: data, note: note, editing: editing)
    }
    /// Tummy time (抬头) or sun time (晒太阳), `activity` "tummy" or "sun": when it happened is
    /// the entry's time, how long is `minutes`.
    func logTummy(activity: String, minutes: Double?, time: Date, note: String, editing: Record? = nil) {
        let sun = activity == "sun"
        let written: String = sun ? "sun" : "tummy"
        let data: [String: Any] = ["minutes": orNull(minutes), "activity": written]
        let saved = write(type: "tummy", time: time, data: data, note: note, editing: editing)
        // The toast names what was logged: sun time is a tummy entry, but not tummy time.
        if sun && saved != nil {
            lastMessage = S("toast.saved", ["type": S("tummy.sun"), "time": timeText(time)])
        }
    }
    /// A spit-up (溢奶): its own entry, never part of a feed. `ml` is a guess and may be left out.
    func logSpitup(ml: Double?, time: Date, note: String, editing: Record? = nil) {
        write(type: "spitup", time: time, data: ["ml": orNull(ml)], note: note, editing: editing)
    }
    /// A sleep (睡觉): `end` nil is one still going — its timer runs until End sleep — else a
    /// finished sleep typed in with its start and end. `place` is the PC's Where.
    @discardableResult
    func logSleep(start: Date, end: Date?, place: String, note: String, editing: Record? = nil) -> Record? {
        let trimmed = place.trimmingCharacters(in: .whitespaces)
        var data: [String: Any] = ["where": orNull(trimmed), "timer": NSNull()]
        if end == nil { data["timer"] = ["running": true] as [String: Any] }
        let saved = write(type: "sleep", time: start, data: data, note: note, editing: editing,
                          setsEnd: true, end: end)
        if saved != nil && end == nil && editing == nil {
            lastMessage = S("siri.sleepStarted", ["time": timeText(start)])
        }
        return saved
    }
    /// Today's one tap: a sleep starting now, undoable while the toast shows.
    func startSleep() {
        guard runningSleep == nil else { return }
        undoable = logSleep(start: Date(), end: nil, place: "", note: "")
    }
    /// The running sleep stopped now (or at `at`), its place and note kept.
    func endSleep(_ rec: Record, at: Date = Date()) {
        guard let start = rec.instant else { return }
        // The End button takes the Start button's place on the row: the second half of a double
        // tap must not end the sleep it has just begun.
        if at.timeIntervalSince(start) < 3 { return }
        undoable = nil     // Undo deletes an entry; it must not take back a whole sleep
        let place = (rec.data["where"] as? String) ?? ""
        if logSleep(start: start, end: at, place: place, note: rec.note, editing: rec) != nil {
            lastMessage = S("siri.sleepStopped", ["duration": durationText(at.timeIntervalSince(start))])
        }
    }
    /// An edit starts from the entry's own data, so what the PC recorded (colour, rash...) stays.
    @discardableResult
    func logDiaper(wet: Bool, dirty: Bool, washed: Bool = false, details: DiaperDetails? = nil,
                   time: Date, note: String, editing: Record? = nil) -> Record? {
        var data = editing?.data ?? [:]
        data["wet"] = wet
        data["dirty"] = dirty
        data["washed"] = washed
        // The sheet passes every detail; the one-tap buttons, Siri and the watch pass none and
        // keep whatever the entry already had.
        if let det = details {
            data["color"] = det.color.map { $0 as Any } ?? NSNull()
            data["texture"] = det.texture.map { $0 as Any } ?? NSNull()
            data["size"] = det.size.map { $0 as Any } ?? NSNull()
            data["rash"] = det.rash
            data["blowout"] = det.blowout
        }
        return write(type: "diaper", time: time, data: data, note: note, editing: editing)
    }
    /// The toast's 洗屁股 after a one-tap diaper: the same diaper again with the bottom washed,
    /// still undoable while the toast shows.
    func markWashed() {
        guard let rec = undoable, rec.type == "diaper", !rec.washed else { return }
        undoable = logDiaper(wet: rec.wet, dirty: rec.dirty, washed: true, time: rec.instant ?? Date(),
                             note: rec.note, editing: rec)
    }
    /// The log bar's one tap: written now, undoable while the toast shows. A mis-tap at 3 a.m.
    /// is one more tap to take back; the journal keeps the tombstone with reason "undo".
    func logDiaperQuick(wet: Bool, dirty: Bool) {
        undoable = logDiaper(wet: wet, dirty: dirty, time: Date(), note: "")
    }
    func undo() {
        guard let rec = undoable else { return }
        undoable = nil
        delete(rec, reason: "undo")
    }
    func logNote(text: String, time: Date, editing: Record? = nil) {
        write(type: "note", time: time, data: [:], note: text, editing: editing)
    }
    /// A time or note change on a type this app has no editor for (sleep, pump, growth...).
    func saveOther(time: Date, note: String, editing: Record) {
        write(type: editing.type, time: time, data: [:], note: note, editing: editing)
    }
    func delete(_ rec: Record, reason: String = "swipe") {
        guard let id = rec.eventId else { return }
        var body = rec.body
        body["revision"] = journal.highestRevision(of: id) + 1
        body["deleted"] = true
        body["reason"] = reason
        body["edited_by"] = orNull(label)
        if stampAndWrite(&body) == nil { return }
        lastMessage = S("toast.deletedType", ["type": rec.isSun ? S("tummy.sun") : typeName(rec.type),
                                              "time": timeText(rec.instant)])
    }

    @discardableResult
    private func write(type: String, time: Date, data: [String: Any], note: String, editing: Record?,
                       setsEnd: Bool = false, end: Date? = nil) -> Record? {
        guard let childId = child?.childId else {
            lastMessage = folderMissing ? S("sync.folderUnavailable") : S("siri.noChildYet")
            return nil
        }
        var body: [String: Any]
        var merged: [String: Any]
        if let old = editing, let id = old.eventId {
            // A revision keeps everything it does not change, breast minutes and timers included.
            body = old.body
            body["revision"] = journal.highestRevision(of: id) + 1
            body["edited_by"] = orNull(label)
            if (body["logged_by"] as? String) == nil { body["logged_by"] = label.isEmpty ? "phone" : label }
            merged = old.type == type ? old.data : AppModel.defaults(for: type)
            if let endDate = Names.parseIso(old.end), endDate < time { body["end"] = NSNull() }
        } else {
            body = ["event_id": Names.newId("E"), "revision": 1, "deleted": false, "reason": NSNull(),
                    "logged_by": label.isEmpty ? "phone" : label, "edited_by": NSNull(), "end": NSNull()]
            merged = AppModel.defaults(for: type)
        }
        for (k, v) in data { merged[k] = v }
        body["child_id"] = childId
        body["type"] = type
        body["time"] = Names.isoLocal(time)
        body["data"] = merged
        body["note"] = note
        // A sleep says its end outright: none while it runs.
        if setsEnd {
            if let end = end { body["end"] = Names.isoLocal(end) } else { body["end"] = NSNull() }
        }
        let written = stampAndWrite(&body)
        // A failed write keeps its error on screen instead of "Saved".
        if written != nil {
            lastMessage = S("toast.saved", ["type": typeName(type), "time": timeText(time)])
        }
        return written
    }
    @discardableResult
    private func stampAndWrite(_ body: inout [String: Any]) -> Record? {
        body["device"] = device
        body["entered_from"] = "phone"
        body["created_at"] = Names.nowIso()
        if folderMissing {
            lastMessage = S("sync.folderUnavailable")
            return nil
        }
        var written: Record? = nil
        do {
            let rel = try journal.write(event: body)
            written = journal.records[rel]
        } catch {
            lastMessage = error.localizedDescription
        }
        refresh()
        // No sync to run: the file is in the folder, and iCloud carries it to the others.
        return written
    }
    /// The fixture's defaults for the types this app writes (tests/fixtures/data_cases.json).
    private static func defaults(for type: String) -> [String: Any] {
        switch type {
        case "feed":
            return ["breast": ["left_s": NSNull(), "right_s": NSNull(), "total_s": NSNull(),
                               "last_side": NSNull(), "approx": false] as [String: Any],
                    "bottles": [[String: Any]](), "made_ml": NSNull(), "leftover_ml": NSNull(), "timer": NSNull()]
        case "diaper":
            return ["wet": false, "dirty": false, "color": NSNull(), "texture": NSNull(), "size": NSNull(),
                    "rash": false, "blowout": false, "washed": false]
        case "note":
            return ["milestone": false]
        case "growth":
            return ["weight_g": NSNull(), "length_cm": NSNull(), "head_cm": NSNull()]
        case "tummy":
            return ["minutes": NSNull(), "activity": NSNull()]
        case "spitup":
            return ["ml": NSNull()]
        case "sleep":
            return ["where": NSNull(), "timer": NSNull()]
        default:
            return [:]
        }
    }
    private func orNull(_ s: String) -> Any {
        if s.isEmpty { return NSNull() }
        return s
    }
    private func orNull(_ x: Double?) -> Any {
        if let x = x, x > 0 { return x }
        return NSNull()
    }
}
