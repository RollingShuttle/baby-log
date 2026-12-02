import Foundation

/// The iCloud Drive folder the user chose in the Files picker, holding the journal's children/
/// and events/<day>/ files. The family shares it in the Files app, so both phones and the PC
/// (iCloud for Windows) see one journal; nothing here talks to a server.
/// The choice is kept as a bookmark, and access to it is held for the life of the process.
/// Every read and write is coordinated: a file the other phone wrote may still be in iCloud
/// only, and a coordinated read is what downloads it and waits.
enum FolderStore {
    private static let bookmarkKey = "bl.folder_bookmark"
    private static let nameKey = "bl.folder_name"
    /// A read of a file still in iCloud gives up after this long, so a download that never
    /// finishes (offline) cannot hold a reading lane for good; the next read tries again.
    static let downloadWait: Double = 120
    /// The folder whose security scope this process holds (main thread only).
    private static var held: URL? = nil

    /// What a read of the folder found that is not indexed yet, as relative paths with real
    /// names ("events/<day>/<file>"): files already on this phone, and files still in iCloud.
    struct Listing: Sendable {
        var local: [String] = []
        var cloud: [String] = []
    }

    /// The folder's name, for Settings ("" before one is chosen).
    static var name: String { UserDefaults.standard.string(forKey: nameKey) ?? "" }

    /// Keep the folder the picker returned. The picker's URL is security-scoped: access starts
    /// before the bookmark is made and is kept, so the read that follows needs nothing more.
    /// Nil when the folder cannot be opened.
    static func save(_ url: URL) -> URL? {
        guard url.startAccessingSecurityScopedResource() else { return nil }
        let data: Data
        do {
            data = try url.bookmarkData(options: [], includingResourceValuesForKeys: nil, relativeTo: nil)
        } catch {
            url.stopAccessingSecurityScopedResource()
            return nil
        }
        UserDefaults.standard.set(data, forKey: bookmarkKey)
        UserDefaults.standard.set(url.lastPathComponent, forKey: nameKey)
        if let previous = held, previous != url { previous.stopAccessingSecurityScopedResource() }
        held = url
        return url
    }

    /// The saved folder with access started, or nil when there is none or it cannot be had
    /// (moved to the trash, iCloud signed out, the share withdrawn).
    static func resolve() -> URL? {
        if let url = held { return url }
        guard let data = UserDefaults.standard.data(forKey: bookmarkKey) else { return nil }
        var stale = false
        guard let url = try? URL(resolvingBookmarkData: data, options: [], relativeTo: nil,
                                 bookmarkDataIsStale: &stale) else { return nil }
        guard url.startAccessingSecurityScopedResource() else { return nil }
        // A renamed or moved folder still resolves, with a stale bookmark: write a fresh one.
        if stale, let fresh = try? url.bookmarkData(options: [], includingResourceValuesForKeys: nil, relativeTo: nil) {
            UserDefaults.standard.set(fresh, forKey: bookmarkKey)
            UserDefaults.standard.set(url.lastPathComponent, forKey: nameKey)
        }
        held = url
        return url
    }

    // -- the files (pure: any thread)

