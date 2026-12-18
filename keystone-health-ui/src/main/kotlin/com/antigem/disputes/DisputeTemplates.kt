package com.antigem.disputes

enum class TemplateLocale(val code: String) {
    EN("en"),
    ES("es");

    companion object {
        fun fromCode(code: String): TemplateLocale =
            entries.firstOrNull { it.code.equals(code.trim(), ignoreCase = true) }
                ?: throw IllegalArgumentException("Unsupported template locale: '$code'")
    }
}

data class DisputeTemplate(
    val id: String,
    val locale: TemplateLocale,
    val title: String,
    val requiredPlaceholders: Set<String>,
    val body: String,
) {
    init {
        require(id.isNotBlank()) { "Template id must not be blank" }
        require(title.isNotBlank()) { "Template title must not be blank" }
        require(body.isNotBlank()) { "Template body must not be blank" }
        require(requiredPlaceholders.isNotEmpty()) {
            "Template '$id' (${locale.code}) must declare at least one required placeholder"
        }
    }

    fun missingPlaceholders(values: Map<String, String>): List<String> =
        requiredPlaceholders
            .filter { key -> values[key].isNullOrBlank() }
            .sorted()

    fun render(
        values: Map<String, String>,
        strict: Boolean = true,
    ): String {
        val missing = missingPlaceholders(values)
        if (strict && missing.isNotEmpty()) {
            throw IllegalArgumentException(
                "Missing or blank required placeholders for $id (${locale.code}): ${missing.joinToString(", ")}"
            )
        }

        var rendered = body
        for ((rawKey, rawValue) in values) {
            val key = rawKey.trim()
            if (key.isEmpty()) continue
            rendered = rendered.replace("{{$key}}", rawValue)
        }
        return rendered
    }
}

object DisputeTemplateRegistry {
    private val tokenPattern = Regex("""\{\{([A-Z0-9_]+)\}\}""")

