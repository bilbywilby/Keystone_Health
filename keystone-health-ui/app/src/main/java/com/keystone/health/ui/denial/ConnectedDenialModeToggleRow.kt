/**
 * Connected Material 3 toggle group using ToggleButton + ButtonGroupDefaults shapes
 * and explicit Role.RadioButton semantics for mutually exclusive inspection modes.
 */
@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
private fun ConnectedDenialModeToggleRow(
    selectedTab: DecoderTab,
    onSelectTab: (DecoderTab) -> Unit
) {
    val tabs = listOf(DecoderTab.MEANING, DecoderTab.APPEAL, DecoderTab.CONTRACT)

    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(ButtonGroupDefaults.ConnectedSpaceBetween)
        ) {
            tabs.forEachIndexed { index, tab ->
                val checked = tab == selectedTab
                val shape = when (index) {
                    0 -> ButtonGroupDefaults.connectedLeadingButtonShapes().shape
                    2 -> ButtonGroupDefaults.connectedTrailingButtonShapes().shape
                    else -> ButtonGroupDefaults.connectedMiddleButtonShapes().shape
                }

                ToggleButton(
                    checked = checked,
                    onCheckedChange = { if (!checked) onSelectTab(tab) },
                    shapes = ToggleButtonDefaults.shapes(shape = shape),
                    modifier = Modifier
                        .weight(1f)
                        .semantics {
                            role = Role.RadioButton
                            selected = checked
                            contentDescription = "${tab.label}: ${tab.shortDescription}"
                        }
                ) {
                    Text(
                        text = tab.label,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.labelLarge
                    )
                }
            }
        }

        Text(
            text = selectedTab.shortDescription,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}