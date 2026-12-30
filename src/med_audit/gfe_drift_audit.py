"""Line-level GFE vs. 837P/835 drift diffing and adversarial HTML table parser."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from typing import Iterable


def _q_cents(val: str | Decimal | int) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class DriftLine:
    cpt_code: str
    gfe_cents: int
    billed_cents: int
    paid_cents: int
    delta_cents: int
    delta_pct: str
    status: str  # "MATCH" | "OVER_GFE" | "UNDER_GFE" | "UNESTIMATED" | "UNBILLED"


def compute_gfe_drift(
    gfe_lines: Iterable[tuple[str, int]],
    billed_lines: Iterable[tuple[str, int]],
    paid_lines: Iterable[tuple[str, int]] = (),
) -> list[DriftLine]:
    gfe_map: dict[str, int] = {}
    for code, cents in gfe_lines:
        k = code.strip().upper()
        gfe_map[k] = gfe_map.get(k, 0) + int(cents)

    billed_map: dict[str, int] = {}
    for code, cents in billed_lines:
        k = code.strip().upper()
        billed_map[k] = billed_map.get(k, 0) + int(cents)

    paid_map: dict[str, int] = {}
    for code, cents in paid_lines:
        k = code.strip().upper()
        paid_map[k] = paid_map.get(k, 0) + int(cents)

    all_codes = sorted(set(gfe_map) | set(billed_map))
    out: list[DriftLine] = []
    for code in all_codes:
        g = gfe_map.get(code, 0)
        b = billed_map.get(code, 0)
        p = paid_map.get(code, 0)
        if code not in gfe_map:
            status = "UNESTIMATED"
            pct = "N/A"
            delta = b
        elif code not in billed_map:
            status = "UNBILLED"
            pct = "-100.00"
            delta = -g
        else:
            delta = b - g
            if delta > 0:
                status = "OVER_GFE"
            elif delta < 0:
                status = "UNDER_GFE"
            else:
                status = "MATCH"
            if g > 0:
                ratio = (Decimal(delta * 100) / Decimal(g)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                pct = f"{ratio:+.2f}"
            else:
                pct = "N/A"
        out.append(
            DriftLine(
                cpt_code=code,
                gfe_cents=g,
                billed_cents=b,
                paid_cents=p,
                delta_cents=delta,
                delta_pct=pct,
                status=status,
            )
        )
    return out


class AdversarialTableParser(HTMLParser):
    """Zero-dependency HTML table parser tolerating unclosed rows, colspan, and rowspan."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._grid: list[list[str]] = []
        self._spans: dict[tuple[int, int], str] = {}
        self._in_table = 0
        self._in_cell = False
        self._buf: list[str] = []
        self._row_idx = -1
        self._col_idx = 0
        self._colspan = 1
        self._rowspan = 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        if t == "table":
            if self._in_table == 0:
                self._grid = []
                self._spans = {}
                self._row_idx = -1
            self._in_table += 1
        elif t == "tr" and self._in_table == 1:
            self._row_idx += 1
            self._col_idx = 0
            self._ensure_row(self._row_idx)
        elif t in ("td", "th") and self._in_table == 1:
            self._in_cell = True
            self._buf = []
            self._colspan = max(1, int(amap.get("colspan", "1") or "1"))
            self._rowspan = max(1, int(amap.get("rowspan", "1") or "1"))

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            text = " ".join("".join(self._buf).split())
            self._place_cell(text)
            self._in_cell = False
        elif t == "table" and self._in_table > 0:
            self._in_table -= 1
            if self._in_table == 0:
                self.tables.append(self._grid)

    def _ensure_row(self, r: int) -> None:
        while len(self._grid) <= r:
            self._grid.append([])

    def _place_cell(self, text: str) -> None:
        r = max(0, self._row_idx)
        c = self._col_idx
        while (r, c) in self._spans:
            c += 1
        for dr in range(self._rowspan):
            rr = r + dr
            self._ensure_row(rr)
            for dc in range(self._colspan):
                cc = c + dc
                while len(self._grid[rr]) <= cc:
                    self._grid[rr].append("")
                self._grid[rr][cc] = text
                if dr > 0 or dc > 0:
                    self._spans[(rr, cc)] = text
        self._col_idx = c + self._colspan
