package com.keystone.health.ui.v13

// JVM unit tests for the #7 bill wizard router.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class BillWizardModelsTest {

    private fun route(answers: WizardAnswers): WizardUiState.ReadyToRoute =
        BillWizardRouter.evaluate(answers)

    @Test
    fun stepsAdvanceAndGoBack() {
        assertEquals(WizardStep.CODE, BillWizardRouter.nextStep(WizardStep.BILLER))
        assertEquals(WizardStep.COLLECTION, BillWizardRouter.nextStep(WizardStep.EMERGENCY))
        assertNull(BillWizardRouter.nextStep(WizardStep.COLLECTION))
        assertNull(BillWizardRouter.previousStep(WizardStep.BILLER))
        assertEquals(WizardStep.BILLER, BillWizardRouter.previousStep(WizardStep.CODE))
    }

    @Test
    fun eachStepRequiresItsAnswer() {
        WizardStep.entries.forEach { step ->
            assertFalse("${step}: unanswered must block", isStepAnswered(step, WizardAnswers()))
        }
        val all = WizardAnswers(
            biller = BillerType.HOSPITAL_FACILITY,
            codeContext = CodeContext.HAVE_CODE_UNSURE,
            planPayment = PlanPaymentStatus.NO_EOB_YET,
            emergency = EmergencyStatus.UNSURE,
            collectionNotice = CollectionNoticeStatus.NONE
        )
        WizardStep.entries.forEach { step ->
            assertTrue("${step}: answered must allow", isStepAnswered(step, all))
        }
    }

    @Test
    fun firstCollectionNoticeRoutesToValidationCalendarThenComposer() {
        val state = route(WizardAnswers(collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS))

        val primary = state.primaryTarget as WizardRouteTarget.ToAppealCalendar
        assertEquals(DeadlineTriggerType.DEBT_VALIDATION_30_DAY, primary.triggerType)
        assertEquals(30, primary.windowDays)
        assertEquals(1, state.secondaryTargets.size)
        assertTrue(state.secondaryTargets.single() is WizardRouteTarget.ToDisputeComposer)
    }

    @Test
    fun creditOrLegalThreatRoutesToEcaComposer() {
        val state = route(
            WizardAnswers(
                biller = BillerType.DEBT_COLLECTOR,
                collectionNotice = CollectionNoticeStatus.THREATENING_CREDIT_OR_LEGAL
            )
        )
        val primary = state.primaryTarget as WizardRouteTarget.ToDisputeComposer
        assertEquals(DisputeTemplate.ECA_MORATORIUM_501R, primary.template)
        assertTrue(primary.statutoryHint.contains("501(r)"))
    }

    @Test
    fun emergencyRoutesToNsaComposer() {
        val state = route(WizardAnswers(emergency = EmergencyStatus.YES_EMERGENCY))
        val primary = state.primaryTarget as WizardRouteTarget.ToDisputeComposer
        assertEquals(DisputeTemplate.BALANCE_BILLING_NSA, primary.template)
    }

    @Test
    fun billEobMismatchRoutesToReconciliationWithPrefill() {
        val state = route(
            WizardAnswers(
                planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
                claimIdHint = "CLM-PA-0001",
                cptHint = "99285"
            )
        )
        val primary = state.primaryTarget as WizardRouteTarget.ToReconciliationViewer
        assertEquals("CLM-PA-0001", primary.prefillClaimId)
        assertTrue(primary.startWithIssuesFilterOn)
        assertEquals("99285", primary.highlightCptHint)
    }

    @Test
    fun planPaidZeroRoutesToInternalAppealCalendar() {
        val state = route(WizardAnswers(planPayment = PlanPaymentStatus.PLAN_PAID_ZERO))
        val primary = state.primaryTarget as WizardRouteTarget.ToAppealCalendar
        assertEquals(DeadlineTriggerType.PLAN_INTERNAL_APPEAL, primary.triggerType)
        assertEquals(180, primary.windowDays)
    }

    @Test
    fun benignAnswersFallBackToReconciliationWithoutIssuesFilter() {
        val state = route(
            WizardAnswers(
                biller = BillerType.LAB_OR_IMAGING,
                codeContext = CodeContext.PREVENTIVE_OR_SCREENING,
                planPayment = PlanPaymentStatus.NO_EOB_YET,
                emergency = EmergencyStatus.NO_OUT_OF_NETWORK_CHOICE,
                collectionNotice = CollectionNoticeStatus.NONE
            )
        )
        val primary = state.primaryTarget as WizardRouteTarget.ToReconciliationViewer
        assertEquals("NEW-CLAIM", primary.prefillClaimId)
        assertFalse(primary.startWithIssuesFilterOn)
    }

    @Test
    fun multipleTriggersKeepADeterministicOrderAndDistinctSecondaries() {
        val state = route(
            WizardAnswers(
                planPayment = PlanPaymentStatus.PLAN_PAID_ZERO,
                emergency = EmergencyStatus.YES_EMERGENCY,
                collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS
            )
        )
        assertTrue(state.primaryTarget is WizardRouteTarget.ToAppealCalendar)
        assertEquals(3, state.secondaryTargets.size)
        assertEquals(state.secondaryTargets.distinct().size, state.secondaryTargets.size)
    }

    @Test
    fun everyRationaleIsBilingual() {        val targets = listOf(
            route(WizardAnswers(collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS)).primaryTarget,
            route(WizardAnswers(emergency = EmergencyStatus.YES_EMERGENCY)).primaryTarget,
            route(WizardAnswers(planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB)).primaryTarget
        )
        targets.forEach { target ->
            assertTrue(target.rationale(V13Language.EN).isNotBlank())
            assertTrue(target.rationale(V13Language.ES).isNotBlank())
            assertTrue(target.rationale(V13Language.EN) != target.rationale(V13Language.ES))
        }
    }

    @Test
    fun composerTargetCarriesTheClaimAndCptHints() {
        val state = route(
            WizardAnswers(
                emergency = EmergencyStatus.YES_EMERGENCY,
                claimIdHint = "CLM-9",
                cptHint = "99285"
            )
        )
        val primary = state.primaryTarget as WizardRouteTarget.ToDisputeComposer
        assertEquals("CLM-9", primary.claimIdHint)
        assertEquals("99285", primary.cptHint)
    }

    @Test
    fun firstCollectionNoticeOverridesNsaAndEobMismatch() {
        val state = route(
            WizardAnswers(
                biller = BillerType.ER_OR_AMBULANCE,
                codeContext = CodeContext.DUPLICATE_OR_WRONG_CODE,
                planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
                emergency = EmergencyStatus.YES_EMERGENCY,
                collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS,
                claimIdHint = "CLM-URGENT-1",
                cptHint = "99285"
            )
        )

        val primary = state.primaryTarget as WizardRouteTarget.ToAppealCalendar
        assertEquals(DeadlineTriggerType.DEBT_VALIDATION_30_DAY, primary.triggerType)
        assertEquals(30, primary.windowDays)

        assertTrue(
            state.secondaryTargets.any {
                it is WizardRouteTarget.ToDisputeComposer &&
                    it.template == DisputeTemplate.ECA_MORATORIUM_501R
            }
        )
        assertTrue(
            state.secondaryTargets.any {
                it is WizardRouteTarget.ToDisputeComposer &&
                    it.template == DisputeTemplate.BALANCE_BILLING_NSA
            }
        )
        assertTrue(
            state.secondaryTargets.any {
                it is WizardRouteTarget.ToReconciliationViewer &&
                    it.prefillClaimId == "CLM-URGENT-1" &&
                    it.startWithIssuesFilterOn
            }
        )
    }

    @Test
    fun threateningCollectionNoticeOverridesNsaAndEobMismatch() {
        val state = route(
            WizardAnswers(
                biller = BillerType.HOSPITAL_FACILITY,
                codeContext = CodeContext.DUPLICATE_OR_WRONG_CODE,
                planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
                emergency = EmergencyStatus.NON_EMERG_AT_IN_NETWORK_FACILITY,
                collectionNotice = CollectionNoticeStatus.THREATENING_CREDIT_OR_LEGAL,
                claimIdHint = "CLM-THREAT-2"
            )
        )

        val primary = state.primaryTarget as WizardRouteTarget.ToDisputeComposer
        assertEquals(DisputeTemplate.ECA_MORATORIUM_501R, primary.template)
        assertTrue(state.secondaryTargets.any { it is WizardRouteTarget.ToReconciliationViewer })
    }

    @Test
    fun nsaEmergencyOverridesEobMismatchWhenNoCollectionNotice() {
        val state = route(
            WizardAnswers(
                biller = BillerType.OUT_OF_NETWORK_SPECIALIST,
                codeContext = CodeContext.DUPLICATE_OR_WRONG_CODE,
                planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
                emergency = EmergencyStatus.YES_EMERGENCY,
                collectionNotice = CollectionNoticeStatus.NONE,
                claimIdHint = "CLM-NSA-3",
                cptHint = "27447"
            )
        )

        val primary = state.primaryTarget as WizardRouteTarget.ToDisputeComposer
        assertEquals(DisputeTemplate.BALANCE_BILLING_NSA, primary.template)

        val secondaryReconcile = state.secondaryTargets
            .filterIsInstance<WizardRouteTarget.ToReconciliationViewer>()
            .single()
        assertEquals("CLM-NSA-3", secondaryReconcile.prefillClaimId)
        assertEquals("27447", secondaryReconcile.highlightCptHint)
        assertTrue(secondaryReconcile.startWithIssuesFilterOn)
    }

    @Test
    fun fallbackRoutesToReconciliationWithFilterOffAndDefaultClaimId() {
        val state = route(
            WizardAnswers(
                biller = BillerType.LAB_OR_IMAGING,
                codeContext = CodeContext.HAVE_CODE_UNSURE,
                planPayment = PlanPaymentStatus.NO_EOB_YET,
                emergency = EmergencyStatus.NO_OUT_OF_NETWORK_CHOICE,
                collectionNotice = CollectionNoticeStatus.NONE,
                claimIdHint = "   ",
                cptHint = ""
            )
        )

        val primary = state.primaryTarget as WizardRouteTarget.ToReconciliationViewer
        assertEquals("NEW-CLAIM", primary.prefillClaimId)
        assertEquals(false, primary.startWithIssuesFilterOn)
        assertEquals(null, primary.highlightCptHint)
        assertTrue(state.secondaryTargets.isEmpty())
    }

    @Test
    fun stepBoundariesAreExact() {
        assertEquals(5, WizardStep.entries.size)
        assertNull(BillWizardRouter.previousStep(WizardStep.BILLER))
        assertNull(BillWizardRouter.nextStep(WizardStep.COLLECTION))
    }

    @Test
    fun stepChainWalksForwardAndBackwardAndLocksTheOrder() {
        val expectedOrder = listOf(
            WizardStep.BILLER,
            WizardStep.CODE,
            WizardStep.PLAN_PAYMENT,
            WizardStep.EMERGENCY,
            WizardStep.COLLECTION
        )
        assertEquals(expectedOrder, WizardStep.entries)

        // Forward: every step advances to the next, the last returns null.
        expectedOrder.zipWithNext().forEach { (current, next) ->
            assertEquals(next, BillWizardRouter.nextStep(current))
        }
        assertNull(BillWizardRouter.nextStep(WizardStep.COLLECTION))

        // Backward: symmetric, the first returns null.
        expectedOrder.reversed().zipWithNext().forEach { (current, previous) ->
            assertEquals(previous, BillWizardRouter.previousStep(current))
        }
        assertNull(BillWizardRouter.previousStep(WizardStep.BILLER))
    }

    @Test
    fun sanitizersNormalizeClaimAndCptHints() {
        assertEquals("NEW-CLAIM", sanitizeClaimId("   "))
        assertEquals("CLM-123", sanitizeClaimId("CLM 123\u0000"))
        assertEquals("NEW-CLAIM", sanitizeClaimId("\t\n"))
        assertEquals(40, sanitizeClaimId("C".repeat(80)).length)
        // Path separators and traversal can never survive as a path segment.
        assertEquals("CLM-..-..-etc", sanitizeClaimId("CLM/../../etc"))
        assertEquals("etc-passwd", sanitizeClaimId("../../etc/passwd"))
        assertEquals("NEW-CLAIM", sanitizeClaimId(".."))
        assertEquals("NEW-CLAIM", sanitizeClaimId("."))
        assertEquals("a-b", sanitizeClaimId("a\\b"))

        assertEquals("AB12C", normalizeCptHint(" ab12c "))
        assertNull(normalizeCptHint("2744"))
        assertNull(normalizeCptHint("ABCDE-extra"))
        assertNull(normalizeCptHint(""))
    }

    @Test
    fun malformedClaimIdsAreSanitizedOrFallBack() {
        listOf("", "   ", "\t\n", "CLM/../../etc", "CLM 123\u0000").forEach { badId ->
            val state = route(WizardAnswers(claimIdHint = badId))
            val primary = state.primaryTarget as WizardRouteTarget.ToReconciliationViewer
            assertTrue(
                "bad id '$badId' -> '${primary.prefillClaimId}'",
                primary.prefillClaimId == "NEW-CLAIM" ||
                    (primary.prefillClaimId.isNotBlank() &&
                        primary.prefillClaimId.none { it.isISOControl() } &&
                        !primary.prefillClaimId.contains('/') &&
                        !primary.prefillClaimId.contains('\\') &&
                        primary.prefillClaimId != "." &&
                        primary.prefillClaimId != "..")
            )
        }
    }

    @Test
    fun normalizeCptHintAcceptsOnlyCanonicalFiveCharCodes() {
        // Accepted / normalized
        assertEquals("99213", normalizeCptHint("99213"))
        assertEquals("99213", normalizeCptHint(" 99213 "))
        assertEquals("AB12C", normalizeCptHint("ab12c"))
        assertEquals("J0129", normalizeCptHint("J0129"))
        assertEquals("0001F", normalizeCptHint("0001F"))

        // Space-normalized but valid after cleaning (documents actual contract)
        assertEquals("99213", normalizeCptHint("99 213"))
        assertEquals("ABCDE", normalizeCptHint("A B C D E"))

        // Fail-closed malformed inputs
        val malformed = listOf(
            "",
            "   ",
            "992",
            "9921",
            "992133",
            "99213A",
            "ABCDE-extra",
            "99213-25",
            "\u200B99213",      // zero-width space (Cf) not stripped
            "99\u200D213",      // zero-width joiner
            "\uFF19\uFF19\uFF12\uFF11\uFF13", // fullwidth digits
            "99213\u0301",      // combining diacritic
            ".....",
            "ABCDEF",
            "12-34"
        )
        malformed.forEach { raw ->
            assertNull("expected null for malformed CPT '$raw'", normalizeCptHint(raw))
        }
    }

    @Test
    fun sanitizeClaimIdHandlesAdversarialInputs() {
        assertEquals("NEW-CLAIM", sanitizeClaimId(""))
        assertEquals("NEW-CLAIM", sanitizeClaimId("   "))
        assertEquals("NEW-CLAIM", sanitizeClaimId("\u0000\u0001"))
        assertEquals("NEW-CLAIM", sanitizeClaimId(".."))
        assertEquals("NEW-CLAIM", sanitizeClaimId("..."))
        assertEquals("CLM-123", sanitizeClaimId("CLM/123"))
        assertEquals("CLM-123", sanitizeClaimId("CLM\\123"))
        assertEquals("CLM-123", sanitizeClaimId("CLM:123"))
        // control chars stripped
        assertEquals("CLM123", sanitizeClaimId("CLM\u0000123"))
        // length cap
        val long = sanitizeClaimId("A".repeat(200))
        assertEquals(40, long.length)
    }

    @Test
    fun routingIsDeterministicForSameAnswers() {
        val answers = WizardAnswers(
            biller = BillerType.HOSPITAL_FACILITY,
            codeContext = CodeContext.DUPLICATE_OR_WRONG_CODE,
            planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
            emergency = EmergencyStatus.YES_EMERGENCY,
            collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS,
            claimIdHint = "CLM-1",
            cptHint = "99285"
        )
        val first = route(answers)
        val second = route(answers)
        assertEquals(first.primaryTarget, second.primaryTarget)
        assertEquals(first.secondaryTargets, second.secondaryTargets)
        assertEquals(first.secondaryTargets.size, first.secondaryTargets.distinct().size)
    }

    @Test
    fun malformedCptHintsNeverLeakButNsaRoutingStillWins() {
        listOf("", "   ", "2744", "ABCDE", "27447-extra").forEach { badCpt ->
            val state = route(
                WizardAnswers(
                    emergency = EmergencyStatus.YES_EMERGENCY,
                    planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
                    cptHint = badCpt
                )
            )
            assertEquals(
                DisputeTemplate.BALANCE_BILLING_NSA,
                (state.primaryTarget as WizardRouteTarget.ToDisputeComposer).template
            )
            val reconcile = state.secondaryTargets
                .filterIsInstance<WizardRouteTarget.ToReconciliationViewer>()
                .single()
            assertEquals("NEW-CLAIM", reconcile.prefillClaimId)
            assertTrue(reconcile.startWithIssuesFilterOn)
            assertTrue(
                "bad cpt '$badCpt' -> '${reconcile.highlightCptHint}'",
                reconcile.highlightCptHint == null ||
                    reconcile.highlightCptHint.matches(Regex("^[0-9A-Z]{5}$"))
            )
        }
    }

    @Test
    fun fullCollisionSecondaryOrderIsStableAndDeduplicated() {
        val state = route(
            WizardAnswers(
                biller = BillerType.ER_OR_AMBULANCE,
                codeContext = CodeContext.DUPLICATE_OR_WRONG_CODE,
                planPayment = PlanPaymentStatus.BILLED_ABOVE_EOB,
                emergency = EmergencyStatus.YES_EMERGENCY,
                collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS,
                claimIdHint = "CLM-ORDER-1",
                cptHint = "27447"
            )
        )

        assertTrue(state.primaryTarget is WizardRouteTarget.ToAppealCalendar)
        val secondaries = state.secondaryTargets
        assertEquals(3, secondaries.size)
        assertEquals(secondaries.size, secondaries.distinct().size)
        assertFalse(secondaries.contains(state.primaryTarget))

        val composers = secondaries.filterIsInstance<WizardRouteTarget.ToDisputeComposer>()
        assertEquals(
            listOf(DisputeTemplate.ECA_MORATORIUM_501R, DisputeTemplate.BALANCE_BILLING_NSA),
            composers.map { it.template }
        )
        val reconcile = secondaries
            .filterIsInstance<WizardRouteTarget.ToReconciliationViewer>()
            .single()
        assertEquals("CLM-ORDER-1", reconcile.prefillClaimId)
        assertEquals("27447", reconcile.highlightCptHint)
    }

    @Test
    fun evaluationIsIdempotent() {
        val answers = WizardAnswers(
            collectionNotice = CollectionNoticeStatus.FIRST_NOTICE_UNDER_30_DAYS,
            emergency = EmergencyStatus.YES_EMERGENCY
        )
        assertEquals(route(answers), route(answers))
    }
}