    val TPL_01_EN = DisputeTemplate(
        id = "TPL-01",
        locale = TemplateLocale.EN,
        title = "Surprise / Out-of-Network Balance Bill Dispute",
        requiredPlaceholders = setOf(
            "LETTER_DATE",
            "RECIPIENT_NAME",
            "RECIPIENT_DEPARTMENT",
            "RECIPIENT_ADDRESS",
            "PATIENT_FULL_NAME",
            "PATIENT_MAILING_ADDRESS",
            "PATIENT_PHONE",
            "PATIENT_EMAIL",
            "MEMBER_ID",
            "PLAN_NAME",
            "PLAN_REGULATORY_TYPE",
            "CLAIM_OR_ACCOUNT_ID",
            "SERVICE_DATE_START",
            "SERVICE_DATE_END",
            "FACILITY_NAME",
            "FACILITY_NETWORK_STATUS",
            "PROVIDER_NAME",
            "PROVIDER_SPECIALTY",
            "RECIPIENT_CONTACT_OR_TEAM",
            "ENCOUNTER_CATEGORY",
            "OPTIONAL_STATE_STATUTE",
            "EOB_DATE",
            "BILLED_AMOUNT_USD",
            "ALLOWED_OR_RECOGNIZED_AMOUNT_USD",
            "PLAN_PAID_AMOUNT_USD",
            "EXPECTED_IN_NETWORK_COST_SHARE_USD",
            "BILLED_PATIENT_AMOUNT_USD",
            "VARIANCE_AMOUNT_USD",
            "CARC_RARC_OR_BILL_NOTES",
            "RESPONSE_DEADLINE_DAYS",
            "ENCLOSURE_1",
            "ENCLOSURE_2",
            "ENCLOSURE_3",
        ),
        body = """
            Date: {{LETTER_DATE}}

            To:
            {{RECIPIENT_NAME}}
            {{RECIPIENT_DEPARTMENT}}
            {{RECIPIENT_ADDRESS}}

            From:
            {{PATIENT_FULL_NAME}}
            {{PATIENT_MAILING_ADDRESS}}
            {{PATIENT_PHONE}} | {{PATIENT_EMAIL}}

            Re: Dispute of Out-of-Network Balance Bill / Cost-Sharing Variance
                Member / Policy ID: {{MEMBER_ID}}
                Group / Plan Name: {{PLAN_NAME}} (Plan Type: {{PLAN_REGULATORY_TYPE}})
                Claim / Account Number: {{CLAIM_OR_ACCOUNT_ID}}
                Date(s) of Service: {{SERVICE_DATE_START}} to {{SERVICE_DATE_END}}
                Facility Name & Network Status: {{FACILITY_NAME}} ({{FACILITY_NETWORK_STATUS}})
                Rendering Provider Name & Specialty: {{PROVIDER_NAME}} ({{PROVIDER_SPECIALTY}})

            Dear {{RECIPIENT_CONTACT_OR_TEAM}},

            I am writing to dispute a balance bill and/or cost-sharing calculation for health care services furnished on {{SERVICE_DATE_START}} at {{FACILITY_NAME}} by {{PROVIDER_NAME}}.

            1. Basis for Protection
            This encounter involves {{ENCOUNTER_CATEGORY}}. Under the federal No Surprises Act (45 CFR Part 149, including 45 CFR §§ 149.110, 149.120, 149.410, and 149.420) [and applicable state surprise-billing provisions: {{OPTIONAL_STATE_STATUTE}}], out-of-network balance billing is prohibited in covered situations and patient cost-sharing may not exceed applicable in-network cost-sharing calculated using the recognized amount.

            2. Audit Summary & Variance Figures
            Based on my claim records and Explanation of Benefits (EOB) dated {{EOB_DATE}}:
            - Provider Billed Amount: {{BILLED_AMOUNT_USD}}
            - Plan Allowed / Recognized Amount: {{ALLOWED_OR_RECOGNIZED_AMOUNT_USD}}
            - Plan Payment Issued: {{PLAN_PAID_AMOUNT_USD}}
            - In-Network Cost-Sharing Expected Under Plan: {{EXPECTED_IN_NETWORK_COST_SHARE_USD}}
            - Amount Billed or Assigned to Patient: {{BILLED_PATIENT_AMOUNT_USD}}
            - Identified Variance / Prohibited Balance Bill: {{VARIANCE_AMOUNT_USD}}
            - Reason Codes / Notes on EOB or Bill: {{CARC_RARC_OR_BILL_NOTES}}

            3. Requested Action
            Please review this claim and take the following corrective actions within {{RESPONSE_DEADLINE_DAYS}} calendar days:
            - If you are the billing provider/facility: Cancel or adjust off any prohibited balance bill above my in-network cost-sharing amount ({{EXPECTED_IN_NETWORK_COST_SHARE_USD}}), cease any collection or dunning notices on the disputed balance, and issue a corrected statement showing only my verified in-network responsibility.
            - If you are the health plan/issuer: Re-adjudicate claim {{CLAIM_OR_ACCOUNT_ID}} in compliance with 45 CFR Part 149, apply any cost-sharing paid toward my in-network deductible and in-network out-of-pocket maximum, provide Qualifying Payment Amount (QPA) and any downcoding disclosures required under 45 CFR § 149.140, and issue a revised EOB.

            Please send written confirmation of the adjustment to the address above.

            Sincerely,

            {{PATIENT_FULL_NAME}}

            Enclosures:
            - {{ENCLOSURE_1}}
            - {{ENCLOSURE_2}}
            - {{ENCLOSURE_3}}
        """.trimIndent(),
    )

