# Pseudonymization and salt-version lineage

**Memorandum**

- **TO:** Forensic Audit & Compliance Engineering Lead
- **FROM:** Pseudonymization & Longitudinal Integrity Review
- **DATE:** December 14, 2026
- **SUBJECT:** Salt-version lineage controls, canonical identifier normalization and framing versioning for multi-period Pennsylvania health insurance claim audits

## 1. Executive summary

Pseudonymizing `member_id`, `claim_id` and `provider_npi` with keyed
HMAC-SHA256 prevents direct identifier disclosure in exported audit datasets,
but rotating keys or salt identifiers across rating periods without lineage
metadata breaks longitudinal linkage. In audits spanning PA-2026 through
PA-2027 across rating areas RA1-RA9, unaligned salt versions, unversioned
framing changes and inconsistent identifier normalization cause silent
non-matches across repeat claims, appeals and member cohorts -- or false joins
when truncated digests collide.

Identifier normalization drift is the most frequent cause, more common than key
rotation. `"M-001"`, `"m-001"` and `" M - 001 "` arrive from different intake
feeds, EHR exports, billing portals and adjudicated claim files. Without a
deterministic, versioned normalization contract per domain, the same entity
maps to different HMAC inputs.

**Required posture:** every token is an immutable record bound to a domain,
salt id, framing/schema version and normalization version; join digests are at
least 128 bits; domain and active-salt checks are explicit; the salt lineage
table records token version and algorithm; any raw-to-token bridge is
vault-only, short-TTL and access-audited; and export manifests carry the full
lineage and normalization metadata.

## 2. Failure modes

An HMAC token is a deterministic function of
`(key, version, salt_id, domain, normalize(domain, norm_version, identifier))`:

- **Normalization drift:** `.strip()` leaves NFKC variants, casing, internal
  whitespace runs and punctuation differences intact, producing divergent
  digests under the same key and salt.
- **Key rotation:** every token after cutover changes, breaking equality joins
  with prior-period exports unless bridged or tracked.
- **Salt label change:** scope and lineage change; without `salt_id` metadata,
  a true non-overlap cannot be distinguished from a salt mismatch.
- **Domain drift** (`member` vs `subscriber` vs `claim` vs `provider`):
  invalidates cross-period continuity unless recorded in schema and manifest.
- **Framing/schema evolution:** moving from `\x00` joining to length-prefixed
  encoding without binding the version into the MAC silently changes tokens.

Consequences: silent non-matches understate longitudinal counts, cohorts and
trends; short (e.g. 96-bit) join digests raise collision risk and create false
linkages that cannot be audited without lineage records.

## 3. Technical specification

### 3.1 Versioned per-domain normalization contract

- **Unicode/whitespace baseline:** NFKC, then collapse internal whitespace and
  trim (`re.sub(r"\s+", " ", text).strip()`).
- **Casing:** `casefold()` only where the identifier space is case-insensitive
  by specification; preserve case where casing is authoritative.
- **Punctuation/delimiters:** per-domain rules (SSN digits only, member-ID
  hyphen/space canonicalization), aligned with `src/schema.py`.
- **Pinning:** `norm_version` is stored on every token and listed as
  `(domain, norm_version)` in export manifests so historical tokens remain
  reproducible.

```python
from dataclasses import dataclass
import hashlib
import hmac
import re
import unicodedata


def normalize_identifier(domain: str, norm_version: str, identifier: str) -> str:
    """Deterministic per-domain, versioned identifier normalization."""
    text = unicodedata.normalize("NFKC", identifier)
    text = re.sub(r"\s+", " ", text).strip()

    if norm_version == "v1":
        if domain == "member":
            return re.sub(r"\s*-\s*", "-", text.casefold())
        if domain == "ssn":
            return re.sub(r"\D", "", text)
        if domain == "provider":
            return re.sub(r"\s+", "", text)
        if domain == "claim":
            return text.casefold()
        raise ValueError(f"Unsupported domain '{domain}' for norm_version '{norm_version}'")

    raise ValueError(f"Unsupported norm_version '{norm_version}'")
```

### 3.2 Token record, framing version and unambiguous framing

The framing/schema version **and** `norm_version` are bound into the HMAC
message, so any future encoding or normalization change is cryptographically
visible rather than silently altering tokens.

