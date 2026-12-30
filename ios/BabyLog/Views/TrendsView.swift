import Charts
import SwiftUI

/// Two pages behind a switch at the top. Feeding (the default): the last 7 or 14 days as
/// charts: bottle ml, feeds, diapers (wet and dirty stacked), sleep hours, tummy and sun minutes (stacked), the day's milk
/// as a cumulative line per day with a forecast for the rest of today, and the 24-hour rhythm (feeds, wet,
/// dirty as dots by time of day, sleep as bars, or all), then the same numbers as a table. Day labels are "M/d" strings, so those axes are categorical and keep their order.
/// Weight: weight for age against China's standard (WeightForAgeSection).
struct TrendsView: View {
    @EnvironmentObject var model: AppModel
    @State private var span = 7
    // Kept, as the PC keeps its Show sleep switch: whoever looks at sleep looks at it every time.
    @AppStorage("bl.rhythm_kind") private var rhythmKind = "feed"
    @State private var growthRange: Int? = nil     // nil: the default for the latest weighing
    @State private var page = "feeding"            // "feeding" or "weight"

    var body: some View {
        List {
            // Feeding first: it is what the parents look at every day. Weight is one tap away,
            // and only the shown page is computed.
            Section {
                Picker(S("tab.trends"), selection: $page) {
                    Text(S("day.feeding")).tag("feeding")
                    Text(S("log.weight")).tag("weight")
                }
                .pickerStyle(.segmented)
                .labelsHidden()
            }
            if page == "weight" {
                weightSections
            } else {
                feedingSections
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(S("tab.trends"))
        .navigationBarTitleDisplayMode(.inline)
    }

    @ViewBuilder private var weightSections: some View {
        if let w = model.weightChart() {
            WeightForAgeSection(chart: w, range: $growthRange)
        } else {
            Section {
                Text(S("growth.noWeightsYet")).foregroundStyle(.secondary)
            }
        }
    }

    @ViewBuilder private var feedingSections: some View {
        let stats = model.dailyStats(days: span)
        let labels = stats.map { $0.label }
        // Six past days whichever span is shown, as the PC: thirteen lagged a growing baby (a
        // backtest on 30 Dec 2026: off by 69 ml against 66, and 10 ml low on average).
        let forecast = model.intakeForecast(Array(stats.suffix(7)))
        Section {
            Picker(S("tab.trends"), selection: $span) {
                Text(S("trends.last7Days")).tag(7)
                Text(S("trends.last14Days")).tag(14)
            }
            .pickerStyle(.segmented)
            .labelsHidden()
        }
        Section(S("trends.bottlePerDay")) {
            Chart(stats) { d in
                BarMark(x: .value("day", d.label), y: .value("ml", d.ml))
                    .foregroundStyle(Color.blue)
                    .annotation(position: .top) {
                        Text(d.ml > 0 ? String(d.ml) : "").font(.caption2).foregroundStyle(.secondary)
                    }
            }
            .chartXScale(domain: labels)
            .frame(height: 170)
        }
        Section(header: Text(S("trends.intakeTitle")), footer: Text(S("trends.intakeSub"))) {
            Chart {
                ForEach(stats) { d in
                    ForEach(stairs(d.intake)) { pt in
                        LineMark(x: .value("hour", pt.hour), y: .value("ml", pt.ml), series: .value("day", d.label))
                            .foregroundStyle(d.isToday ? Color.blue : Color.gray.opacity(0.35))
                            .lineStyle(StrokeStyle(lineWidth: d.isToday ? 3 : 1))
                    }
                }
                RuleMark(x: .value("now", model.hourNow))
                    .foregroundStyle(Color.orange.opacity(0.7))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
            }
            .chartXScale(domain: 0...24)
            .chartXAxis { AxisMarks(values: [0, 6, 12, 18, 24]) }
            .frame(height: 200)
            if let f = forecast {
                forecastText(f)
            }
        }
        Section(S("trends.feedsPerDay")) {
            Chart(stats) { d in
                BarMark(x: .value("day", d.label), y: .value("n", d.feeds))
                    .foregroundStyle(Color.blue.opacity(0.55))
            }
            .chartXScale(domain: labels)
            .frame(height: 120)
        }
        Section(S("trends.diapersPerDay")) {
            Chart {
                ForEach(stats) { d in
                    BarMark(x: .value("day", d.label), y: .value("n", d.wet))
                        .foregroundStyle(by: .value("kind", S("log.wet")))
                    BarMark(x: .value("day", d.label), y: .value("n", d.dirty))
                        .foregroundStyle(by: .value("kind", S("log.dirty")))
                }
            }
            .chartForegroundStyleScale([S("log.wet"): Color.teal, S("log.dirty"): Color.brown])
            .chartXScale(domain: labels)
            .frame(height: 140)
        }
        Section(header: Text(S("trends.sleepPerDay")), footer: Text(S("trends.sleepSub"))) {
            Chart(stats) { d in
                BarMark(x: .value("day", d.label), y: .value("h", Double(d.sleepMin) / 60))
                    .foregroundStyle(Color.indigo.opacity(0.7))
                    .annotation(position: .top) {
                        Text(sleepLabel(d)).font(.caption2).foregroundStyle(.secondary)
                    }
            }
            .chartXScale(domain: labels)
            .frame(height: 150)
        }
        Section(S("trends.tummySunPerDay")) {
            Chart {
                ForEach(stats) { d in
                    BarMark(x: .value("day", d.label), y: .value("min", d.tummyMin))
                        .foregroundStyle(by: .value("kind", S("log.tummy")))
                    // Stacked on the tummy bar, so its top is the day's total: the label goes there.
                    BarMark(x: .value("day", d.label), y: .value("min", d.sunMin))
                        .foregroundStyle(by: .value("kind", S("tummy.sun")))
                        .annotation(position: .top) {
                            Text(tummyLabel(d)).font(.caption2).foregroundStyle(.secondary)
                        }
                }
            }
            .chartForegroundStyleScale([S("log.tummy"): Color.green, S("tummy.sun"): Color.orange])
            .chartXScale(domain: labels)
            .frame(height: 160)
        }
        Section(S("trends.spitupPerDay")) {
            Chart(stats) { d in
                BarMark(x: .value("day", d.label), y: .value("ml", d.spitupMl))
                    .foregroundStyle(Color.purple.opacity(0.55))
                    .annotation(position: .top) {
                        Text(spitupLabel(d)).font(.caption2).foregroundStyle(.secondary)
                    }
            }
            .chartXScale(domain: labels)
            .frame(height: 120)
        }
        Section(header: Text(S("trends.rhythm")), footer: Text(S("trends.rhythmPhone"))) {
            Picker(S("trends.rhythm"), selection: $rhythmKind) {
                Text(S("log.feed")).tag("feed")
                Text(S("log.wet")).tag("wet")
                Text(S("log.dirty")).tag("dirty")
                Text(S("log.sleep")).tag("sleep")
                Text(S("trends.rhythmAll")).tag("all")
            }
            .pickerStyle(.segmented)
            .labelsHidden()
            Chart {
                ForEach(stats) { d in
                    // Under the dots, so a diaper changed in the night still shows on its sleep.
                    ForEach(showsSleep ? d.sleepSpans : []) { s in
                        BarMark(xStart: .value("from", s.from), xEnd: .value("to", s.to),
                                y: .value("day", d.label), height: .fixed(8))
                            .foregroundStyle(by: .value("kind", S("log.sleep")))
                            .opacity(0.75)
                    }
                    ForEach(rhythmPoints(d)) { pt in
                        PointMark(x: .value("hour", pt.hour), y: .value("day", d.label))
                            .foregroundStyle(by: .value("kind", pt.kind))
                    }
                }
                // The time now, down every day: what usually comes next is to its right.
                RuleMark(x: .value("now", model.hourNow))
                    .foregroundStyle(Color.orange.opacity(0.7))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
            }
            .chartForegroundStyleScale([S("log.feed"): Color.blue, S("log.wet"): Color.teal,
                                        S("log.dirty"): Color.brown, S("log.sleep"): Color.indigo])
            .chartLegend(rhythmKind == "all" ? .visible : .hidden)
            .chartXScale(domain: 0...24)
            .chartXAxis { AxisMarks(values: [0, 6, 12, 18, 24]) }
            // Oldest at the top, today at the bottom, as on the PC.
            .chartYScale(domain: labels)
            .frame(height: CGFloat(stats.count) * 24 + 40)
        }
        Section(S("trends.dayTable")) {
            ForEach(stats.reversed()) { d in
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 10) {
                        Text(d.label).frame(width: 46, alignment: .leading).monospacedDigit()
                        Text(SP("count.feeds", d.feeds))
                        Text(S("amount.ml", ["n": String(d.ml)]))
                        Spacer()
                        Text(S("now.wetTotal", ["n": String(d.wet)]))
                        Text(S("now.dirtyTotal", ["n": String(d.dirty)]))
                    }
                    // The day's sleep on a line of its own: the row above is full on a phone.
                    if d.sleeps > 0 {
                        Text(model.sleepTotalText(count: d.sleeps, seconds: Double(d.sleepMin) * 60))
                            .foregroundStyle(.secondary)
                            .padding(.leading, 56)
                    }
                }
                .font(.footnote)
            }
        }
    }

