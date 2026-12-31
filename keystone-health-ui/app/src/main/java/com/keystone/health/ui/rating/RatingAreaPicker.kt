@Composable
fun RatingAreaPicker(
    selectedRa: String,
    onRaSelected: (String) -> Unit,
    mode: RatingAreaPickerMode = RatingAreaPickerMode.RatingAreas,
    modifier: Modifier = Modifier
) {
    when (mode) {
        RatingAreaPickerMode.RatingAreas -> ratingAreaSelector(selectedRa, onRaSelected, modifier)
        RatingAreaPickerMode.PlanYears -> planYearSelector(selectedRa, onRaSelected, modifier)
        RatingAreaPickerMode.LocalityMultipliers -> localitySelector(selectedRa, onRaSelected, modifier)
    }
}

enum class RatingAreaPickerMode {
    RatingAreas,
    PlanYears,
    LocalityMultipliers
}

@Composable
fun ratingAreaSelector(
    selectedRa: String,
    onRaSelected: (String) -> Unit,
    modifier: Modifier
) {
    // M3 ScrollField with expressive scroll + direct input modes
    ScrollField(
        value = selectedRa,
        onValueChange = onRaSelected,
        modifier = modifier.fillMaxWidth(),
        mode = ScrollFieldMode.Expressive,
        trailingIcon = {
            Icon(
                imageVector = Icons.Outlined.ArrowDropDown,
                contentDescription = "Open rating area options"
            )
        },
        leadingIcon = {
            Icon(
                imageVector = Icons.Outlined.LocationOn,
                contentDescription = "Rating area selector"
            )
        },
        values = listOf("RA1", "RA2", "RA3", "RA4", "RA5", "RA6", "RA7", "RA8", "RA9")
    )
}

@Composable
fun planYearSelector(
    selectedRa: String,
    onRaSelected: (String) -> Unit,
    modifier: Modifier
) {
    ScrollField(
        value = selectedRa,
        onValueChange = onRaSelected,
        modifier = modifier.fillMaxWidth(),
        mode = ScrollFieldMode.Expressive,
        trailingIcon = {
            Icon(
                imageVector = Icons.Outlined.CalendarMonth,
                contentDescription = "Open plan year options"
            )
        },
        leadingIcon = {
            Icon(
                imageVector = Icons.Outlined.DateRange,
                contentDescription = "Plan year selector"
            )
        },
        values = listOf("2026", "PY2027", "PY2028", "PY2029")
    )
}

@Composable
fun localitySelector(
    selectedRa: String,
    onRaSelected: (String) -> Unit,
    modifier: Modifier
) {
    ScrollField(
        value = selectedRa,
        onValueChange = onRaSelected,
        modifier = modifier.fillMaxWidth(),
        mode = ScrollFieldMode.Expressive,
        trailingIcon = {
            Icon(
                imageVector = Icons.Outlined.Map,
                contentDescription = "Open locality options"
            )
        },
        leadingIcon = {
            Icon(
                imageVector = Icons.Outlined.LocationOn,
                contentDescription = "Locality multiplier selector"
            )
        },
        values = listOf("Urban", "Suburban", "Rural", "Mountain", "Coastal")
    )
}

@Composable
fun GPCISlider(
    selectedGpci: Double,
    onGpciChanged: (Double) -> Unit,
    modifier: Modifier = Modifier
) {
    Slider(
        value = selectedGpci,
        onValueChange = onGpciChanged,
        modifier = modifier.fillMaxWidth(),
        valueStringFormatter = { "$it" },
        label = { Text("GPCI: $selectedGpci") },
        colors = SliderDefaults.colors(
            thumbColor = MaterialTheme.colorScheme.primary,
            trackColor = MaterialTheme.colorScheme.secondary
        )
    )
}