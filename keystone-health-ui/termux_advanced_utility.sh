#!/bin/bash
# Termux System Utility Advanced Framework
# Version: 2.3-repo-audit
# Date: December 2026

set -euo pipefail
umask 077

# --- Global Configuration & Defaults ---
LOG_DIR="${HOME}/.logs/termux-utility"
PLUGIN_DIR="${HOME}/.local/share/termux-utility/plugins"
CONFIG_FILE="${HOME}/.config/termux-utility/config.json"
NON_INTERACTIVE=0
CLI_SUBCOMMAND=""
CLI_PLUGIN_NAME=""
OVERRIDE_PKG_CMD=""
OVERRIDE_MAX_RETRIES=""
OVERRIDE_RETRY_DELAY=""

DEFAULT_CONFIG='{
  "projects_dir": "'"${HOME}"'/projects",
  "pkg_cmd": "pkg",
  "log_level": "info",
  "max_retries": 3,
  "retry_delay": 3
}'

# --- Safe Directory & Atomic File Helpers ---

ensure_private_dir() {
    local dir_path="$1"
    if [[ -L "$dir_path" ]]; then
        echo "Refusing symlink directory: $dir_path" >&2
        return 1
    fi
    if [[ ! -d "$dir_path" ]]; then
        mkdir -p "$dir_path"
    fi
    chmod 0700 "$dir_path" 2>/dev/null || true
}

_staging_dir() {
    local target_dir="$1"
    if [[ -d "$target_dir" && -w "$target_dir" ]]; then
        printf '%s\n' "$target_dir"
    elif [[ -n "${TMPDIR:-}" && -d "${TMPDIR}" ]]; then
        printf '%s\n' "${TMPDIR}"
    elif [[ -n "${PREFIX:-}" && -d "${PREFIX}/tmp" ]]; then
        printf '%s\n' "${PREFIX}/tmp"
    else
        printf '%s\n' "/tmp"
    fi
}

# atomic_write_stdin <dest_file> [mode]
atomic_write_stdin() {
    local dest="$1"
    local mode="${2:-0600}"
    local dest_dir stage_dir tmp_file

    if [[ -z "$dest" || -L "$dest" ]]; then
        echo "Invalid or symlink destination: ${dest:-<empty>}" >&2
        return 1
    fi

    dest_dir="$(dirname "$dest")"
    ensure_private_dir "$dest_dir"
    stage_dir="$(_staging_dir "$dest_dir")"
    tmp_file="$(mktemp "${stage_dir}/.tmp.XXXXXX")"

    if ! cat > "$tmp_file"; then
        rm -f "$tmp_file"
        return 1
    fi
    chmod "$mode" "$tmp_file"

    if [[ "$(dirname "$tmp_file")" == "$dest_dir" ]]; then
        mv -f "$tmp_file" "$dest"
    else
        cp -f "$tmp_file" "$dest"
        chmod "$mode" "$dest"
        rm -f "$tmp_file"
    fi
}

# atomic_write_file <src_file> <dest_file> [mode]
atomic_write_file() {
    local src="$1"
    local dest="$2"
    local mode="${3:-0600}"
    local dest_dir stage_dir tmp_file

    if [[ ! -f "$src" || -z "$dest" || -L "$dest" ]]; then
        echo "Invalid source or symlink destination: $src -> ${dest:-<empty>}" >&2
        return 1
    fi

    dest_dir="$(dirname "$dest")"
    ensure_private_dir "$dest_dir"
    stage_dir="$(_staging_dir "$dest_dir")"
    tmp_file="$(mktemp "${stage_dir}/.tmp.XXXXXX")"

    if ! cp -f "$src" "$tmp_file"; then
        rm -f "$tmp_file"
        return 1
    fi
    chmod "$mode" "$tmp_file"

    if [[ "$(dirname "$tmp_file")" == "$dest_dir" ]]; then
        mv -f "$tmp_file" "$dest"
    else
        cp -f "$tmp_file" "$dest"
        chmod "$mode" "$dest"
        rm -f "$tmp_file"
    fi
}