    val TPL_01_ES = DisputeTemplate(
        id = "TPL-01",
        locale = TemplateLocale.ES,
        title = "Disputa de Factura Sorpresa / Fuera de Red",
        requiredPlaceholders = TPL_01_EN.requiredPlaceholders,
        body = """
            Fecha: {{LETTER_DATE}}

            Para:
            {{RECIPIENT_NAME}}
            {{RECIPIENT_DEPARTMENT}}
            {{RECIPIENT_ADDRESS}}

            De:
            {{PATIENT_FULL_NAME}}
            {{PATIENT_MAILING_ADDRESS}}
            {{PATIENT_PHONE}} | {{PATIENT_EMAIL}}

            Asunto: Disputa de factura por saldo fuera de la red / Variación en el costo compartido
                    ID de miembro / Póliza: {{MEMBER_ID}}
                    Nombre del grupo / Plan: {{PLAN_NAME}} (Tipo de plan: {{PLAN_REGULATORY_TYPE}})
                    Número de reclamación / Cuenta: {{CLAIM_OR_ACCOUNT_ID}}
                    Fecha(s) de servicio: {{SERVICE_DATE_START}} a {{SERVICE_DATE_END}}
                    Nombre del centro y estado en la red: {{FACILITY_NAME}} ({{FACILITY_NETWORK_STATUS}})
                    Nombre del proveedor que presta el servicio y especialidad: {{PROVIDER_NAME}} ({{PROVIDER_SPECIALTY}})

            Estimado/a {{RECIPIENT_CONTACT_OR_TEAM}}:

            Le escribo para disputar una factura por el saldo restante y/o el cálculo del costo compartido correspondiente a los servicios de atención médica prestados el {{SERVICE_DATE_START}} en {{FACILITY_NAME}} por {{PROVIDER_NAME}}.

            1. Fundamento de protección
            Este encuentro corresponde a {{ENCOUNTER_CATEGORY}}. Conforme a la Ley Federal Sin Facturas Sorpresa (No Surprises Act, 45 CFR Part 149, incluidos 45 CFR §§ 149.110, 149.120, 149.410 y 149.420) [y las disposiciones estatales aplicables sobre facturación sorpresa: {{OPTIONAL_STATE_STATUTE}}], se prohíbe la facturación del saldo fuera de la red en las situaciones cubiertas y el costo compartido del paciente no puede superar el costo compartido aplicable dentro de la red calculado mediante el monto reconocido.

            2. Resumen de auditoría y cifras de variación
            Según mis registros de reclamación y la Explicación de Beneficios (EOB) con fecha {{EOB_DATE}}:
            - Monto facturado por el proveedor: {{BILLED_AMOUNT_USD}}
            - Monto permitido / Reconocido por el plan: {{ALLOWED_OR_RECOGNIZED_AMOUNT_USD}}
            - Pago emitido por el plan: {{PLAN_PAID_AMOUNT_USD}}
            - Costo compartido esperado dentro de la red según el plan: {{EXPECTED_IN_NETWORK_COST_SHARE_USD}}
            - Monto facturado o asignado al paciente: {{BILLED_PATIENT_AMOUNT_USD}}
            - Variación identificada / Factura de saldo prohibida: {{VARIANCE_AMOUNT_USD}}
            - Códigos de razón / Notas en la EOB o factura: {{CARC_RARC_OR_BILL_NOTES}}

            3. Medida solicitada
            Solicito que revisen esta reclamación y adopten las siguientes medidas correctivas dentro de {{RESPONSE_DEADLINE_DAYS}} días calendario:
            - Si usted es el proveedor o centro que factura: Cancele o ajuste cualquier cobro prohibido por saldo fuera de la red que supere mi monto de costo compartido dentro de la red ({{EXPECTED_IN_NETWORK_COST_SHARE_USD}}), suspenda cualquier gestión de cobro o aviso de mora sobre el saldo disputado y emita un estado de cuenta corregido que muestre únicamente mi responsabilidad verificada dentro de la red.
            - Si usted es el plan de salud o aseguradora: Re-adjudique la reclamación {{CLAIM_OR_ACCOUNT_ID}} conforme a 45 CFR Part 149, aplique cualquier costo compartido pagado hacia mi deducible dentro de la red y mi máximo de desembolso personal dentro de la red, proporcione el Monto de Pago Calificado (QPA) y cualquier divulgación sobre reducción de códigos (downcoding) exigida por 45 CFR § 149.140, y emita una EOB revisada.

            Envíe una confirmación por escrito del ajuste a la dirección indicada arriba.

            Atentamente,

            {{PATIENT_FULL_NAME}}

            Anexos:
            - {{ENCLOSURE_1}}
            - {{ENCLOSURE_2}}
            - {{ENCLOSURE_3}}
        """.trimIndent(),
    )

