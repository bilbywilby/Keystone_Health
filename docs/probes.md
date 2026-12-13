# Probe exit-code reference

| Script | 0 | 1 | 2 | 3 | 4 | Other |
|---|---|---|---|---|---|---|
| `scripts/linux/tls_probe.py` | reachable, 2xx | transport/DNS/timeout | - | HTTP error | TLS cert failure | - |
| `scripts/linux/run_probe.sh` | all reachable and cache checks pass | unreachable or timeout | cache/header violation | HTTP error | TLS cert failure | 64 usage, 70 internal |
| `scripts/linux/fdroid_index_cache_check.sh` | index reachable with strict cache headers | index endpoint unreachable | reachable index failed cache-header check | - | - | - |
| `scripts/linux/fdroid_http_verify.sh` | repo verified | verification failed | - | - | - | - |

Shared convention: **1 = unreachable, 2 = header/cache violation, 3 = HTTP error,
4 = TLS certificate failure** (64 usage, 70 internal in `run_probe.sh`).

`tls_probe.py` / `run_probe.sh` are transport and cache diagnostics that can
gate any URL. `fdroid_index_cache_check.sh` stays the F-Droid index matrix
probe: it knows the four index artifact names and their 404-skip semantics.
Run the transport probe first, then the index probe.
