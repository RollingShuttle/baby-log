import SwiftUI
import UniformTypeIdentifiers

struct SettingsView: View {
    @EnvironmentObject var model: AppModel
    @State private var choosing = false
    @State private var pickFailed = false
    @State private var addingChild = false

    var body: some View {
        Form {
            storageSection
            if model.storage != "folder" {
                syncSection
            }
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
                } else if model.storage != "folder" {
                    Text(S("now.childCreatedOnPc")).foregroundStyle(.secondary)
                }
                Text(S("settings.thisPhone") + " · " + model.device).font(.footnote).foregroundStyle(.secondary)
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

    /// Where the journal lives: the iCloud folder the family shares, or OneDrive (the old way,
    /// kept until both phones have switched).
    private var storageSection: some View {
        Section(S("storage.title")) {
            if model.storage == "folder" {
                Text(S("storage.icloudFolder", ["name": model.folderName]))
                Text(model.statusText).font(.footnote).foregroundStyle(.secondary)
                Button(S("storage.reread")) { model.requestSync(after: 0) }
                    .disabled(model.busy)
                Text(S("storage.files", ["n": String(model.journal.fileCount)])).font(.footnote)
                if let at = model.lastFolderRead {
                    Text(S("storage.lastRead", ["time": at.formatted(date: .abbreviated, time: .shortened)]))
                        .font(.footnote)
                }
                Text(S("storage.shareHint")).font(.footnote).foregroundStyle(.secondary)
                Button(S("storage.changeFolder")) { choosing = true }
                Button(S("storage.switchToOneDrive")) { model.useOneDrive() }
            } else {
                Text(S("storage.oneDrive"))
                Button(S("storage.switchToFolder")) { choosing = true }
            }
            if pickFailed {
                Text(S("onboard.cannotOpen")).font(.footnote).foregroundStyle(.red)
            }
        }
    }

    /// The Microsoft sign-in and sync, in OneDrive mode only.
    private var syncSection: some View {
        Section(S("syncCard.title")) {
            if model.signedIn {
                Text(S("syncCard.signedInAs", ["who": model.auth.account ?? ""]))
                Button(S("syncCard.syncNow")) { model.requestSync(after: 0) }
                Button(S("syncCard.checkAll")) { model.checkEverything() }
                Button(S("syncCard.signOut"), role: .destructive) { model.signOut() }
            } else {
                Text(S("syncCard.notSignedIn")).foregroundStyle(.secondary)
                Button(S("syncCard.signInWithMicrosoft")) { model.signIn() }
            }
            Text(model.statusText).font(.footnote).foregroundStyle(.secondary)
            if let at = model.sync.state.lastSyncAt {
                Text(S("syncCard.lastSync", ["time": at.formatted(date: .abbreviated, time: .shortened)]))
                    .font(.footnote)
            }
            if !model.journal.pending.isEmpty {
                Text(S("syncCard.waiting", ["n": String(model.journal.pending.count)])).font(.footnote)
            }
            if let retry = model.sync.state.retry, !retry.isEmpty {
                Text(S("sync.retrying", ["n": String(retry.count)])).font(.footnote).foregroundStyle(.secondary)
            }
            if let error = model.sync.state.lastError {
                Text(error).font(.footnote).foregroundStyle(.red)
            }
        }
    }
}