    val TPL_05_EN = DisputeTemplate(
        id = "TPL-05",
        locale = TemplateLocale.EN,
        title = "Debt Validation & Dispute (15 U.S.C. § 1692g & 12 CFR § 1006.34)",
        requiredPlaceholders = setOf(
            "LETTER_DATE",
            "DELIVERY_METHOD",
            "COLLECTOR_NAME",
            "COLLECTOR_DISPUTE_ADDRESS",
            "CONSUMER_FULL_NAME",
            "CONSUMER_MAILING_ADDRESS",
            "COLLECTOR_ACCOUNT_ID",
            "ORIGINAL_CREDITOR_OR_PROVIDER",
            "VALIDATION_NOTICE_DATE",
            "CLAIMED_BALANCE_USD",
            "OPTIONAL_STATE_DEBT_STATUTE",
            "DISPUTE_SCOPE",
            "DISPUTED_AMOUNT_USD",
            "SPECIFIC_DISPUTE_DETAILS",
            "ENCLOSURE_1",
            "ENCLOSURE_2",
        ),
        body = """
            Date: {{LETTER_DATE}}
            Sent Via: {{DELIVERY_METHOD}}

            To:
            {{COLLECTOR_NAME}}
            {{COLLECTOR_DISPUTE_ADDRESS}}

            From:
            {{CONSUMER_FULL_NAME}}
            {{CONSUMER_MAILING_ADDRESS}}

            Re: Notice of Dispute and Request for Debt Validation Pursuant to 15 U.S.C. § 1692g and 12 CFR § 1006.34
                Collector Reference / Account ID: {{COLLECTOR_ACCOUNT_ID}}
                Original Creditor / Health Care Provider: {{ORIGINAL_CREDITOR_OR_PROVIDER}}
                Date of Validation / Initial Notice: {{VALIDATION_NOTICE_DATE}}
                Claimed Balance Stated in Notice: {{CLAIMED_BALANCE_USD}}

            Dear {{COLLECTOR_NAME}} Validation & Disputes Team,

            I am writing in response to your communication dated {{VALIDATION_NOTICE_DATE}} regarding account {{COLLECTOR_ACCOUNT_ID}} referencing {{ORIGINAL_CREDITOR_OR_PROVIDER}} in the stated amount of {{CLAIMED_BALANCE_USD}}.

            1. Dispute of Debt & Validation Request
            Pursuant to the Fair Debt Collection Practices Act (15 U.S.C. § 1692g) and Regulation F (12 CFR § 1006.34) [and applicable state consumer protection/debt-collection law: {{OPTIONAL_STATE_DEBT_STATUTE}}], I dispute this debt in {{DISPUTE_SCOPE}} (disputed amount: {{DISPUTED_AMOUNT_USD}}).

            Please provide written verification and validation information required under 15 U.S.C. § 1692g and 12 CFR § 1006.34, including:
            - The name of the current creditor and the original creditor/provider associated with the account;
            - The account number associated with the debt on the itemization date, the itemization date used, the amount of the debt on the itemization date, and an itemization of interest, fees, payments, and credits since that date; and
            - Supporting documentation establishing the amount claimed and my liability for the balance.

            2. Specific Billing / Insurance Discrepancy Notes
            {{SPECIFIC_DISPUTE_DETAILS}}

            3. Statutory Cease-Collection / Reporting Notice
            Until you mail written verification of the disputed debt in accordance with 15 U.S.C. § 1692g(b), please cease collection activities on the disputed portion as required by federal law and ensure all communications are directed in writing to my mailing address above.

            Sincerely,

            {{CONSUMER_FULL_NAME}}

            Enclosures:
            - {{ENCLOSURE_1}}
            - {{ENCLOSURE_2}}
        """.trimIndent(),
    )

