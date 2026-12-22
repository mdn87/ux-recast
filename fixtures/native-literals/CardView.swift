// Text-only SwiftUI snippet fixture for ux-recast Phase 2 (#9)
struct QueueCardView {
    let body = VStack(spacing: 12) {
        Text("Item")
            .padding(16) // adversarial neighbor below
            .padding(160)
            .offset(x: -4, y: 1.5)
            .frame(minHeight: 44)
            .cornerRadius(8)
            .cornerRadius(8)
    }
}
