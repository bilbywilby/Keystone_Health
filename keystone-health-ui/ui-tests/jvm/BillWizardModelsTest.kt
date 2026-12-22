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
}
