// Text-only Jetpack Compose snippet fixture for ux-recast Phase 2 (#9)
@Composable
fun QueueCardRow() {
    Column(
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(text = "Item", fontSize = 16.sp)
        Spacer(modifier = Modifier.height(160.dp))
        Spacer(modifier = Modifier.height(16.dp))
    }
}