# --- Utility Helpers ---

cprint() {
    local msg="$1"
    local color_code="${2:-0}"

    if [[ "${NON_INTERACTIVE:-0}" -eq 1 && "${CLI_SUBCOMMAND:-}" == "config" ]]; then
        if [[ -n "${LOG_FILE:-}" && ! -L "${LOG_FILE}" ]]; then
            printf '%s [INFO] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$msg" >> "${LOG_FILE}"
            chmod 0600 "${LOG_FILE}" 2>/dev/null || true
        fi
        return 0
    fi

    echo -e "\e[${color_code}m${msg}\e[0m" >&1

    if [[ -n "${LOG_FILE:-}" && ! -L "${LOG_FILE}" ]]; then
        printf '%s [INFO] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$msg" >> "${LOG_FILE}"
        chmod 0600 "${LOG_FILE}" 2>/dev/null || true
    fi
}

pkg_install() {
    local pkg_name="${1:-}"
    if [[ -z "$pkg_name" ]]; then
        cprint "   -> pkg_install requires a non-empty package name." "31"
        return 1
    fi

    local attempt=1
    while [ "$attempt" -le "$MAX_RETRIES" ]; do
        cprint "   -> Installing $pkg_name (Attempt $attempt/$MAX_RETRIES)..."
        if "${PKG_CMD}" install -y "$pkg_name"; then
            cprint "   -> $pkg_name successfully installed." "32"
            return 0
        else
            cprint "   -> Installation of $pkg_name failed. Retrying in $RETRY_DELAY seconds..." "33"
            sleep "$RETRY_DELAY"
            attempt=$((attempt + 1))
        fi
    done
    cprint "   -> Failed to install $pkg_name after $MAX_RETRIES attempts." "31"
    return 1
}

pkg_upgrade_system() {
    local attempt=1
    cprint "\n--- Running explicit system update & upgrade (${PKG_CMD} update -y && ${PKG_CMD} upgrade -y) ---" "36"
    while [ "$attempt" -le "$MAX_RETRIES" ]; do
        cprint "   -> Updating & upgrading packages (Attempt $attempt/$MAX_RETRIES)..."
        if "${PKG_CMD}" update -y && "${PKG_CMD}" upgrade -y; then
            cprint "   -> Package lists updated and packages upgraded." "32"
            return 0
        else
            cprint "   -> Update/upgrade failed. Retrying in $RETRY_DELAY seconds..." "33"
            sleep "$RETRY_DELAY"
            attempt=$((attempt + 1))
        fi
    done
    cprint "   -> Failed to update/upgrade system after $MAX_RETRIES attempts." "31"
    return 1
}

# --- Logging & Initialization Helpers ---

