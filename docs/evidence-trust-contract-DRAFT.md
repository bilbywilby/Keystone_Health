# Evidence Trust and Provenance Contract

- Status: Draft
- Scope: Android Evidence Vault and existing Python evidence workflow

## 1. Existing trust model

The existing Python evidence model is reported to contain:

- evidence_uid
- retention_class
- source_path
- sha256
- size_bytes
- collected_at
- deadline
- retain_until
- disposition
- notes

Existing quarantine and audit-log behavior must be inspected and reused.

This document does not authorize replacing those mechanisms.

## 2. Integrity

SHA-256 identifies the bytes that were hashed.

A matching digest demonstrates that the checked bytes match the recorded
digest. It does not independently prove:

- who created the document;
- whether the document is authentic;
- whether its contents are accurate;
- whether the original hash was trustworthy.

The UI must not describe a hash match as proof of document authenticity.

## 3. Import requirements

1. Preserve the original document.
2. Calculate SHA-256 from the final stored bytes.
3. Record the byte size.
4. Associate the evidence UID with its metadata.
5. Record import and verification events using the established audit mechanism.
6. Do not silently overwrite an existing evidence record.

## 4. Android storage

- Prefer app-private storage for imported copies.
- Use opaque internal filenames.
- Do not use patient names or member identifiers in filenames.
- Treat SAF URIs as storage references, not cryptographic identities.
- Recover safely from interrupted imports.
- Do not delete the only evidence copy after a database failure.

## 5. Verification states

- verified: applicable integrity checks passed;
- unverified: checks have not been completed;
- mismatch: calculated and recorded digests differ;
- error: verification could not complete.

A verification result must include enough information to identify the
evidence record and the check performed.

## 6. Retention and disposition

The existing retention class, deadlines, retain-until values, disposition,
and quarantine rules remain authoritative.

Android must not invent a competing retention policy.

Deletion and disposition actions must respect existing policy and audit
requirements.

## 7. Privacy

- No PHI in application logs.
- No PHI in GitHub fixtures.
- Synthetic data only in automated tests.
- No automatic remote upload of evidence.
- Minimize locally stored identifiers.
- Redact exception messages before logging.

## 8. Implementation blockers

Before implementation, inspect the actual database and gate code to confirm:

- field nullability;
- timestamp representation;
- retention-class values;
- disposition values;
- quarantine transitions;
- audit-log event structure.

This draft does not redefine those contracts.
