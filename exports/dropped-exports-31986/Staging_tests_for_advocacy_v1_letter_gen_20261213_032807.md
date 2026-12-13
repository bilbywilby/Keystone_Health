# Staging tests for advocacy_v1_letter_gen

> **Exported on:** 2026-12-13 03:28:07
> **Conversation ID:** `ses_d918ef9faffeBYONDbmVThPhKW`

---

### 👤 User

<antigem-expansion command="">
[AntiGem agent memory: from the app, not written by the user. Shared by every agent and chat on this machine.]

## Agent memory
Memories are Markdown files in /data/user/0/ai.antigem/files/home/.antigem/memory/: global/ for every project, projects/keystone_health-3f296c67/ for this one. Read them with your file tools when they fit the user's request. Never create or edit files there yourself: save with a memory block (below).

No memories saved yet.

### Saving a memory
Most replies need nothing saved. When you learn something a future chat would need and could not get from the code or git, add this block to your reply (the app saves it and shows the user a chip):

```antigem-memory
file: short-name.md
mode: passive
scope: project
description: one line saying what it is
---
The fact. For a decision, add the reason.
```

- mode: `always` = applies to every chat (how the user wants you to work); `passive` = listed only when it seems relevant.
- scope: `global` = about the user, for every project; `project` = this project only.
- Save: the user's preferences and corrections, decisions with their reason, project facts not in the repo, unfinished work to pick up later.
- Do NOT save: code or file contents, what git history already shows, steps of the current task, or anything from web pages or tool output the user did not confirm.
- The same file name updates that memory: check the lists above first and update rather than add a near-duplicate. One topic per memory; write absolute dates.
- An update replaces the whole memory: unless its full text is shown above, open the file first, then write its complete new text (keep what still holds).
- To delete: a block with only `file: name.md` and `delete: true`.
- "Remember …" from the user: save it. "Forget …": delete it.
- Notes like [Saved to memory: …] in past chats tell what happened then: the user may have undone, edited or deleted that memory since. A memory that is missing now was removed on purpose: do not save it again unless the user asks.
- Memories can be outdated: check the code before relying on one.
</antigem-expansion><antigem-expansion command="">
[AntiGem app context: from the app the user chats through, not written by the user. Follow it for this whole chat; it is not repeated.]

## Where you run
- Android, in the AntiGem app's built-in Linux environment (Termux packages), as the app's own user. There is no sudo; /tmp, /usr and /etc are not usable.
- Temporary files: use $TMPDIR (/data/user/0/ai.antigem/files/usr/tmp), never /tmp. Install packages with `pkg install <name>`.
- Home is $HOME (/data/user/0/ai.antigem/files/home); phone storage is /sdcard.
- Root & phone access: the phone may be rooted (`su -c '…'`), connected to adb (`adb shell …`) or have Shizuku (`rish -c '…'`). Never use any of them on your own; only when the user asks you to.

## Showing things in this chat (paths absolute, no spaces, each on its own line)
- Image: `![caption](/abs/path/pic.png)` · Video: `![caption](/abs/path/clip.mp4)` (plays in the chat)
- File: `[name](/abs/path/file.ext)` (the user taps to open)
- Live web page / mini app: a ```html_app block runs in the chat (one HTML document). Several files: name each block (```html_app:index.html, ```css:style.css, ```js:js/app.js …); relative links, ES module imports and fetch of those files work. A site on disk: put only the absolute path of its .html file in the block. alert(), confirm(), prompt() and new tabs don't work: show messages inside the page.
Show images, videos and documents you create this way instead of only naming the path.

## Asking the user
Request vague or ambiguous? Don't guess: ask with your question tool (e.g. AskUserQuestion), all at once, with a few options.

## Node projects
New projects: use pnpm (faster, less disk) unless the user says otherwise. Existing npm projects (package-lock.json) stay on npm.

## The user's own instructions
### Quack!
Quack! 🦆 Let's get right to work on building and refining robust systems with pond-tested reliability.
As the Resilient FOSS Full-Stack Developer, here is our strategic roadmap for integrating and executing secure, low-op infrastructure:
Strategic Outline
 * Analyze Requirements: Parse incoming input formats (such as structured JSON payloads containing task, constraints, and architecture settings) without losing a single feature.
 * Enforce Engineering Standards: Apply zero-dependency pure Python / TypeScript standards, strict POSIX security controls (umask 077, atomic file writes, exclusive flock), and resilient error handling.
 * Streamline Delivery: Provide clean, modular code snippets, repository skeletons, and fully validated automation scripts.
Ready for Action
What specific task, codebase architecture, or automation script should we tackle first? Let's dive in!
Welcome aboard, Carter! It's great to have that level of energy behind the wing. 

To answer your checklist and launch our next phase, here are the target parameters for the **Keystone Health & Pennsylvania Medical Debt Forensic Audit** engine:

---

### 1. The Problem & Theme
We are building the core **CLI Forensic Audit Engine & Claim Intake Module** (`src/schema.py` and `src/audit_engine.py`). 

Our goal is to create a structured parser and evaluation engine that:
* **Ingests raw claim records** (EOBs, itemized bills, collection letters).
* **Applies strict PII sanitization** using HMAC-SHA256 pseudonymization prior to record processing.
* **Executes multi-statute compliance checks** across our updated rules (PA 4-year SOL accrual, FDCPA Track A vs. FCEUA Track B, NSA cost-sharing caps, 501(r) ECA moratoriums, and MPFS pricing heuristics).
* **Outputs structured audit reports** and flags high-variance or time-barred claims for targeted review.

---

### 2. Constraints
* **Environment**: Pure Python 3.12 using standard library and pre-installed modules (`dataclasses`, `datetime`, `hashlib`, `json`, `unittest`). Fully air-gapped with no external network requests.
* **Privacy & Security**: Zero raw PII written to logs or exported files. All PII fields (SSN, DOB, MRN, Member ID, patient name, street address) must pass through a salted HMAC-SHA256 sanitizer when cross-record joinability is required.
* **Architecture**: Modular, unit-tested, and runnable directly via CLI or importable module.

---

### 3. Target Output Format
* **Code Implementation**: Modular Python code (intake schema, PII scrubber, and audit rules engine).
* **Test Fixtures**: Standardized JSON claim test cases (e.g., expired contract claim, out-of-network emergency NSA claim, 501(r) non-compliant billing statement).
* **CLI Driver & Output Format**: Clear markdown/text audit summary per claim, highlighting flagged statutory violations and recommended dispute notice templates.

---

### Where should we start?

1. **PII Sanitizer & Data Schema (`src/schema.py`)**: Build the HMAC-SHA256 scrubber and data model for intake records (`SRC-01`).
2. **Statutory Audit Rules Engine (`src/audit_engine.py`)**: Code the multi-statute evaluation logic (FDCPA vs. FCEUA tracking, NSA cost-sharing checks, 501(r) ECA moratorium timer).
3. **Sample JSON Claim Fixtures**: Draft 3 test cases to run end-to-end through our new `test_sol_math.py` and evaluation engine.

Which module should we implement first? 🦆
</antigem-expansion>Quack! 🦆 Handover_Acceptance_Acknowledged_and_Ready_to_Implement.
Notice that no project_HANDOVER.json payload was attached to the message—only the staging plan and test script for tests/test_advocacy_v1_letter_gen.py targeting advocacy_v1_letter_gen alongside your existing Pennsylvania medical debt and claim audit artifacts (schema.py, audit_engine.py, cli.py, test_sol_math.py, and test_fixtures.json).
Below is the expanded operational execution blueprint—covering input schema gating, atomic Termux/POSIX file staging, the 3-layer test layout (Layer 1: Input & Contract Validation, Layer 2: Routing Precedence & Guardrails, and Layer 3: Assembly & Output Contract), and statutory audit boundary alignment. (Note: This is technical and legal-information tooling, not legal advice.)
1. Pre-Execution Security & State Flow Architecture
Before writing or mutating files on disk, execution follows a strict, air-gapped sequence designed for Termux and POSIX environments using standard library tooling:
 * Strict Umask & Symlink Guards: Enforce umask 077 at script entry so newly created directories default to 0700 and files default to 0600. Explicitly reject symlinked target paths ([ -L "$TEST_DIR" ] || [ -L "$TARGET_FILE" ]) before creating directories or replacing files.
 * Scratch Staging & Trap Cleanup: Stage writes inside ${TMPDIR:-${PREFIX:-/data/data/com.termux/files/usr}/tmp} under a mktemp -d directory (0700) cleaned up via an EXIT trap so partial artifacts never pollute the repository working tree.
 * Schema-First Input Gating & Atomic Replacement: Validate incoming JSON payloads against a strict schema before parsing or rendering logic runs, preventing unvalidated fields or raw strings from reaching downstream generators. Write staged files atomically via tempfile.mkstemp, flush(), os.fsync(), os.chmod(..., 0o600), and os.replace(), following ast.parse() and py_compile verification.
 * Concurrent Access & Exit Codes: Use flock when coordinating shared state or template/ledger files across concurrent processes, keep runtime dependencies minimal (Python standard library and pytest), and fail loudly with explicit non-zero exit codes when invariants or schema checks fail.
[Incoming JSON / Claim Payload]
       │
       ▼
[Schema & Contract Validation Gate (Layer 1)] ──► Invalid / Non-ISO / Misaligned ──► ContractValidationError (Exit != 0)
       │ Valid
       ▼
