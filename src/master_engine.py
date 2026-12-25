#!/usr/bin/env python3
"""master_engine.py -- Master Automation & Handover Engine (v2.1, pure stdlib).

Background monitor for the Keystone Health audit toolchain:

1. Loads HANDOVER.json defensively (missing -> empty default state; malformed
   input -> a clear error that never echoes file content).
2. Audits block *and* inode utilization on the host-truth mounts, catching
   thin-provisioned or inode-starved filesystems early.
3. Surfaces active blockers and the next runbook frontier step.

Exit codes mirror audit_report_cli's gate semantics:
  0 = audit-clean, 2 = configuration/input error, 3 = critical storage finding.

Stdlib only, Python 3.12+. Run as ``python3 -m src.master_engine --once``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import signal
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping, Protocol, Sequence

__version__ = "2.1"
SCHEMA_VERSION = "2.1"
DEFAULT_HANDOVER = "~/HANDOVER.json"
BYTES_CRITICAL_PCT = 95.0
INODES_CRITICAL_PCT = 90.0
HOST_TRUTH_MOUNTS: Sequence[str] = ("/", "/data/user/0")
EXIT_OK = 0
EXIT_CONFIG_ERROR = 2
EXIT_CRITICAL_FINDING = 3

logger = logging.getLogger("HandoverEngine")


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AppConfig:
    """Immutable runtime configuration sourced from env or defaults."""

    handover_path: Path = field(default_factory=lambda: Path(DEFAULT_HANDOVER).expanduser())
    poll_interval_seconds: float = 60.0
    single_cycle: bool = False
    debug_mode: bool = False

    @classmethod
    def from_env(cls) -> "AppConfig":
        raw_interval = os.getenv("POLL_INTERVAL", "60.0")
        try:
            interval = float(raw_interval)
        except ValueError:
            raise ValueError(f"POLL_INTERVAL must be numeric, got {raw_interval!r}") from None
        if interval <= 0:
            raise ValueError("POLL_INTERVAL must be greater than zero")

        def env_flag(name: str) -> bool:
            return os.getenv(name, "false").strip().lower() in {"true", "1", "yes"}

        return cls(
            handover_path=Path(os.getenv("HANDOVER_PATH", DEFAULT_HANDOVER)).expanduser(),
            poll_interval_seconds=interval,
            single_cycle=env_flag("SINGLE_CYCLE"),
            debug_mode=env_flag("DEBUG"),
        )


# ---------------------------------------------------------------------------
# Handover state
# ---------------------------------------------------------------------------


class HandoverStateError(RuntimeError):
    """Raised when HANDOVER.json cannot be read or does not match the contract."""


def _default_state() -> dict[str, Any]:
    return {
        "handover_version": SCHEMA_VERSION,
        "blockers": [],
        "unresolved_items": [],
        "next_session_runbook": [],
    }


def load_handover(path: Path) -> dict[str, Any]:
    """Load HANDOVER.json defensively. Error messages never include file content."""
    if not path.exists():
        logger.warning("handover file not found at %s; using empty state", path)
        return _default_state()
    try:
        raw = path.read_text(encoding="utf-8")
    except PermissionError as exc:
        raise HandoverStateError("handover file is unreadable (permission)") from exc
    except OSError as exc:
        raise HandoverStateError(f"handover file could not be read: {exc.strerror or exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        # Position only: the offending line could carry PII.
        raise HandoverStateError(
            f"handover JSON is malformed at line {exc.lineno} column {exc.colno}"
        ) from exc

    if not isinstance(data, dict):
        raise HandoverStateError("handover root must be a JSON object")

    merged = _default_state()
    merged.update(data)
    for key in ("blockers", "unresolved_items", "next_session_runbook"):
        value = merged.get(key)
        if not isinstance(value, list):
            raise HandoverStateError(f"handover field {key!r} must be a list")
        merged[key] = [str(item) for item in value]
    return merged


# ---------------------------------------------------------------------------
# Storage audit
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StorageSnapshot:
    mount: str
    bytes_used_pct: float
    inodes_used_pct: float

    @property
    def is_critical(self) -> bool:
        return (
            self.bytes_used_pct >= BYTES_CRITICAL_PCT
            or self.inodes_used_pct >= INODES_CRITICAL_PCT
        )


def storage_snapshot(mount: str) -> StorageSnapshot:
    """Return block and inode utilization for a mount point."""
    stats = os.statvfs(mount)

    total_bytes = stats.f_blocks * stats.f_frsize
    free_bytes = stats.f_bfree * stats.f_frsize
    bytes_pct = 0.0 if total_bytes == 0 else (total_bytes - free_bytes) / total_bytes * 100.0

    total_inodes = stats.f_files
    free_inodes = stats.f_ffree
    inodes_pct = 0.0 if total_inodes == 0 else (total_inodes - free_inodes) / total_inodes * 100.0

    return StorageSnapshot(mount, round(bytes_pct, 2), round(inodes_pct, 2))


# ---------------------------------------------------------------------------
# Processors and engine
# ---------------------------------------------------------------------------


class StateProcessorProtocol(Protocol):
    """Contract for pluggable state-inspection processors."""

    async def process(self, state_data: Mapping[str, Any]) -> int: ...


class AuditProcessor:
    """Default processor: report blockers/frontier and audit storage."""

    async def process(self, state_data: Mapping[str, Any]) -> int:
        blockers = list(state_data.get("blockers", []))
        frontier = list(state_data.get("next_session_runbook", []))

        logger.info("active blockers: %d", len(blockers))
        for blocker in blockers:
            logger.info("  blocker: %s", blocker)
        if frontier:
            logger.info("next runbook step: %s", frontier[0])

        worst = EXIT_OK
        for mount in HOST_TRUTH_MOUNTS:
            try:
                snapshot = storage_snapshot(mount)
            except OSError as exc:
                logger.warning("storage check unavailable for %s: %s", mount, exc.strerror or exc)
                continue
            if snapshot.is_critical:
                logger.critical(
                    "storage critical on %s: bytes=%.2f%% inodes=%.2f%%",
                    snapshot.mount, snapshot.bytes_used_pct, snapshot.inodes_used_pct,
                )
                worst = EXIT_CRITICAL_FINDING
            else:
                logger.info(
                    "storage ok on %s: bytes=%.2f%% inodes=%.2f%%",
                    snapshot.mount, snapshot.bytes_used_pct, snapshot.inodes_used_pct,
                )

        if worst == EXIT_OK and not blockers and not frontier:
            logger.info("audit-clean: no blockers and runbook frontier is empty")
        return worst


class MasterEngine:
    """Runs one audit cycle or a cancellable poll loop."""

    def __init__(
        self,
        config: AppConfig,
        processor: StateProcessorProtocol | None = None,
    ) -> None:
        self._config = config
        self._processor = processor or AuditProcessor()
        self._stop = asyncio.Event()

    def request_stop(self) -> None:
        self._stop.set()

    async def run_once(self) -> int:
        try:
            state = load_handover(self._config.handover_path)
        except HandoverStateError as exc:
            logger.error("%s", exc)
            return EXIT_CONFIG_ERROR
        return await self._processor.process(state)

    async def run(self) -> int:
        if self._config.single_cycle:
            return await self.run_once()

        worst = EXIT_OK
        while not self._stop.is_set():
            worst = max(worst, await self.run_once())
            try:
                await asyncio.wait_for(
                    self._stop.wait(), timeout=self._config.poll_interval_seconds
                )
            except asyncio.TimeoutError:
                pass
        return worst


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="master_engine.py",
        description="Master Automation & Handover Engine for the Keystone Health audit toolchain.",
    )
    parser.add_argument("--once", action="store_true", help="run one audit cycle and exit")
    parser.add_argument("--handover", type=Path, help="override the HANDOVER.json path")
    parser.add_argument("--interval", type=float, help="override the poll interval in seconds")
    parser.add_argument("--debug", action="store_true", help="enable debug logging")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _install_signal_handlers(engine: MasterEngine, loop: asyncio.AbstractEventLoop) -> None:
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, engine.request_stop)
        except (NotImplementedError, RuntimeError):
            signal.signal(sig, lambda *_: engine.request_stop())


async def _run_async(engine: MasterEngine) -> int:
    _install_signal_handlers(engine, asyncio.get_running_loop())
    return await engine.run()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )

    try:
        config = AppConfig.from_env()
    except ValueError as exc:
        logger.error("configuration error: %s", exc)
        return EXIT_CONFIG_ERROR

    overrides: dict[str, Any] = {}
    if args.handover is not None:
        overrides["handover_path"] = args.handover.expanduser()
    if args.interval is not None:
        if args.interval <= 0:
            logger.error("configuration error: --interval must be greater than zero")
            return EXIT_CONFIG_ERROR
        overrides["poll_interval_seconds"] = args.interval
    if args.once:
        overrides["single_cycle"] = True
    if args.debug:
        overrides["debug_mode"] = True
    if overrides:
        config = replace(config, **overrides)

    if config.debug_mode:
        logging.getLogger().setLevel(logging.DEBUG)

    return asyncio.run(_run_async(MasterEngine(config)))


if __name__ == "__main__":
    raise SystemExit(main())