    /// The running total as steps, as the PC draws it: flat between bottles, straight up at each
    /// one. A plain line between the feeds' totals made a ramp, as if milk were drunk between
    /// bottles; so each feed gets a point at the old total just before its own, and the line
    /// (joined in the order given) draws the stair.
    private func stairs(_ pts: [IntakePoint]) -> [IntakePoint] {
        var out: [IntakePoint] = []
        for (i, p) in pts.enumerated() {
            if i > 0 {
                out.append(IntakePoint(id: out.count, hour: p.hour, ml: pts[i - 1].ml))
            }
            out.append(IntakePoint(id: out.count, hour: p.hour, ml: p.ml))
        }
        return out
    }

    /// The day's tummy and sun minutes together. "15 min" fits a bar of seven; fourteen bars
    /// take the number alone. Nothing on an empty day.
    private func tummyLabel(_ d: DayStat) -> String {
        let total = d.tummyMin + d.sunMin
        if total <= 0 { return "" }
        return span == 7 ? S("describe.minutes", ["n": String(total)]) : String(total)
    }

    /// The day's sleep in hours to one decimal: "13.5 hr" over seven bars, the number alone over
    /// fourteen. Nothing on a day with none.
    private func sleepLabel(_ d: DayStat) -> String {
        if d.sleepMin <= 0 { return "" }
        let h = (Double(d.sleepMin) / 6).rounded() / 10
        let text = h == h.rounded() ? String(Int(h)) : String(h)
        return span == 7 ? S("amount.hours", ["n": text]) : text
    }

