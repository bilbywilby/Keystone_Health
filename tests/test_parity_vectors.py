from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from src.appeal_router import route_tracks
from tests.parity_vectors import (
    load_parity_vectors,
    normalize_vector_inputs,
    parse_vector_lines,
)

SAMPLE_VECTORS = """\
# Comment line ignored
case=nested_overrides_flat
internalAppealWaived=false
appeal.internal.waived=  WAIVED  
appeal.deemedExhausted=true
expeditedRequested=false
appeal.expeditedRequested=true
expect.status=Indeterminate
expect.exhaustion=DeemedExhausted
expect.waived=Applicable
expect.expedited=Requested
expect.reasonCode=NESTED_WAIVED

case=numeric_and_whitespace_non_coercion
deemedExhausted=1
expeditedRequested=0
appeal.internal.waived=  \\t\\n 
expect.status=Indeterminate
expect.exhaustion=Indeterminate
expect.waived=Indeterminate
expect.expedited=Indeterminate
expect.reasonCode=UNRESOLVED_FLAG
"""


def project_case(raw_fields: dict[str, str]) -> dict[str, str]:
    """Harness projection: router status plus normalized override tokens.

    The routers do not read the dotted ``appeal.*`` keys, so nested-over-flat
    precedence is a harness concern applied here, at the projection boundary.
    """
    inputs = normalize_vector_inputs(raw_fields)

    track_status = route_tracks(raw_fields)["FEDERAL_EXTERNAL_REVIEW"]
    status = {"Applicable": "Eligible", "Excluded": "NotEligible"}.get(
        track_status, "Indeterminate"
    )

    exhaustion = (
        "DeemedExhausted"
        if inputs.deemed_exhausted_token in {"TRUE", "DEEMED_EXHAUSTED"}
        else "Indeterminate"
    )
    waived = (
        "Applicable"
        if inputs.internal_waived_token in {"TRUE", "WAIVED"}
        else "NotApplicable"
        if inputs.internal_waived_token == "FALSE"
        else "Indeterminate"
    )
    expedited = (
        "Requested"
        if inputs.expedited_requested_token == "TRUE"
        else "NotRequested"
        if inputs.expedited_requested_token == "FALSE"
        else "Indeterminate"
    )

    tokens = (
        inputs.deemed_exhausted_token,
        inputs.expedited_requested_token,
        inputs.internal_waived_token,
    )
    if all(token is None for token in tokens) and raw_fields:
        reason_code = "UNRESOLVED_FLAG"
    elif waived == "Applicable" and "appeal.internal.waived" in raw_fields:
        reason_code = "NESTED_WAIVED"
    elif expedited == "Requested":
        reason_code = "EXPEDITED_RULE"
    elif exhaustion != "Indeterminate":
        reason_code = "EXHAUSTION_RULE"
    else:
        reason_code = "FLAT_FALLBACK"

    return {
        "status": status,
        "exhaustion": exhaustion,
        "waived": waived,
        "expedited": expedited,
        "reasonCode": reason_code,
    }


class ParityVectorTests(unittest.TestCase):
    def test_parse_and_normalize_nested_precedence(self) -> None:
        cases = parse_vector_lines(SAMPLE_VECTORS.splitlines(keepends=True))
        self.assertEqual(len(cases), 2)

        first = cases[0]
        self.assertEqual(first.name, "nested_overrides_flat")
        inputs = normalize_vector_inputs(first.raw_fields)
        self.assertEqual(inputs.internal_waived_token, "WAIVED")
        self.assertEqual(inputs.deemed_exhausted_token, "TRUE")
        self.assertEqual(inputs.expedited_requested_token, "TRUE")
        self.assertEqual(first.expected["reasonCode"], "NESTED_WAIVED")

    def test_numeric_zero_one_and_whitespace_stay_unresolved(self) -> None:
        cases = parse_vector_lines(SAMPLE_VECTORS.splitlines(keepends=True))
        second = cases[1]
        self.assertEqual(second.name, "numeric_and_whitespace_non_coercion")

        inputs = normalize_vector_inputs(second.raw_fields)
        self.assertIsNone(inputs.deemed_exhausted_token)
        self.assertIsNone(inputs.expedited_requested_token)
        self.assertIsNone(inputs.internal_waived_token)

    def test_missing_plan_facts_keep_status_indeterminate(self) -> None:
        # No market/funding/issuing-state facts are present, so the federal
        # track cannot be Eligible -- both routers return Indeterminate.
        cases = parse_vector_lines(SAMPLE_VECTORS.splitlines(keepends=True))
        self.assertEqual(project_case(cases[0].raw_fields)["status"], "Indeterminate")

    def test_load_from_file_and_projection_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            vector_path = Path(tmpdir) / "router.vectors"
            vector_path.write_text(SAMPLE_VECTORS, encoding="utf-8")

            for case in load_parity_vectors(str(vector_path)):
                with self.subTest(case=case.name):
                    projection = project_case(case.raw_fields)
                    for key, expected_val in case.expected.items():
                        self.assertEqual(projection[key], expected_val, key)

    def test_flat_fallback_order_for_expedited(self) -> None:
        inputs = normalize_vector_inputs(
            {
                "expeditedExternalReviewEligible": "  true ",
            }
        )
        self.assertEqual(inputs.expedited_requested_token, "TRUE")

    def test_external_vector_file_if_provided(self) -> None:
        env_path = os.environ.get("PARITY_VECTOR_FILE")
        if not env_path:
            self.skipTest("PARITY_VECTOR_FILE not set")
        cases = load_parity_vectors(env_path)
        self.assertGreater(len(cases), 0)
        for case in cases:
            with self.subTest(case=case.name):
                projection = project_case(case.raw_fields)
                for key, expected_val in case.expected.items():
                    self.assertEqual(projection[key], expected_val, key)


if __name__ == "__main__":
    unittest.main()
