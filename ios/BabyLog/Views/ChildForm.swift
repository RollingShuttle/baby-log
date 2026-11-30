import SwiftUI

/// Name, birth date, sex and birth weight: the PC's child record, made on this phone when the
/// journal has none. Sections only, so it sits in the first-run form and in the sheet below.
struct ChildForm: View {
    @EnvironmentObject var model: AppModel
    let saved: () -> Void
    @State private var name = ""
    @State private var born = Date()
    @State private var sex = ""             // "", "boy" or "girl"; "" is written as null
    @State private var weightText = ""      // grams, kept as typed (the number pad has no Return)
    @State private var problem: String? = nil
    @FocusState private var typing: Bool

    // Written out: the private state would make the memberwise init private to this file.
    init(saved: @escaping () -> Void) {
        self.saved = saved
    }

    var body: some View {
        Section(S("child.whoIsThisLogFor")) {
            TextField(S("child.name"), text: $name)
            DatePicker(S("child.born"), selection: $born, in: ...Date(), displayedComponents: .date)
            Picker(S("child.sex"), selection: $sex) {
                Text(S("child.boy")).tag("boy")
                Text(S("child.girl")).tag("girl")
            }
            .pickerStyle(.segmented)
            TextField(S("child.birthWeight"), text: $weightText)
                .keyboardType(.numberPad)
                .focused($typing)
                .toolbar {
                    // The number pad has no Return key; this is how it goes away.
                    ToolbarItemGroup(placement: .keyboard) {
                        Spacer()
                        Button(S("catchup.done")) { typing = false }
                    }
                }
        }
        Section {
            Button(S("child.saveChild")) { save() }
                .fontWeight(.semibold)
            if let problem = problem {
                Text(problem).font(.footnote).foregroundStyle(.red)
            }
        }
    }

    private func save() {
        let trimmed = name.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty {
            problem = S("child.nameNeeded")
            return
        }
        let digits = weightText.filter { $0.isNumber }
        var grams: Int? = nil
        if let g = Int(digits), g > 0 { grams = g }
        let chosenSex: String? = sex.isEmpty ? nil : sex
        typing = false
        if model.createChild(name: trimmed, born: Names.dayOf(born), sex: chosenSex, birthWeightG: grams) {
            problem = nil
            saved()
        } else {
            problem = model.lastMessage
        }
    }
}

/// The child form on its own, for Settings and Today when the journal has no child.
struct ChildSheet: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                ChildForm(saved: { dismiss() })
            }
            .navigationTitle(S("child.addChild"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(S("editor.cancel")) { dismiss() }
                }
            }
        }
    }
}
