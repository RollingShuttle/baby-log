import Foundation
import Security

enum JournalError: Error {
    case badRecord
}

/// The scan's per-lane results, handed back under a lock (a class, not a captured var, so the
/// lanes never mutate shared state directly).
private final class ScanResults: @unchecked Sendable {
    private let lock = NSLock()
    private(set) var parts: [[String: Record]]

    init(_ n: Int) {
        parts = Array(repeating: [:], count: n)
    }
    func put(_ i: Int, _ part: [String: Record]) {
        lock.lock()
        parts[i] = part
        lock.unlock()
    }
}

/// The iCloud Drive folder the user chose (FolderStore): the same children/ and events/<day>/
/// files the PC and the other phone read, read and written in place. Files are immutable
/// (CLAUDE.md rule 1): a change is a new file. Reading and parsing are static and thread-safe
/// so they run off the main thread; the index itself belongs to the main thread.
final class Journal {
    let root: URL
    private(set) var records: [String: Record] = [:]      // relative path -> record

    /// Nothing is created in the folder here: no outbox, no state file, and the children/ and
    /// events/ folders only when the first file goes into them. AppModel fills the index (the
    /// cache, then FolderStore.list and `readAll`) and `install`s what it finds.
    init(folder: URL) {
        root = folder
    }

    /// Read and parse `paths` under `root`. Files already on this phone are read in batches,
    /// one coordinated read per batch; `cloud` marks files still in iCloud, whose reads each
    /// wait for a download, so they get a lane each (the wait is the network, not the cores).
    static func readAll(root: URL, paths: [String], cloud: Bool = false) -> [String: Record] {
        if paths.isEmpty { return [:] }
        if !cloud {
            var out: [String: Record] = [:]
            out.reserveCapacity(paths.count)
            for (rel, data) in FolderStore.readMany(root: root, paths: paths) {
                if let rec = parse(data: data, relative: rel) { out[rel] = rec }
            }
            return out
        }
        let lanes = max(1, min(16, paths.count))
        let results = ScanResults(lanes)
        DispatchQueue.concurrentPerform(iterations: lanes) { lane in
            var part: [String: Record] = [:]
            var i = lane
            while i < paths.count {
                if let data = FolderStore.read(root: root, relative: paths[i], cloud: true),
                   let rec = Journal.parse(data: data, relative: paths[i]) {
                    part[paths[i]] = rec
                }
                i += lanes
            }
            results.put(lane, part)
        }
        var out: [String: Record] = [:]
        out.reserveCapacity(paths.count)
        for part in results.parts {
            out.merge(part) { current, _ in current }
        }
        return out
    }
    /// Files of the folder still in iCloud: every download asked for at once, then each read
    /// as it arrives.
    static func download(root: URL, paths: [String]) -> [String: Record] {
        FolderStore.startDownloads(root: root, paths: paths)
        return readAll(root: root, paths: paths, cloud: true)
    }
    static func parse(data: Data, relative: String) -> Record? {
        guard let obj = try? JSONSerialization.jsonObject(with: data),
              let dict = obj as? [String: Any] else { return nil }
        return Record(body: dict, file: String(relative.split(separator: "/").last ?? ""))
    }

    /// A read arrives after the UI is live; this phone may have written files meanwhile, and
    /// both sides describe the same immutable file, so keep what is already there.
    func install(_ found: [String: Record]) {
        records.merge(found) { current, _ in current }
    }
    /// Write one revision file into today's UTC folder.
    @discardableResult
    func write(event body: [String: Any]) throws -> String {
        guard let id = body["event_id"] as? String, let rev = body["revision"] as? Int else {
            throw JournalError.badRecord
        }
        let rel = "events/" + Names.utcDate() + "/" + Names.fileName(id, rev)
        try writeNew(relative: rel, body: body)
        return rel
    }
    /// A child record into children/, the same way: the PC's shape (store.write_child).
    @discardableResult
    func write(child body: [String: Any]) throws -> String {
        guard let id = body["child_id"] as? String, let rev = body["revision"] as? Int else {
            throw JournalError.badRecord
        }
        let rel = "children/" + Names.fileName(id, rev)
        try writeNew(relative: rel, body: body)
        return rel
    }
    /// Straight into the folder; iCloud carries it to the other devices.
    private func writeNew(relative rel: String, body: [String: Any]) throws {
        let data = try JSONSerialization.data(withJSONObject: body, options: [.prettyPrinted, .sortedKeys])
        try FolderStore.write(root: root, relative: rel, data: data)
        if let rec = Journal.parse(data: data, relative: rel) { records[rel] = rec }
    }

    // -- resolved views

    var events: [Record] {
        Record.live(records.values.filter { $0.eventId != nil }, key: { $0.eventId })
    }
    /// Live children, oldest id first: the first one is the current child.
    var child: Record? {
        Record.live(records.values.filter { $0.childId != nil && $0.eventId == nil }, key: { $0.childId }).first
    }
    func resolved(_ eventId: String) -> Record? {
        Record.resolve(records.values.filter { $0.eventId == eventId }, key: { $0.eventId })[eventId]
    }
    func highestRevision(of eventId: String) -> Int {
        records.values.filter { $0.eventId == eventId }.map { $0.revision }.max() ?? 0
    }
    var fileCount: Int { records.count }

    // -- what the OneDrive version left on this phone (until 30 Nov 2026)

    /// Its local mirror of the OneDrive app folder, with the outbox and sync state in it.
    static func legacyRoot() -> URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return base.appendingPathComponent("BabyLog/journal", isDirectory: true)
    }
    /// Copy into the folder every event of `childId` that the mirror holds and the folder
    /// lacks (one logged on OneDrive and never uploaded), then delete the mirror. Only events
    /// of the folder's own child travel, never a child file, so a mirror can never add a second
    /// child. Returns how many were copied, or nil when a copy failed: the mirror is kept and
    /// the next launch tries again. Pure: any thread.
    static func retireMirror(into root: URL, known: Set<String>, childId: String) -> Int? {
        let legacy = legacyRoot()
        let fm = FileManager.default
        guard fm.fileExists(atPath: legacy.path) else { return 0 }
        var carried = 0
        let days = (try? fm.contentsOfDirectory(atPath: legacy.appendingPathComponent("events").path)) ?? []
        for day in days where day.count == 10 {
            let names = (try? fm.contentsOfDirectory(atPath: legacy.appendingPathComponent("events/" + day).path)) ?? []
            for name in names where Names.parseName(name) != nil {
                let rel = "events/" + day + "/" + name
                if known.contains(rel) || FolderStore.exists(root: root, relative: rel) { continue }
                guard let data = try? Data(contentsOf: legacy.appendingPathComponent(rel)),
                      let rec = parse(data: data, relative: rel), rec.childId == childId else { continue }
                do {
                    try FolderStore.write(root: root, relative: rel, data: data)
                    carried += 1
                } catch {
                    return nil
                }
            }
        }
        try? fm.removeItem(at: legacy)
        return carried
    }
    /// The Microsoft sign-in the OneDrive version kept in the keychain.
    static func forgetMicrosoft() {
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                    kSecAttrService as String: "com.rollingshuttle.babylog",
                                    kSecAttrAccount as String: "microsoft"]
        SecItemDelete(query as CFDictionary)
    }
}
