"""Intake schema and PII pseudonymization for the Keystone audit engine.

Privacy boundary
----------------
This module is the only place raw patient PII enters the process. Each PII
value is normalized and replaced with a keyed HMAC-SHA256 token while a
record is parsed, so :class:`ClaimRecord` -- and everything downstream
(audit rules, reports, logs) -- only ever sees :class:`PiiRef` tokens.

Tokens are deterministic: the same normalized value, field name and key
always produce the same token. That preserves cross-record joinability
(matching an EOB to a collection letter, for example) without storing
reversibly identifying data.

Key management
--------------
There is deliberately no default key. Supply a 32+ byte secret directly,
through ``KEYSTONE_AUDIT_HMAC_KEY`` (hex) via :meth:`PiiSanitizer.from_env`,
or through a permission-restricted file via
:meth:`PiiSanitizer.from_key_file`.

Record identifiers
------------------
``record_id`` is an operational identifier assigned by the intake source. It
must never be derived from patient PII (no SSNs, MRNs or names as record IDs).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import stat
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path
from typing import Any

TOKEN_PREFIX = "pii:v1"
MIN_KEY_BYTES = 32
KEY_ENV_VAR = "KEYSTONE_AUDIT_HMAC_KEY"

#: Version of the persisted record envelope. Bump when serialized fields change
#: so readers can distinguish old payloads from new ones.
SCHEMA_VERSION = "1.3"
_SCHEMA_VERSION_RE = re.compile(r"^1\.[0-9]+$")

#: Canonical PII field names and the data they protect. Downstream reports may
#: use this registry to label tokens without ever handling raw values.
PII_FIELDS: dict[str, str] = {
    "patient.name": "Patient legal name",
    "patient.dob": "Date of birth",
    "patient.ssn": "Social Security number",
    "patient.mrn": "Medical record number",
    "patient.address": "Street address",
    "payer.member_id": "Insurance member ID",
}

_ABSENT_SENTINELS = frozenset({"", "n/a", "na", "none", "null", "unknown", "-", "--"})
_DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%Y/%m/%d", "%m/%d/%y")


# ---------------------------------------------------------------------------
# Key handling
# ---------------------------------------------------------------------------


class PiiKeyError(ValueError):
    """Raised when the HMAC key is missing, malformed or too weak."""


def _require_key(key: bytes | bytearray) -> bytes:
    if not isinstance(key, (bytes, bytearray)):
        raise PiiKeyError("HMAC key must be bytes")
    key = bytes(key)
    if len(key) < MIN_KEY_BYTES:
        raise PiiKeyError(
            f"HMAC key must be at least {MIN_KEY_BYTES} bytes, got {len(key)}"
        )
    return key


def load_key_from_env(env_var: str = KEY_ENV_VAR) -> bytes:
    """Load a hex-encoded HMAC key from an environment variable."""
    raw = os.environ.get(env_var)
    if not raw:
        raise PiiKeyError(f"{env_var} is not set")
    try:
        key = bytes.fromhex(raw.strip())
    except ValueError as exc:
        raise PiiKeyError(f"{env_var} must be hex-encoded") from exc
    return _require_key(key)


def load_key_from_file(path: str | os.PathLike[str]) -> bytes:
    """Load a hex-encoded HMAC key from a regular file with mode 0600."""
    key_path = Path(path)
    st = key_path.stat()
    if not stat.S_ISREG(st.st_mode):
        raise PiiKeyError(f"key file is not a regular file: {key_path}")
    mode = stat.S_IMODE(st.st_mode)
    if mode & 0o077:
        raise PiiKeyError(
            f"key file permissions must be 0600, got {oct(mode)}: {key_path}"
        )
    try:
        key = bytes.fromhex(key_path.read_text(encoding="ascii").strip())
    except ValueError as exc:
        raise PiiKeyError("key file must contain hex-encoded key material") from exc
    return _require_key(key)


# ---------------------------------------------------------------------------
# PII pseudonymization
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PiiRef:
    """Opaque pseudonym for one PII field. Never holds the raw value."""

    field: str
    token: str

    def __str__(self) -> str:
        return self.token

    def to_dict(self) -> dict[str, str]:
        return {"pii_field": self.field, "token": self.token}


def _normalize_date_text(text: str) -> str:
    for fmt in _DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text


def normalize_pii_value(field: str, value: str) -> str:
    """Normalize a PII value before hashing.

    Normalization is intentionally conservative: it only removes differences
    that are pure formatting (SSN punctuation, date format, name casing and
    whitespace, identifier spacing). It never guesses at equivalence.
    """
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip()
    if not text:
        return ""
    leaf = field.rsplit(".", 1)[-1]
    if leaf == "dob":
        return _normalize_date_text(text)
    if leaf == "ssn":
        return re.sub(r"\D", "", text)
    if leaf in {"mrn", "member_id"}:
        return re.sub(r"\s+", "", text).upper()
    # Names and addresses: Unicode-normalize, casefold, collapse whitespace.
    return " ".join(text.casefold().split())


class PiiSanitizer:
    """Keyed HMAC-SHA256 pseudonymizer with field-name domain separation."""

    def __init__(self, key: bytes, *, token_hex_length: int = 32):
        self._key = _require_key(key)
        if not 16 <= token_hex_length <= 64:
            raise ValueError("token_hex_length must be between 16 and 64")
        self._token_hex_length = token_hex_length

    def __repr__(self) -> str:
        return f"PiiSanitizer(token_hex_length={self._token_hex_length})"

    @classmethod
    def from_env(
        cls, env_var: str = KEY_ENV_VAR, **kwargs: Any
    ) -> PiiSanitizer:
        return cls(load_key_from_env(env_var), **kwargs)

    @classmethod
    def from_key_file(
        cls, path: str | os.PathLike[str], **kwargs: Any
    ) -> PiiSanitizer:
        return cls(load_key_from_file(path), **kwargs)

    def tokenize(self, field: str, value: str | None) -> PiiRef:
        """Return the deterministic token for ``value`` in ``field``.

        The field name is mixed into the HMAC message, so the same value in
        two different fields yields two different tokens.
        """
        normalized = normalize_pii_value(field, value)  # type: ignore[arg-type]
        if not normalized:
            raise ValueError(f"refusing to tokenize empty PII value for {field!r}")
        message = field.encode("utf-8") + b"\x00" + normalized.encode("utf-8")
        digest = hmac.new(self._key, message, hashlib.sha256).hexdigest()
        return PiiRef(
            field=field,
            token=f"{TOKEN_PREFIX}:{digest[: self._token_hex_length]}",
        )


# ---------------------------------------------------------------------------
# Schema errors and primitive parsers
# ---------------------------------------------------------------------------


class SchemaError(ValueError):
    """A validation failure at a specific field path."""

    def __init__(self, path: str, message: str):
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


def _mapping(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise SchemaError(path, f"expected object, got {type(value).__name__}")
    return value


def _check_keys(
    data: Mapping[str, Any], allowed: frozenset[str], path: str
) -> None:
    unknown = sorted(str(key) for key in set(data) - allowed)
    if unknown:
        raise SchemaError(path, f"unknown field(s): {', '.join(unknown)}")


def _as_str(
    value: Any,
    path: str,
    *,
    required: bool = False,
    max_length: int | None = None,
) -> str | None:
    if value is None:
        if required:
            raise SchemaError(path, "is required")
        return None
    if not isinstance(value, str):
        raise SchemaError(path, f"expected string, got {type(value).__name__}")
    value = value.strip()
    if not value:
        if required:
            raise SchemaError(path, "must not be empty")
        return None
    if max_length is not None and len(value) > max_length:
        raise SchemaError(path, f"too long ({len(value)} > {max_length})")
    return value


def _as_bool(value: Any, path: str, *, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    raise SchemaError(path, f"expected boolean, got {type(value).__name__}")


def _as_int(
    value: Any,
    path: str,
    *,
    default: int | None = None,
    minimum: int | None = None,
) -> int | None:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise SchemaError(path, f"expected integer, got {type(value).__name__}")
    if minimum is not None and value < minimum:
        raise SchemaError(path, f"must be >= {minimum}, got {value}")
    return value


def _as_cents(value: Any, path: str, *, default: int = 0) -> int:
    """Parse money into integer cents.

    Accepts integer cents or a decimal string (``"1,234.56"``). Floats are
    rejected on purpose: binary floating point is not an acceptable
    representation for money in a forensic tool.

    Rounding policy: more than two decimal places is rejected, never rounded.
    A sub-cent amount is an input error, not something to silently quantize.
    """
    if value is None:
        return default
    if isinstance(value, bool):
        raise SchemaError(path, "expected money amount, got boolean")
    if isinstance(value, int):
        if value < 0:
            raise SchemaError(path, f"must be >= 0, got {value}")
        return value
    if isinstance(value, float):
        raise SchemaError(
            path,
            "floating-point money is not accepted; use integer cents or a decimal string",
        )
    if isinstance(value, str):
        text = value.strip().replace("$", "").replace(",", "")
        try:
            amount = Decimal(text)
        except InvalidOperation as exc:
            raise SchemaError(path, f"invalid money amount: {value!r}") from exc
        if amount < 0:
            raise SchemaError(path, f"must be >= 0, got {value!r}")
        cents = amount * 100
        if cents != cents.to_integral_value():
            raise SchemaError(path, f"more than 2 decimal places: {value!r}")
        return int(cents)
    raise SchemaError(
        path, f"expected integer cents or decimal string, got {type(value).__name__}"
    )


def _as_date(value: Any, path: str, *, required: bool = False) -> dt.date | None:
    if value is None:
        if required:
            raise SchemaError(path, "is required")
        return None
    if isinstance(value, dt.datetime):
        raise SchemaError(path, "expected a date, got a datetime")
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        try:
            return dt.date.fromisoformat(value.strip())
        except ValueError as exc:
            raise SchemaError(
                path, f"expected ISO date (YYYY-MM-DD), got {value!r}"
            ) from exc
    raise SchemaError(path, f"expected ISO date string, got {type(value).__name__}")


def _as_enum(
    value: Any,
    path: str,
    enum_cls: type[Enum],
    *,
    default: Enum | None = None,
) -> Any:
    if value is None:
        return default
    if isinstance(value, enum_cls):
        return value
    if not isinstance(value, str):
        raise SchemaError(path, f"expected string, got {type(value).__name__}")
    try:
        return enum_cls(value.strip().lower())
    except ValueError as exc:
        allowed = ", ".join(sorted(member.value for member in enum_cls))
        raise SchemaError(
            path, f"invalid value {value!r}; expected one of: {allowed}"
        ) from exc


def _as_state(value: Any, path: str) -> str | None:
    text = _as_str(value, path)
    if text is None:
        return None
    text = text.upper()
    if len(text) != 2 or not text.isalpha():
        raise SchemaError(path, f"expected two-letter state code, got {value!r}")
    return text


def _as_npi(value: Any, path: str) -> str | None:
    text = _as_str(value, path)
    if text is None:
        return None
    if not re.fullmatch(r"\d{10}", text):
        raise SchemaError(path, f"NPI must be 10 digits, got {value!r}")
    return text


def _as_list(value: Any, path: str) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    raise SchemaError(path, f"expected array, got {type(value).__name__}")


def _is_absent(value: Any) -> bool:
    return value is None or str(value).strip().casefold() in _ABSENT_SENTINELS


def _as_pii(
    value: Any,
    path: str,
    sanitizer: PiiSanitizer,
    *,
    field: str,
) -> PiiRef | None:
    """Validate and tokenize one PII value.

    ``path`` is the error location; ``field`` is the canonical PII field name
    mixed into the HMAC. They are kept separate so tokens never depend on
    where in a document the value was found.
    """
    if _is_absent(value):
        return None
    if not isinstance(value, str):
        raise SchemaError(path, f"expected string, got {type(value).__name__}")
    try:
        return sanitizer.tokenize(field, value)
    except ValueError as exc:
        raise SchemaError(path, str(exc)) from exc


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class SourceType(str, Enum):
    EOB = "eob"
    ITEMIZED_BILL = "itemized_bill"
    COLLECTION_LETTER = "collection_letter"
    BILLING_STATEMENT = "billing_statement"


class FacilityType(str, Enum):
    HOSPITAL = "hospital"
    CLINIC = "clinic"
    PHYSICIAN = "physician"
    LAB = "lab"
    COLLECTION_AGENCY = "collection_agency"
    OTHER = "other"
    UNKNOWN = "unknown"


class NetworkStatus(str, Enum):
    IN_NETWORK = "in_network"
    OUT_OF_NETWORK = "out_of_network"
    UNKNOWN = "unknown"


class PlanType(str, Enum):
    COMMERCIAL = "commercial"
    MEDICARE = "medicare"
    MEDICAID = "medicaid"
    UNINSURED = "uninsured"
    OTHER = "other"
    UNKNOWN = "unknown"


class EcaType(str, Enum):
    CREDIT_REPORTING = "credit_reporting"
    LAWSUIT = "lawsuit"
    LIEN = "lien"
    WAGE_GARNISHMENT = "wage_garnishment"
    DEBT_SALE = "debt_sale"
    OTHER = "other"


# ---------------------------------------------------------------------------
# Record model
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PatientIdentity:
    name: PiiRef | None = None
    dob: PiiRef | None = None
    ssn: PiiRef | None = None
    mrn: PiiRef | None = None
    address: PiiRef | None = None
    state: str | None = None

    _KEYS = frozenset({"name", "dob", "ssn", "mrn", "address", "state"})

    @classmethod
    def from_dict(
        cls,
        data: Any,
        sanitizer: PiiSanitizer,
        *,
        path: str = "patient",
    ) -> PatientIdentity:
        data = _mapping(data, path)
        _check_keys(data, cls._KEYS, path)
        return cls(
            name=_as_pii(
                data.get("name"), f"{path}.name", sanitizer, field="patient.name"
            ),
            dob=_as_pii(
                data.get("dob"), f"{path}.dob", sanitizer, field="patient.dob"
            ),
            ssn=_as_pii(
                data.get("ssn"), f"{path}.ssn", sanitizer, field="patient.ssn"
            ),
            mrn=_as_pii(
                data.get("mrn"), f"{path}.mrn", sanitizer, field="patient.mrn"
            ),
            address=_as_pii(
                data.get("address"),
                f"{path}.address",
                sanitizer,
                field="patient.address",
            ),
            state=_as_state(data.get("state"), f"{path}.state"),
        )


@dataclass(frozen=True, slots=True)
class Provider:
    name: str
    npi: str | None = None
    facility_type: FacilityType = FacilityType.UNKNOWN
    nonprofit_hospital: bool = False
    emergency_services: bool = False
    network_status: NetworkStatus = NetworkStatus.UNKNOWN
    state: str | None = None

    _KEYS = frozenset(
        {
            "name",
            "npi",
            "facility_type",
            "nonprofit_hospital",
            "emergency_services",
            "network_status",
            "state",
        }
    )

    @classmethod
    def from_dict(cls, data: Any, *, path: str = "provider") -> Provider:
        data = _mapping(data, path)
        _check_keys(data, cls._KEYS, path)
        return cls(
            name=_as_str(
                data.get("name"), f"{path}.name", required=True, max_length=256
            ),
            npi=_as_npi(data.get("npi"), f"{path}.npi"),
            facility_type=_as_enum(
                data.get("facility_type"),
                f"{path}.facility_type",
                FacilityType,
                default=FacilityType.UNKNOWN,
            ),
            nonprofit_hospital=_as_bool(
                data.get("nonprofit_hospital"), f"{path}.nonprofit_hospital"
            ),
            emergency_services=_as_bool(
                data.get("emergency_services"), f"{path}.emergency_services"
            ),
            network_status=_as_enum(
                data.get("network_status"),
                f"{path}.network_status",
                NetworkStatus,
                default=NetworkStatus.UNKNOWN,
            ),
            state=_as_state(data.get("state"), f"{path}.state"),
        )


@dataclass(frozen=True, slots=True)
class Payer:
    name: str | None = None
    plan_type: PlanType = PlanType.UNKNOWN
    member_id: PiiRef | None = None

    _KEYS = frozenset({"name", "plan_type", "member_id"})

    @classmethod
    def from_dict(
        cls,
        data: Any,
        sanitizer: PiiSanitizer,
        *,
        path: str = "payer",
    ) -> Payer:
        data = _mapping(data, path)
        _check_keys(data, cls._KEYS, path)
        return cls(
            name=_as_str(data.get("name"), f"{path}.name", max_length=256),
            plan_type=_as_enum(
                data.get("plan_type"),
                f"{path}.plan_type",
                PlanType,
                default=PlanType.UNKNOWN,
            ),
            member_id=_as_pii(
                data.get("member_id"),
                f"{path}.member_id",
                sanitizer,
                field="payer.member_id",
            ),
        )


@dataclass(frozen=True, slots=True)
class DebtSnapshot:
    principal_cents: int = 0
    interest_cents: int = 0
    fees_cents: int = 0
    current_balance_cents: int = 0
    date_of_service: dt.date | None = None
    statement_date: dt.date | None = None
    date_first_delinquency: dt.date | None = None
    last_payment_date: dt.date | None = None
    itemized_statement_provided: bool = False
    validation_notice_sent: dt.date | None = None
    collection_agency: str | None = None
    initial_communication_date: dt.date | None = None
    eca_date: dt.date | None = None
    eca_type: EcaType | None = None
    financial_assistance_application_date: dt.date | None = None
    financial_assistance_pending: bool = False

    _KEYS = frozenset(
        {
            "principal_cents",
            "interest_cents",
            "fees_cents",
            "current_balance_cents",
            "date_of_service",
            "statement_date",
            "date_first_delinquency",
            "last_payment_date",
            "itemized_statement_provided",
            "validation_notice_sent",
            "collection_agency",
            "initial_communication_date",
            "eca_date",
            "eca_type",
            "financial_assistance_application_date",
            "financial_assistance_pending",
        }
    )

    @classmethod
    def from_dict(cls, data: Any, *, path: str = "debt") -> DebtSnapshot:
        data = _mapping(data, path)
        _check_keys(data, cls._KEYS, path)
        return cls(
            principal_cents=_as_cents(
                data.get("principal_cents"), f"{path}.principal_cents"
            ),
            interest_cents=_as_cents(
                data.get("interest_cents"), f"{path}.interest_cents"
            ),
            fees_cents=_as_cents(data.get("fees_cents"), f"{path}.fees_cents"),
            current_balance_cents=_as_cents(
                data.get("current_balance_cents"), f"{path}.current_balance_cents"
            ),
            date_of_service=_as_date(
                data.get("date_of_service"), f"{path}.date_of_service"
            ),
            statement_date=_as_date(
                data.get("statement_date"), f"{path}.statement_date"
            ),
            date_first_delinquency=_as_date(
                data.get("date_first_delinquency"), f"{path}.date_first_delinquency"
            ),
            last_payment_date=_as_date(
                data.get("last_payment_date"), f"{path}.last_payment_date"
            ),
            itemized_statement_provided=_as_bool(
                data.get("itemized_statement_provided"),
                f"{path}.itemized_statement_provided",
            ),
            validation_notice_sent=_as_date(
                data.get("validation_notice_sent"), f"{path}.validation_notice_sent"
            ),
            collection_agency=_as_str(
                data.get("collection_agency"),
                f"{path}.collection_agency",
                max_length=256,
            ),
            initial_communication_date=_as_date(
                data.get("initial_communication_date"),
                f"{path}.initial_communication_date",
            ),
            eca_date=_as_date(data.get("eca_date"), f"{path}.eca_date"),
            eca_type=_as_enum(
                data.get("eca_type"), f"{path}.eca_type", EcaType, default=None
            ),
            financial_assistance_application_date=_as_date(
                data.get("financial_assistance_application_date"),
                f"{path}.financial_assistance_application_date",
            ),
            financial_assistance_pending=_as_bool(
                data.get("financial_assistance_pending"),
                f"{path}.financial_assistance_pending",
            ),
        )


@dataclass(frozen=True, slots=True)
class ServiceLine:
    cpt: str
    modifier: str | None = None
    description: str | None = None
    units: int = 1
    charge_cents: int = 0
    allowed_cents: int | None = None
    patient_resp_cents: int | None = None
    date_of_service: dt.date | None = None

    _KEYS = frozenset(
        {
            "cpt",
            "modifier",
            "description",
            "units",
            "charge_cents",
            "allowed_cents",
            "patient_resp_cents",
            "date_of_service",
        }
    )

    @classmethod
    def from_dict(cls, data: Any, *, path: str = "service_line") -> ServiceLine:
        data = _mapping(data, path)
        _check_keys(data, cls._KEYS, path)
        return cls(
            cpt=_as_str(
                data.get("cpt"), f"{path}.cpt", required=True, max_length=16
            ),
            modifier=_as_str(data.get("modifier"), f"{path}.modifier", max_length=8),
            description=_as_str(
                data.get("description"), f"{path}.description", max_length=512
            ),
            units=_as_int(data.get("units"), f"{path}.units", default=1, minimum=1),
            charge_cents=_as_cents(data.get("charge_cents"), f"{path}.charge_cents"),
            allowed_cents=(
                None
                if data.get("allowed_cents") is None
                else _as_cents(data.get("allowed_cents"), f"{path}.allowed_cents")
            ),
            patient_resp_cents=(
                None
                if data.get("patient_resp_cents") is None
                else _as_cents(
                    data.get("patient_resp_cents"), f"{path}.patient_resp_cents"
                )
            ),
            date_of_service=_as_date(
                data.get("date_of_service"), f"{path}.date_of_service"
            ),
        )


@dataclass(frozen=True, slots=True)
class ClaimRecord:
    """Audit-safe claim record: every PII value is already a PiiRef token."""

    record_id: str
    source_type: SourceType
    patient: PatientIdentity | None = None
    provider: Provider | None = None
    payer: Payer | None = None
    debt: DebtSnapshot | None = None
    service_lines: tuple[ServiceLine, ...] = ()
    received_at: dt.date | None = None

    _KEYS = frozenset(
        {
            "record_id",
            "source_type",
            "patient",
            "provider",
            "payer",
            "debt",
            "service_lines",
            "received_at",
            "schema_version",
        }
    )

    @classmethod
    def from_dict(
        cls,
        data: Any,
        sanitizer: PiiSanitizer,
        *,
        path: str = "record",
    ) -> ClaimRecord:
        data = _mapping(data, path)
        _check_keys(data, cls._KEYS, path)

        # schema_version is optional on read: v1.x payloads predate it, and any
        # 1.y version is readable by this 1.z reader (backward compatible).
        version = data.get("schema_version")
        if version is not None:
            if not isinstance(version, str) or not _SCHEMA_VERSION_RE.match(version):
                raise SchemaError(
                    f"{path}.schema_version",
                    f"expected '1.<minor>' string, got {version!r}",
                )

        record_id = _as_str(
            data.get("record_id"),
            f"{path}.record_id",
            required=True,
            max_length=128,
        )
        source_type = _as_enum(
            data.get("source_type"),
            f"{path}.source_type",
            SourceType,
            default=None,
        )
        if source_type is None:
            raise SchemaError(f"{path}.source_type", "is required")

        patient_data = data.get("patient")
        patient = (
            None
            if patient_data is None
            else PatientIdentity.from_dict(
                patient_data, sanitizer, path=f"{path}.patient"
            )
        )
        provider_data = data.get("provider")
        provider = (
            None
            if provider_data is None
            else Provider.from_dict(provider_data, path=f"{path}.provider")
        )
        payer_data = data.get("payer")
        payer = (
            None
            if payer_data is None
            else Payer.from_dict(payer_data, sanitizer, path=f"{path}.payer")
        )
        debt_data = data.get("debt")
        debt = (
            None
            if debt_data is None
            else DebtSnapshot.from_dict(debt_data, path=f"{path}.debt")
        )

        service_lines = tuple(
            ServiceLine.from_dict(item, path=f"{path}.service_lines[{index}]")
            for index, item in enumerate(
                _as_list(data.get("service_lines"), f"{path}.service_lines")
            )
        )

        return cls(
            record_id=record_id,
            source_type=source_type,
            patient=patient,
            provider=provider,
            payer=payer,
            debt=debt,
            service_lines=service_lines,
            received_at=_as_date(data.get("received_at"), f"{path}.received_at"),
        )

    def to_safe_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict containing only tokens, never raw PII.

        The envelope is stamped with :data:`SCHEMA_VERSION` so readers can tell
        which schema produced a persisted record.
        """
        result = to_safe_value(self)
        if not isinstance(result, dict):  # pragma: no cover - internal invariant
            raise TypeError("ClaimRecord did not serialize to an object")
        result["schema_version"] = SCHEMA_VERSION
        return result

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_safe_dict(), indent=indent, sort_keys=True)


def to_safe_value(value: Any) -> Any:
    """Recursively convert schema values to JSON-safe, PII-free primitives."""
    if value is None:
        return None
    if isinstance(value, PiiRef):
        return value.to_dict()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, (tuple, list)):
        return [to_safe_value(item) for item in value]
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: to_safe_value(getattr(value, field.name)) for field in fields(value)}
    return value


def parse_records(
    payload: Any,
    sanitizer: PiiSanitizer,
    *,
    path: str = "records",
) -> tuple[ClaimRecord, ...]:
    """Parse a JSON batch (``{"records": [...]}``) or a bare array."""
    if isinstance(payload, Mapping):
        _check_keys(payload, frozenset({"records"}), path)
        payload = payload.get("records")
    return tuple(
        ClaimRecord.from_dict(item, sanitizer, path=f"{path}[{index}]")
        for index, item in enumerate(_as_list(payload, path))
    )
