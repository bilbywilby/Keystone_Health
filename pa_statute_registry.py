#!/usr/bin/env python3
"""
Pennsylvania 2026 Statute Registry
Domain-mapped registry of newly enacted 2026 Pennsylvania statutes
most relevant to health insurance, healthcare facilities, public health,
and consumer/civil compliance.

Intended for ingestion into deterministic rule engines (e.g., Keystone_Health,
pa_audit) using immutable primary-source keys per the integration schema.
"""

STATUTES_2026 = [
    {
        "act_number": "2026-85",
        "bill_number": "HB 2464",
        "target_citation": "40 P.S. §§ 908-1 to 908-8 (Insurance Company Law of 1921, Art. VI-A)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "health_insurance_benefits",
        "rule_trigger": "behavioral_health_sud_non_hospital_residential_or_outpatient_claim",
        "statutory_requirement": "licensed_physician_or_psychologist_certification_required_prior_to_benefit_application; updated_sud_terminology_governs_policy_forms"
    },
    {
        "act_number": "2026-105",
        "bill_number": "SB 1210",
        "target_citation": "Insurance Department Act of 1921 (P.L. 789, No. 285)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "insurance_administration",
        "rule_trigger": "insurance_producer_pre_licensure_education_course_oversee_duties",
        "statutory_requirement": "pennsylvania_insurance_commissioner_statutory_authority_over_producer_pre_licensure_education_and_departmental_oversight_duties"
    },
    {
        "act_number": "2026-hb2473",
        "bill_number": "HB 2473",
        "target_citation": "Insurance Company Law of 1921 / related insurance acts",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "insurance_code_cleanup",
        "rule_trigger": "obsolete_provision_repeal_statutory_study_mandate_cleanup",
        "statutory_requirement": "repeals_obsolete_insurance_provisions_and_completed_statutory_study_mandates_to_cleanup_inactive_cross_references_in_pennsylvania_insurance_code"
    },
    {
        "act_number": "2025-88",
        "bill_number": "SB 88",
        "target_citation": "Insurance Company Law of 1921",
        "enacted_date": "2025-11-25",
        "effective_date": "2026-01-01",
        "domain": "health_insurance_benefits",
        "rule_trigger": "supplemental_breast_cancer_screenings_no_cost_sharing",
        "statutory_requirement": "prohibits_cost_sharing_deductibles_copayments_coinsurance_for_supplemental_breast_cancer_screenings_and_diagnostic_exams_for_insured_patients_at_average_or_elevated_risk"
    },
    {
        "act_number": "2026-59",
        "bill_number": "HB 27",
        "target_citation": "Health Care Facilities Act (1979 P.L. 130, No. 48)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "healthcare_facilities",
        "rule_trigger": "surgical_smoke_evacuation_system_licensing_requirement",
        "statutory_requirement": "mandates_surgical_smoke_evacuation_systems_as_licensing_requirement_for_pennsylvania_hospitals_and_ambulatory_surgical_facilities"
    },
    {
        "act_number": "2026-98",
        "bill_number": "SB 804",
        "target_citation": "35 Pa.C.S. § 7390 (Title 35, Health and Safety)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "public_health_environmental",
        "rule_trigger": "phased_out_restricted_chemicals_iv_bags_medical_devices_pfas_firefighting_foam",
        "statutory_requirement": "phases_out_restricted_chemicals_in_intravenous_bags_and_covered_medical_devices_restricts_pfas_in_class_b_firefighting_foam_with_exemptions_airports_refineries_chemical_plants; enforced_via_dep_investigation_and_attorney_general_civil_penalties"
    },
    {
        "act_number": "2026-106",
        "bill_number": "SB 1212",
        "target_citation": "Sexual Assault Testing and Evidence Collection Act (35 P.S. § 10172.1 et seq.)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "sexual_assault_evidence",
        "rule_trigger": "lab_submission_sexual_assault_forensic_kits_victim_consent_6_month_analysis",
        "statutory_requirement": "mandates_labor_submission_of_all_sexual_assault_forensic_kits_with_victim_consent_requires_lab_analysis_within_6_months_of_receipt_codifies_survivor_track_kit_status_visibility_and_storage_rules"
    },
    {
        "act_number": "2026-74",
        "bill_number": "newborn_testing",
        "target_citation": "Newborn Child Testing Act (35 P.S. § 621 et seq.)",
        "enacted_date": "2026",
        "effective_date": "2026",
        "domain": "newborn_screening",
        "rule_trigger": "newborn_child_screening_panel_follow_up_care_program_updates",
        "statutory_requirement": "updates_statutory_mandates_for_pennsylvanias_newborn_child_screening_panel_and_follow_up_care_program"
    },
    {
        "act_number": "2026-97",
        "bill_number": "SB 1328",
        "target_citation": "Title 35 / Labor & Industry workplace safety",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "workplace_safety",
        "rule_trigger": "aed_required_at_utility_electrical_worksites",
        "statutory_requirement": "requires_automated_external_defibrillators_aeds_at_utility_and_electrical_worksites_with_department_of_labor_and_industry_enforcement_and_civil_penalties"
    },
    {
        "act_number": "2026-81",
        "bill_number": "HB 2299",
        "target_citation": "18 Pa.C.S. § 5704 (Wiretap Act)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "civil_procedure",
        "rule_trigger": "county_probation_officers_wear_body_worn_cameras_official_duties",
        "statutory_requirement": "amends_pennsylvanias_wiretap_act_to_permit_county_probation_officers_to_wear_body_worn_cameras_during_official_duties"
    },
    {
        "act_number": "2026-82",
        "bill_number": "HB 1935",
        "target_citation": "18 Pa.C.S. § 2706 (Crimes Code - terroristic threats)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "criminal_code",
        "rule_trigger": "terroristic_threats_definition_and_grading_elements",
        "statutory_requirement": "amends_the_crimes_code_definition_and_grading_elements_for_terroristic_threats"
    },
    {
        "act_number": "2026-87",
        "bill_number": "HB 2474",
        "target_citation": "23 Pa.C.S. Ch. 63 (Child Protective Services Law)",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "child_protective_services",
        "rule_trigger": "statutory_exclusions_child_abuse_mandated_reporter_obligations",
        "statutory_requirement": "amends_the_child_protective_services_law_regarding_statutory_exclusions_from_child_abuse_and_mandated_reporter_obligations"
    },
    {
        "act_number": "2026-113",
        "bill_number": "67 Pa.C.S.",
        "target_citation": "Human Services Code",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "child_care_standards",
        "rule_trigger": "mandatory_carbon_monoxide_alarms_child_care_centers_family_child_care_homes",
        "statutory_requirement": "establishes_mandatory_carbon_monoxide_alarm_standards_and_inspection_authority_for_child_care_centers_and_family_child_care_homes"
    },
    {
        "act_number": "2026-908",
        "bill_number": "SB 908",
        "enacted_date": "2026-11-25",
        "effective_date": "2026-12-21",
        "domain": "prevailing_wage",
        "rule_trigger": "closes_off_site_fabrication_loopholes_prevailing_wage_locality_tie",
        "statutory_requirement": "ties_prevailing_wage_rates_to_physical_project_locality_for_off_site_plumbing_HVAC_ductwork_electrical_welding_and_rebar_assembly"
    },
    {
        "act_number": "2026-119",
        "bill_number": "SB 1273",
        "target_citation": "74 Pa.C.S. Turnpike Code",
        "enacted_date": "2026-10-22",
        "effective_date": "2026-12-21",
        "domain": "transportation_tolling",
        "rule_trigger": "electronic_tolling_provisions_updates_authorizes_toll_records_sharing_law_enforcement_missing_person_investigations",
        "statutory_requirement": "updates_electronic_tolling_provisions_and_authorizes_pennsylvania_turnpike_commission_to_share_automated_tolling_records_with_law_enforcement_in_qualifying_missing_person_investigations"
    }
]

# Registry index by act number for O(1) lookup
STATUTE_INDEX = {s["act_number"]: s for s in STATUTES_2026}

# Domain summary for rule engine dispatch
DOMAIN_INDEX = {}
for s in STATUTES_2026:
    DOMAIN_INDEX.setdefault(s["domain"], []).append(s)

if __name__ == "__main__":
    import json
    print(json.dumps(STATUTES_2026, indent=2))
    print(f"\nTotal statutes: {len(STATUTES_2026)}")
    print(f"Domains: {list(DOMAIN_INDEX.keys())}")