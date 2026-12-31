@Composable
fun CarrierCarousel(
    // Carrier filing deltas: individual/small-group trend shifts across Pennsylvania filings
    carrierDeltas: List<CarrierDelta>,
    modifier: Modifier = Modifier
) {
   Carousel(
        modifier = modifier.fillMaxWidth(height = 120.dp),
        orientation = Orientation.Horizontal,
        pagingEnabled = true,
        contentPadding = PaddingValues(horizontal = 8.dp),
        verticalArrangement = Arrangement.Center,
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        items(carrierDeltas, key = { it.carrier }) { delta ->
            CarouselItem(
                modifier = Modifier
                    .padding(4.dp)
                    .then(Modifier.carouselParallaxScrollEffect())
            ) {
                Card(
                    elevation = CardElevation.normal,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        verticalArrangement = Arrangement.Center,
                        horizontalArrangement = Arrangement.Start
                    ) {
                        Text(
                            text = delta.carrier,
                            style = MaterialTheme.typography.titleMedium,
                            overflow = TextOverflow.Ellipsis,
                            maxLines = 1
                        )
                        Text(
                            text = "Trend: ${delta.trendShift}%",
                            style = MaterialTheme.typography.bodySmall,
                            color = if (delta.trendShift >= 0) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.error
                            }
                        )
                        Text(
                            text = "Filing Period: ${delta.filingPeriod}",
                            style = MaterialTheme.typography.bodySmall,
                            overflow = TextOverflow.Ellipsis,
                            maxLines = 1
                        )
                    }
                }
            }
        }
    }
}

data class CarrierDelta(
    val carrier: String,
    val trendShift: Double, // Percentage point shift
    val filingPeriod: String,
    val marketSegment: String, // individual, small-group, large-group
    val effectiveDate: String
)