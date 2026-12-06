import SwiftUI
import UniformTypeIdentifiers

struct SettingsView: View {
    static let privacyURL = URL(string: "https://rollingshuttle.github.io/babylog-support/privacy")!
    static let helpURL = URL(string: "https://rollingshuttle.github.io/babylog-support/")!
    static var version: String {
        let info = Bundle.main.infoDictionary ?? [:]
        let short = info["CFBundleShortVersionString"] as? String ?? "?"
        let build = info["CFBundleVersion"] as? String ?? "?"
        return "\(short) (\(build))"
    }

    @EnvironmentObject var model: AppModel
    @State private var choosing = false
    @State private var pickFailed = false
    @State private var addingChild = false

    var body: some View {
        Form {
            storageSection
            Section(S("label.title")) {
                TextField(S("settings.labelPlaceholder"), text: $model.label)
                HStack {
                    Button(S("label.dad")) { model.label = "Dad" }
                    Button(S("label.mom")) { model.label = "Mom" }
                }
                .buttonStyle(.bordered)
            }
            Section(S("settings.quickAmounts")) {
                Stepper(S("settings.rangeFrom") + ": \(model.quickFrom)", value: $model.quickFrom, in: 10...400, step: 5)
                Stepper(S("settings.rangeTo") + ": \(model.quickTo)", value: $model.quickTo, in: 10...400, step: 5)
                Stepper(S("settings.rangeStep") + ": \(model.quickStep)", value: $model.quickStep, in: 5...50, step: 5)
                Text(model.quickAmounts.map { String($0) }.joined(separator: " · "))
                    .font(.footnote).foregroundStyle(.secondary)
                // Only the bottle made; leftover and the amount drunk stay ml.
                Picker(S("settings.madeUnit"), selection: $model.madeUnit) {
                    Text(S("settings.unitMl")).tag("ml")
                    Text(S("settings.unitOz")).tag("oz")
                }
            }
            Section(S("settings.language")) {
                Picker(S("settings.language"), selection: $model.language) {
                    Text(S("settings.languageFollowPhone")).tag("")
                    Text(S("settings.languageEnglish")).tag("en")
                    Text(S("settings.languageChinese")).tag("zh-Hans")
                }
                .pickerStyle(.inline)
                .labelsHidden()
            }
            Section(S("child.showing")) {
                if let c = model.child {
                    Text((c.string("name") ?? "") + " · " + (c.string("born") ?? ""))
                } else if model.canCreateChild {
                    Button(S("child.addChild")) { addingChild = true }
                }
                Text(S("settings.thisPhone") + " · " + model.device).font(.footnote).foregroundStyle(.secondary)
            }
            // App Review wants the privacy policy reachable inside the app as well as on the
            // listing (5.1.1). Both pages live in the separate babylog-support repository.
            Section(S("about.title")) {
                Link(S("about.privacy"), destination: Self.privacyURL)
                Link(S("about.help"), destination: Self.helpURL)
                Text(S("about.version", ["version": Self.version])).font(.footnote).foregroundStyle(.secondary)
            }
        }
        .navigationTitle(S("tab.settings"))
        .fileImporter(isPresented: $choosing, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let url):
                pickFailed = !model.useFolder(url)
            case .failure:
                pickFailed = true
            }
        }
        .sheet(isPresented: $addingChild) { ChildSheet() }
    }

    /// Where the journal lives: the iCloud folder the family shares.
    private var storageSection: some View {
        Section(S("storage.title")) {
            if model.storage == "folder" {
                Text(S("storage.icloudFolder", ["name": model.folderName]))
                Text(model.statusText).font(.footnote).foregroundStyle(.secondary)
                if model.waitingUpload > 0 {
                    Text(S("storage.uploadHint")).font(.footnote).foregroundStyle(.orange)
                }
                if let problem = model.uploadError {
                    Text(S("storage.uploadError", ["error": problem])).font(.footnote).foregroundStyle(.red)
                }
                Button(S("storage.reread")) { model.requestSync(after: 0) }
                    .disabled(model.busy)
                Text(S("storage.files", ["n": String(model.journal.fileCount)])).font(.footnote)
                if let at = model.lastFolderRead {
                    Text(S("storage.lastRead", ["time": at.formatted(date: .abbreviated, time: .shortened)]))
                        .font(.footnote)
                }
                if model.oldInCloud > 0 {
                    Text(S("storage.notKeptDownloaded", ["n": String(model.oldInCloud)]))
                        .font(.footnote).foregroundStyle(.orange)
                }
                Text(S("storage.keepDownloaded")).font(.footnote).foregroundStyle(.secondary)
                Text(S("storage.shareHint")).font(.footnote).foregroundStyle(.secondary)
                Button(S("storage.changeFolder")) { choosing = true }
            } else {
                Button(S("onboard.chooseFolder")) { choosing = true }
            }
            if pickFailed {
                Text(S("onboard.cannotOpen")).font(.footnote).foregroundStyle(.red)
            }
        }
    }
}