    val TPL_05_ES = DisputeTemplate(
        id = "TPL-05",
        locale = TemplateLocale.ES,
        title = "Validación y Disputa de Deuda (15 U.S.C. § 1692g y 12 CFR § 1006.34)",
        requiredPlaceholders = TPL_05_EN.requiredPlaceholders,
        body = """
            Fecha: {{LETTER_DATE}}
            Enviado por: {{DELIVERY_METHOD}}

            Para:
            {{COLLECTOR_NAME}}
            {{COLLECTOR_DISPUTE_ADDRESS}}

            De:
            {{CONSUMER_FULL_NAME}}
            {{CONSUMER_MAILING_ADDRESS}}

            Asunto: Aviso de disputa y solicitud de validación de deuda conforme a 15 U.S.C. § 1692g y 12 CFR § 1006.34
                    Referencia de cobrador / ID de cuenta: {{COLLECTOR_ACCOUNT_ID}}
                    Acreedor original / Proveedor de atención médica: {{ORIGINAL_CREDITOR_OR_PROVIDER}}
                    Fecha de validación / Aviso inicial: {{VALIDATION_NOTICE_DATE}}
                    Saldo reclamado indicado en el aviso: {{CLAIMED_BALANCE_USD}}

            Estimado equipo de Validación y Disputas de {{COLLECTOR_NAME}}:

            Le escribo en respuesta a su comunicación con fecha {{VALIDATION_NOTICE_DATE}} relativa a la cuenta {{COLLECTOR_ACCOUNT_ID}} que hace referencia a {{ORIGINAL_CREDITOR_OR_PROVIDER}} por el monto indicado de {{CLAIMED_BALANCE_USD}}.

            1. Disputa de la deuda y solicitud de validación
            Conforme a la Ley de Prácticas Justas de Cobro de Deudas (FDCPA, 15 U.S.C. § 1692g) y al Reglamento F (12 CFR § 1006.34) [y a la ley estatal aplicable de protección al consumidor o cobro de deudas: {{OPTIONAL_STATE_DEBT_STATUTE}}], disputo esta deuda en {{DISPUTE_SCOPE}} (monto disputado: {{DISPUTED_AMOUNT_USD}}).

            Sirva proporcionar la verificación por escrito y la información de validación exigidas por 15 U.S.C. § 1692g y 12 CFR § 1006.34, incluyendo:
            - El nombre del acreedor actual y del acreedor o proveedor original asociado con la cuenta;
            - El número de cuenta asociado con la deuda en la fecha de desglose (itemization date), la fecha de desglose utilizada, el monto de la deuda en dicha fecha y un desglose de intereses, cargos, pagos y créditos desde esa fecha; y
            - Documentación de respaldo que acredite el monto reclamado y mi responsabilidad por el saldo.

            2. Observaciones específicas sobre discrepancias de facturación o seguro
            {{SPECIFIC_DISPUTE_DETAILS}}

            3. Aviso legal de suspensión de cobro / Reporte
            Hasta que envíen por correo la verificación por escrito de la deuda disputada de conformidad con 15 U.S.C. § 1692g(b), sirvan suspender las actividades de cobro sobre la parte disputada según lo exige la ley federal y aseguren que todas las comunicaciones se dirijan por escrito a mi dirección postal arriba indicada.

            Atentamente,

            {{CONSUMER_FULL_NAME}}

            Anexos:
            - {{ENCLOSURE_1}}
            - {{ENCLOSURE_2}}
        """.trimIndent(),
    )

