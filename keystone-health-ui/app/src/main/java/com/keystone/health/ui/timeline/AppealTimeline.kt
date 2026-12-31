@Composable
fun AppealTimeline(
    // Appeal deadlines: internal appeal, external review, No Surprises Act, certified mail
    val appealDays: Int = 180,         // Internal appeal window (days from EOB)
    val externalReviewDays: Int = 365, // External review window
    val nsaDays: Int = 120,            // No Surprises Act filing window
    val certifiedMailDays: Int = 7,    // Certified mail receipt offset
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Segmented list item row for appeal types
        SegmentedButtonGroup(
            modifier = Modifier.fillMaxWidth(),
            value = 0, // Default to internal appeal
            onValueChange = { },
            toggleButtons = {
                SegmentedButton(
                    value = 0,
                    onClick = { },
                    text = { Text("Internal Appeal") }
                )
                SegmentedButton(
                    value = 1,
                    onClick = { },
                    text = { Text("External Review") }
                )
                SegmentedButton(
                    value = 2,
                    onClick = { },
                    text = { Text("No Surprises Act") }
                )
                SegmentedButton(
                    value = 3,
                    onClick = { },
                    text = { Text("Certified Mail") }
                )
            }
        )

        // Wavy progress indicators for each deadline window
        Spacer(modifier = Modifier.height(8.dp))

        // Internal appeal wavy progress
        Row(
            modifier = Modifier.fillMaxWidth().padding(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("Internal Appeal", style = MaterialTheme.typography.bodySmall)
            Spacer(modifier = Modifier.weight(1f))
            LinearWavyProgressIndicator(
                progress = calculateProgress(appealDays, 365),
                modifier = Modifier.width(120.dp)
            )
            Text("${appealDays}d", style = MaterialTheme.typography.bodySmall)
        }

        // External review wavy progress
        Row(
            modifier = Modifier.fillMaxWidth().padding(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("External Review", style = MaterialTheme.typography.bodySmall)
            Spacer(modifier = Modifier.weight(1f))
            LinearWavyProgressIndicator(
                progress = calculateProgress(externalReviewDays, 365),
                modifier = Modifier.width(120.dp)
            )
            Text("${externalReviewDays}d", style = MaterialTheme.typography.bodySmall)
        }

        // No Surprises Act wavy progress
        Row(
            modifier = Modifier.fillMaxWidth().padding(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("No Surprises Act", style = MaterialTheme.typography.bodySmall)
            Spacer(modifier = Modifier.weight(1f))
            LinearWavyProgressIndicator(
                progress = calculateProgress(nsaDays, 365),
                modifier = Modifier.width(120.dp)
            )
            Text("${nsaDays}d", style = MaterialTheme.typography.bodySmall)
        }

        // Certified mail wavy progress
        Row(
            modifier = Modifier.fillMaxWidth().padding(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("Certified Mail", style = MaterialTheme.typography.bodySmall)
            Spacer(modifier = Modifier.weight(1f))
            LinearWavyProgressIndicator(
                progress = calculateProgress(certifiedMailDays, 365),
                modifier = Modifier.width(120.dp)
            )
            Text("${certifiedMailDays}d", style = MaterialTheme.typography.bodySmall)
        }
    }
}

private fun calculateProgress(daysRemaining: Int, totalWindow: Int): Float {
    if (totalWindow <= 0) return 0f
    val progress = daysRemaining.toFloat() / totalWindow.toFloat()
    return if (progress <= 0f) 0f else if (progress >= 1f) 1f else progress
}

@Composable
fun AppealDeadlineSummary(
    appealDays: Int,
    externalReviewDays: Int,
    nsaDays: Int,
    certifiedMailDays: Int,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier.fillMaxWidth().padding(16.dp),
        elevation = CardElevation.normal
    ) {
        Column(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("Internal Appeal Window:", style = MaterialTheme.typography.bodyMedium)
                Spacer(modifier = Modifier.weight(1f))
                Text("${appealDays}d", style = MaterialTheme.typography.bodyMedium)
            }
            Spacer(modifier = Modifier.width(8.dp))
            LinearWavyProgressIndicator(
                progress = calculateProgress(appealDays, 365),
                modifier = Modifier.weight(1f)
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
                Text("External Review Window:", style = MaterialTheme.typography.bodyMedium)
                Spacer(modifier = Modifier.weight(1f))
                Text("${externalReviewDays}d", style = MaterialTheme.typography.bodyMedium)
            }
            Spacer(modifier = Modifier.width(8.dp))
            LinearWavyProgressIndicator(
                progress = calculateProgress(externalReviewDays, 365),
                modifier = Modifier.weight(1f)
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
                Text("NSA Filing Window:", style = MaterialTheme.typography.bodyMedium)
                Spacer(modifier = Modifier.weight(1f))
                Text("${nsaDays}d", style = MaterialTheme.typography.bodyMedium)
            }
            Spacer(modifier = Modifier.width(8.dp))
            LinearWavyProgressIndicator(
                progress = calculateProgress(nsaDays, 365),
                modifier = Modifier.weight(1f)
            )
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
                Text("Certified Mail Offset:", style = MaterialTheme.typography.bodyMedium)
                Spacer(modifier = Modifier.weight(1f))
                Text("${certifiedMailDays}d", style = MaterialTheme.typography.bodyMedium)
            }
            Spacer(modifier = Modifier.width(8.dp))
            LinearWavyProgressIndicator(
                progress = calculateProgress(certifiedMailDays, 365),
                modifier = Modifier.weight(1f)
            )
        }
    }
}