package com.keystone.health.ui.audit

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.keystone.health.ui.m3.directbill.DirectBillUiLine
import com.keystone.health.ui.m3.directbill.DirectBillUiState
import com.keystone.health.ui.m3.directbill.DirectBillReviewScreen

@Composable
fun DirectBillReviewPlaceholder(modifier: Modifier = Modifier) {
    DirectBillReviewScreen(
        state = DirectBillUiState(
            hospitalName = "Pennsylvania Hospital",
            lines = listOf(
                DirectBillUiLine(
                    lineId = "L1",
                    cptCode = "99213",
                    description = "Office visit",
                    billedCents = 12500,
                    postedPriceCents = 10000,
                    stateAverageCents = 9800,
                    flagged = true,
                ),
            ),
            isAnalyzing = false,
            manifestVerified = false,
        ),
        onAddLine = {},
        onGenerateDispute = {},
        modifier = modifier,
    )
}