    val TPL_02_EN = DisputeTemplate(
        id = "TPL-02",
        locale = TemplateLocale.EN,
        title = "Improper Cost-Sharing on Preventive / Diagnostic Care",
        requiredPlaceholders = setOf(
            "LETTER_DATE",
            "RECIPIENT_NAME",
            "RECIPIENT_DEPARTMENT",
            "RECIPIENT_ADDRESS",
            "PATIENT_FULL_NAME",
            "PATIENT_MAILING_ADDRESS",
            "PATIENT_PHONE",
            "PATIENT_EMAIL",
            "MEMBER_ID",
            "PLAN_NAME",
            "PLAN_REGULATORY_TYPE",
            "CLAIM_OR_ACCOUNT_ID",
            "SERVICE_DATE_START",
            "SERVICE_DATE_END",
            "FACILITY_NAME",
            "PROVIDER_NAME",
            "RECIPIENT_CONTACT_OR_TEAM",
            "RESPONSE_DEADLINE_DAYS",
            "CPT_OR_HCPCS_CODES",
            "CLINICAL_INDICATION_OR_RISK_TIER",
            "APPLICABLE_MANDATE_CITATION",
            "EOB_DATE",
            "BILLED_COST_SHARE_USD",
            "EXPECTED_COST_SHARE_USD",
            "COST_SHARE_VARIANCE_USD",
            "CARC_RARC_NOTES",
            "ENCLOSURE_1",
            "ENCLOSURE_2",
        ),
        body = """
            {{LETTER_DATE}}

            {{RECIPIENT_NAME}}
            Attention: {{RECIPIENT_DEPARTMENT}}
            {{RECIPIENT_ADDRESS}}

            Re: Improper Cost-Sharing on Covered Preventive / Diagnostic Care
            Member: {{PATIENT_FULL_NAME}}
            Member ID: {{MEMBER_ID}}
            Plan: {{PLAN_NAME}} ({{PLAN_REGULATORY_TYPE}})
            Claim / Account: {{CLAIM_OR_ACCOUNT_ID}}
            Service date(s): {{SERVICE_DATE_START}} to {{SERVICE_DATE_END}}
            Facility: {{FACILITY_NAME}}
            Provider: {{PROVIDER_NAME}}
            Contact: {{RECIPIENT_CONTACT_OR_TEAM}}

            Dear Claims Review Team:

            I am writing to dispute the cost-sharing applied to the above claim. The services involved CPT/HCPCS
            {{CPT_OR_HCPCS_CODES}}, performed for {{CLINICAL_INDICATION_OR_RISK_TIER}}. Under
            {{APPLICABLE_MANDATE_CITATION}}, the patient cost share for this covered service should be
            {{EXPECTED_COST_SHARE_USD}}.

            The EOB dated {{EOB_DATE}} applied a cost share of {{BILLED_COST_SHARE_USD}}, a variance of
            {{COST_SHARE_VARIANCE_USD}}. The claim notes show: {{CARC_RARC_NOTES}}.

            Please reprocess the claim and refund or credit the difference within {{RESPONSE_DEADLINE_DAYS}} days.
            Enclosed for your review:
            - {{ENCLOSURE_1}}
            - {{ENCLOSURE_2}}

            You can reach me at {{PATIENT_PHONE}} or {{PATIENT_EMAIL}}.

            Sincerely,
            {{PATIENT_FULL_NAME}}
            {{PATIENT_MAILING_ADDRESS}}
        """.trimIndent(),
    )