setup_logging() {
    ensure_private_dir "${LOG_DIR}"
    ls -1t "${LOG_DIR}"/*.log 2>/dev/null | awk 'NR>7' | xargs -r rm -f --
    LOG_FILE="${LOG_DIR}/termux_util_$(date +%Y%m%d_%H%M%S).log"
    if [[ -L "${LOG_FILE}" ]]; then
        echo "Refusing symlink log file: ${LOG_FILE}" >&2
        return 1
    fi
    : > "${LOG_FILE}"
    chmod 0600 "${LOG_FILE}"
    exec 3>&1
    exec > >(tee -a "${LOG_FILE}") 2>&1
    chmod 0600 "${LOG_FILE}" 2>/dev/null || true

    cprint "Log: ${LOG_FILE}"
}

check_dependencies() {
    local need=(jq rsync)
    cprint "Checking dependencies..."
    for pkg in "${need[@]}"; do
        if ! command -v "$pkg" &>/dev/null; then
            cprint " - $pkg missing; attempting to install..."
            if ! pkg_install "$pkg"; then
                cprint " ❌ Failed to install $pkg. Some features may be limited." "31"
            fi
        else
            cprint " - $pkg OK" "32"
        fi
    done
    ensure_private_dir "${PLUGIN_DIR}"
    ensure_private_dir "$(dirname "${CONFIG_FILE}")"
}

# --- Configuration Management ---

create_default_config() {
    if [[ ! -f "${CONFIG_FILE}" ]]; then
        printf '%s\n' "${DEFAULT_CONFIG}" | atomic_write_stdin "${CONFIG_FILE}" "0600"
        cprint "Default configuration created at ${CONFIG_FILE} (mode 0600)"
    else
        chmod 0600 "${CONFIG_FILE}" 2>/dev/null || true
    fi
}

load_config() {
    create_default_config
    if command -v jq &>/dev/null; then
        CONFIG="$(jq -c '.' "${CONFIG_FILE}")"
        PROJECTS_DIR="$(jq -r '.projects_dir // empty' "${CONFIG_FILE}")"
        PKG_CMD="$(jq -r '.pkg_cmd // "pkg"' "${CONFIG_FILE}")"
        MAX_RETRIES="$(jq -r '.max_retries // 3' "${CONFIG_FILE}")"
        RETRY_DELAY="$(jq -r '.retry_delay // 3' "${CONFIG_FILE}")"
    else
        cprint "jq not available; loading minimal defaults." "33"
        CONFIG="${DEFAULT_CONFIG}"
        PROJECTS_DIR="${HOME}/projects"
        PKG_CMD="pkg"
        MAX_RETRIES=3
        RETRY_DELAY=3
    fi

    if [[ -n "${OVERRIDE_PKG_CMD}" ]]; then
        PKG_CMD="${OVERRIDE_PKG_CMD}"
    fi
    if [[ -n "${OVERRIDE_MAX_RETRIES}" ]]; then
        MAX_RETRIES="${OVERRIDE_MAX_RETRIES}"
    fi
    if [[ -n "${OVERRIDE_RETRY_DELAY}" ]]; then
        RETRY_DELAY="${OVERRIDE_RETRY_DELAY}"
    fi

    export PROJECTS_DIR PKG_CMD MAX_RETRIES RETRY_DELAY
}

# --- Plugin Loader ---

load_plugins() {
    cprint "Loading plugins from ${PLUGIN_DIR}..."
    if [[ -d "${PLUGIN_DIR}" ]]; then
        ensure_private_dir "${PLUGIN_DIR}"
        for f in "${PLUGIN_DIR}"/*.sh; do
            [[ -f "$f" && ! -L "$f" ]] || continue
            chmod 0700 "$f" 2>/dev/null || true
            # shellcheck source=/dev/null
            source "$f"
            cprint " - loaded $(basename "$f")" "36"
        done
    else
        cprint "Plugin directory not found; creating ${PLUGIN_DIR}"
        ensure_private_dir "${PLUGIN_DIR}"
    fi
}

# --- Plugin Executor ---

execute_plugin() {
    local plugin_name="${1:-}"
    local run_func="run_${plugin_name}"

    if [[ -z "$plugin_name" ]]; then
        cprint "❌ Plugin name is required." "31"
        return 2
    fi

    cprint "\n--- Executing Plugin: ${plugin_name} ---"
    if declare -f "$run_func" > /dev/null; then
        if declare -f "${run_func}_meta" > /dev/null; then
            cprint "Plugin Metadata: $(${run_func}_meta)"
        fi
        "$run_func"
        cprint "--- Plugin Execution Complete ---" "32"
    else
        cprint "❌ Plugin function '${run_func}' not found. Check name and file." "31"
        cprint "Available functions:"
        declare -F | grep 'run_' | sed 's/declare -f run_//' || true
        return 1
    fi
}

# --- Repository Audit Subcommand ---

_repo_audit_json_escape() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\"/\\\"}"
    s="${s//$'\n'/\\n}"
    s="${s//$'\r'/\\r}"
    s="${s//$'\t'/\\t}"
    printf '%s' "$s"
}

run_repo_audit_subcommand() {
    local base_dir="${REPO_AUDIT_DIR:-${PROJECTS_DIR:-${HOME}/projects}}"
    local report_path="${REPO_AUDIT_REPORT:-${LOG_DIR}/repo_audit_latest.json}"
    local max_bytes="${REPO_AUDIT_MAX_BYTES:-10485760}"
    local failures=0

    export NON_INTERACTIVE=1 REPO_AUDIT_DIR="$base_dir" REPO_AUDIT_REPORT="$report_path"

    if [[ -L "$base_dir" || ! -d "$base_dir" ]]; then
        cprint "❌ Audit target directory missing or is a symlink: $base_dir" "31"
        return 1
    fi

    ensure_private_dir "$(dirname "$report_path")"
    cprint "\n--- Repository Audit ($base_dir) ---" "36"

    if declare -f run_repo_audit >/dev/null; then
        cprint "Delegating to loaded repo_audit plugin..." "36"
        if ! run_repo_audit; then
            cprint "❌ repo_audit plugin reported an execution failure." "31"
            return 1
        fi
    fi

    local json_items=""
    local repo_dir
    for repo_dir in "${base_dir}"/*; do
        [[ -e "$repo_dir" ]] || continue
        local repo_name
        repo_name="$(basename "$repo_dir")"

        if [[ -L "$repo_dir" || ! -d "$repo_dir" ]]; then
            cprint "  ⚠️ Skipping invalid or symlink entry: $repo_dir" "33"
            continue
        fi

        if [[ ! -d "${repo_dir}/.git" ]]; then
            cprint "  • $repo_name: not a git repository (skipped)" "37"
            continue
        fi

        local branch dirty_count large_files manifest_status repo_failed=0
        branch="$(git -C "$repo_dir" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "detached")"
        dirty_count="$(git -C "$repo_dir" status --porcelain 2>/dev/null | wc -l | tr -d '[:space:]')"
        large_files=0

        while IFS= read -r -d '' f; do
            local full_path="${repo_dir}/${f}"
            if [[ -f "$full_path" && ! -L "$full_path" ]]; then
                local sz
                sz="$(wc -c <"$full_path" 2>/dev/null || echo 0)"
                if [[ "$sz" -gt "$max_bytes" ]]; then
                    large_files=$((large_files + 1))
                fi
            fi
        done < <(git -C "$repo_dir" ls-files -z 2>/dev/null || true)

        if [[ -L "${repo_dir}/MANIFEST.sha256" ]]; then
            manifest_status="symlink"
            repo_failed=1
        elif [[ -f "${repo_dir}/MANIFEST.sha256" ]]; then
            if command -v sha256sum >/dev/null 2>&1; then
                if (cd "$repo_dir" && sha256sum -c MANIFEST.sha256 --status >/dev/null 2>&1); then
                    manifest_status="ok"
                else
                    manifest_status="mismatch"
                    repo_failed=1
                fi
            else
                manifest_status="no_sha256sum"
                repo_failed=1
            fi
        else
            manifest_status="absent"
        fi

        if [[ "${dirty_count:-0}" -gt 0 ]]; then
            repo_failed=1
        fi

        if [[ "$repo_failed" -eq 1 ]]; then
            failures=$((failures + 1))
            cprint "  ❌ $repo_name [branch=$branch dirty=${dirty_count:-0} large=$large_files manifest=$manifest_status]" "31"
        else
            cprint "  ✅ $repo_name [branch=$branch dirty=${dirty_count:-0} large=$large_files manifest=$manifest_status]" "32"
        fi

        local item
        item="$(printf '{"name":"%s","branch":"%s","dirty":%s,"large_files":%s,"manifest":"%s","failed":%s}' \
            "$(_repo_audit_json_escape "$repo_name")" \
            "$(_repo_audit_json_escape "$branch")" \
            "${dirty_count:-0}" \
            "${large_files:-0}" \
            "$(_repo_audit_json_escape "$manifest_status")" \
            "$([[ "$repo_failed" -eq 1 ]] && printf 'true' || printf 'false')")"

        if [[ -n "$json_items" ]]; then
            json_items="${json_items},${item}"
        else
            json_items="$item"
        fi
    done

    local payload
    payload="$(printf '{"audited_at":"%s","base_dir":"%s","failures":%s,"repos":[%s]}\n' \
        "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" \
        "$(_repo_audit_json_escape "$base_dir")" \
        "$failures" \
        "$json_items")"

    printf '%s' "$payload" | atomic_write_stdin "$report_path" "0600"
    cprint "Audit report written to ${report_path} (mode 0600)" "36"

    if [[ "$failures" -gt 0 ]]; then
        cprint "❌ Repository audit failed: $failures repo(s) dirty or manifest-invalid." "31"
        return 1
    fi

    cprint "✅ Repository audit passed: all audited repositories clean." "32"
    return 0
}

# --- Advanced Package Management ---

advanced_package_management() {
    local mode="$1"
    case "$mode" in
        "list-upgradable")
            cprint "Listing upgradable packages..."
            if command -v "${PKG_CMD}" &>/dev/null; then
                "${PKG_CMD}" list-upgradable || cprint "Package manager does not support list-upgradable; run update to see changes." "33"
            else
                cprint "Package manager '${PKG_CMD}' not found." "31"
                return 1
            fi
            ;;
        "cleanup")
            cprint "Cleaning package cache and removing obsolete packages..."
            if command -v "${PKG_CMD}" &>/dev/null; then
                "${PKG_CMD}" clean || cprint "Clean failed or unsupported." "33"
                "${PKG_CMD}" autoremove -y 2>/dev/null || cprint "Autoremove unsupported; skipped." "33"
            else
                cprint "Package manager '${PKG_CMD}' not found." "31"
                return 1
            fi
            ;;
        "backup-packages")
            cprint "Backing up installed package list..."
            local out="${HOME}/termux-packages-$(date +%Y%m%d).txt"
            local tmp_out
            tmp_out="$(mktemp "$(_staging_dir "${HOME}")/.pkglist.XXXXXX")"
            if command -v "${PKG_CMD}" &>/dev/null; then
                if "${PKG_CMD}" list-installed > "$tmp_out" && atomic_write_file "$tmp_out" "$out" "0600"; then
                    rm -f "$tmp_out"
                    cprint "Backup saved: ${out} (mode 0600)" "32"
                else
                    rm -f "$tmp_out"
                    cprint "Failed to save installed package backup." "31"
                    return 1
                fi
            else
                rm -f "$tmp_out"
                cprint "Package manager '${PKG_CMD}' not found." "31"
                return 1
            fi
            ;;
        *)
            cprint "Unknown advanced_package_management mode: ${mode}" "31"
            return 1
            ;;
    esac
    return 0
}

# --- System Health Check ---

system_health_check() {
    cprint "\n--- System Health Report ---" "36"
    cprint "Uptime: $(uptime -p 2>/dev/null || cat /proc/uptime 2>/dev/null | awk '{print int($1/3600)"h"}')"

    cprint "Disk usage (home):"
    df -h "${HOME}" | tail -n1 | awk '{printf "  Used: %s / %s (%s)\n", $3,$2,$5}' >&3

    cprint "Memory:"
    if command -v free &>/dev/null; then
        free -h | sed -n '1,2p' >&3
    else
        grep -E 'MemTotal|MemAvailable' /proc/meminfo >&3
    fi

    cprint "CPU:"
    awk -vORS=' ' '/^model name/ {print $0; exit}' /proc/cpuinfo 2>/dev/null | sed 's/model name\t: //'

    cprint "\nTop processes by CPU (5):"
    ps -eo pid,comm,%cpu --sort=-%cpu | head -n6 >&3

    if command -v "${PKG_CMD}" &>/dev/null; then
        cprint "\nPackage manager quick-check: updating package lists..."
        if "${PKG_CMD}" update -y >/dev/null 2>&1; then
            cprint "Package lists updated." "32"
        else
            cprint "Package list update failed." "31"
        fi
    fi

    cprint "--- End Health Report ---" "36"
}

# --- CLI Usage & Argument Parsing ---

usage() {
    cat >&3 <<EOF
Usage: $(basename "$0") [OPTIONS] [SUBCOMMAND] [ARGS]

Subcommands:
  health            Run system health check and exit
  upgrade           List upgradable packages and run explicit update + upgrade
  backup            Save installed package list snapshot (mode 0600)
  cleanup           Clean package cache and remove obsolete packages
  list-upgradable   List available package upgrades
  repo-audit        Run repo_audit and exit 1 on dirty or manifest-mismatch repos
  config            Print JSON configuration to stdout
  plugin <name>     Execute plugin function run_<name>
  menu              Launch interactive menu loop

Options:
  --no-interactive, -y   Disable interactive prompts/pauses
  --pkg-cmd <cmd>        Override package manager command (default: pkg)
  --max-retries <n>      Override retry count (default: 3)
  --retry-delay <sec>    Override retry sleep seconds (default: 3)
  --log-dir <dir>        Override log directory
  --plugin-dir <dir>     Override plugin directory
  --config-file <file>   Override config file path
  -h, --help             Show this help and exit
EOF
}

parse_cli_args() {
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --no-interactive|-y)
                NON_INTERACTIVE=1
                shift
                ;;
            --pkg-cmd)
                [[ $# -ge 2 ]] || { echo "Missing value for --pkg-cmd" >&2; exit 2; }
                OVERRIDE_PKG_CMD="$2"
                shift 2
                ;;
            --max-retries)
                [[ $# -ge 2 ]] || { echo "Missing value for --max-retries" >&2; exit 2; }
                OVERRIDE_MAX_RETRIES="$2"
                shift 2
                ;;
            --retry-delay)
                [[ $# -ge 2 ]] || { echo "Missing value for --retry-delay" >&2; exit 2; }
                OVERRIDE_RETRY_DELAY="$2"
                shift 2
                ;;
            --log-dir)
                [[ $# -ge 2 ]] || { echo "Missing value for --log-dir" >&2; exit 2; }
                LOG_DIR="$2"
                shift 2
                ;;
            --plugin-dir)
                [[ $# -ge 2 ]] || { echo "Missing value for --plugin-dir" >&2; exit 2; }
                PLUGIN_DIR="$2"
                shift 2
                ;;
            --config-file)
                [[ $# -ge 2 ]] || { echo "Missing value for --config-file" >&2; exit 2; }
                CONFIG_FILE="$2"
                shift 2
                ;;
            -h|--help)
                exec 3>&1
                usage
                exit 0
                ;;
            health|upgrade|backup|cleanup|list-upgradable|repo-audit|config|menu)
                CLI_SUBCOMMAND="$1"
                NON_INTERACTIVE=1
                [[ "$1" == "menu" ]] && NON_INTERACTIVE=0
                shift
                break
                ;;
            plugin)
                CLI_SUBCOMMAND="plugin"
                NON_INTERACTIVE=1
                shift
                if [[ $# -gt 0 ]]; then
                    CLI_PLUGIN_NAME="$1"
                    shift
                fi
                break
                ;;
            -*)
                echo "Unknown option: $1" >&2
                exit 2
                ;;
            *)
                echo "Unknown subcommand: $1" >&2
                exit 2
                ;;
        esac
    done

    if [[ -z "${CLI_SUBCOMMAND}" && ( ! -t 0 || ! -t 1 ) ]]; then
        NON_INTERACTIVE=1
    fi
}

run_subcommand() {
    case "${CLI_SUBCOMMAND}" in
        health)
            system_health_check
            ;;
        upgrade)
            advanced_package_management "list-upgradable"
            pkg_upgrade_system
            ;;
        backup)
            advanced_package_management "backup-packages"
            ;;
        cleanup)
            advanced_package_management "cleanup"
            ;;
        list-upgradable)
            advanced_package_management "list-upgradable"
            ;;
        repo-audit)
            run_repo_audit_subcommand
            ;;
        config)
            echo "$CONFIG" | jq '.' >&3
            ;;
        plugin)
            if [[ -z "${CLI_PLUGIN_NAME}" ]]; then
                cprint "❌ 'plugin' subcommand requires a plugin name." "31"
                return 2
            fi
            execute_plugin "${CLI_PLUGIN_NAME}"
            ;;
        menu|"")
            if [[ "${NON_INTERACTIVE:-0}" -eq 1 ]]; then
                echo "Non-interactive mode active without subcommand; specify health, upgrade, backup, cleanup, list-upgradable, repo-audit, config, or plugin <name>." >&2
                return 2
            fi
            main_loop
            ;;
        *)
            echo "Unknown subcommand: ${CLI_SUBCOMMAND}" >&2
            return 2
            ;;
    esac
}

# --- Main Menu System ---

show_menu() {
    clear
    echo "================================================="
    echo "🚀 Termux Advanced Utility Framework (v2.3) 🚀"
    echo "================================================="
    echo "   [ System & Health ]"
    echo "   1) ℹ️  Display System Health Report"
    echo "   [ Package Management ]"
    echo "   2) 🔄  Update Lists, Upgrade Packages & Show Upgradable"
    echo "   3) 🧹  Clean Cache & Remove Obsolete"
    echo "   4) 💾  Backup Installed Package List"
    echo "   [ Framework & Plugins ]"
    echo "   5) ⚙️  View Current Configuration"
    echo "   6) 🔌  Execute Plugin"
    echo "   7) 🚪  Exit Script"
    echo "-------------------------------------------------"
    echo "   [ Advanced ]"
    echo "   8) 📁  Repo Audit (non-interactive)"
    echo "================================================="
}

main_loop() {
    while true; do
        show_menu
        read -rp "Enter your choice (1-8): " choice

        case $choice in
            1)
                system_health_check
                ;;
            2)
                advanced_package_management "list-upgradable"
                pkg_upgrade_system
                ;;
            3)
                advanced_package_management "cleanup"
                ;;
            4)
                advanced_package_management "backup-packages"
                ;;
            5)
                cprint "--- Current Configuration ($CONFIG_FILE) ---" "36"
                echo "$CONFIG" | jq '.' >&3
                ;;
            6)
                read -rp "Enter plugin name (e.g., 'project_init', 'config_edit', 'server_status'): " plugin_name
                execute_plugin "$plugin_name"
                ;;
            7)
                cprint "\n👋 Framework shutting down. Log saved to ${LOG_FILE}." "32"
                break
                ;;
            8)
                run_repo_audit_subcommand
                ;;
            *)
                cprint "\n❌ Invalid option: $choice." "31"
                sleep 2
                ;;
        esac

        if [[ "$choice" != 7 ]]; then
            cprint "Press ENTER to return to the menu..."
            read -rsn1 -p ""
        fi
    done
}

initialize() {
    export MAX_RETRIES=3 RETRY_DELAY=3 PKG_CMD="pkg"

    cprint "--- Initializing Termux Advanced Utility Framework ---"
    setup_logging
    check_dependencies
    load_config
    load_plugins

    cprint "--- Initialization Complete ---" "32"
}

parse_cli_args "$@"
initialize
run_subcommand