# Reference data (folded)

Small, public reference datasets folded from related PA health-insurance repos.
These are **reference inputs**; verify against primary sources before using for
regulated decisions.

| File | Contents | Source |
|---|---|---|
| `rating_area_counties.csv` | PA rating area ↔ county/FIPS mapping (CMS-style crosswalk). | `Pennsylvania_Health_Insurance_November_2026` |
| `key_dates.csv` | Key PA ACA/Pennie dates. | `Pennsylvania_Health_Insurance_November_2026` |
| `oop_limits.csv` | Out-of-pocket limit reference values. | `Pennsylvania_Health_Insurance_November_2026` |
| `py2027_area_rate_ranges.csv` | PY2027 area-level rate range summary. | `Pennsylvania_Health_Insurance_November_2026` |
| `source_inventory.csv` | Source inventory / provenance index for the packet. | `Pennsylvania_Health_Insurance_November_2026` |
| `statutes_2026.json` | Statute/citation registry used by the November packet. **Not the same schema as Keystone's engine rules**; reconcile before programmatic use. | `Pennsylvania_Health_Insurance_November_2026` |

See `docs/REPO_INVENTORY.md` for provenance and fold policy.
