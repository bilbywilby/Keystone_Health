@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
private fun DenialFloatingSearchToolbar(
    query: String,
    onQueryChange: (String) -> Unit,
    activeEntry: DenialCodeRecord?,
    onCopyActive: (DenialCodeRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    HorizontalFloatingToolbar(
        expanded = true,
        modifier = modifier,
        content = {
            OutlinedTextField(
                value = query,
                onValueChange = onQueryChange,
                singleLine = true,
                placeholder = { Text("Search CARC, RARC, KH-07...") },
                leadingIcon = {
                    Icon(
                        imageVector = Icons.Outlined.Search,
                        contentDescription = null
                    )
                },
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier
                    .weight(1f)
                    .height(52.dp)
            }

            Spacer(modifier = Modifier.width(6.dp))

            IconButton(
                onClick = { activeEntry?.let(onCopyActive) },
                enabled = activeEntry != null
            ) {
                Icon(
                    imageVector = Icons.Outlined.ContentCopy,
                    contentDescription = "Copy active denial citation"
                )
            }
        }
    )
}