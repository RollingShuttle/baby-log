import Foundation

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

/// The local mirror of the OneDrive app folder (the same children/ and events/<day>/ files)
/// plus an outbox of the files this phone wrote and has not uploaded yet; or, with
/// `init(folder:)`, the iCloud folder the user chose, read and written in place with no outbox
/// (FolderStore). Files are immutable (CLAUDE.md rule 1): a change is a new file, and sync only
/// ever copies files across. Reading and parsing files is static and thread-safe so it can run
/// off the main thread; the index itself belongs to the main thread.
final class Journal {
    let root: URL
    /// The chosen iCloud folder: only children/ and events/ files are ever written into it.
    let isFolder: Bool
    private(set) var records: [String: Record] = [:]      // relative path -> record
    private(set) var pending: [String] = []               // relative paths awaiting upload
    private let fm = FileManager.default

    static func defaultRoot() -> URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return base.appendingPathComponent("BabyLog/journal", isDirectory: true)
    }

    init(root: URL = Journal.defaultRoot(), load: Bool = true) {
        self.root = root
        isFolder = false
        try? fm.createDirectory(at: root, withIntermediateDirectories: true)
        let outbox = root.appendingPathComponent("outbox.json")
        pending = (try? JSONDecoder().decode([String].self, from: Data(contentsOf: outbox))) ?? []
        if load { records = Journal.scan(root: root) }
    }
    /// The chosen folder. Nothing is created in it here: no outbox, no state file, and the
    /// children/ and events/ folders only when the first file goes into them. AppModel reads it
    /// (FolderStore.list, then `readAll`) and `install`s what it finds.
    init(folder: URL) {
        root = folder
        isFolder = true
    }

    /// Whether the mirror holds any journal file: an install from before the iCloud folder.
    static func hasFiles(root: URL) -> Bool {
        let fm = FileManager.default
        for sub in ["children", "events"] {
            if let names = try? fm.contentsOfDirectory(atPath: root.appendingPathComponent(sub).path), !names.isEmpty {
                return true
            }
        }
        return false
    }

    /// Every record on disk. Pure: safe to call from a background task at startup.
    static func scan(root: URL) -> [String: Record] {
        let fm = FileManager.default
        func list(_ rel: String) -> [String] {
            (try? fm.contentsOfDirectory(atPath: root.appendingPathComponent(rel).path)) ?? []
        }
        var found: [String] = []
        for name in list("children") where Names.parseName(name) != nil {
            found.append("children/" + name)
        }
        for day in list("events") where day.count == 10 {
            for name in list("events/" + day) where Names.parseName(name) != nil {
                found.append("events/" + day + "/" + name)
            }
        }
        return readAll(root: root, paths: found)
    }
    /// Read and parse `paths` under `root`. In the chosen folder (`folder`) each read is
    /// coordinated, and `cloud` marks files still in iCloud, whose reads wait for the download.
    static func readAll(root: URL, paths: [String], folder: Bool = false, cloud: Bool = false) -> [String: Record] {
        // Reading and parsing is most of a cold launch's wait, so it is spread over the
        // cores. Each lane takes every lanes-th path, not a folder: the import days hold hundreds
        // of files. A small journal stays on one lane, as before. Every path is unique and read
        // by one lane only, so the merge never has to choose. Downloads wait on the network,
        // not the cores, so even a few of them get a lane each.
        let lanes = cloud ? max(1, min(16, paths.count))
                          : max(1, min(ProcessInfo.processInfo.activeProcessorCount * 4, paths.count / 50))
        let results = ScanResults(lanes)
        DispatchQueue.concurrentPerform(iterations: lanes) { lane in
            var part: [String: Record] = [:]
            var i = lane
            while i < paths.count {
                let rec = folder ? Journal.readFolder(root: root, relative: paths[i], cloud: cloud)
                                 : Journal.read(root: root, relative: paths[i])
                if let rec = rec { part[paths[i]] = rec }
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
    static func read(root: URL, relative: String) -> Record? {
        guard let data = try? Data(contentsOf: root.appendingPathComponent(relative)) else { return nil }
        return parse(data: data, relative: relative)
    }
    /// Files of the chosen folder still in iCloud: every download asked for at once, then each
    /// read as it arrives.
    static func download(root: URL, paths: [String]) -> [String: Record] {
        FolderStore.startDownloads(root: root, paths: paths)
        return readAll(root: root, paths: paths, folder: true, cloud: true)
    }
    static func readFolder(root: URL, relative: String, cloud: Bool) -> Record? {
        guard let data = FolderStore.read(root: root, relative: relative, cloud: cloud) else { return nil }
        return parse(data: data, relative: relative)
    }
    static func parse(data: Data, relative: String) -> Record? {
        guard let obj = try? JSONSerialization.jsonObject(with: data),
              let dict = obj as? [String: Any] else { return nil }
        return Record(body: dict, file: String(relative.split(separator: "/").last ?? ""))
    }
    /// Write a downloaded file exactly as it came (pure, any thread); `insert` indexes it.
    static func writeFile(root: URL, relative: String, data: Data) throws {
        let url = root.appendingPathComponent(relative)
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try data.write(to: url, options: .atomic)
    }

    /// The startup scan arrives after the UI is live; a sync may have indexed files meanwhile,
    /// and both sides describe the same immutable file, so keep what is already there.
    func install(_ scanned: [String: Record]) {
        records.merge(scanned) { current, _ in current }
    }
    func insert(relative: String, record: Record) { records[relative] = record }
    func exists(_ relative: String) -> Bool {
        fm.fileExists(atPath: root.appendingPathComponent(relative).path)
    }
    func data(of relative: String) -> Data? { try? Data(contentsOf: root.appendingPathComponent(relative)) }

    /// Keep a downloaded file and index it (main thread).
    func store(relative: String, data: Data) throws {
        try Journal.writeFile(root: root, relative: relative, data: data)
        if let rec = Journal.parse(data: data, relative: relative) { records[relative] = rec }
    }
    /// Write one revision file into today's UTC folder and queue it for upload.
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
    /// The mirror keeps the file and queues it for upload; the chosen folder takes it straight
    /// in, and iCloud carries it to the other devices.
    private func writeNew(relative rel: String, body: [String: Any]) throws {
        let data = try JSONSerialization.data(withJSONObject: body, options: [.prettyPrinted, .sortedKeys])
        if isFolder {
            try FolderStore.write(root: root, relative: rel, data: data)
            if let rec = Journal.parse(data: data, relative: rel) { records[rel] = rec }
            return
        }
        try store(relative: rel, data: data)
        pending.append(rel)
        savePending()
    }
    func markUploaded(_ relative: String) {
        pending.removeAll { $0 == relative }
        savePending()
    }
    private func savePending() {
        if isFolder { return }      // nothing but journal files ever goes into the user's folder
        if let data = try? JSONEncoder().encode(pending) {
            try? data.write(to: root.appendingPathComponent("outbox.json"), options: .atomic)
        }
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
}