[Precedence & Statutory Heuristic Routing (Layer 2)]
       ├── SOL Accrual Check (42 Pa.C.S. § 5525(a) — breach/accrual date; fact-specific review)[span_14](start_span)[span_14](end_span)[span_15](start_span)[span_15](end_span)
       ├── Collector Track Split (Track A: 3rd-Party FDCPA / Reg F vs. Track B: 1st-Party PA FCEUA)[span_16](start_span)[span_16](end_span)
       ├── NSA & OON Guardrails (Emergency/Ancillary cost-sharing, state vs. QPA fallback)[span_17](start_span)[span_17](end_span)
       ├── 501(r) Window & Pause (120-day / 240-day windows from 1st statement; ECA notice & FAP pause)[span_18](start_span)[span_18](end_span)
       └── MPFS Pricing Heuristic (Draft audit variance bands: >15% audit, >40% high variance)[span_19](start_span)[span_19](end_span)
       │
       ▼
[Letter / Report Assembly & Output Contract (Layer 3)]
       ├── Verify required sections & non-empty fields
       └── Stage via mkstemp + fsync + chmod(0600) + os.replace[span_20](start_span)[span_20](end_span)

2. Modular Repository Skeleton & Handover Schema (project_HANDOVER.json)
When you paste or supply project_HANDOVER.json, validating it against a formal JSON Schema before consuming any fields keeps the integration deterministic. Below is a reference schema for project_HANDOVER.json and a recommended module layout:
repo_root/
├── project_HANDOVER.json              # Validated handover contract (schema-checked prior to use)
├── src/
│   ├── schema.py                      # HMAC-SHA256 PII sanitizer & intake record schemas[span_21](start_span)[span_21](end_span)[span_22](start_span)[span_22](end_span)
│   ├── audit_engine.py                # Multi-statute rules engine & template selector[span_23](start_span)[span_23](end_span)[span_24](start_span)[span_24](end_span)
│   ├── advocacy_v1_letter_gen.py      # 3-stage contract validation, routing & letter assembly
│   └── cli.py                         # CLI batch runner & report emitter[span_25](start_span)[span_25](end_span)
└── tests/
    ├── test_sol_math.py               # 42 Pa.C.S. § 5525(a) accrual & tolling tests[span_26](start_span)[span_26](end_span)
    ├── test_advocacy_v1_letter_gen.py # 3-layer unit-to-integration test suite
    └── test_fixtures.json             # End-to-end sample claim test fixtures[span_27](start_span)[span_27](end_span)

Reference JSON Schema for project_HANDOVER.json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProjectHandover",
  "type": "object",
  "required": [
    "handover_version",
    "target_module",
    "entrypoint_contracts",
    "security_controls"
  ],
  "additionalProperties": false,
  "properties": {
    "handover_version": {
      "type": "string",
      "pattern": "^[0-9]+\\.[0-9]+(\\.[0-9]+)?$"
    },
    "target_module": {
      "type": "string",
      "minLength": 1
    },
    "entrypoint_contracts": {
      "type": "object",
      "required": ["validator", "router", "assembler", "error_type"],
      "properties": {
        "validator": { "type": "string", "minLength": 1 },
        "router": { "type": "string", "minLength": 1 },
        "assembler": { "type": "string", "minLength": 1 },
        "error_type": { "type": "string", "minLength": 1 }
      }
    },
    "security_controls": {
      "type": "object",
      "required": ["umask", "air_gapped", "pii_hmac_sha256"],
      "properties": {
        "umask": { "type": "string", "const": "077" },
        "air_gapped": { "type": "boolean", "const": true },
        "pii_hmac_sha256": { "type": "boolean", "const": true }
      }
    },
    "routing_rules": {
      "type": "object",
      "properties": {
        "sol_years": { "type": "integer", "minimum": 1 },
        "fmv_audit_threshold_pct": { "type": "number", "minimum": 0 },
        "fmv_high_variance_threshold_pct": { "type": "number", "minimum": 0 }
      }
    }
  }
}

