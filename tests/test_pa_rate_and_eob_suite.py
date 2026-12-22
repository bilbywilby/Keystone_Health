from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
import json
import unittest


@dataclass
class RateTable:
    rows: list[list[str]]


class _HtmlTableParser(HTMLParser):
    """Zero-dependency HTML table parser with rowspan/colspan expansion."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[RateTable] = []
        self._in_table = False
        self._in_cell = False
        self._row_open = False
        self._buf: list[str] = []
        self._row_idx = 0
        self._col_idx = 0
        self._span_rowspan = 1
        self._span_colspan = 1
        self._grid: dict[tuple[int, int], str] = {}
        self._active_row: list[str] = []
        self._max_col_seen = 0
        self._table_start_row = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag == "table":
            if self._in_table:
                # Flush outer row before nested table; ignore nested table cells in flat grid.
                return
            self._in_table = True
            self._row_idx = 0
            self._grid = {}
            self._max_col_seen = 0
            self._table_start_row = 0
        elif tag == "tr" and self._in_table:
            # Implicitly close previous row if it was never closed.
            if self._row_open:
                if self._in_cell:
                    self._finalize_cell()
                self._finalize_row()
            self._active_row = []
            self._col_idx = 0
            self._row_open = True
        elif tag in ("td", "th") and self._in_table:
            if self._in_cell:
                self._finalize_cell()
            self._in_cell = True
            self._buf = []
            self._span_rowspan = self._parse_span(attr_map.get("rowspan"), default=1, allow_zero=True)
            self._span_colspan = max(1, self._parse_span(attr_map.get("colspan"), default=1, allow_zero=False))

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._in_cell:
            self._finalize_cell()
        elif tag == "tr" and self._in_table:
            self._finalize_row()
        elif tag == "table" and self._in_table:
            if self._row_open:
                if self._in_cell:
                    self._finalize_cell()
                self._finalize_row()
            self._finalize_table()

    def close(self) -> None:
        super().close()
        if self._in_table:
            if self._in_cell:
                self._finalize_cell()
            if self._row_open:
                self._finalize_row()
            self._finalize_table()

    def _finalize_cell(self) -> None:
        text = " ".join("".join(self._buf).split())
        self._place_cell(text)
        self._in_cell = False
        self._buf = []

    def _finalize_row(self) -> None:
        # Fill any remaining open columns in this row from grid/spans.
        width = max(self._max_col_seen, self._col_idx)
        row: list[str] = []
        for c in range(width):
            if (self._row_idx, c) in self._grid:
                row.append(self._grid[(self._row_idx, c)])
            else:
                row.append("")
        self._active_row = row
        self._row_idx += 1
        self._row_open = False

    def _finalize_table(self) -> None:
        rows: list[list[str]] = []
        total_rows = self._row_idx
        total_cols = self._max_col_seen
        for r in range(total_rows):
            row_vals = [self._grid.get((r, c), "") for c in range(total_cols)]
            if any(cell != "" for cell in row_vals):
                rows.append(row_vals)
        self.tables.append(RateTable(rows=rows))
        self._in_table = False

    def _place_cell(self, text: str) -> None:
        while (self._row_idx, self._col_idx) in self._grid:
            self._col_idx += 1

        rowspan = self._span_rowspan
        colspan = self._span_colspan
        # rowspan="0" extends to the end of the table's current row group (approximated as 64 rows max if unclosed).
        effective_rows = 64 if rowspan == 0 else rowspan

        for r_off in range(effective_rows):
            r = self._row_idx + r_off
            for c_off in range(colspan):
                c = self._col_idx + c_off
                # Preserve earlier overlapping span instead of clobbering.
                self._grid.setdefault((r, c), text)
                if c + 1 > self._max_col_seen:
                    self._max_col_seen = c + 1

        self._col_idx += colspan

    @staticmethod
    def _parse_span(raw: str | None, default: int, allow_zero: bool) -> int:
        if raw is None:
            return default
        try:
            val = int(raw.strip())
        except ValueError:
            return default
        if val == 0 and allow_zero:
            return 0
        return max(1, val)


def parse_rate_filing_html(html: str) -> list[RateTable]:
    parser = _HtmlTableParser()
    parser.feed(html)
    parser.close()
    return parser.tables


def reconcile_eob_cents(payload: dict) -> tuple[bool, int]:
    """Verify line-level responsibility/allowed sums and claim-level cent reconciliation."""
    summary = payload["claim_summary"]
    lines = payload["lines"]

    billed_sum = 0
    allowed_sum = 0
    paid_sum = 0
    member_sum = 0

    for line in lines:
        resp_parts = (
            int(line["deductible_cents"])
            + int(line["copay_cents"])
            + int(line["coinsurance_cents"])
        )
        if resp_parts != int(line["member_responsibility_cents"]):
            return False, resp_parts - int(line["member_responsibility_cents"])

        line_allowed = int(line["allowed_cents"])
        line_paid = int(line["plan_paid_cents"])
        line_member = int(line["member_responsibility_cents"])
        if line_allowed != line_paid + line_member:
            return False, (line_paid + line_member) - line_allowed

        billed_sum += int(line["billed_cents"])
        allowed_sum += line_allowed
        paid_sum += line_paid
        member_sum += line_member

    delta = (
        (billed_sum - int(summary["billed_cents"]))
        + (allowed_sum - int(summary["allowed_cents"]))
        + (paid_sum - int(summary["plan_paid_cents"]))
        + (member_sum - int(summary["member_responsibility_cents"]))
    )
    ok = (
        billed_sum == int(summary["billed_cents"])
        and allowed_sum == int(summary["allowed_cents"])
        and paid_sum == int(summary["plan_paid_cents"])
        and member_sum == int(summary["member_responsibility_cents"])
        and delta == int(summary["reconciliation_delta_cents"])
    )
    return ok, delta


def coinsurance_cents_half_up(allowed_cents: int, rate: Decimal) -> int:
    if allowed_cents <= 0:
        return 0
    exact = Decimal(allowed_cents) * rate
    return int(exact.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class TestPaRateAndEobSuite(unittest.TestCase):
    def test_pa_rate_filing_colspan_and_rowspan(self) -> None:
        html = """
        <table>
          <tr>
            <th rowspan="2">Rating Area</th>
            <th colspan="2">PY2027 Silver Benchmark</th>
          </tr>
          <tr>
            <th>Age 21</th>
            <th>Age 40</th>
          </tr>
          <tr>
            <td>RA-6 (Lehigh)</td>
            <td>$450.00</td>
            <td>$575.10</td>
          </tr>
        </table>
        """
        tables = parse_rate_filing_html(html)
        self.assertEqual(len(tables), 1)
        rows = tables[0].rows
        self.assertEqual(rows[0], ["Rating Area", "PY2027 Silver Benchmark", "PY2027 Silver Benchmark"])
        self.assertEqual(rows[1], ["Rating Area", "Age 21", "Age 40"])
        self.assertEqual(rows[2], ["RA-6 (Lehigh)", "$450.00", "$575.10"])

    def test_overlapping_spans_do_not_clobber_earlier_cells(self) -> None:
        html = """
        <table>
          <tr>
            <td rowspan="2">Pinned</td>
            <td>A</td>
          </tr>
          <tr>
            <td colspan="1">B</td>
          </tr>
        </table>
        """
        tables = parse_rate_filing_html(html)
        self.assertEqual(tables[0].rows[0], ["Pinned", "A"])
        self.assertEqual(tables[0].rows[1], ["Pinned", "B"])

    def test_rowspan_zero_and_unclosed_tags(self) -> None:
        html = """
        <table>
          <tr><td rowspan="0">Carrier</td><td>Plan 1</td>
          <tr><td>Plan 2</td>
        """
        tables = parse_rate_filing_html(html)
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0].rows[0][0], "Carrier")
        self.assertEqual(tables[0].rows[1][0], "Carrier")
        self.assertEqual(tables[0].rows[1][1], "Plan 2")

    def test_eob_multi_line_reconciliation_and_edge_cases(self) -> None:
        fixture = json.loads(
            """
            {
              "claim_summary": {
                "billed_cents": 184500,
                "allowed_cents": 92000,
                "plan_paid_cents": 68400,
                "member_responsibility_cents": 23600,
                "reconciliation_delta_cents": 0
              },
              "lines": [
                {
                  "billed_cents": 32500, "allowed_cents": 14500,
                  "deductible_cents": 5000, "copay_cents": 0, "coinsurance_cents": 1900,
                  "plan_paid_cents": 7600, "member_responsibility_cents": 6900
                },
                {
                  "billed_cents": 42000, "allowed_cents": 12500,
                  "deductible_cents": 0, "copay_cents": 2500, "coinsurance_cents": 0,
                  "plan_paid_cents": 10000, "member_responsibility_cents": 2500
                },
                {
                  "billed_cents": 110000, "allowed_cents": 65000,
                  "deductible_cents": 0, "copay_cents": 0, "coinsurance_cents": 14200,
                  "plan_paid_cents": 50800, "member_responsibility_cents": 14200
                }
              ]
            }
            """
        )
        ok, delta = reconcile_eob_cents(fixture)
        self.assertTrue(ok)
        self.assertEqual(delta, 0)

    def test_coinsurance_rounding_and_zero_allowed_guard(self) -> None:
        self.assertEqual(coinsurance_cents_half_up(0, Decimal("0.20")), 0)
        self.assertEqual(coinsurance_cents_half_up(10001, Decimal("0.20")), 2000)


if __name__ == "__main__":
    unittest.main()
