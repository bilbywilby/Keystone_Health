@Composable
fun EobIntakeFields(
    modifier: Modifier = Modifier,
    onCptCodeChanged: (String) -> Unit = { },
    onModifierChanged: (String) -> Unit = { },
    onBilledAmountChanged: (String) -> Unit = { },
    onAllowedAmountChanged: (String) -> Unit = { },
    cptCode: String = "",
    modifier: String = "",
    billedAmount: String = "",
    allowedAmount: String = "",
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // CPT/HCPCS Code + Modifier row
        OutlinedTextField(
            value = cptCode,
            onValueChange = onCptCodeChanged,
            label = { Text("CPT/HCPCS Code") },
            placeholder = { Text("e.g., 99213") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
            keyboardType = KeyboardType.Number,
            filter = FilterInstance(FilterValidator.alphanumeric),
            leadingIcon = {
                Icon(
                    imageVector = Icons.Outlined.MedicalInfo,
                    contentDescription = "CPT code input"
                )
            }
        )

        // Modifier field
        OutlinedTextField(
            value = modifier,
            onValueChange = onModifierChanged,
            label = { Text("Modifier") },
            placeholder = { Text("e.g., -25, -59") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
            keyboardType = KeyboardType.Text,
            leadingIcon = {
                Icon(
                    imageVector = Icons.Outlined.ContentPerspective,
                    contentDescription = "Modifier input"
                )
            }
        )

        // Billed Amount row
        OutlinedTextField(
            value = billedAmount,
            onValueChange = onBilledAmountChanged,
            label = { Text("Billed Amount") },
            placeholder = { Text("$0.00") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
            keyboardType = KeyboardType.Decimal,
            leadingIcon = {
                Icon(
                    imageVector = Icons.Outlined.Money,
                    contentDescription = "Billed amount input"
                )
            }
        )

        // Allowed Amount row
        OutlinedTextField(
            value = allowedAmount,
            onValueChange = onAllowedAmountChanged,
            label = { Text("Allowed Amount") },
            placeholder = { Text("$0.00") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
            keyboardType = KeyboardType.Decimal,
            leadingIcon = {
                Icon(
                    imageVector = Icons.Outlined.Money,
                    contentDescription = "Allowed amount input"
                )
            }
        )
    }
}

@Composable
fun EobIntakeHeader(
    modifier: Modifier = Modifier
) {
    Text(
        text = "EOB & Claim Intake",
        style = MaterialTheme.typography.headlineSmall,
        modifier = modifier.padding(16.dp)
    )
}