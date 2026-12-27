import SwiftUI

struct TodayView: View {
    @EnvironmentObject var model: AppModel
    @State private var draft: EntryDraft? = nil
    @State private var addingChild = false

    var body: some View {
        List {
            Section { syncPill }
            if model.storage == "folder" && !model.keepDownloadedSeen {
                Section { keepDownloadedCard }
            }
            Section { NowPanel(addChild: { addingChild = true }) }
            Section(header: dayHeader) {
                if model.loading {
                    Text(S("common.loading")).foregroundStyle(.secondary)
                } else if model.dayEvents.isEmpty {
                    Text(S("now.nothingLoggedYet")).foregroundStyle(.secondary)
                }
                ForEach(model.dayEvents, id: \.file) { rec in
                    Button {
                        draft = EntryDraft(editing: rec)
                    } label: {
                        EntryRow(rec: rec)
                    }
                    .buttonStyle(.plain)
                    .swipeActions(edge: .trailing) {
                        Button(role: .destructive) {
                            model.delete(rec)
                        } label: {
                            Label(S("swipe.delete"), systemImage: "trash")
                        }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .refreshable { await model.refreshNow() }
        .safeAreaInset(edge: .bottom) { logBar }
        .sheet(item: $draft) { d in EntrySheet(draft: d) }
        .sheet(isPresented: $addingChild) { ChildSheet() }
    }

    // A read of the folder now.
    private var syncPill: some View {
        Button {
            model.requestSync(after: 0)
        } label: {
            HStack {
                Image(systemName: pillIcon)
                Text(model.statusText).font(.footnote)
                Spacer()
                if model.busy { ProgressView() }
            }
        }
    }
    private var pillIcon: String {
        model.hasFolder && !model.folderFailed ? "icloud" : "icloud.slash"
    }
    /// Keep Downloaded, until dismissed; it comes back when a read finds old files off the phone.
    private var keepDownloadedCard: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label(S("storage.keepDownloadedTitle"), systemImage: "icloud.and.arrow.down")
                .font(.subheadline)
                .fontWeight(.semibold)
            if model.oldInCloud > 0 {
                Text(S("storage.notKeptDownloaded", ["n": String(model.oldInCloud)]))
                    .font(.footnote)
                    .foregroundStyle(.orange)
            }
            Text(S("storage.keepDownloaded"))
                .font(.footnote)
                .foregroundStyle(.secondary)
            Button(S("storage.gotIt")) { model.dismissKeepDownloaded() }
                .font(.footnote)
                .fontWeight(.semibold)
                .buttonStyle(.borderless)
        }
        .padding(.vertical, 2)
    }

    private var dayHeader: some View {
        HStack {
            Button {
                model.day = Names.shiftDay(model.day, -1)
            } label: {
                Image(systemName: "chevron.left")
            }
            Spacer()
            Text(dayTitle)
            Spacer()
            Button {
                model.day = Names.shiftDay(model.day, 1)
            } label: {
                Image(systemName: "chevron.right")
            }
            .disabled(model.day >= Names.dayOf(Date()))
        }
        .buttonStyle(.borderless)
    }
    private var dayTitle: String {
        guard let date = Names.dateOfDay(model.day) else { return model.day }
        var text = date.formatted(.dateTime.weekday(.abbreviated).month(.abbreviated).day())
        if model.day == Names.dayOf(Date()) { text += " · " + S("day.todayMark") }
        return text
    }

    // The log bar: a feed is chip -> Save in the sheet; a diaper is one tap, logged now.
    private var logBar: some View {
        HStack(spacing: 8) {
            Button {
                draft = feedDraft()
            } label: {
                Text(S("log.feed")).frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            Button {
                model.logDiaperQuick(wet: true, dirty: false)
            } label: {
                Text(S("log.wet")).frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
            Button {
                model.logDiaperQuick(wet: false, dirty: true)
            } label: {
                Text(S("log.dirty")).frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
            Button {
                model.logDiaperQuick(wet: true, dirty: true)
            } label: {
                Text(S("log.both")).frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
            Menu {
                // A sleep already going opens that one (to stop or correct it), never a second.
                Button {
                    draft = model.runningSleep.map { EntryDraft(editing: $0) } ?? EntryDraft(kind: "sleep")
                } label: {
                    Label(S("log.sleep"), systemImage: "moon.zzz.fill")
                }
                Button {
                    draft = EntryDraft(kind: "growth")
                } label: {
                    Label(S("log.weight"), systemImage: "scalemass")
                }
                Button {
                    draft = EntryDraft(kind: "tummy")
                } label: {
                    Label(S("log.tummy"), systemImage: "figure.play")
                }
                Button {
                    draft = EntryDraft(kind: "tummy", activity: "sun")
                } label: {
                    Label(S("tummy.sun"), systemImage: "sun.max.fill")
                }
                Button {
                    draft = EntryDraft(kind: "spitup")
                } label: {
                    Label(S("log.spitup"), systemImage: "drop.triangle")
                }
                Button {
                    draft = EntryDraft(kind: "note")
                } label: {
                    Label(S("log.note"), systemImage: "note.text")
                }
            } label: {
                Image(systemName: "ellipsis")
            }
            .buttonStyle(.bordered)
        }
        .controlSize(.large)
        .lineLimit(1)
        .minimumScaleFactor(0.7)     // five buttons across a phone: no wrapped CJK labels
        .disabled(model.child == nil)
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(.bar)
    }
    private func feedDraft() -> EntryDraft {
        let last = model.lastFeed
        return EntryDraft(kind: "feed",
                          ml: last.map { Int($0.bottleMl.rounded()) } ?? (model.quickAmounts.first ?? 60),
                          formula: model.formulaChoices.first ?? "")
    }
}

struct NowPanel: View {
    @EnvironmentObject var model: AppModel
    /// Opens the child form, offered when the journal is known to have no child.
    let addChild: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if let c = model.child {
                HStack {
                    Text(c.string("name") ?? "").font(.headline)
                    Spacer()
                    Text(model.ageText).foregroundStyle(.secondary)
                }
            } else if model.canCreateChild {
                Button(S("child.addChild")) { addChild() }
                    .buttonStyle(.borderless)
            } else {
                Text(model.statusText).font(.footnote).foregroundStyle(.secondary)
            }
            row(S("now.lastFeed"),
                model.lastFeed.map { model.sinceText($0.instant) + " · " + model.describe($0) } ?? S("now.noFeedYet"))
            row(S("now.lastDiaper"),
                model.lastDiaper.map { model.sinceText($0.instant) + " · " + model.describe($0) } ?? S("now.noDiaperYet"))
            if model.child != nil { sleepRow }
            Text(model.todayTotals).font(.footnote).foregroundStyle(.secondary)
        }
        .padding(.vertical, 4)
    }
    private func row(_ title: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value)
        }
    }
    /// Sleep: one tap starts the timer, one tap ends it; the length ticks while it runs.
    private var sleepRow: some View {
        TimelineView(.periodic(from: .now, by: 30)) { _ in
            HStack(spacing: 10) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(S("log.sleep")).font(.caption).foregroundStyle(.secondary)
                    if let run = model.runningSleep {
                        Text(model.describe(run))
                        Text(S("running.sleepingSince", ["time": model.timeText(run.instant)]))
                            .font(.footnote).foregroundStyle(.secondary)
                        // Over six hours: a timer someone forgot, never stopped for them.
                        if model.sleepSeconds(run) > 6 * 3600 {
                            Text(S("running.staleSleep")).font(.footnote).foregroundStyle(.orange)
                        }
                    } else if let last = model.lastSleep {
                        Text(model.describe(last))
                        if let woke = last.endInstant {
                            Text(S("sleep.wokeAgo", ["ago": model.sinceText(woke)]))
                                .font(.footnote).foregroundStyle(.secondary)
                        }
                    } else {
                        Text(S("sleep.noSleepYet"))
                    }
                }
                Spacer()
                if let run = model.runningSleep {
                    Button(S("sleep.endSleep")) { model.endSleep(run) }
                        .buttonStyle(.borderedProminent)
                } else {
                    Button(S("sleep.startNow")) { model.startSleep() }
                        .buttonStyle(.bordered)
                }
            }
            .tint(.indigo)
        }
    }
}

struct EntryRow: View {
    @EnvironmentObject var model: AppModel
    let rec: Record

    var body: some View {
        HStack(spacing: 10) {
            Text(model.timeText(rec.instant)).monospacedDigit().lineLimit(1).minimumScaleFactor(0.8)
                .frame(width: 84, alignment: .leading)
            Image(systemName: model.icon(for: rec)).foregroundStyle(model.color(for: rec)).frame(width: 22)
            VStack(alignment: .leading, spacing: 2) {
                Text(model.describe(rec))
                if !rec.note.isEmpty && rec.type != "note" {
                    Text(rec.note).font(.caption).foregroundStyle(.secondary)
                }
            }
            Spacer()
            Text(rec.editedBy ?? rec.loggedBy ?? "").font(.caption2).foregroundStyle(.tertiary)
        }
        .contentShape(Rectangle())
    }
}