    /// The journal files under `root` that are not in `known`, or nil when the folder itself
    /// cannot be listed. The listing is a coordinated read for metadata only, which never
    /// downloads anything; if iCloud keeps it waiting, the folder is listed as it stands.
    static func list(root: URL, skipping known: Set<String>) -> Listing? {
        var out: Listing? = nil
        let coordinator = NSFileCoordinator(filePresenter: nil)
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 30) {
            coordinator.cancel()
        }
        coordinator.coordinate(readingItemAt: root, options: .immediatelyAvailableMetadataOnly, error: nil) { dir in
            out = listNow(dir, skipping: known)
        }
        if let found = out { return found }
        return listNow(root, skipping: known)
    }

    /// A file still in iCloud is listed under its real name with no data in it, or, on older
    /// systems, as a hidden ".<name>.icloud" stand-in; both come back under the real name, in
    /// `cloud`. Every subfolder of events/ is a day, as the PC reads them: a "2026-11-30 2"
    /// that iCloud made when two phones created one day's folder at once is read, not lost.
    private static func listNow(_ root: URL, skipping known: Set<String>) -> Listing? {
        let fm = FileManager.default
        guard (try? fm.contentsOfDirectory(atPath: root.path)) != nil else { return nil }
        var found: [String: Bool] = [:]      // relative path -> still in iCloud only
        func names(_ rel: String) -> [String] {
            (try? fm.contentsOfDirectory(atPath: root.appendingPathComponent(rel).path)) ?? []
        }
        func add(_ folder: String, _ raw: String) {
            var name = raw
            var cloud = false
            if raw.hasPrefix(".") && raw.hasSuffix(".icloud") {
                name = String(raw.dropFirst().dropLast(7))
                cloud = true
            }
            guard Names.parseName(name) != nil else { return }
            let rel = folder + "/" + name
            if known.contains(rel) { return }
            if !cloud && !isDownloaded(root.appendingPathComponent(rel)) { cloud = true }
            // Mid-download a file can be listed twice (stand-in and real name); the real one wins.
            if let was = found[rel] {
                found[rel] = was && cloud
            } else {
                found[rel] = cloud
            }
        }
        for raw in names("children") { add("children", raw) }
        for day in names("events") where !day.hasPrefix(".") {
            for raw in names("events/" + day) { add("events/" + day, raw) }
        }
        var out = Listing()
        // Sorted, so children/ comes first: the child is known before the events are.
        for rel in found.keys.sorted() {
            if found[rel] == true {
                out.cloud.append(rel)
            } else {
                out.local.append(rel)
            }
        }
        return out
    }

    /// False only when iCloud says the file's data is not on this phone yet.
    private static func isDownloaded(_ url: URL) -> Bool {
        guard let values = try? url.resourceValues(forKeys: [.ubiquitousItemDownloadingStatusKey]),
              let status = values.ubiquitousItemDownloadingStatus else { return true }
        return status != .notDownloaded
    }

    /// Whether the folder has `relative`, on this phone or still in iCloud (where an older
    /// system shows it as a hidden ".<name>.icloud" stand-in).
    static func exists(root: URL, relative: String) -> Bool {
        let url = root.appendingPathComponent(relative)
        if FileManager.default.fileExists(atPath: url.path) { return true }
        let standIn = url.deletingLastPathComponent().appendingPathComponent("." + url.lastPathComponent + ".icloud")
        return FileManager.default.fileExists(atPath: standIn.path)
    }

    /// A file iCloud would long since have brought to this phone if the folder were kept
    /// downloaded: the child file, or an event in a day folder (UTC) before `cutoff`.
    static func isOld(_ relative: String, before cutoff: String) -> Bool {
        if relative.hasPrefix("children/") { return true }
        let parts = relative.split(separator: "/")
        return parts.count == 3 && String(parts[1]) < cutoff
    }

    /// Of `paths` (files this phone wrote), how many iCloud has not uploaded yet, and the first
    /// upload error it reports (the owner's iCloud storage full, say). Reads status only; a
    /// folder outside iCloud reports nothing.
    static func uploadState(root: URL, paths: [String]) -> (waiting: Int, error: String?) {
        var waiting = 0
        var error: String? = nil
        for rel in paths {
            let url = root.appendingPathComponent(rel)
            guard let values = try? url.resourceValues(forKeys: [.ubiquitousItemIsUploadedKey,
                                                                .ubiquitousItemUploadingErrorKey]) else { continue }
            if values.ubiquitousItemIsUploaded == false {
                waiting += 1
                if error == nil, let problem = values.ubiquitousItemUploadingError {
                    error = problem.localizedDescription
                }
            }
        }
        return (waiting, error)
    }

    /// Ask iCloud for every file at once, so the reads that follow mostly find them arriving.
    static func startDownloads(root: URL, paths: [String]) {
        for rel in paths {
            try? FileManager.default.startDownloadingUbiquitousItem(at: root.appendingPathComponent(rel))
        }
    }

    /// One file's bytes through a coordinated read, which downloads a file still in iCloud and
    /// waits for it. Nil when it cannot be had now; the next read of the folder tries again.
    static func read(root: URL, relative: String, cloud: Bool) -> Data? {
        let url = root.appendingPathComponent(relative)
        let coordinator = NSFileCoordinator(filePresenter: nil)
        if cloud {
            DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + downloadWait) {
                coordinator.cancel()
            }
        }
        var data: Data? = nil
        coordinator.coordinate(readingItemAt: url, options: [], error: nil) { readURL in
            data = try? Data(contentsOf: readURL)
        }
        return data
    }

    /// Files already on this phone, read under one coordination per batch instead of one per
    /// file: the first read of a folder is a couple of thousand files, and each coordination is
    /// a round trip to the system. A batch not granted in time (a file in it was not on the
    /// phone after all, and its download holds the batch) is read file by file instead.
    static func readMany(root: URL, paths: [String]) -> [String: Data] {
        let found = Collected()
        let queue = OperationQueue()
        let batch = 200
        var start = 0
        while start < paths.count {
            let chunk = Array(paths[start ..< min(start + batch, paths.count)])
            start += batch
            let intents = chunk.map { NSFileAccessIntent.readingIntent(with: root.appendingPathComponent($0), options: []) }
            let coordinator = NSFileCoordinator(filePresenter: nil)
            let done = DispatchSemaphore(value: 0)
            coordinator.coordinate(with: intents, queue: queue) { error in
                if error == nil {
                    DispatchQueue.concurrentPerform(iterations: intents.count) { i in
                        if let data = try? Data(contentsOf: intents[i].url) { found.put(chunk[i], data) }
                    }
                }
                done.signal()
            }
            if done.wait(timeout: .now() + 20) == .timedOut {
                coordinator.cancel()
                _ = done.wait(timeout: .now() + 5)
            }
            for rel in chunk where !found.has(rel) {
                if let data = read(root: root, relative: rel, cloud: true) { found.put(rel, data) }
            }
        }
        return found.all
    }

    /// Write one new file, creating its day folder when needed; both steps coordinated, so
    /// iCloud never uploads half a file.
    static func write(root: URL, relative: String, data: Data) throws {
        let url = root.appendingPathComponent(relative)
        let folder = url.deletingLastPathComponent()
        let coordinator = NSFileCoordinator(filePresenter: nil)
        var coordError: NSError? = nil
        var failure: Error? = nil
        if !FileManager.default.fileExists(atPath: folder.path) {
            coordinator.coordinate(writingItemAt: folder, options: [], error: &coordError) { target in
                do {
                    try FileManager.default.createDirectory(at: target, withIntermediateDirectories: true)
                } catch let problem {
                    failure = problem
                }
            }
            if let e = coordError { throw e }
            if let e = failure { throw e }
        }
        coordinator.coordinate(writingItemAt: url, options: .forReplacing, error: &coordError) { target in
            do {
                try data.write(to: target, options: .atomic)
            } catch let problem {
                failure = problem
            }
        }
        if let e = coordError { throw e }
        if let e = failure { throw e }
    }
}

