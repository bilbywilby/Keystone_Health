from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ConsumerReferenceEntry:
    """Bilingual English/Spanish consumer reference entry for a Pennsylvania statute."""

    act_id: str
    act_number: int
    bill_number: str
    short_title_en: str
    short_title_es: str
    effective_date: date
    enacted_date: date
    what_it_does_en: str
    what_it_does_es: str
    what_you_need_to_know_en: list[str]
    what_you_need_to_know_es: list[str]
    action_steps_en: list[str]
    action_steps_es: list[str]
    summary: str = ""
    domain: str = ""

    def to_dict(self) -> dict[str, Any]:
        raw = {
            "act_id": self.act_id,
            "act_number": self.act_number,
            "bill_number": self.bill_number,
            "short_title_en": self.short_title_en,
            "short_title_es": self.short_title_es,
            "effective_date": self.effective_date.isoformat(),
            "enacted_date": self.enacted_date.isoformat(),
            "what_it_does_en": self.what_it_does_en,
            "what_it_does_es": self.what_it_does_es,
            "what_you_need_to_know_en": self.what_you_need_to_know_en,
            "what_you_need_to_know_es": self.what_you_need_to_know_es,
            "action_steps_en": self.action_steps_en,
            "action_steps_es": self.action_steps_es,
            "summary": self.summary,
            "domain": self.domain,
        }
        return raw


