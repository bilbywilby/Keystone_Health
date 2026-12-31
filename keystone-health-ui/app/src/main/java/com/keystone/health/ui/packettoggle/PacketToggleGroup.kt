@Composable
fun PacketToggleGroup(
    // Delivery assumptions toggle buttons
    val deliveryMode: String = "Electronic",
    onDeliveryModeChanged: (String) -> Unit = { },
    // Packet sections toggle buttons
    val packetSection: String = "Itemized Bill",
    onPacketSectionChanged: (String) -> Unit = { },
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Delivery mode toggle button group using M3 Expressive ToggleButtons
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceEvenly
        ) {
            ExpressiveToggleButton(
                selected = deliveryMode == "Electronic",
                onSelected = { onDeliveryModeChanged("Electronic") },
                text = { Text("Electronic") },
                tonal = true
            )
            ExpressiveToggleButton(
                selected = deliveryMode == "First-Class",
                onSelected = { onDeliveryModeChanged("First-Class") },
                text = { Text("First-Class") },
                tonal = true
            )
            ExpressiveToggleButton(
                selected = deliveryMode == "Certified Mail",
                onSelected = { onDeliveryModeChanged("Certified Mail") },
                text = { Text("Certified Mail") },
                tonal = true
            )
        }

        // Packet section toggle button group
        Spacer(modifier = Modifier.height(8.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceEvenly
        ) {
            ExpressiveToggleButton(
                selected = packetSection == "Itemized Bill",
                onSelected = { onPacketSectionChanged("Itemized Bill") },
                text = { Text("Itemized Bill") },
                tonal = true
            )
            ExpressiveToggleButton(
                selected = packetSection == "EOB Diff",
                onSelected = { onPacketSectionChanged("EOB Diff") },
                text = { Text("EOB Diff") },
                tonal = true
            )
            ExpressiveToggleButton(
                selected = packetSection == "FMV Table",
                onSelected = { onPacketSectionChanged("FMV Table") },
                text = { Text("FMV Table") },
                tonal = true
            )
        }
    }
}

@Composable
fun ExpressiveToggleButton(
    selected: Boolean,
    onSelected: () -> Unit,
    text: @Composable () -> Unit,
    tonal: Boolean = false
) {
    TonedButton(
        selected = selected,
        onClick = onSelected,
        enabled = true,
        tonal = tonal,
        modifier = Modifier.padding(2.dp),
        content = text
    )
}