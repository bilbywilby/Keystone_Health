# Repository Environment Audit & Diagnostic Suite

## Overview

A zero-dependency diagnostic command suite for capturing the complete state of a development repository, including directory structure, git tracking status, active Python package versions (`pip freeze`), and core script contents (`carl_setup.py`, `fdcpa_freeze_bot.py`, `sync_wiki_to_readme.py`, etc.). Tracks verified `PA_Health_Folded_2026` (`bilbywilby/Pennsylvania_Health_Insurance_2026`) `main` state at commit `56fa82d` (`0` ahead/behind `origin/main` after PR #12 `667d223`, `scripts/sync_fold_manifests.sh`, and `tests/test_sync_fold_manifests.py`).

## Audit Command Suite

Run the following combined shell command to output the full workspace diagnostic report:

```bash
echo "---DIR_TREE---"
find . -maxdepth 3 -not -path '*/.*'

echo "---GIT_STATUS---"
git status -s

echo "---PIP_FREEZE---"
pip freeze

echo "---CORE_FILES---"
for f in carl_setup.py fdcpa_freeze_bot.py sync_wiki_to_readme.py; do
    if [ -f "$f" ]; then
        echo "FILE: $f"
        cat "$f"
        echo "---"
    fi
done
```

## Key Components

1. **Directory Structure (`DIR_TREE`):** Maps project folders and subdirectories up to depth 3, omitting hidden files and directories (`.*/`).
2. **Version Control Status (`GIT_STATUS`):** Quick status overview of modified, untracked, or staged files.
3. **Environment Dependencies (`PIP_FREEZE`):** Captures exact installed Python package versions for reproducibility.
4. **Core Script Inspection (`CORE_FILES`):** Dumps the source code of critical automation scripts (`carl_setup.py`, `fdcpa_freeze_bot.py`, `sync_wiki_to_readme.py`) for review and verification.