def build_default_entries() -> list[ConsumerReferenceEntry]:
    """Build the default set of bilingual consumer reference entries for key 2025–2026 PA statutes."""
    entries = [
        ConsumerReferenceEntry(
            act_id="2026-85",
            act_number=85,
            bill_number="HB 2464",
            short_title_en="Substance Use Disorder Treatment Coverage (Act 85 of 2026 / HB 2464)",
            short_title_es="Cobertura para el Tratamiento de Trastornos por Uso de Sustancias (Ley 85 de 2026 / HB 2464)",
            effective_date=date(2026, 12, 21),
            enacted_date=date(2026, 10, 22),
            what_it_does_en=(
                "Updates Pennsylvania's commercial insurance rules governing coverage for "
                "inpatient detoxification, non-hospital residential rehabilitation, and "
                "outpatient substance-use disorder treatment, replacing outdated statutory "
                "terminology with modern clinical definitions."
            ),
            what_it_does_es=(
                "Actualiza las normas de seguros comerciales de Pensilvania que rigen la "
                "cobertura de desintoxicación para pacientes hospitalizados, rehabilitación "
                "residencial no hospitalaria y tratamiento ambulatorio por trastornos por "
                "uso de sustancias, reemplazando términos legales obsoletos por definiciones "
                "clínicas actuales."
            ),
            what_you_need_to_know_en=[
                "Clinical Certification: Before non-hospital residential or outpatient "
                "substance-use disorder benefits apply, a licensed physician or licensed "
                "psychologist must certify your condition and refer you to treatment.",
                "Facility Standards: Covered residential treatment programs must hold "
                "state licensure and meet Pennsylvania staffing standards.",
                "Parity Rights: Under federal and state mental health parity rules, "
                "insurers that cover substance-use disorder services cannot impose stricter "
                "financial or treatment limits than they apply to comparable medical or "
                "surgical care.",
            ],
            what_you_need_to_know_es=[
                "Certificación clínica: Antes de que se apliquen los beneficios residenciales "
                "no hospitalarios o ambulatorios, un médico con licencia o un psicólogo con "
                "licencia debe certificar su condición y derivarlo a tratamiento.",
                "Estándares de los centros: Los programas de tratamiento residencial cubiertos "
                "deben contar con licencia estatal y cumplir con los estándares de personal de "
                "Pensilvania.",
                "Derechos de paridad: Según las leyes federales y estatales de paridad de salud "
                "mental, las aseguradoras que cubren servicios por uso de sustancias no pueden "
                "imponer límites financieros o de tratamiento más estrictos que los aplicados "
                "a la atención médica o quirúrgica comparable.",
            ],
            action_steps_en=[
                "Keep a copy of your physician's or psychologist's written certification and "
                "referral before starting residential or outpatient care.",
                "Verify that your treatment facility is state-licensed.",
            ],
            action_steps_es=[
                "Conserve una copia de la certificación escrita y la derivación de su médico "
                "o psicólogo antes de iniciar atención residencial o ambulatoria.",
                "Verifique que el centro de tratamiento tenga licencia estatal.",
            ],
            summary="Updates SUD benefit definitions and clinical certification rules for "
                    "inpatient detox, residential, and outpatient care.",
            domain="health_insurance_benefits",
        ),
        ConsumerReferenceEntry(
            act_id="2026-98",
            act_number=98,
            bill_number="SB 804",
            short_title_en="Medical Device & IV Bag Chemical Restrictions (Act 98 of 2026 / SB 804)",
            short_title_es="Restricciones Químicas en Dispositivos Médicos y Bolsas Intravenosas (Ley 98 de 2026 / SB 804)",
            effective_date=date(2027, 1, 20),
            enacted_date=date(2026, 10, 22),
            what_it_does_en=(
                "Phases out intentionally added DEHP (a chemical plasticizer) from intravenous "
                "(IV) solution containers and IV tubing used in medical care, while separately "
                "phasing out PFAS (\"forever chemicals\") in Class B firefighting foam and "
                "requiring PFAS labels on firefighter protective gear."
            ),
            what_it_does_es=(
                "Elimina gradualmente el DEHP (un plastificante químico) añadido intencionalmente "
                "en bolsas de soluciones intravenosas (IV) y tubos IV utilizados en la atención "
                "médica, al tiempo que prohíbe gradualmente los químicos PFAS en espumas contra "
                "incendios Clase B y exige etiquetas de PFAS en el equipo de protección de "
                "bomberos."
            ),
            what_you_need_to_know_en=[
                "IV Solution Bags: Manufacturers must notify customers of DEHP-free container "
                "development by December 31, 2026, and are prohibited from manufacturing, "
                "selling, or distributing DEHP IV solution containers in Pennsylvania starting "
                "January 1, 2030.",
                "IV Tubing: Restrictions on intentionally added DEHP in IV tubing take effect "
                "January 1, 2035.",
                "Exemptions: Certain specialized medical products (such as blood bags, "
                "apheresis kits, and FDA-exempt devices) follow specific statutory exceptions.",
            ],
            what_you_need_to_know_es=[
                "Bolsas de solución intravenosa: Los fabricantes deben notificar a los clientes "
                "sobre el desarrollo de envases sin DEHP antes del 31 de diciembre de 2026, y "
                "están prohibidos de fabricar, vender o distribuir bolsas IV con DEHP en "
                "Pensilvania a partir del 1 de enero de 2030.",
                "Tubos intravenosos: Las restricciones sobre el DEHP añadido intencionalmente "
                "en tubos IV entran en vigor el 1 de enero de 2035.",
                "Exenciones: Ciertos productos médicos especializados (como bolsas de sangre, "
                "equipos de aféresis y dispositivos exentos por la FDA) siguen excepciones "
                "legales específicas.",
            ],
            action_steps_en=[
                "Patients undergoing frequent or prolonged IV infusions (such as chemotherapy, "
                "dialysis, or neonatal care) can ask their hospital or infusion center about "
                "the availability of DEHP-free IV bags and tubing during the transition period.",
            ],
            action_steps_es=[
                "Los pacientes que reciben infusiones intravenosas frecuentes o prolongadas "
                "(como quimioterapia, diálisis o cuidados neonatales) pueden consultar a su "
                "hospital o centro de infusión sobre la disponibilidad de bolsas y tubos IV sin "
                "DEHP durante el período de transición.",
            ],
            summary="Phases out DEHP in IV bags/tubing and restricts PFAS in Class B "
                    "firefighting foam and gear.",
            domain="medical_devices_and_environment",
        ),
        ConsumerReferenceEntry(
            act_id="2025-88",
            act_number=52,
            bill_number="SB 88",
            short_title_en="No-Cost Breast Cancer Screening & Diagnostic Imaging (Act 52 of 2025 / SB 88)",
            short_title_es="Pruebas de Detección e Imágenes Diagnósticas de Cáncer de Mama Sin Costo (Ley 52 de 2025 / SB 88)",
            effective_date=date(2026, 1, 1),  # First policies issued/renewed in 2026
            enacted_date=date(2025, 11, 24),
            what_it_does_en=(
                "Expands Pennsylvania's breast imaging protections (building on Act 1 of 2023) "
                "so patients with state-regulated health plans pay $0 out of pocket (no deductible, "
                "copayment, or coinsurance) for required diagnostic and supplemental breast imaging."
            ),
            what_it_does_es=(
                "Amplía las protecciones de imágenes mamarias de Pensilvania (complementando la "
                "Ley 1 de 2023) para que los pacientes con planes regulados por el estado paguen "
                "$0 de su bolsillo (sin deducible, copago ni coseguro) por estudios diagnósticos "
                "y complementarios requeridos."
            ),
            what_you_need_to_know_en=[
                "Covered Services at $0 Cost-Sharing: Diagnostic mammograms, diagnostic breast "
                "MRIs, and diagnostic breast ultrasounds, as well as supplemental screenings for "
                "individuals assessed at average or elevated risk (including annual mammograms "
                "for eligible patients under age 40).",
                "Eligible Plans: Applies when your state-regulated policy is issued or renewed "
                "on or after the law's effective schedule.",
            ],
            what_you_need_to_know_es=[
                "Servicios cubiertos con $0 de costo compartido: Mamografías diagnósticas, "
                "resonancias magnéticas (MRI) mamarias diagnósticas y ecografías (ultrasonidos) "
                "mamarias diagnósticas, además de pruebas complementarias para personas con "
                "riesgo promedio o elevado (incluidas mamografías anuales para pacientes elegibles "
                "menores de 40 años).",
                "Planos elegibles: Se aplica cuando su póliza regulada por el estado se emite o "
                "renueva en o después de la fecha de entrada en vigor correspondiente.",
            ],
            action_steps_en=[
                "Ask your employer's HR department or check your plan's Evidence of Coverage "
                "to confirm whether your policy is state-regulated (fully insured in PA) rather "
                "than self-insured.",
                "If you are billed a copay or deductible for covered diagnostic breast imaging, "
                "contact your insurer or file a consumer complaint with the Pennsylvania Insurance "
                "Department.",
            ],
            action_steps_es=[
                "Consulte con el departamento de Recursos Humanos de su empleador o revise la "
                "Evidencia de Cobertura de su plan para confirmar si su póliza está regulada por "
                "el estado (totalmente asegurada en Pensilvania) y no es autoasegurada.",
                "Si le facturan un copago o deducible por estudios diagnósticos cubiertos, "
                "comuníquese con su aseguradora o presente una queja ante el Departamento de "
                "Seguros de Pensilvania.",
            ],
            summary="Expands $0 cost-sharing for diagnostic and supplemental breast imaging "
                    "under state-regulated health plans.",
            domain="health_insurance_benefits",
        ),
    ]
    return entries


def validate_registry(entries: list[ConsumerReferenceEntry]) -> list[str]:
    """Validate a list of consumer reference entries. Returns warnings/errors; empty list = clean."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    for item in entries:
        if item.act_id in seen_ids:
            errors.append(f"Duplicate act_id in registry: {item.act_id}")
        seen_ids.add(item.act_id)
        # Validate date ordering
        if item.effective_date < item.enacted_date:
            errors.append(
                f"{item.act_id}: effective_date {item.effective_date} precedes enacted_date {item.enacted_date}"
            )
    return errors


def export_registry_json(entries: list[ConsumerReferenceEntry], output_path: Path) -> None:
    """Export a list of ConsumerReferenceEntry objects to a JSON file."""
    payload = {"jurisdiction": "PA", "session_year": 2026, "entries": [e.to_dict() for e in entries]}
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    items = build_default_entries()
    issues = validate_registry(items)
    if issues:
        raise SystemExit("Validation issues: " + "; ".join(issues))
    export_registry_json(items, Path("pa_2026_consumer_references_fixture.json"))
    print(f"Validated and exported {len(items)} PA 2026 consumer reference entries.")