    /// The day's estimated ml; spit-ups with no amount guessed show as a count, "2×".
    private func spitupLabel(_ d: DayStat) -> String {
        if d.spitups == 0 { return "" }
        if d.spitupMl == 0 { return "\(d.spitups)×" }
        return span == 7 ? S("amount.ml", ["n": String(d.spitupMl)]) : String(d.spitupMl)
    }

    private func mlText(_ n: Int) -> String { S("amount.ml", ["n": String(n)]) }

    private func forecastText(_ f: IntakeForecast) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(S("trends.intakeSoFar", ["ml": mlText(f.soFar)]))
            if let last = f.lastFeed, f.due > 0 {
                Text(S("trends.intakeDue", ["time": model.timeText(last), "ml": mlText(f.due)]))
            }
            Text(S("trends.intakeExpect", ["total": mlText(f.projectedTotal),
                                           "left": mlText(max(0, f.projectedTotal - f.soFar))]))
                .fontWeight(.semibold)
            Text(S("trends.intakeAverage", ["avg": mlText(f.averageTotal),
                                            "left": mlText(max(0, f.averageTotal - f.soFar))]))
        }
        .font(.footnote)
    }

    private var showsSleep: Bool { rhythmKind == "sleep" || rhythmKind == "all" }

    private struct RhythmPoint: Identifiable {
        let id: Int
        let hour: Double
        let kind: String
    }
    /// The dots of one day's rhythm row for the chosen kind(s), keyed by the legend name.
    private func rhythmPoints(_ d: DayStat) -> [RhythmPoint] {
        var out: [RhythmPoint] = []
        func add(_ hours: [Double], _ kind: String) {
            for h in hours { out.append(RhythmPoint(id: out.count, hour: h, kind: kind)) }
        }
        if rhythmKind == "feed" || rhythmKind == "all" { add(d.feedHours, S("log.feed")) }
        if rhythmKind == "wet" || rhythmKind == "all" { add(d.wetHours, S("log.wet")) }
        if rhythmKind == "dirty" || rhythmKind == "all" { add(d.dirtyHours, S("log.dirty")) }
        return out
    }
}