/// What the lanes of a batched read found, under a lock.
private final class Collected: @unchecked Sendable {
    private let lock = NSLock()
    private var files: [String: Data] = [:]

    func put(_ rel: String, _ data: Data) {
        lock.lock()
        files[rel] = data
        lock.unlock()
    }
    func has(_ rel: String) -> Bool {
        lock.lock()
        defer { lock.unlock() }
        return files[rel] != nil
    }
    var all: [String: Data] {
        lock.lock()
        defer { lock.unlock() }
        return files
    }
}

/// Tells the model when something in the chosen folder changes (the other phone's entry
/// arriving through iCloud, the PC's through iCloud for Windows), so it is read within seconds
/// instead of at the next minute's read. Registered only while the app is in front: a file
/// presenter in a suspended app can hold up the coordinated writes of iCloud and other apps.
final class FolderWatcher: NSObject, NSFilePresenter {
    private let url: URL
    private let queue: OperationQueue
    private let onChange: @Sendable () -> Void
    private var active = false

    init(url: URL, onChange: @escaping @Sendable () -> Void) {
        self.url = url
        self.onChange = onChange
        queue = OperationQueue()
        queue.maxConcurrentOperationCount = 1
        super.init()
    }

    var presentedItemURL: URL? { url }
    var presentedItemOperationQueue: OperationQueue { queue }

    /// Main thread only.
    func start() {
        if active { return }
        active = true
        NSFileCoordinator.addFilePresenter(self)
    }
    func stop() {
        if !active { return }
        active = false
        NSFileCoordinator.removeFilePresenter(self)
    }

    func presentedSubitemDidAppear(at url: URL) { onChange() }
    func presentedSubitemDidChange(at url: URL) { onChange() }
    func presentedItemDidChange() { onChange() }
}
