package com.keystone.health.ui.carousel

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
fun CarrierCarousel(
    carrierDeltas: List<CarrierDelta>,
    modifier: Modifier = Modifier,
) {
    val pagerState = rememberPagerState(pageCount = { carrierDeltas.size })

    HorizontalPager(
        state = pagerState,
        modifier = modifier.fillMaxWidth().height(120.dp),
        contentPadding = PaddingValues(horizontal = 8.dp),
    ) { page ->
        val delta = carrierDeltas[page]
        Card(
            elevation = CardDefaults.cardElevation(),
            modifier = Modifier.fillMaxWidth().padding(4.dp),
        ) {
            Column(
                modifier = Modifier.fillMaxWidth().padding(12.dp),
                verticalArrangement = Arrangement.Center,
            ) {
                Text(
                    text = delta.carrier,
                    style = MaterialTheme.typography.titleMedium,
                    overflow = TextOverflow.Ellipsis,
                    maxLines = 1,
                )
                Text(
                    text = "Trend: ${delta.trendShift}%",
                    style = MaterialTheme.typography.bodySmall,
                    color = if (delta.trendShift >= 0) {
                        MaterialTheme.colorScheme.primary
                    } else {
                        MaterialTheme.colorScheme.error
                    },
                )
                Text(
                    text = "Filing Period: ${delta.filingPeriod}",
                    style = MaterialTheme.typography.bodySmall,
                    overflow = TextOverflow.Ellipsis,
                    maxLines = 1,
                )
            }
        }
    }
}

data class CarrierDelta(
    val carrier: String,
    val trendShift: Double,
    val filingPeriod: String,
)