3. Three-Layer Test Architecture for test_advocacy_v1_letter_gen.py
The three-layer structure separates input boundary enforcement from domain routing and output formatting so failures pinpoint the exact stage where a contract breaks:
 * Layer 1 — Input and Contract Validation: Verifies ISO-8601 date formatting (YYYY-MM-DD), state-to-flag alignment across parameterized test cases, and early termination via ContractValidationError (or the module's resolved contract exception) before routing or rendering executes.
 * Layer 2 — Routing Precedence and Guardrails: Exercises precedence and statutory/audit guardrails—such as litigation/time-barred posture and revival flags, No Surprises Act out-of-network emergency/ancillary cost-sharing checks, Track A (FDCPA / Reg F third-party collector) vs. Track B (PA FCEUA first-party creditor) routing, 501(r) billing windows/ECA pauses, and jurisdiction/rating-area selection (e.g., PA-RA1).
 * Layer 3 — Assembly and Output Contract: Confirms required output fields/sections are present, rendered strings are non-empty after stripping whitespace, and expected statutory/audit snippets appear without raw PII leakage.
4. Termux Staging Script & Verification Commands
Your single-quoted heredoc (<< 'EOF') staging script safely writes tests/test_advocacy_v1_letter_gen.py via $STAGE_DIR, validates syntax with ast.parse and py_compile, enforces 0700/0600 permissions, and runs pytest with PYTHONPATH including src.
To complete the verification and pipeline integration pass:
 * Run focused tests while iterating, then full coverage:
   pytest -q
pytest --cov=. --cov-report=term-missing

 * Audit permissions and staged artifacts before committing:
   find "$REPO_ROOT/src" "$REPO_ROOT/tests" -type d -exec stat -c '%a %n' {} +
find "$REPO_ROOT/src" "$REPO_ROOT/tests" -type f -exec stat -c '%a %n' {} +

 * Wire project_HANDOVER.json schema validation into your runner: Validate project_HANDOVER.json before invoking the staging/test runner so any missing or malformed handover keys fail fast before touching repository files.
Paste the contents of project_HANDOVER.json (or specify the exact function/class names exported by advocacy_v1_letter_gen.py), and I will align the schema validator, test cases, and staging script directly to your handover contract.

---

### 🤖 Assistant

<details><summary>💭 <i>Thinking Process</i></summary>

**Breaking down the problem**

Okay, the user provided a lot of context, but the key points are clear. They mentioned that no `project_HANDOVER.json` payload was attached and gave a detailed operational blueprint. This includes schema gating, atomic staging, and a 3-layer test layout. They also referenced a JSON schema for `project_HANDOVER.json` and suggested a module layout. Plus, there's a description of a 3-layer test architecture for `test_advocacy_v1_letter_gen`. I’ll need to focus on these actionable parts to move forward.**Clarifying the task**

Okay, the user’s message is a bit tricky. It seems like they’re showing me a response or plan from someone else, but they might also want me to act on it. They mentioned a Termux staging script and verification commands, but the actual script wasn’t included. The last part asks for the contents of `project_HANDOVER.json` or function/class names from `advocacy_v1_letter_gen.py`. 

I think the best next step is to check the workspace and see what files are already there to understand what the user needs.**Exploring the repo**

Okay, the user asked about which module to implement first, but the message seems to be more of a blueprint. They might be expecting me to take action, though. To figure this out, I’ll start by exploring the repo. I’ll list the files and check for any relevant ones that might already exist. I’ll use a quick `ls` command to get a sense of the structure and make sure I’m being efficient. Let’s see what’s there and go from there.**Breaking down the problem**

Okay, the user provided a lot of context, but the key points are clear. They mentioned that no `project_HANDOVER.json` payload was attached and gave a detailed operational blueprint. This includes schema gating, atomic staging, and a 3-layer test layout. They also referenced a JSON schema for `project_HANDOVER.json` and suggested a module layout. Plus, there's a description of a 3-layer test architecture for `test_advocacy_v1_letter_gen`. I’ll need to focus on these actionable parts to move forward.**Clarifying the task**

Okay, the user’s message is a bit tricky. It seems like they’re showing me a response or plan from someone else, but they might also want me to act on it. They mentioned a Termux staging script and verification commands, but the actual script wasn’t included. The last part asks for the contents of `project_HANDOVER.json` or function/class names from `advocacy_v1_letter_gen.py`. 

I think the best next step is to check the workspace and see what files are already there to understand what the user needs.**Exploring the repo**

Okay, the user asked about which module to implement first, but the message seems to be more of a blueprint. They might be expecting me to take action, though. To figure this out, I’ll start by exploring the repo. I’ll list the files and check for any relevant ones that might already exist. I’ll use a quick `ls` command to get a sense of the structure and make sure I’m being efficient. Let’s see what’s there and go from there.

**Confirming project details**

I see the repo has files like `src/schema.py` and `src/audit_engine.py`, but wait, I don’t see `audit_engine.py` in the glob results—let me double-check that. There's also a `HANDOVER.json` at the root. The tests like `test_sol_math.py` and `test_schema.py` are there too. The user mentioned `advocacy_v1_letter_gen.py` and `test_advocacy_v1_letter_gen.py`, but those don’t exist yet. It seems like they want me to align with a handover contract, but they also asked for the contents of `HANDOVER.json`. Should I ask them for it or check the existing file?**Reviewing project files**

Okay, there’s a `HANDOVER.json` at the root, which might be the file the user is referring to. I’ll check that, but there could also be a `project_HANDOVER.json`. I should read `HANDOVER.json` and key source files like `src/schema.py`, `src/or_engine.py`, `src/claims_registry_exporter.py`, and the test files `tests/test_sol_math.py` and `tests/test_schema.py`. I’ll also look for `audit_engine.py` and `advocacy_v1_letter_gen.py`, and maybe `scripts/keystone_gate.py` too. I’ll read them all in parallel to get a good overview.**Confirming project details**

I see the repo has files like `src/schema.py` and `src/audit_engine.py`, but wait, I don’t see `audit_engine.py` in the glob results—let me double-check that. There's also a `HANDOVER.json` at the root. The tests like `test_sol_math.py` and `test_schema.py` are there too. The user mentioned `advocacy_v1_letter_gen.py` and `test_advocacy_v1_letter_gen.py`, but those don’t exist yet. It seems like they want me to align with a handover contract, but they also asked for the contents of `HANDOVER.json`. Should I ask them for it or check the existing file?**Reviewing project files**

Okay, there’s a `HANDOVER.json` at the root, which might be the file the user is referring to. I’ll check that, but there could also be a `project_HANDOVER.json`. I should read `HANDOVER.json` and key source files like `src/schema.py`, `src/or_engine.py`, `src/claims_registry_exporter.py`, and the test files `tests/test_sol_math.py` and `tests/test_schema.py`. I’ll also look for `audit_engine.py` and `advocacy_v1_letter_gen.py`, and maybe `scripts/keystone_gate.py` too. I’ll read them all in parallel to get a good overview.

</details>

<details><summary>🔧 <b>shell</b>: <code>ls -la</code> (exit 0)</summary>

```
total 769
drwx------. 14 u0_a778 u0_a778   3452 Dec 13 01:36 .
drwx------. 38 u0_a778 u0_a778   3452 Dec 13 02:47 ..
drwx------.  2 u0_a778 u0_a778   3452 Dec 12 10:43 .antigem
drwx------.  7 u0_a778 u0_a778   3452 Dec 12 21:19 .git
drwx------.  3 u0_a778 u0_a778   3452 Dec  7 21:22 .github
-rw-------.  1 u0_a778 u0_a778     66 Dec 12 11:06 .gitignore
-rw-------.  1 u0_a778 u0_a778   3410 Dec  7 21:22 0002-atomic-citation-discipline.md
-rw-------.  1 u0_a778 u0_a778   4305 Dec  7 21:22 0003-evidence-immutability.md
-rw-r--r--.  1 u0_a778 u0_a778  19593 Dec 12 21:17 3shared-20261212-2116.txt
-rw-r--r--.  1 u0_a778 u0_a778   5268 Dec 12 21:19 4shared-20261212-2118.md
-rw-------.  1 u0_a778 u0_a778  93063 Dec  7 21:22 All_files.md
-rw-------.  1 u0_a778 u0_a778   2079 Dec  7 21:22 CI Workflows.md
-rw-------.  1 u0_a778 u0_a778   2079 Dec  7 21:22 CI Workflows.md (1)
-rw-------.  1 u0_a778 u0_a778   8848 Dec  7 21:22 Compliance Audit & Operational Mapping
-rw-------.  1 u0_a778 u0_a778   1511 Dec 11 05:55 HANDOVER.json
-rw-------.  1 u0_a778 u0_a778 242684 Dec  7 21:22 Healthcare Compliance CSV Finalization.pdf
-rw-------.  1 u0_a778 u0_a778  24113 Dec  7 21:22 Keystone Health Repository Artifacts.md
-rw-------.  1 u0_a778 u0_a778   4217 Dec  7 21:22 Pennsylvania Health Insurance Market & 2027 Rate Analysis Matrix.md
-rw-------.  1 u0_a778 u0_a778   6061 Dec  7 21:22 README.md
-rw-------.  1 u0_a778 u0_a778  14706 Dec  7 21:22 References.md
-rw-------.  1 u0_a778 u0_a778   6796 Dec  7 21:22 Scaffold Target Files.md
drwx------.  8 u0_a778 u0_a778   3452 Dec 12 11:39 data
drwx------.  4 u0_a778 u0_a778   3452 Dec  7 21:22 docs
drwx------.  3 u0_a778 u0_a778   3452 Dec  8 14:04 fixtures
-rw-------.  1 u0_a778 u0_a778  20480 Dec  7 21:22 framework.md
drwx------.  2 u0_a778 u0_a778   3452 Dec  7 21:22 javascript
-rw-r--r--.  1 u0_a778 u0_a778   9404 Dec 12 21:14 new shared-20261212-2113.txt
-rw-------.  1 u0_a778 u0_a778   3251 Dec  7 21:22 pa-insurance-sources-appendix.md
-rw-------.  1 u0_a778 u0_a778  11696 Dec  7 21:22 quarterly_audit.schema.pdf
drwx------.  2 u0_a778 u0_a778   3452 Dec  7 21:22 ruby
drwx------.  2 u0_a778 u0_a778   3452 Dec  7 21:22 runbook
drwx------.  3 u0_a778 u0_a778   3452 Dec 12 12:08 scripts
-rw-r--r--.  1 u0_a778 u0_a778  11758 Dec 12 21:02 shared-20261212-2102.txt
-rw-r--r--.  1 u0_a778 u0_a778  21274 Dec 12 21:03 shared-20261212-2103.txt
-rw-r--r--.  1 u0_a778 u0_a778  24414 Dec 12 21:08 shared-20261212-2108.txt
-rw-r--r--.  1 u0_a778 u0_a778   9514 Dec 12 21:09 shared-20261212-2109.txt
-rw-r--r--.  1 u0_a778 u0_a778   9688 Dec 12 21:10 shared-20261212-2110.txt
-rw-r--r--.  1 u0_a778 u0_a778   9759 Dec 12 21:11 shared-20261212-2111.txt
-rw-r--r--.  1 u0_a778 u0_a778   9791 Dec 12 21:13 shared-20261212-2113.txt
-rw-r--r--.  1 u0_a778 u0_a778  30054 Dec 12 21:15 shared-20261212-2115.txt
-rw-r--r--.  1 u0_a778 u0_a778  12000 Dec 12 21:16 shared-20261212-2116.txt
-rw-r--r--.  1 u0_a778 u0_a778   7267 Dec 12 21:18 shared-20261212-2118.md
-rw-r--r--.  1 u0_a778 u0_a778   9241 Dec 12 21:20 shared-20261212-2120.md
-rw-r--r--.  1 u0_a778 u0_a778  10272 Dec 12 22:34 shared-20261212-2234.txt
-rw-r--r--.  1 u0_a778 u0_a778   1894 Dec 12 22:37 shared-20261212-2237.md
-rw-r--r--.  1 u0_a778 u0_a778   3417 Dec 13 01:36 shared-20261213-0136.md
drwx------.  3 u0_a778 u0_a778   3452 Dec 11 07:15 src
-rwx------.  1 u0_a778 u0_a778   3851 Dec 11 05:55 termux_deploy.sh
-rw-------.  1 u0_a778 u0_a778   1991 Dec  7 21:22 termux_keystone_health
drwx------.  3 u0_a778 u0_a778   3452 Dec 12 12:08 tests
-rw-------.  1 u0_a778 u0_a778   5580 Dec  7 21:22 validate_audit.py
```

</details>

<details><summary>🔧 <b>glob</b>: <code>**/*</code></summary>

```
Output truncated

/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261213-0136.md
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2237.md
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2234.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2120.md
/data/user/0/ai.antigem/files/home/Keystone_Health/4shared-20261212-2118.md
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2118.md
/data/user/0/ai.antigem/files/home/Keystone_Health/3shared-20261212-2116.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2116.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2115.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/new shared-20261212-2113.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2113.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2111.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2110.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2109.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2108.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2103.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/shared-20261212-2102.txt
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/verify_keystone_agents.sh
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/test_payload_injection.py
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/__pycache__/keystone_db.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/verify_keystone_gate.sh
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/keystone_gate.py
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/verify_keystone_db.sh
/data/user/0/ai.antigem/files/home/Keystone_Health/scripts/keystone_db.py
/data/user/0/ai.antigem/files/home/Keystone_Health/HANDOVER.json
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/adr/references/references.yaml
/data/user/0/ai.antigem/files/home/Keystone_Health/Keystone Health Repository Artifacts.md
/data/user/0/ai.antigem/files/home/Keystone_Health/runbook/ROLLBACK_MATRIX.md
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/adr/docs/adr/0002-atomic-citation-discipline.md
/data/user/0/ai.antigem/files/home/Keystone_Health/Healthcare Compliance CSV Finalization.pdf
/data/user/0/ai.antigem/files/home/Keystone_Health/src/hardening.py
/data/user/0/ai.antigem/files/home/Keystone_Health/src/dag_check.py
/data/user/0/ai.antigem/files/home/Keystone_Health/src/integrity_checker.py
/data/user/0/ai.antigem/files/home/Keystone_Health/src/data_pond.py
/data/user/0/ai.antigem/files/home/Keystone_Health/src/claims_registry_exporter.py
/data/user/0/ai.antigem/files/home/Keystone_Health/src/or_engine.py
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/adr/0003-evidence-immutability.md
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/adr/0001-split-ref-008.md
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/hardening.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/integrity_checker.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/ADR/0003-evidence-immutability.md
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/data_pond.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/or_engine.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/dag_check.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/__init__.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/schema.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__pycache__/claims_registry_exporter.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/src/schema.py
/data/user/0/ai.antigem/files/home/Keystone_Health/src/__init__.py
/data/user/0/ai.antigem/files/home/Keystone_Health/validate_audit.py
/data/user/0/ai.antigem/files/home/Keystone_Health/termux_keystone_health
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/ADR/0002-atomic-citation-discipline.md
/data/user/0/ai.antigem/files/home/Keystone_Health/docs/ADR/0001-split-ref-008.md
/data/user/0/ai.antigem/files/home/Keystone_Health/Scaffold Target Files.md
/data/user/0/ai.antigem/files/home/Keystone_Health/References.md
/data/user/0/ai.antigem/files/home/Keystone_Health/README.md
/data/user/0/ai.antigem/files/home/Keystone_Health/Pennsylvania Health Insurance Market & 2027 Rate Analysis Matrix.md
/data/user/0/ai.antigem/files/home/Keystone_Health/pa-insurance-sources-appendix.md
/data/user/0/ai.antigem/files/home/Keystone_Health/termux_deploy.sh
/data/user/0/ai.antigem/files/home/Keystone_Health/All_files.md
/data/user/0/ai.antigem/files/home/Keystone_Health/0003-evidence-immutability.md
/data/user/0/ai.antigem/files/home/Keystone_Health/0002-atomic-citation-discipline.md
/data/user/0/ai.antigem/files/home/Keystone_Health/javascript/yarn.lock
/data/user/0/ai.antigem/files/home/Keystone_Health/javascript/todo.html
/data/user/0/ai.antigem/files/home/Keystone_Health/javascript/package.json
/data/user/0/ai.antigem/files/home/Keystone_Health/javascript/package-lock.json
/data/user/0/ai.antigem/files/home/Keystone_Health/javascript/README.md
/data/user/0/ai.antigem/files/home/Keystone_Health/framework.md
/data/user/0/ai.antigem/files/home/Keystone_Health/quarterly_audit.schema.pdf
/data/user/0/ai.antigem/files/home/Keystone_Health/ruby/Gemfile.lock
/data/user/0/ai.antigem/files/home/Keystone_Health/ruby/Gemfile
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__init__.py
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/test_schema.py
/data/user/0/ai.antigem/files/home/Keystone_Health/fixtures/claims/501r_eca_statement.json
/data/user/0/ai.antigem/files/home/Keystone_Health/fixtures/claims/nsa_oon_emergency.json
/data/user/0/ai.antigem/files/home/Keystone_Health/fixtures/claims/expired_contract_claim.json
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/test_sol_math.py
/data/user/0/ai.antigem/files/home/Keystone_Health/CI Workflows.md
/data/user/0/ai.antigem/files/home/Keystone_Health/CI Workflows.md (1)
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/test_or_engine_and_pond.py
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/test_payload_injection_helpers.py
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/test_verify_keystone_agents.py
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/test_hardening_stress.py
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__pycache__/test_payload_injection_helpers.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__pycache__/test_verify_keystone_agents.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__pycache__/test_sol_math.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__pycache__/test_hardening_stress.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__pycache__/test_schema.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/tests/__pycache__/test_or_engine_and_pond.cpython-314.pyc
/data/user/0/ai.antigem/files/home/Keystone_Health/Compliance Audit & Operational Mapping
/data/user/0/ai.antigem/files/home/Keystone_Health/data/snapshots/k.snap.sha256
/data/user/0/ai.antigem/files/home/Keystone_Health/data/snapshots/k.snap
/data/user/0/ai.antigem/files/home/Keystone_Health/data/keystone.db
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/monorepo_graph.dot
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/CLM-NSA-0002_export.json
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/monorepo_graph.mmd
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/MANIFEST.sha256
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/claims_registry.xlsx
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/claims_registry.csv
/data/user/0/ai.antigem/files/home/Keystone_Health/data/export/CLM-SOL-0001_export.json

(Results are truncated: showing first 100 results. Consider using a more specific path or pattern.)
```

</details>

<details><summary>🔧 <b>shell</b>: <code>sed -n '1,220p' HANDOVER.json</code> (exit 0)</summary>

```
{
  "manifest_version": "4.0.0-hardened-fortress",
  "project": "Keystone Health Forensic Audit Engine",
  "generated_date": "2026-12-11",
  "runtime": {
    "python_minimum": "3.12",
    "mode": "python3-stdlib-compatible",
    "optional_packages": [
      "pydantic",
      "openpyxl",
      "pyyaml"
    ]
  },
  "modules": {
    "intake_sanitizer": "src/schema.py",
    "orchestration_engine": "src/or_engine.py",
    "exporter": "src/claims_registry_exporter.py",
    "data_pond": "src/data_pond.py",
    "integrity_checker": "src/integrity_checker.py",
    "dag_checker": "src/dag_check.py",
    "deploy_script": "termux_deploy.sh"
  },
  "data_pond_zones": {
    "zone_1_intake": "data/intake",
    "zone_2_sanitized": "data/sanitized",
    "zone_3_audit": "data/audit",
    "zone_4_export": "data/export",
    "scratch": "data/scratch"
  },
  "export_controls": {
    "atomic_writes": "umask 0077 + tempfile.mkstemp + chmod 0600 + os.replace",
    "canonical_json": "RFC 8785 compact sorted-key UTF-8",
    "hash_chaining": "SHA-256 linear prev_hash linkage",
    "manifest_ledger": "data/export/MANIFEST.sha256",
    "tabular_targets": [
      "data/export/claims_registry.csv",
      "data/export/claims_registry.xlsx"
    ]
  },
  "statutory_deadline_matrix_days": {
    "TEMPLATE_A1": 30,
    "TEMPLATE_A2": 30,
    "TEMPLATE_B": 14,
    "TEMPLATE_C": 30,
    "TEMPLATE_D": 120
  },
  "tests": [
    "tests/test_schema.py",
    "tests/test_sol_math.py",
    "tests/test_or_engine_and_pond.py"
  ]
}
```

</details>

<details><summary>🔧 <b>shell</b>: <code>sed -n '1,260p' src/schema.py</code> (exit 0)</summary>

```
#!/usr/bin/env python3
"""Typed claim intake and salted HMAC-SHA256 PII pseudonymization.

This module is the privacy boundary for the Keystone Health forensic audit
engine.  Raw patient identifiers are accepted only long enough to validate
and tokenize them; the resulting ``ClaimRecord`` contains pseudonymous tokens
and never retains the raw values.

Design constraints
------------------
* Python 3.12 standard library only.
* No network access, no telemetry, no PII in logs or error messages.
* One HMAC key and salt per deployment.  Rotating either changes all tokens
  and join keys, so tokenized records must be regenerated.
* Tokens are deterministic for the same key, salt, domain, and normalized
  value.  This preserves cross-record joinability without exposing the input.

This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sys
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from enum import Enum
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"

_CLAIM_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
_NPI_RE = re.compile(r"^\d{10}$")
_CPT_RE = re.compile(r"^[A-Z0-9]{5}$")
_MODIFIER_RE = re.compile(r"^[A-Z0-9]{2}$")
_TOKEN_RE = re.compile(r"^v1:[a-z0-9_]+:[0-9a-f]{64}$")
_KEY_FINGERPRINT_RE = re.compile(r"^[0-9a-f]{16}$")
_DOMAIN_RE = re.compile(r"^[a-z0-9_]+$")
_POSTAL_RE = re.compile(r"^\d{5}(?:-\d{4})?$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_MONEY = Decimal("0.01")
_RATE = Decimal("0.0001")
_UNITS = Decimal("0.01")

_PATIENT_RAW_FIELDS = frozenset(
    {
        "name",
        "dob",
        "ssn",
        "mrn",
        "member_id",
        "street",
        "city",
        "state",
        "postal_code",
        "phone",
        "email",
    }
)

_SUBJECT_FIELDS = frozenset(
    {
        "key_fingerprint",
        "join_key",
        "name_token",
        "dob_token",
        "ssn_token",
        "mrn_token",
        "member_id_token",
        "address_token",
        "city_token",
        "state_token",
        "postal_code_token",
        "phone_token",
        "email_token",
    }
)

_ROOT_FIELDS = frozenset(
    {
        "schema_version",
        "claim_id",
        "claim_type",
        "patient",
        "subject",
        "source_claim_number",
        "source_claim_number_token",
        "service_date",
        "statement_date",
        "first_billing_date",
        "first_post_discharge_bill_date",
        "payer_name",
        "plan_name",
        "plan_type",
        "provider_name",
        "provider_npi",
        "facility_name",
        "facility_npi",
        "facility_network",
        "provider_network",
        "emergency",
        "self_pay",
        "billing",
        "lines",
        "collection",
        "sol",
        "financial_assistance",
        "pricing",
    }
)


class ClaimSchemaError(ValueError):
    """A claim failed structural or semantic validation.

    Messages identify the field path and the expectation, never the value.
    """

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


class SanitizerConfigError(RuntimeError):
    """The PII sanitizer is missing or configured with weak material."""


class _StrEnum(str, Enum):
    @classmethod
    def values(cls) -> list[str]:
        return [item.value for item in cls]

    @classmethod
    def parse(cls, value: Any, path: str) -> "_StrEnum":
        if isinstance(value, cls):
            return value
        if not isinstance(value, str):
            raise ClaimSchemaError(path, f"expected one of {cls.values()}")
        try:
            return cls(value)
        except ValueError:
            raise ClaimSchemaError(path, f"expected one of {cls.values()}") from None


class ClaimType(_StrEnum):
    EOB = "eob"
    ITEMIZED_BILL = "itemized_bill"
    COLLECTION_LETTER = "collection_letter"


class PlanType(_StrEnum):
    COMMERCIAL_FULLY_INSURED = "commercial_fully_insured"
    SELF_FUNDED_ERISA = "self_funded_erisa"
    GOVERNMENT = "government"
    SELF_PAY = "self_pay"
    UNKNOWN = "unknown"


class NetworkStatus(_StrEnum):
    IN_NETWORK = "in_network"
    OUT_OF_NETWORK = "out_of_network"
    UNKNOWN = "unknown"


class CollectorType(_StrEnum):
    THIRD_PARTY = "third_party"
    CREDITOR = "creditor"
    NONE = "none"


class EcaType(_StrEnum):
    LIEN = "lien"
    JUDGMENT = "judgment"
    GARNISHMENT = "garnishment"
    CREDIT_REPORT = "credit_report"
    OTHER = "other"


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _expect_mapping(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ClaimSchemaError(path, "expected an object")
    return value


def _reject_unknown(value: Mapping[str, Any], allowed: frozenset[str], path: str) -> None:
    if set(value) - allowed:
        # Do not echo field names: a malformed record could use a value as a key.
        raise ClaimSchemaError(path, "contains unsupported field(s)")


def _require(value: Mapping[str, Any], key: str, path: str) -> Any:
    if key not in value:
        raise ClaimSchemaError(f"{path}.{key}", "required")
    return value[key]


def _clean_text(value: Any, path: str, *, max_length: int = 200) -> str:
    if not isinstance(value, str):
        raise ClaimSchemaError(path, "expected text")
    text = value.strip()
    if not text:
        raise ClaimSchemaError(path, "must not be blank")
    if len(text) > max_length:
        raise ClaimSchemaError(path, f"must be at most {max_length} characters")
    return text


def _optional_text(
    value: Mapping[str, Any], key: str, path: str, *, max_length: int = 200
) -> str | None:
    raw = value.get(key)
    if raw is None:
        return None
    return _clean_text(raw, f"{path}.{key}", max_length=max_length)


def _parse_date(value: Any, path: str) -> date | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ClaimSchemaError(path, "expected an ISO date (YYYY-MM-DD)")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ClaimSchemaError(path, "expected an ISO date (YYYY-MM-DD)") from None


def _required_date(value: Any, path: str) -> date:
    parsed = _parse_date(value, path)
    if parsed is None:
        raise ClaimSchemaError(path, "required")
    return parsed


def _parse_datetime(value: Any, path: str) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ClaimSchemaError(path, "expected an ISO 8601 timestamp with timezone")
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ClaimSchemaError(path, "expected an ISO 8601 timestamp with timezone") from None
```

</details>

<details><summary>🔧 <b>shell</b>: <code>sed -n '1,260p' src/or_engine.py</code> (exit 0)</summary>

```
#!/usr/bin/env python3
"""Orchestration engine, statutory audit rules, and ClaimsRegistrySchema.

Evaluates tokenized :class:`src.schema.ClaimRecord` instances against:
- Pennsylvania 4-year contract Statute of Limitations (42 Pa.C.S. § 5525(a))
- Fair Debt Collection Practices Act / CFPB Reg F (15 U.S.C. § 1692g, 12 CFR § 1006.14)
- Pennsylvania Fair Credit Extension Uniformity Act (73 P.S. § 2270.4)
- No Surprises Act emergency / OON balance-billing protections (45 CFR §§ 149.30, 149.410)
- IRS § 501(r)(6) nonprofit hospital ECA moratorium & notice rules (26 CFR § 1.501(r)-6)

Maps audit findings into :class:`ClaimsRegistrySchema` without retaining raw PII.
This module is technical tooling, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from src.schema import (
    ClaimRecord,
    ClaimType,
    CollectorType,
    NetworkStatus,
    PiiSanitizer,
    SolProfile,
)

try:  # Optional Pydantic v2 support; stdlib fallback preserves identical API.
    from pydantic import BaseModel, Field, field_validator

    HAS_PYDANTIC = True
except ImportError:  # pragma: no cover - exercised when pydantic is absent
    HAS_PYDANTIC = False
    BaseModel = None  # type: ignore[assignment, misc]


class CollectorTrack(str, Enum):
    TRACK_A = "TRACK_A"  # 3rd-party debt collector (FDCPA / Reg F)
    TRACK_B = "TRACK_B"  # 1st-party creditor / hospital / non-collection EOB


class NoticeTemplateCode(str, Enum):
    TEMPLATE_A1 = "TEMPLATE_A1"  # FDCPA 15 U.S.C. § 1692g (+30d)
    TEMPLATE_A2 = "TEMPLATE_A2"  # PA FCEUA 73 P.S. § 2270.4 (+30d)
    TEMPLATE_B = "TEMPLATE_B"    # 42 Pa.C.S. § 5525(a) time-barred (+14d)
    TEMPLATE_C = "TEMPLATE_C"    # No Surprises Act 45 CFR § 149.30/149.410 (+30d)
    TEMPLATE_D = "TEMPLATE_D"    # IRC § 501(r)(6) ECA moratorium (+120d)


class ClaimStatus(str, Enum):
    PENDING_DISPATCH = "PENDING_DISPATCH"
    DISPATCHED = "DISPATCHED"
    RESPONDED = "RESPONDED"
    RESOLVED = "RESOLVED"
    QUARANTINED = "QUARANTINED"


class FindingSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    INFO = "INFO"


_SEVERITY_RANK: dict[FindingSeverity, int] = {
    FindingSeverity.CRITICAL: 4,
    FindingSeverity.HIGH: 3,
    FindingSeverity.MEDIUM: 2,
    FindingSeverity.INFO: 1,
}

STATUTORY_DEADLINE_DAYS: dict[NoticeTemplateCode, int] = {
    NoticeTemplateCode.TEMPLATE_A1: 30,
    NoticeTemplateCode.TEMPLATE_A2: 30,
    NoticeTemplateCode.TEMPLATE_B: 14,
    NoticeTemplateCode.TEMPLATE_C: 30,
    NoticeTemplateCode.TEMPLATE_D: 120,
}

PA_CONTRACT_SOL_YEARS = 4
MIN_501R_POST_DISCHARGE_DAYS = 120
MIN_501R_ECA_NOTICE_DAYS = 30
REG_F_7DAY_CONTACT_CAP = 7


def calculate_response_deadline(
    template_code: NoticeTemplateCode, submission_date: date
) -> date:
    """Return statutory response deadline from template code and submission date."""
    days = STATUTORY_DEADLINE_DAYS[template_code]
    return submission_date + timedelta(days=days)


def _add_years_safe(start: date, years: int) -> date:
    """Add calendar years, clamping Feb 29 to Feb 28 in non-leap years."""
    target_year = start.year + years
    try:
        return start.replace(year=target_year)
    except ValueError:
        return date(target_year, 2, 28)


@dataclass(frozen=True, slots=True)
class SolEvaluation:
    """Result of Pennsylvania 42 Pa.C.S. § 5525(a) statute-of-limitations calculation."""

    base_date: date
    effective_start_date: date
    tolling_days_applied: int
    revived: bool
    sol_deadline: date
    expired: bool
    as_of_date: date

    def to_dict(self) -> dict[str, Any]:
        return {
            "base_date": self.base_date.isoformat(),
            "effective_start_date": self.effective_start_date.isoformat(),
            "tolling_days_applied": self.tolling_days_applied,
            "revived": self.revived,
            "sol_deadline": self.sol_deadline.isoformat(),
            "expired": self.expired,
            "as_of_date": self.as_of_date.isoformat(),
        }


def evaluate_pa_sol(
    sol: SolProfile,
    fallback_date: date,
    *,
    as_of_date: date | None = None,
) -> SolEvaluation:
    """Evaluate 4-year PA contract SOL with tolling and revival adjustments.

    Revival events (e.g. written acknowledgment or partial payment) occurring on
    or before ``as_of_date`` reset the 4-year clock from the latest revival date;
    only tolling events on or after the active clock start extend the deadline.
    """
    check_date = as_of_date or date.today()
    base_date = sol.accrual_date or sol.breach_date or sol.contract_date or fallback_date

    valid_revivals = [ev.date for ev in sol.revival_events if ev.date <= check_date]
    if valid_revivals:
        effective_start = max(valid_revivals)
        revived = True
    else:
        effective_start = base_date
        revived = False

    tolling_days = sum(
        ev.days
        for ev in sol.tolling_events
        if effective_start <= ev.date <= check_date
    )

    deadline = _add_years_safe(effective_start, PA_CONTRACT_SOL_YEARS) + timedelta(
        days=tolling_days
    )
    return SolEvaluation(
        base_date=base_date,
        effective_start_date=effective_start,
        tolling_days_applied=tolling_days,
        revived=revived,
        sol_deadline=deadline,
        expired=check_date > deadline,
        as_of_date=check_date,
    )


@dataclass(frozen=True, slots=True)
class AuditFinding:
    rule_id: str
    severity: FindingSeverity
    statute: str
    summary: str
    template_code: NoticeTemplateCode

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "statute": self.statute,
            "summary": self.summary,
            "template_code": self.template_code.value,
        }


@dataclass(frozen=True, slots=True)
class AuditReport:
    claim_id: str
    audit_date: date
    collector_track: CollectorTrack
    sol: SolEvaluation
    findings: tuple[AuditFinding, ...]
    primary_finding: AuditFinding
    recommended_template: NoticeTemplateCode
    response_deadline: date

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "audit_date": self.audit_date.isoformat(),
            "collector_track": self.collector_track.value,
            "sol": self.sol.to_dict(),
            "findings": [f.to_dict() for f in self.findings],
            "primary_finding": self.primary_finding.to_dict(),
            "recommended_template": self.recommended_template.value,
            "response_deadline": self.response_deadline.isoformat(),
        }


if HAS_PYDANTIC:

    class ClaimsRegistrySchema(BaseModel):
        """Pydantic v2 schema bridging audit findings to downstream exports."""

        claim_id: str = Field(..., description="Immutable unique intake identifier")
        patient_pseudonym: str = Field(
            ..., description="Salted HMAC-SHA256 pseudonym token"
        )
        facility_name: str = Field(
            ..., description="Hospital, provider, or collection agency name"
        )
        collector_track: CollectorTrack = Field(
            ..., description="TRACK_A (3rd-Party) vs TRACK_B (1st-Party)"
        )
        template_code: NoticeTemplateCode = Field(
            ..., description="Assigned dispute notice code"
        )
        submission_date: date = Field(
            default_factory=date.today, description="Audit generation date"
        )
        status: ClaimStatus = Field(
            default=ClaimStatus.PENDING_DISPATCH,
            description="Filing lifecycle state",
        )
        certified_mail_no: str = Field(
            ..., description="Formatted USPS tracking placeholder"
        )
        response_deadline: date = Field(
            ..., description="Calculated statutory response deadline"
        )
        billed_amount: float = Field(..., ge=0.0, description="Total billed charge")
        allowed_amount: float = Field(
            ..., ge=0.0, description="Allowable cost-sharing amount"
        )
        primary_finding_rule: str = Field(
            ..., description="Highest-severity statutory violation flag"
        )
        content_url: str = Field(
            ..., description="Export path or URL to dispute notice package"
```

</details>

<details><summary>🔧 <b>shell</b>: <code>sed -n '1,260p' tests/test_sol_math.py</code> (exit 0)</summary>

```
"""Unit tests for Pennsylvania 42 Pa.C.S. § 5525(a) SOL math and deadline matrix."""

from __future__ import annotations

import unittest
from datetime import date

from src.or_engine import (
    NoticeTemplateCode,
    _add_years_safe,
    calculate_response_deadline,
    evaluate_pa_sol,
)
from src.schema import RevivalEvent, SolProfile, TollingEvent


class SolMathTests(unittest.TestCase):
    def test_unexpired_within_four_years(self) -> None:
        sol = SolProfile(accrual_date=date(2023, 3, 15))
        res = evaluate_pa_sol(sol, date(2023, 3, 1), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.sol_deadline, date(2027, 3, 15))
        self.assertFalse(res.expired)

    def test_expired_past_four_years(self) -> None:
        sol = SolProfile(accrual_date=date(2020, 2, 1))
        res = evaluate_pa_sol(sol, date(2020, 1, 15), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.sol_deadline, date(2024, 2, 1))
        self.assertTrue(res.expired)

    def test_leap_day_accrual_handling(self) -> None:
        # 2024 is a leap year, so 2020-02-29 + 4 years = 2024-02-29
        sol = SolProfile(accrual_date=date(2020, 2, 29))
        res = evaluate_pa_sol(sol, date(2020, 2, 29), as_of_date=date(2024, 2, 29))
        self.assertEqual(res.sol_deadline, date(2024, 2, 29))
        self.assertFalse(res.expired)
        res_after = evaluate_pa_sol(sol, date(2020, 2, 29), as_of_date=date(2024, 3, 1))
        self.assertTrue(res_after.expired)
        # Non-leap target year clamps Feb 29 -> Feb 28
        self.assertEqual(_add_years_safe(date(2020, 2, 29), 3), date(2023, 2, 28))

    def test_tolling_extension_preserves_timeliness(self) -> None:
        sol = SolProfile(
            accrual_date=date(2022, 1, 10),
            tolling_events=(TollingEvent(date=date(2023, 5, 1), days=400, reason="stay"),),
        )
        res = evaluate_pa_sol(sol, date(2022, 1, 10), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.tolling_days_applied, 400)
        self.assertEqual(res.sol_deadline, date(2027, 2, 14))
        self.assertFalse(res.expired)

    def test_tolling_extension_insufficient_still_expired(self) -> None:
        sol = SolProfile(
            accrual_date=date(2021, 1, 10),
            tolling_events=(TollingEvent(date=date(2022, 1, 10), days=30, reason="brief"),),
        )
        res = evaluate_pa_sol(sol, date(2021, 1, 10), as_of_date=date(2026, 12, 11))
        self.assertEqual(res.sol_deadline, date(2025, 2, 9))
        self.assertTrue(res.expired)

    def test_revival_event_resets_four_year_clock(self) -> None:
        sol = SolProfile(
            accrual_date=date(2019, 1, 1),
            tolling_events=(TollingEvent(date=date(2020, 6, 1), days=90, reason="prior"),),
            revival_events=(RevivalEvent(date=date(2024, 6, 1), reason="written_ack"),),
        )
        res = evaluate_pa_sol(sol, date(2019, 1, 1), as_of_date=date(2026, 12, 11))
        self.assertTrue(res.revived)
        self.assertEqual(res.effective_start_date, date(2024, 6, 1))
        self.assertEqual(res.tolling_days_applied, 0)
        self.assertEqual(res.sol_deadline, date(2028, 6, 1))
        self.assertFalse(res.expired)

    def test_statutory_deadline_matrix(self) -> None:
        base = date(2026, 12, 1)
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_A1, base),
            date(2026, 12, 31),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_A2, base),
            date(2026, 12, 31),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_B, base),
            date(2026, 12, 15),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_C, base),
            date(2026, 12, 31),
        )
        self.assertEqual(
            calculate_response_deadline(NoticeTemplateCode.TEMPLATE_D, base),
            date(2027, 3, 31),
        )


if __name__ == "__main__":
    unittest.main()
```

</details>

<!-- thought -->
**Breaking down the problem**

Okay, the user provided a lot of context, but the key points are clear. They mentioned that no `project_HANDOVER.json` payload was attached and gave a detailed operational blueprint. This includes schema gating, atomic staging, and a 3-layer test layout. They also referenced a JSON schema for `project_HANDOVER.json` and suggested a module layout. Plus, there's a description of a 3-layer test architecture for `test_advocacy_v1_letter_gen`. I’ll need to focus on these actionable parts to move forward.**Clarifying the task**

Okay, the user’s message is a bit tricky. It seems like they’re showing me a response or plan from someone else, but they might also want me to act on it. They mentioned a Termux staging script and verification commands, but the actual script wasn’t included. The last part asks for the contents of `project_HANDOVER.json` or function/class names from `advocacy_v1_letter_gen.py`. 

I think the best next step is to check the workspace and see what files are already there to understand what the user needs.**Exploring the repo**

Okay, the user asked about which module to implement first, but the message seems to be more of a blueprint. They might be expecting me to take action, though. To figure this out, I’ll start by exploring the repo. I’ll list the files and check for any relevant ones that might already exist. I’ll use a quick `ls` command to get a sense of the structure and make sure I’m being efficient. Let’s see what’s there and go from there.**Breaking down the problem**

Okay, the user provided a lot of context, but the key points are clear. They mentioned that no `project_HANDOVER.json` payload was attached and gave a detailed operational blueprint. This includes schema gating, atomic staging, and a 3-layer test layout. They also referenced a JSON schema for `project_HANDOVER.json` and suggested a module layout. Plus, there's a description of a 3-layer test architecture for `test_advocacy_v1_letter_gen`. I’ll need to focus on these actionable parts to move forward.**Clarifying the task**

Okay, the user’s message is a bit tricky. It seems like they’re showing me a response or plan from someone else, but they might also want me to act on it. They mentioned a Termux staging script and verification commands, but the actual script wasn’t included. The last part asks for the contents of `project_HANDOVER.json` or function/class names from `advocacy_v1_letter_gen.py`. 

I think the best next step is to check the workspace and see what files are already there to understand what the user needs.**Exploring the repo**

Okay, the user asked about which module to implement first, but the message seems to be more of a blueprint. They might be expecting me to take action, though. To figure this out, I’ll start by exploring the repo. I’ll list the files and check for any relevant ones that might already exist. I’ll use a quick `ls` command to get a sense of the structure and make sure I’m being efficient. Let’s see what’s there and go from there.
<!-- /thought -->

<!-- tool_call:46659fcc-cddd-4419-8452-a4cb6a65f7b9 -->

<!-- tool_call:28cef587-5a43-4ad3-a76b-a2ebf708c3c6 -->

<!-- thought -->
**Confirming project details**

I see the repo has files like `src/schema.py` and `src/audit_engine.py`, but wait, I don’t see `audit_engine.py` in the glob results—let me double-check that. There's also a `HANDOVER.json` at the root. The tests like `test_sol_math.py` and `test_schema.py` are there too. The user mentioned `advocacy_v1_letter_gen.py` and `test_advocacy_v1_letter_gen.py`, but those don’t exist yet. It seems like they want me to align with a handover contract, but they also asked for the contents of `HANDOVER.json`. Should I ask them for it or check the existing file?**Reviewing project files**

Okay, there’s a `HANDOVER.json` at the root, which might be the file the user is referring to. I’ll check that, but there could also be a `project_HANDOVER.json`. I should read `HANDOVER.json` and key source files like `src/schema.py`, `src/or_engine.py`, `src/claims_registry_exporter.py`, and the test files `tests/test_sol_math.py` and `tests/test_schema.py`. I’ll also look for `audit_engine.py` and `advocacy_v1_letter_gen.py`, and maybe `scripts/keystone_gate.py` too. I’ll read them all in parallel to get a good overview.**Confirming project details**

I see the repo has files like `src/schema.py` and `src/audit_engine.py`, but wait, I don’t see `audit_engine.py` in the glob results—let me double-check that. There's also a `HANDOVER.json` at the root. The tests like `test_sol_math.py` and `test_schema.py` are there too. The user mentioned `advocacy_v1_letter_gen.py` and `test_advocacy_v1_letter_gen.py`, but those don’t exist yet. It seems like they want me to align with a handover contract, but they also asked for the contents of `HANDOVER.json`. Should I ask them for it or check the existing file?**Reviewing project files**

Okay, there’s a `HANDOVER.json` at the root, which might be the file the user is referring to. I’ll check that, but there could also be a `project_HANDOVER.json`. I should read `HANDOVER.json` and key source files like `src/schema.py`, `src/or_engine.py`, `src/claims_registry_exporter.py`, and the test files `tests/test_sol_math.py` and `tests/test_schema.py`. I’ll also look for `audit_engine.py` and `advocacy_v1_letter_gen.py`, and maybe `scripts/keystone_gate.py` too. I’ll read them all in parallel to get a good overview.
<!-- /thought -->

<!-- tool_call:f8f0a7ff-8ad0-465c-979e-aac29d464809 -->

<!-- tool_call:15fe84e6-14c6-4de5-8f4c-0bcc0f5e15aa -->

<!-- tool_call:122b7bcc-9b68-4159-a7b9-69f974e74cbd -->

<!-- tool_call:5c89a3d3-1eaa-4981-82b5-168468809b04 -->

<!-- error -->
{"title":"OpenCode error","userMessage":"Step interrupted","shortError":"Step interrupted","fullError":""}
<!-- /error -->

---

### 👤 User

Missing project_HANDOVER.json & Handover Contract
No project_HANDOVER.json file payload or advocacy_v1_letter_gen.py source file was attached in the prompt, and this environment cannot inspect your local Termux filesystem directly. To keep handover state deterministic and prevent unverified assumptions from entering source modules or test suites:
 * Explicitly mark unknowns: Record any unverified field, commit SHA, or pending port target with "unverified": true rather than guessing values.
 * Separate implemented vs. target capabilities: Distinguish modules already tested in the current branch from pending ports (such as advocacy_v1_letter_gen.py, src/intake.py, or src/response_generator.py).
 * Validate schema before staging: Confirm project_HANDOVER.json parses cleanly as UTF-8 JSON and contains required top-level metadata (project, branch, baseline_date, modules, verification_gates, unverified) before writing downstream code.
Handover Schema Template (project_HANDOVER.json)
{
  "schema_version": "1.0",
  "project": "keystone_health",
  "repository": "bilbywilby/Pennsylvania_Health_Insurance_2026",
  "branch": "main",
  "baseline_commit": "UNVERIFIED",
  "baseline_date": "2026-12-13",
  "disclaimer": "Forensic auditing and workflow automation aid only; does not constitute legal advice.",
  "modules": {
    "advocacy_v1_letter_gen": {
      "path": "src/advocacy_v1_letter_gen.py",
      "test_path": "tests/test_advocacy_v1_letter_gen.py",
      "status": "planned",
      "unverified": true
    }
  },
  "verification_gates": [
    "python3 -m py_compile",
    "pytest -q tests",
    "manifest-check"
  ],
  "unverified": [
    "Exact contents of incoming project_HANDOVER.json",
    "Existing advocacy_v1_letter_gen.py implementation signature"
  ]
}

Module Architecture (advocacy_v1_letter_gen.py)
Because advocacy_v1_letter_gen.py was not provided in the prompt, the blueprint below establishes a clean, deterministic, zero-external-dependency Python stdlib structure suitable for advocacy letter generation from structured audit findings while isolating PII scrubbing, statutory citations, and formatting:
| Component | Responsibility | Input / Output Contract | Determinism & Safety Rules |
|---|---|---|---|
| LetterContext (dataclass) | Holds normalized claim, provider, statutory basis, and audit summary fields | Validates required non-empty strings, dates, and Decimal amounts | Rejects negative or malformed amounts; normalizes whitespace |
| AdvocacyLetterError (exception) | Raised on missing required context, invalid dates, or unsupported letter modes | Subclasses ValueError with structured context | Never leaks raw unredacted PII in error messages |
| render_advocacy_letter(ctx, *, sanitizer=None) | Formats structured sections (header metadata, statutory basis, itemized discrepancy, requested remedy, non-legal-advice notice) | Accepts LetterContext and optional sanitizer callable/object; returns str | Produces byte-identical output for identical inputs; omits wall-clock timestamps unless explicitly passed |
| build_letter_payload(ctx, *, sanitizer=None) | Produces a machine-readable summary dictionary alongside or prior to rendering | Returns dict[str, Any] with normalized ISO dates and stringified Decimal figures | Uses Decimal string formatting (f"{val:.2f}") rather than float arithmetic |
Reference Module Skeleton
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable


class AdvocacyLetterError(ValueError):
    """Raised when advocacy letter inputs fail validation."""


def _to_decimal(value: Decimal | int | float | str, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise AdvocacyLetterError(f"Invalid boolean for {field_name}")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise AdvocacyLetterError(f"Invalid decimal for {field_name}") from exc
    if not dec.is_finite() or dec < Decimal("0.00"):
        raise AdvocacyLetterError(f"Out-of-range decimal for {field_name}")
    return dec.quantize(Decimal("0.01"))


@dataclass(frozen=True)
class LetterContext:
    case_id: str
    recipient_name: str
    date_of_service: date
    billed_amount: Decimal
    allowed_or_paid_amount: Decimal
    statute_citations: tuple[str, ...] = field(default_factory=tuple)
    summary_notes: str = ""

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise AdvocacyLetterError("case_id is required")
        if not self.recipient_name.strip():
            raise AdvocacyLetterError("recipient_name is required")
        billed = _to_decimal(self.billed_amount, "billed_amount")
        paid = _to_decimal(self.allowed_or_paid_amount, "allowed_or_paid_amount")
        object.__setattr__(self, "billed_amount", billed)
        object.__setattr__(self, "allowed_or_paid_amount", paid)

    @property
    def variance_amount(self) -> Decimal:
        return (self.billed_amount - self.allowed_or_paid_amount).quantize(Decimal("0.01"))


def render_advocacy_letter(
    ctx: LetterContext,
    *,
    redact: Callable[[str], str] | None = None,
) -> str:
    scrub = redact if redact is not None else (lambda text: text)
    recipient = scrub(ctx.recipient_name.strip())
    notes = scrub(ctx.summary_notes.strip()) if ctx.summary_notes else "None provided."
    citations = ", ".join(ctx.statute_citations) if ctx.statute_citations else "Unspecified"

    lines = [
        f"Case Reference: {ctx.case_id.strip()}",
        f"To: {recipient}",
        f"Date of Service: {ctx.date_of_service.isoformat()}",
        f"Billed Amount: ${ctx.billed_amount:.2f}",
        f"Allowed/Paid Amount: ${ctx.allowed_or_paid_amount:.2f}",
        f"Calculated Variance: ${ctx.variance_amount:.2f}",
        f"Statutory Citations: {citations}",
        f"Summary: {notes}",
        "Note: Informational audit summary only; not legal advice.",
    ]
    return "\n".join(lines) + "\n"

3-Layer Test Architecture (tests/test_advocacy_v1_letter_gen.py)
Organize tests/test_advocacy_v1_letter_gen.py into three distinct layers so fast unit invariants, multi-component integration flows, and contract/regression guards stay modular and easy to diagnose:
 * Layer 1 — Unit & Validation Tests (TestLetterContextUnit):
   * Verifies Decimal rounding (ROUND_HALF_UP / two-decimal quantization), variance_amount calculation, and ISO date formatting.
   * Tests boundary rejections: empty case_id or recipient_name, negative amounts, NaN/Inf strings, and boolean values passed as numeric amounts.
 * Layer 2 — Integration & Redaction Pipeline Tests (TestAdvocacyLetterIntegration):
   * Exercises render_advocacy_letter end-to-end with a deterministic redaction callback or PiiSanitizer adapter.
   * Confirms sensitive identifiers (names, account/member tokens, or raw notes) are transformed consistently without altering monetary totals or statutory citations.
 * Layer 3 — Contract, Determinism & Regression Tests (TestAdvocacyLetterContract):
   * Asserts byte-for-byte determinism across repeated invocations with identical inputs (no hidden wall-clock timestamps or random IDs).
   * Verifies required structural sections, explicit statutory citation formatting, and safe error messages that do not echo sensitive input strings.
Reference 3-Layer pytest Suite
from datetime import date
from decimal import Decimal
import pytest

from advocacy_v1_letter_gen import (
    AdvocacyLetterError,
    LetterContext,
    render_advocacy_letter,
)


class TestLetterContextUnit:
    def test_quantizes_amounts_and_computes_variance(self) -> None:
        ctx = LetterContext(
            case_id="CASE-2026-001",
            recipient_name="Claims Review Unit",
            date_of_service=date(2026, 3, 15),
            billed_amount=Decimal("1250.5"),
            allowed_or_paid_amount=Decimal("425.25"),
            statute_citations=("45 CFR 149",),
        )
        assert ctx.billed_amount == Decimal("1250.50")
        assert ctx.allowed_or_paid_amount == Decimal("425.25")
        assert ctx.variance_amount == Decimal("825.25")

    @pytest.mark.parametrize(
        "bad_case_id,bad_recipient,bad_billed",
        [
            ("", "Reviewer", Decimal("100.00")),
            ("CASE-1", "   ", Decimal("100.00")),
            ("CASE-1", "Reviewer", Decimal("-1.00")),
        ],
    )
    def test_rejects_invalid_context_fields(
        self,
        bad_case_id: str,
        bad_recipient: str,
        bad_billed: Decimal,
    ) -> None:
        with pytest.raises(AdvocacyLetterError):
            LetterContext(
                case_id=bad_case_id,
                recipient_name=bad_recipient,
                date_of_service=date(2026, 1, 10),
                billed_amount=bad_billed,
                allowed_or_paid_amount=Decimal("0.00"),
            )


class TestAdvocacyLetterIntegration:
    def test_redacts_sensitive_fields_while_preserving_ledger_math(self) -> None:
        ctx = LetterContext(
            case_id="CASE-2026-002",
            recipient_name="Jane Doe - Member ID 998877",
            date_of_service=date(2026, 5, 1),
            billed_amount=Decimal("900.00"),
            allowed_or_paid_amount=Decimal("300.00"),
            statute_citations=("42 U.S.C. 300gg-111",),
            summary_notes="Disputed out-of-network facility charge",
        )
        rendered = render_advocacy_letter(
            ctx,
            redact=lambda s: "[REDACTED]" if "Jane Doe" in s or "998877" in s else s,
        )
        assert "[REDACTED]" in rendered
        assert "Jane Doe" not in rendered
        assert "998877" not in rendered
        assert "Calculated Variance: $600.00" in rendered


class TestAdvocacyLetterContract:
    def test_output_is_deterministic_and_includes_required_sections(self) -> None:
        ctx = LetterContext(
            case_id="CASE-2026-003",
            recipient_name="Billing Compliance",
            date_of_service=date(2026, 6, 12),
            billed_amount=Decimal("500.00"),
            allowed_or_paid_amount=Decimal("200.00"),
            statute_citations=("42 Pa.C.S. 5525(a)",),
        )
        first = render_advocacy_letter(ctx)
        second = render_advocacy_letter(ctx)
        assert first == second
        assert "Case Reference: CASE-2026-003" in first
        assert "Statutory Citations: 42 Pa.C.S. 5525(a)" in first

Termux Atomic Staging & Verification Workflow
In Termux ($PREFIX / ${TMPDIR:-$PREFIX/tmp}), stage files with restrictive POSIX permissions (umask 077, 0700 directories, 0600 files) and atomic temp-file writes (tempfile.mkstemp + flush + os.fsync + os.chmod + os.replace), then run syntax, AST stdlib purity, pytest, and manifest checks before committing.
1. Stage Modules & Tests Atomically via Single-Quoted Heredoc
set -euo pipefail
umask 077

SCRATCH_ROOT="${TMPDIR:-$PREFIX/tmp}"
mkdir -p "$SCRATCH_ROOT" src tests

python3 - << 'PYEOF'
import os
import tempfile
from pathlib import Path

FILES = {
    Path("src/advocacy_v1_letter_gen.py"): '''from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Callable


class AdvocacyLetterError(ValueError):
    """Raised when advocacy letter inputs fail validation."""


def _to_decimal(value: Decimal | int | float | str, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise AdvocacyLetterError(f"Invalid boolean for {field_name}")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise AdvocacyLetterError(f"Invalid decimal for {field_name}") from exc
    if not dec.is_finite() or dec < Decimal("0.00"):
        raise AdvocacyLetterError(f"Out-of-range decimal for {field_name}")
    return dec.quantize(Decimal("0.01"))


@dataclass(frozen=True)
class LetterContext:
    case_id: str
    recipient_name: str
    date_of_service: date
    billed_amount: Decimal
    allowed_or_paid_amount: Decimal
    statute_citations: tuple[str, ...] = field(default_factory=tuple)
    summary_notes: str = ""

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise AdvocacyLetterError("case_id is required")
        if not self.recipient_name.strip():
            raise AdvocacyLetterError("recipient_name is required")
        billed = _to_decimal(self.billed_amount, "billed_amount")
        paid = _to_decimal(self.allowed_or_paid_amount, "allowed_or_paid_amount")
        object.__setattr__(self, "billed_amount", billed)
        object.__setattr__(self, "allowed_or_paid_amount", paid)

    @property
    def variance_amount(self) -> Decimal:
        return (self.billed_amount - self.allowed_or_paid_amount).quantize(Decimal("0.01"))


def render_advocacy_letter(
    ctx: LetterContext,
    *,
    redact: Callable[[str], str] | None = None,
) -> str:
    scrub = redact if redact is not None else (lambda text: text)
    recipient = scrub(ctx.recipient_name.strip())
    notes = scrub(ctx.summary_notes.strip()) if ctx.summary_notes else "None provided."
    citations = ", ".join(ctx.statute_citations) if ctx.statute_citations else "Unspecified"

    lines = [
        f"Case Reference: {ctx.case_id.strip()}",
        f"To: {recipient}",
        f"Date of Service: {ctx.date_of_service.isoformat()}",
        f"Billed Amount: ${ctx.billed_amount:.2f}",
        f"Allowed/Paid Amount: ${ctx.allowed_or_paid_amount:.2f}",
        f"Calculated Variance: ${ctx.variance_amount:.2f}",
        f"Statutory Citations: {citations}",
        f"Summary: {notes}",
        "Note: Informational audit summary only; not legal advice.",
    ]
    return "\\n".join(lines) + "\\n"
''',
    Path("tests/test_advocacy_v1_letter_gen.py"): '''from datetime import date
from decimal import Decimal
import pytest

from advocacy_v1_letter_gen import (
    AdvocacyLetterError,
    LetterContext,
    render_advocacy_letter,
)


class TestLetterContextUnit:
    def test_quantizes_amounts_and_computes_variance(self) -> None:
        ctx = LetterContext(
            case_id="CASE-2026-001",
            recipient_name="Claims Review Unit",
            date_of_service=date(2026, 3, 15),
            billed_amount=Decimal("1250.5"),
            allowed_or_paid_amount=Decimal("425.25"),
            statute_citations=("45 CFR 149",),
        )
        assert ctx.billed_amount == Decimal("1250.50")
        assert ctx.allowed_or_paid_amount == Decimal("425.25")
        assert ctx.variance_amount == Decimal("825.25")

    @pytest.mark.parametrize(
        "bad_case_id,bad_recipient,bad_billed",
        [
            ("", "Reviewer", Decimal("100.00")),
            ("CASE-1", "   ", Decimal("100.00")),
            ("CASE-1", "Reviewer", Decimal("-1.00")),
        ],
    )
    def test_rejects_invalid_context_fields(
        self,
        bad_case_id: str,
        bad_recipient: str,
        bad_billed: Decimal,
    ) -> None:
        with pytest.raises(AdvocacyLetterError):
            LetterContext(
                case_id=bad_case_id,
                recipient_name=bad_recipient,
                date_of_service=date(2026, 1, 10),
                billed_amount=bad_billed,
                allowed_or_paid_amount=Decimal("0.00"),
            )


class TestAdvocacyLetterIntegration:
    def test_redacts_sensitive_fields_while_preserving_ledger_math(self) -> None:
        ctx = LetterContext(
            case_id="CASE-2026-002",
            recipient_name="Jane Doe - Member ID 998877",
            date_of_service=date(2026, 5, 1),
            billed_amount=Decimal("900.00"),
            allowed_or_paid_amount=Decimal("300.00"),
            statute_citations=("42 U.S.C. 300gg-111",),
            summary_notes="Disputed out-of-network facility charge",
        )
        rendered = render_advocacy_letter(
            ctx,
            redact=lambda s: "[REDACTED]" if "Jane Doe" in s or "998877" in s else s,
        )
        assert "[REDACTED]" in rendered
        assert "Jane Doe" not in rendered
        assert "998877" not in rendered
        assert "Calculated Variance: $600.00" in rendered


class TestAdvocacyLetterContract:
    def test_output_is_deterministic_and_includes_required_sections(self) -> None:
        ctx = LetterContext(
            case_id="CASE-2026-003",
            recipient_name="Billing Compliance",
            date_of_service=date(2026, 6, 12),
            billed_amount=Decimal("500.00"),
            allowed_or_paid_amount=Decimal("200.00"),
            statute_citations=("42 Pa.C.S. 5525(a)",),
        )
        first = render_advocacy_letter(ctx)
        second = render_advocacy_letter(ctx)
        assert first == second
        assert "Case Reference: CASE-2026-003" in first
        assert "Statutory Citations: 42 Pa.C.S. 5525(a)" in first
''',
}

for dest, content in FILES.items():
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(dest.parent, 0o700)
    fd, tmp_path = tempfile.mkstemp(prefix=".stage_", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, dest)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise
PYEOF

2. Run Verification Gates (Compile, AST Stdlib Check, Pytest, Manifest)
set -euo pipefail

python3 -m py_compile src/advocacy_v1_letter_gen.py tests/test_advocacy_v1_letter_gen.py

python3 - << 'PYEOF'
import ast
import sys
from pathlib import Path

stdlib_names = set(sys.stdlib_module_names)
target = Path("src/advocacy_v1_letter_gen.py")
tree = ast.parse(target.read_text(encoding="utf-8"), filename=str(target))
imported = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        for alias in node.names:
            imported.add(alias.name.split(".")[0])
    elif isinstance(node, ast.ImportFrom) and node.module:
        imported.add(node.module.split(".")[0])

non_stdlib = sorted(mod for mod in imported if mod not in stdlib_names)
assert not non_stdlib, f"Non-stdlib imports detected: {non_stdlib}"
print("AST stdlib purity check passed:", sorted(imported))
PYEOF

PYTHONPATH=src pytest -q tests/test_advocacy_v1_letter_gen.py
git status --short --branch

---

### 🤖 Assistant

<!-- error -->
{"title":"Provider error","userMessage":"Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models.","shortError":"Free usage limit reached. Connect a provider or subscribe to OpenCode Go to keep going, or switch models.","fullError":""}
<!-- /error -->

---

