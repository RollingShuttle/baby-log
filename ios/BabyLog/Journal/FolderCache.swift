import Foundation

/// The folder's journal files as this phone last read them, kept in the app's own storage
/// (never in the user's folder). Journal files never change once written, so a file read once
/// never has to be read again: a launch reads this one file, lists the folder, and reads only
/// the names it has not seen. Keyed by the folder's path, so another folder starts empty.
enum FolderCache {
    private static let version = 1

    private static var url: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return base.appendingPathComponent("BabyLog/folder-cache.json")
    }
    /// The same folder reached as /var/... or /private/var/... is one folder.
    private static func key(_ root: URL) -> String {
        root.resolvingSymlinksInPath().path
    }

    /// The records kept for `root`; none when there is no cache, or it is another folder's.
    static func load(root: URL) -> [String: Record] {
        guard let data = try? Data(contentsOf: url),
              let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any],
              (obj["v"] as? Int) == version, (obj["folder"] as? String) == key(root),
              let files = obj["files"] as? [String: [String: Any]] else { return [:] }
        var out: [String: Record] = [:]
        out.reserveCapacity(files.count)
        for (rel, body) in files {
            guard let name = rel.split(separator: "/").last.map(String.init),
                  Names.parseName(name) != nil else { continue }
            out[rel] = Record(body: body, file: name)
        }
        return out
    }

    /// Keep `records` for `root`, written whole and atomically (any thread).
    static func save(root: URL, records: [String: Record]) {
        var files: [String: Any] = [:]
        for (rel, rec) in records { files[rel] = rec.body }
        let obj: [String: Any] = ["v": version, "folder": key(root), "files": files]
        guard JSONSerialization.isValidJSONObject(obj),
              let data = try? JSONSerialization.data(withJSONObject: obj) else { return }
        try? FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: url, options: .atomic)
    }
}
