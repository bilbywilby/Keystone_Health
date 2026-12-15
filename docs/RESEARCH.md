# Research papers and sources

How research is referenced, vetted and (optionally) downloaded for Keystone Health.

This is engineering documentation, not legal or medical advice. Statutory
claims stay `verified = false` until a primary source is recorded.

## Local research corpus already in this repository

| Artifact | Contents |
|---|---|
| `References.md` | Source list with URLs and notes |
| `Pennsylvania Health Insurance Market & 2027 Rate Analysis Matrix.md` | PA carrier rate analysis by plan year |
| `pa-insurance-sources-appendix.md` | PA Insurance Department / Pennie source appendix |
| `docs/probes.md` | Hosting and TLS probe taxonomy |
| `exports/dropped-exports-31986/` | Archived source drops with a SHA-256 manifest |
| `docs/PRIVACY_THREAT_MODEL.md`, `docs/PSEUDONYMIZATION.md` | Privacy design and token/lineage contracts |

## Papers index

Machine-readable index: `docs/research/papers.json`
Validator: `scripts/verify_research_index.py`

The index currently covers the privacy and de-identification foundations the
audit design leans on:

- Dwork, C. (2006). Differential privacy. In *Automata, Languages and Programming* (ICALP 2006), LNCS 4052 (pp. 1-12). Springer. https://doi.org/10.1007/11787006_1
- Machanavajjhala, A., Kifer, D., Gehrke, J., & Venkitasubramaniam, M. (2007). l-Diversity: Privacy beyond k-anonymity. *ACM Transactions on Knowledge Discovery from Data, 1*(1), Article 3. https://doi.org/10.1145/1217299.1217302
- Sweeney, L. (2002). k-anonymity: A model for protecting privacy. *International Journal of Uncertainty, Fuzziness and Knowledge-Based Systems, 10*(5), 557-570. https://doi.org/10.1142/S0218488502001648

Every entry was resolved against Crossref on 2026-12-15 (title, authors and
venue checked) and is now `verified: true` with a `verified_date`. Two
literature traps worth keeping in the notes: Sweeney published two IJUFKS
10(5) papers in 2002 (this index cites the model paper, pp. 557-570), and
Dwork's solo ICALP survey (`10.1007/11787006_1`) is a different work from the
four-author TCC noise-calibration paper (`10.1007/11681878_14`).

## Access and download policy

- Prefer open-access copies (publisher OA, PubMed Central, arXiv, author
  preprints) and link to the landing page rather than a PDF URL.
- Never commit copyrighted PDFs to Git. Downloaded papers live outside the
  repository, by default in `~/.cache/keystone-research/<id>.pdf`.
- When a paper is cached locally, record its SHA-256 as `local_sha256` in the
  index so the validator can prove the file matches.
- A citation is safe to publish only when `verified: true` with a
  `verified_date` (YYYY-MM-DD) after checking the DOI resolves to the expected
  title/authors.

## Adding an entry

1. Add an object to `docs/research/papers.json` with a unique slug `id`,
   `title`, `authors`, `year`, `venue`, `topics`, `identifier_type`
   (`doi` or `url`), `identifier`, `oa_status`, `verified` and optional
   `notes` / `local_sha256`.
2. Resolve the DOI/URL, confirm the metadata, then set `verified: true` and
   `verified_date`.
3. Run the validator.

## Verification

```bash
python3 scripts/verify_research_index.py            # schema, formats, cache digests
python3 scripts/verify_research_index.py --strict   # also fail while any entry is unverified
```

The validator never touches the network; it checks structure and local cache
integrity only.

## Derivations

Arithmetic used by the audit engine, with the full derivation. Statutory text
always controls; see the unverified-claims note above.

### Prompt-pay interest (Act 146, as reported)

Given an unpaid clean-claim balance `P` (Decimal dollars), an annual rate
`r = 0.10`, and `d` days past the payment deadline:

```
daily factor      = r / 365
interest (exact)  = P * (r / 365) * d = P * r * d / 365
interest (posted) = interest.setScale(2, RoundingMode.HALF_UP)
payable           = interest (posted) if interest (posted) > 2.00 else 0.00
```

Worked example, `P = 4000.00`, `d = 30`:

```
4000.00 * 0.10 * 30 / 365
  = 400.00 * 30 / 365
  = 12000.00 / 365
  = 32.876712328...
  -> 32.88   (HALF_UP to cents; above the 2.00 floor)
```

The engine computes this in `Decimal` with an explicit intermediate scale and
`ROUND_HALF_UP`, never in binary floating point. The `$2.00` floor and the
`365`-day divisor are statutory details that must be confirmed against the
current Act 146 text before the result is presented to a patient.
