"""Registry pattern for decoupled regulatory and billing audit rule handlers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .models import AuditFinding, SanitizedClaim

RuleHandler = Callable[[SanitizedClaim, dict[str, Any]], list[AuditFinding]]


@dataclass(frozen=True)
class RegisteredRule:
    """Metadata and callable bound to a registered audit rule."""

    rule_id: str
    category: str
    description: str
    order: int
    handler: RuleHandler


class RuleRegistry:
    """Decoupled registry storing and executing modular audit rule handlers."""

    def __init__(self) -> None:
        self._rules: dict[str, RegisteredRule] = {}

    def register(
        self,
        rule_id: str,
        category: str,
        description: str,
        order: int = 100,
    ) -> Callable[[RuleHandler], RuleHandler]:
        """Decorator that registers a rule handler under a unique `rule_id`."""

        def decorator(fn: RuleHandler) -> RuleHandler:
            self._rules[rule_id] = RegisteredRule(
                rule_id=rule_id,
                category=category,
                description=description,
                order=order,
                handler=fn,
            )
            return fn

        return decorator

    def list_rules(self) -> list[RegisteredRule]:
        """Return registered rules ordered deterministically."""
        return sorted(self._rules.values(), key=lambda r: (r.order, r.rule_id))

    def evaluate_all(
        self,
        claim: SanitizedClaim,
        config: dict[str, Any],
        enabled_rules: set[str] | None = None,
    ) -> tuple[list[AuditFinding], list[str]]:
        """Run every registered (and optionally filtered) rule against a sanitized claim."""
        findings: list[AuditFinding] = []
        evaluated: list[str] = []
        for rule in self.list_rules():
            if enabled_rules is not None and rule.rule_id not in enabled_rules:
                continue
            evaluated.append(rule.rule_id)
            rule_findings = rule.handler(claim, config)
            findings.extend(rule_findings)
        return findings, evaluated


default_registry = RuleRegistry()