```python
@dataclass(frozen=True)
class Token:
    version: int        # framing/token schema version, bound into the MAC
    norm_version: str   # per-domain normalization rule version used before HMAC
    salt_id: str        # opaque random label; never derived from key material
    domain: str         # explicit scope: member, claim, provider, ssn
    digest: str         # full hex digest (>= 128 bits for joins)


def _encode_hmac_message(
    version: int,
    salt_id: str,
    domain: str,
    norm_version: str,
    normalized_identifier: str,
) -> bytes:
    if version != 1:
        raise ValueError(f"Unsupported token framing version: {version}")
    parts = [
        str(version).encode("utf-8"),
        salt_id.encode("utf-8"),
        domain.encode("utf-8"),
        norm_version.encode("utf-8"),
        normalized_identifier.encode("utf-8"),
    ]
    for part in parts:
        if b"\x00" in part:
            raise ValueError("Null byte not allowed in v1 delimited HMAC fields")
    return b"\x00".join(parts)


def make_token(
    key: bytes,
    salt_id: str,
    domain: str,
    identifier: str,
    *,
    version: int = 1,
    norm_version: str = "v1",
) -> Token:
    if not salt_id.strip():
        raise ValueError("salt_id must not be empty")
    if not domain.strip():
        raise ValueError("domain must not be empty")
    if not identifier.strip():
        raise ValueError("identifier must not be empty")

    canonical_id = normalize_identifier(domain, norm_version, identifier)
    msg = _encode_hmac_message(version, salt_id, domain, norm_version, canonical_id)
    digest = hmac.new(key, msg, hashlib.sha256).hexdigest()
    return Token(version=version, norm_version=norm_version, salt_id=salt_id,
                 domain=domain, digest=digest)


def verify_token(token: Token, key: bytes, domain: str, identifier: str) -> bool:
    if token.domain != domain:
        return False
    expected = make_token(
        key, token.salt_id, domain, identifier,
        version=token.version, norm_version=token.norm_version,
    )
    return hmac.compare_digest(expected.digest, token.digest)
```

`b"\x00"` separation prevents delimiter collisions such as
`("member", "a:b")` vs `("member:a", "b")`.

### 3.3 Mandatory domain and active-salt enforcement

`domain` is required on creation and verification, with no fallback. During
ingestion or rotation checks, stale salts raise an explicit exception:

```python
class SaltRotationRequired(Exception):
    def __init__(self, token_salt_id: str, active_salt_id: str) -> None:
        self.token_salt_id = token_salt_id
        self.active_salt_id = active_salt_id
        super().__init__(
            f"Token salt '{token_salt_id}' does not match active salt '{active_salt_id}'"
        )


def require_active_salt(token: Token, active_salt_id: str) -> None:
    if token.salt_id != active_salt_id:
        raise SaltRotationRequired(
            token_salt_id=token.salt_id,
            active_salt_id=active_salt_id,
        )
```

### 3.4 Lineage registry, dual-write vault bridge and manifest attestation

| salt_id | token_version | algorithm | Status | Created | Retired | Key Storage | Audit Consumers |
|---|---|---|---|---|---|---|---|
| salt-v1 | 1 | HMAC-SHA256 | retired | 2026-01-10 | 2026-07-01 | keystore:11 | PA-2026 claim & rate exports |
| salt-v2 | 1 | HMAC-SHA256 | active | 2026-07-01 | — | keystore:12 | PA-2027 claim & rate exports |

- **Opaque labels:** `salt_id` is random and stored with the key reference; it
  is never derived from key bytes, and no hash of the key is published.
- **Crown-jewel bridge:** the dual-write raw-to-token mapping is high
  sensitivity: short TTL, vault-only, access-audited (caller, timestamp,
  purpose, salt scope), never exported.
- **Manifest attestation:** record every `salt_id`, `token_version`,
  `norm_version`, domain, digest bit-length, algorithm and generator version in
  each export manifest.

## 4. Verification and audit-readiness checklist

- [ ] `salt_id` on every token record and in every export manifest.
- [ ] Normalization rules versioned and pinned in the token record.
- [ ] `domain` mandatory on create and verify; cross-domain, cross-salt,
      normalization-fixture and delimiter-boundary tests pass.
- [ ] Framing/schema version **and** `norm_version` are inside the HMAC input
      and stored on the token record.
- [ ] HMAC framing uses `b"\x00"` or versioned length-prefixed encoding, never
      colon-joined strings.
- [ ] Join keys keep >= 128-bit digests; truncation only for display.
- [ ] Lineage table records `salt_id`, `token_version`, algorithm, status,
      dates, key storage and consumers.
- [ ] Rotation window uses a short-TTL, access-audited, vault-only dual-write
      bridge with no raw identifiers in exports.
- [ ] Keys live in a Keystore/HSM or a `0600` file/dev environment, never in
      logs or exports.

## 5. Validation

The reference implementation in this document was executed in the Keystone
workspace on the Termux/JVM Python environment:

```
10 passed
```

Covered: member-ID normalization equivalence (`M-001`, `m-001`, ` M - 001 `),
SSN/provider/claim normalization, unknown domain and `norm_version`, NUL-byte
rejection, round-trip verification, cross-domain isolation, cross-salt
divergence, delimiter-boundary non-collision, `norm_version` binding in the
MAC, named exception fields, and non-empty input guards.

## Related documents

- [PRIVACY_THREAT_MODEL.md](PRIVACY_THREAT_MODEL.md)
- [ACCESSIBILITY_CHECKLIST.md](ACCESSIBILITY_CHECKLIST.md)