    val TPL_02_ES = DisputeTemplate(
        id = "TPL-02",
        locale = TemplateLocale.ES,
        title = "Costo compartido indebido en atención preventiva / diagnóstica",
        requiredPlaceholders = setOf(
            "LETTER_DATE",
            "RECIPIENT_NAME",
            "RECIPIENT_DEPARTMENT",
            "RECIPIENT_ADDRESS",
            "PATIENT_FULL_NAME",
            "PATIENT_MAILING_ADDRESS",
            "PATIENT_PHONE",
            "PATIENT_EMAIL",
            "MEMBER_ID",
            "PLAN_NAME",
            "PLAN_REGULATORY_TYPE",
            "CLAIM_OR_ACCOUNT_ID",
            "SERVICE_DATE_START",
            "SERVICE_DATE_END",
            "FACILITY_NAME",
            "PROVIDER_NAME",
            "RECIPIENT_CONTACT_OR_TEAM",
            "RESPONSE_DEADLINE_DAYS",
            "CPT_OR_HCPCS_CODES",
            "CLINICAL_INDICATION_OR_RISK_TIER",
            "APPLICABLE_MANDATE_CITATION",
            "EOB_DATE",
            "BILLED_COST_SHARE_USD",
            "EXPECTED_COST_SHARE_USD",
            "COST_SHARE_VARIANCE_USD",
            "CARC_RARC_NOTES",
            "ENCLOSURE_1",
            "ENCLOSURE_2",
        ),
        body = """
            {{LETTER_DATE}}

            {{RECIPIENT_NAME}}
            Atención: {{RECIPIENT_DEPARTMENT}}
            {{RECIPIENT_ADDRESS}}

            Asunto: Costo compartido indebido en atención preventiva / diagnóstica cubierta
            Paciente: {{PATIENT_FULL_NAME}}
            ID de miembro: {{MEMBER_ID}}
            Plan: {{PLAN_NAME}} ({{PLAN_REGULATORY_TYPE}})
            Reclamo / Cuenta: {{CLAIM_OR_ACCOUNT_ID}}
            Fecha(s) de servicio: {{SERVICE_DATE_START}} a {{SERVICE_DATE_END}}
            Centro: {{FACILITY_NAME}}
            Proveedor: {{PROVIDER_NAME}}
            Contacto: {{RECIPIENT_CONTACT_OR_TEAM}}

            Estimado equipo de revisión de reclamos:

            Escribo para disputar el costo compartido aplicado al reclamo indicado. Los servicios corresponden a
            CPT/HCPCS {{CPT_OR_HCPCS_CODES}}, realizados por {{CLINICAL_INDICATION_OR_RISK_TIER}}. Bajo
            {{APPLICABLE_MANDATE_CITATION}}, el costo compartido del paciente para este servicio cubierto debería ser
            {{EXPECTED_COST_SHARE_USD}}.

            El EOB fechado {{EOB_DATE}} aplicó un costo compartido de {{BILLED_COST_SHARE_USD}}, una diferencia de
            {{COST_SHARE_VARIANCE_USD}}. Las notas del reclamo indican: {{CARC_RARC_NOTES}}.

            Solicito que se reprocese el reclamo y se reembolse o acredite la diferencia dentro de
            {{RESPONSE_DEADLINE_DAYS}} días. Adjunto para su revisión:
            - {{ENCLOSURE_1}}
            - {{ENCLOSURE_2}}

            Puede comunicarse conmigo en {{PATIENT_PHONE}} o {{PATIENT_EMAIL}}.

            Atentamente,
            {{PATIENT_FULL_NAME}}
            {{PATIENT_MAILING_ADDRESS}}
        """.trimIndent(),
    )

    private val registry: Map<Pair<String, TemplateLocale>, DisputeTemplate> =
        listOf(TPL_01_EN, TPL_01_ES, TPL_02_EN, TPL_02_ES, TPL_05_EN, TPL_05_ES)
            .associateBy { it.id.uppercase() to it.locale }

    fun get(
        templateId: String,
        locale: TemplateLocale,
    ): DisputeTemplate =
        registry[templateId.trim().uppercase() to locale]
            ?: throw IllegalArgumentException("Unknown template '$templateId' for locale '${locale.code}'")

    fun extractTokenKeys(template: DisputeTemplate): Set<String> =
        tokenPattern.findAll(template.body)
            .map { match -> match.groupValues[1] }
            .toSet()
}

fun renderDisputeTemplate(
    templateId: String,
    values: Map<String, String>,
    locale: TemplateLocale = TemplateLocale.EN,
    strict: Boolean = true,
): String = DisputeTemplateRegistry.get(templateId, locale).render(values = values, strict = strict)