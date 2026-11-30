import SwiftUI
import UniformTypeIdentifiers

/// The first run: choose the iCloud Drive folder the family shares, read it, then either find
/// the child already in it or start a new log with the child form. RootView shows this instead
/// of the tabs until "Start logging".
struct OnboardingView: View {
    @EnvironmentObject var model: AppModel
    let done: () -> Void
    @State private var choosing = false
    @State private var pickFailed = false
    @State private var created = false

    // Written out: the private state would make the memberwise init private to this file.
    init(done: @escaping () -> Void) {
        self.done = done
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(S("onboard.welcomeTitle")).font(.title2).fontWeight(.bold)
                        Text(S("onboard.welcomeBody")).foregroundStyle(.secondary)
                    }
                    .padding(.vertical, 4)
                }
                step
            }
            .navigationBarTitleDisplayMode(.inline)
        }
        .fileImporter(isPresented: $choosing, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let url):
                created = false
                pickFailed = !model.useFolder(url)
            case .failure:
                pickFailed = true
            }
        }
    }

    @ViewBuilder private var step: some View {
        if model.storage != "folder" || !model.hasFolder {
            // 1. Choose the folder (again, when the saved one cannot be opened).
            Section {
                Button(S("onboard.chooseFolder")) { choosing = true }
                    .fontWeight(.semibold)
                Text(S("onboard.chooseFolderHint")).font(.footnote).foregroundStyle(.secondary)
                if pickFailed || model.folderFailed {
                    Text(S("onboard.cannotOpen")).font(.footnote).foregroundStyle(.red)
                }
            }
        } else if model.folderFailed {
            Section {
                Text(S("onboard.cannotOpen")).foregroundStyle(.red)
                Button(S("onboard.chooseFolder")) { choosing = true }
                    .fontWeight(.semibold)
            }
        } else if !model.folderReady {
            // 2. Reading it (and fetching from iCloud what is not on this phone yet).
            Section {
                HStack(spacing: 10) {
                    ProgressView()
                    Text(model.downloading > 0 ? S("storage.downloading", ["n": String(model.downloading)])
                                               : S("onboard.reading"))
                }
                keepDownloaded
            }
        } else if let c = model.child {
            // 3a. The family's log is there, or the one just started.
            Section {
                if created {
                    Text(S("toast.childCreated", ["name": c.string("name") ?? ""]))
                } else {
                    Text(S("onboard.foundChild", ["name": c.string("name") ?? "",
                                                  "n": String(model.events.count)]))
                }
                keepDownloaded
                Button(S("onboard.start")) {
                    model.dismissKeepDownloaded()
                    done()
                }
                .fontWeight(.semibold)
            }
        } else {
            // 3b. An empty folder: a new log. A shared folder that has not finished arriving on
            // this phone looks empty too, so reading it again is offered before a second child.
            Section {
                Text(S("onboard.emptyFolder"))
                Text(S("storage.icloudFolder", ["name": model.folderName]))
                    .font(.footnote).foregroundStyle(.secondary)
                Button(S("storage.reread")) { model.requestSync(after: 0) }
                Button(S("storage.changeFolder")) { choosing = true }
                keepDownloaded
            }
            ChildForm(saved: { created = true })
        }
    }

    /// Keep Downloaded: the first files come down slowly from iCloud, and stay only if asked.
    private var keepDownloaded: some View {
        Text(S("storage.keepDownloaded")).font(.footnote).foregroundStyle(.secondary)
    }
}
