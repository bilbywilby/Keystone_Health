@Composable
fun TooltipInspector(
    // Tooltip content for coinsurance caps, GPCI adjustments, KH-* form mappings
    tooltipContent: String,
    tooltipTitle: String = "Regulatory Reference",
    overlayColor: Color = MaterialTheme.colorScheme.surfaceContainerHigh,
    modifier: Modifier = Modifier,
    maxWidth: Int = 300
) {
    // rememberTooltipState maintains orientation/config stability across recompositions
    var showTooltip by rememberTooltipState(false)

    // TooltipBox with explicit orientation control
    TooltipBox(
        expanded = showTooltip,
        // Remember the last shown position to avoid flicker
        offset = remember { IntOffset(0, -12) },
        backgroundColor = overlayColor,
        content = {
            Column(
                modifier = Modifier.maxWidth(maxWidth),
                verticalArrangement = Arrangement.Center,
                horizontalArrangement = Arrangement.Center
            ) {
                Text(
                    text = tooltipTitle,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = tooltipContent,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    textAlign = TextAlign.Center
                )
            }
        },
        // Attach to source element via semantics
        tooltipPosition = TooltipPosition.Start,
        alwaysShow = false,
        // Dismiss on outside tap
        onDismissRequest = { showTooltip = false }
    ) {
        // Source element that triggers the tooltip
        // This would be attached to coinsurance caps, GPCI displays, or KH-* form badges
        Box(
            modifier = modifier
                .semantics {
                    // Enable TalkBack traversal group for accessibility
                    stateDescription = tooltipContent
                    selectableGroup = true
                }
                .clickable {
                    showTooltip = !showTooltip
                }
        )
    }
}

@Composable
fun CoinsuranceCapTooltip(
    capValue: String,
    regulatoryRef: String,
    modifier: Modifier = Modifier
) {
    TooltipInspector(
        tooltipContent = "Coinsurance cap: $capValue\nRegulatory: $regulatoryRef\nAuthority: 42 CFR § 422.",
        tooltipTitle = "Coinsurance Cap Reference",
        modifier = modifier.clickable().padding(4.dp)
    )
}

@Composable
fun GPCIAdjustmentTooltip(
    gpciValue: String,
    region: String,
    modifier: Modifier = Modifier
) {
    TooltipInspector(
        tooltipContent = "GPCI adjustment: $gpciValue\nRegion: $region\nAuthority: 42 CFR § 422.302.",
        tooltipTitle = "GPCI Adjustment Reference",
        modifier = modifier.clickable().padding(4.dp)
    )
}

@Composable
fun KhFormMappingTooltip(
    formId: String,
    formAction: String,
    modifier: Modifier = Modifier
) {
    TooltipInspector(
        tooltipContent = "Form ID: $formId\nAction: $formAction\nAuthority: Keystone Health Audit System.",
        tooltipTitle = "KH-* Form Mapping Reference",
        modifier = modifier.clickable().padding(4.dp)
    )
}