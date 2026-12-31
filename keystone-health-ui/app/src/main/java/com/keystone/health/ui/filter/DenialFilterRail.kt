@Composable
fun DenialFilterRail(
    // Filter state - CARC family, NCCI PTP edit, OON flag, Act 252 disclosure
    selectedFamily: String = "All",
    selectedEdit: String = "All",
    selectedOon: Boolean = false,
    selectedAct252: Boolean = false,
    onFamilySelected: (String) -> Unit = { },
    onEditSelected: (String) -> Unit = { },
    onOonSelected: (Boolean) -> Unit = { },
    onAct252Selected: (Boolean) -> Unit = { },
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        // CARC family filter chip strip
        ChipGroup(
            selected = selectedFamily,
            onSelected = onFamilySelected,
            modifier = Modifier.fillMaxWidth().padding(bottom = 4.dp)
        ) {
            provideChipGroupInteraction{
                chip("All CARC", "all")
                chip("CO/Claim Adjustment", "CO")
                chip("PR/Patient Responsibility", "PR")
                chip("OA/Other Adjustment", "OA")
                chip("MA/Medicare Advantage", "MA")
            }
        }

        // NCCI PTP edit conflict filter chip strip
        ChipGroup(
            selected = selectedEdit,
            onSelected = onEditSelected,
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp, bottom = 4.dp)
        ) {
            provideChipGroupInteraction{
                chip("All Edits", "all")
                chip("NCCI PTP", "NCCI")
                chip("Medicare NCCI", "Medicare-NCCI")
                chip(" Medicaid NCCI", "Medicaid-NCCI")
                chip("Commercial NCCI", "Commercial-NCCI")
            }
        }

        // Out-of-network flag chip
        Chip(
            selected = selectedOon,
            onClick = { onOonSelected(true) },
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.Start
            ) {
                Icon(
                    imageVector = selectedOon ? Icons.Outlined.WarningAmber : Icons.Outlined.Filter,
                    contentDescription = "Out-of-network flag"
                )
                Text(
                    text = selectedOon ? "OON Flag Active" : "Out-of-Network",
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }

        // PA Act 252 disclosure chip
        Chip(
            selected = selectedAct252,
            onClick = { onAct252Selected(true) },
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.Start
            ) {
                Icon(
                    imageVector = selectedAct252 ? Icons.Outlined.Shield : Icons.Outlined.ShieldOutline,
                    contentDescription = "Act 252 disclosure"
                )
                Text(
                    text = selectedAct252 ? "Act 252 Active" : "Act 252 Disclosure",
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}

@Composable
provideChipGroupInteraction(actions: @Composable () -> Unit) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spaceEvenly
    ) {
        actions()
    }
}

@Composable
fun chip(
    text: String,
    value: String,
    modifier: Modifier = Modifier
) {
    Chip(
        selected = false, // Managed by ChipGroup
        onClick = { },
        modifier = modifier.padding(2.dp),
        label = {
            Text(text)
        }
    )
}