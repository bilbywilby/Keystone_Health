@Composable
private fun QuickCodeJumpStrip(
    codes: List<String>,
    activeCarc: String?,
    onJump: (String) -> Unit
) {
    LazyRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.fillMaxWidth()
    ) {
        items(codes, key = { it }) { code ->
            val isSelected = activeCarc?.equals(code, ignoreCase = true) == true
            AssistChip(
                onClick = { onJump(code) },
                label = {
                    Text(
                        text = code,
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.labelLarge
                    )
                },
                leadingIcon = {
                    Icon(
                        imageVector = if (isSelected) Icons.Outlined.CheckCircle else Icons.Outlined.Search,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp)
                    )
                }
            )
        }
    }
}