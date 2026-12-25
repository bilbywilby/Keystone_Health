# Security policy

Keystone Health processes health-insurance documents, so please treat
anything that could expose member data as sensitive.

## Reporting a vulnerability

Use GitHub's private reporting: open the repository's **Security** tab and
choose **Report a vulnerability**. Do not open a public issue, and do not paste
real member data, documents, salts or keys into any report.

Please include:
- affected component (app, Python engine, script),
- steps to reproduce with synthetic data,
- impact you expect.

## Supported versions

The `main` branch is the supported line; fixes land there first.

## What we treat as a vulnerability

- Exposure of raw PII/PHI in logs, exports or UI state.
- A way around the manifest / pre-push verification.
- A false verification result in the crypto boundary.
- Any network access from the Python audit path.
