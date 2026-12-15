from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ParityVectorCase:
    name: str
    raw_fields: dict[str, str] = field(default_factory=dict)
    expected: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedInputs:
    deemed_exhausted_token: str | None
    expedited_requested_token: str | None
    internal_waived_token: str | None


@dataclass(frozen=True)
class NormalizedOutcome:
    status: str
    exhaustion: str
    waived: str
    expedited: str
    reason_code: str

    def to_assertion_map(self) -> dict[str, str]:
        return {
            "status": self.status,
            "exhaustion": self.exhaustion,
            "waived": self.waived,
            "expedited": self.expedited,
            "reasonCode": self.reason_code,
        }


def unescape_value(raw: str) -> str:
    out: list[str] = []
    i = 0
    length = len(raw)
    escapes = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "=": "="}
    while i < length:
        ch = raw[i]
        if ch == "\\" and i + 1 < length:
            nxt = raw[i + 1]
            if nxt in escapes:
                out.append(escapes[nxt])
            else:
                out.append("\\")
                out.append(nxt)
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def split_key_value(line: str) -> tuple[str, str]:
    key_chars: list[str] = []
    i = 0
    length = len(line)
    while i < length:
        ch = line[i]
        if ch == "\\" and i + 1 < length and line[i + 1] == "=":
            key_chars.append("=")
            i += 2
        elif ch == "=":
            key = "".join(key_chars).strip()
            value_part = line[i + 1 :]
            return key, value_part
        else:
            key_chars.append(ch)
            i += 1
    raise ValueError(f"Malformed vector line without '=': {line!r}")


def parse_vector_lines(lines: list[str] | tuple[str, ...]) -> list[ParityVectorCase]:
    cases: list[ParityVectorCase] = []
    current_name: str | None = None
    raw_fields: dict[str, str] = {}
    expected: dict[str, str] = {}

    def flush() -> None:
        nonlocal current_name, raw_fields, expected
        if current_name is not None or raw_fields or expected:
            name = current_name if current_name is not None else f"case_{len(cases) + 1}"
            cases.append(
                ParityVectorCase(
                    name=name,
                    raw_fields=dict(raw_fields),
                    expected=dict(expected),
                )
            )
        current_name = None
        raw_fields = {}
        expected = {}

    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            flush()
            continue
        if line.lstrip().startswith("#"):
            continue
        key, raw_value = split_key_value(line)
        value = unescape_value(raw_value)
        if key == "case":
            if current_name is not None or raw_fields or expected:
                flush()
            current_name = value
        elif key.startswith("expect."):
            expected[key.removeprefix("expect.")] = value
        else:
            raw_fields[key] = value

    flush()
    return cases


def load_parity_vectors(path: str) -> list[ParityVectorCase]:
    with open(path, encoding="utf-8") as handle:
        return parse_vector_lines(handle.readlines())


def _resolve_with_precedence(
    raw_fields: dict[str, str],
    nested_key: str,
    flat_keys: tuple[str, ...],
) -> str | None:
    if nested_key in raw_fields:
        chosen: str | None = raw_fields[nested_key]
    else:
        chosen = None
        for flat_key in flat_keys:
            if flat_key in raw_fields:
                chosen = raw_fields[flat_key]
                break

    if chosen is None:
        return None

    normalized = chosen.strip().upper()
    if not normalized or normalized in {"0", "1"}:
        return None
    return normalized


def normalize_vector_inputs(raw_fields: dict[str, str]) -> NormalizedInputs:
    return NormalizedInputs(
        deemed_exhausted_token=_resolve_with_precedence(
            raw_fields,
            "appeal.deemedExhausted",
            ("deemedExhausted",),
        ),
        expedited_requested_token=_resolve_with_precedence(
            raw_fields,
            "appeal.expeditedRequested",
            ("expeditedRequested", "expeditedExternalReviewEligible"),
        ),
        internal_waived_token=_resolve_with_precedence(
            raw_fields,
            "appeal.internal.waived",
            ("internalAppealWaived",),
        ),
    )


def normalize_router_output(
    *,
    status: str,
    exhaustion: str,
    waived: str,
    expedited: str,
    reason_code: str,
) -> NormalizedOutcome:
    return NormalizedOutcome(
        status=status.strip(),
        exhaustion=exhaustion.strip(),
        waived=waived.strip(),
        expedited=expedited.strip(),
        reason_code=reason_code.strip(),
    )
