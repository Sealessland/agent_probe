from __future__ import annotations

from dataclasses import replace

from .models import CapabilitySpec, Suppression, SuppressionRule


def apply_suppressions(
    specs: list[CapabilitySpec],
    rules: list[SuppressionRule],
) -> list[CapabilitySpec]:
    active_rules = [rule for rule in rules if rule.enabled and rule.action == "suppress"]
    if not active_rules:
        return specs

    suppressed: list[CapabilitySpec] = []
    for spec in specs:
        rule = next((candidate for candidate in active_rules if _matches(spec, candidate)), None)
        if rule is None:
            suppressed.append(spec)
            continue

        suppressed.append(
            replace(
                spec,
                suppression=Suppression(
                    suppressed=True,
                    rule_id=rule.id,
                    reason=rule.reason,
                ),
            )
        )
    return suppressed


def _matches(spec: CapabilitySpec, rule: SuppressionRule) -> bool:
    checks = [
        _match_any(spec.id, rule.ids),
        _match_any(spec.kind, rule.kinds),
        _match_any(spec.provenance.owner, rule.owners),
        _match_any(spec.provenance.injected_by, rule.agents),
        _match_any(spec.discovery.pattern, rule.patterns),
        _match_any(spec.discovery.kind, rule.discoveries),
        _match_prefix(spec.source, rule.source_prefixes),
    ]
    active = [
        bool(rule.ids),
        bool(rule.kinds),
        bool(rule.owners),
        bool(rule.agents),
        bool(rule.patterns),
        bool(rule.discoveries),
        bool(rule.source_prefixes),
    ]
    return any(active) and all(check for check, enabled in zip(checks, active) if enabled)


def _match_any(value: str, patterns: tuple[str, ...]) -> bool:
    return not patterns or value in patterns


def _match_prefix(value: str, prefixes: tuple[str, ...]) -> bool:
    return not prefixes or any(value.startswith(prefix) for prefix in prefixes)
