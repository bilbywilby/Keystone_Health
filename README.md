# keystone-citation-auditor

Citation audit CLI for Keystone Health and Pennsylvania health insurance repositories (`Keystone_Health_downloadable_files`, `PA_Health_Folded_2026`, `Pennsylvania_Health_Insurance_November_2026`, and `Keystone_Health`).

## Repository Layout

* `auditor.py`: Command-line audit entry point scanning target directories and citation ledgers.
* `tests/conftest.py`: Pytest path configuration exposing `auditor.py` to test modules.
* `tests/test_auditor.py`: Isolated `pytest` suite exercising CLI runs against temporary fixture repositories and `auditor.py` module loading.
* `.gitignore`: Ignores `__pycache__/` and `*.py[cod]` artifacts.

## Usage in Termux

Run the auditor against a target repository directory:

```bash
python3 ~/pa_health_repos/keystone-citation-auditor/auditor.py \
  "$HOME/pa_health_repos/Keystone_Health_downloadable_files"
