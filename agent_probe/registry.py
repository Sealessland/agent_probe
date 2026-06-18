from __future__ import annotations

import json
from pathlib import Path

from .catalog import AgentCatalog
from .discovery import discover_injected_capabilities
from .doctor import DoctorReport, run_doctor
from .models import (
    VALID_DISCOVERY_KINDS,
    VALID_GATEWAY_MODES,
    VALID_INTEGRATION_KINDS,
    VALID_KINDS,
    VALID_MANAGERS,
    VALID_SOURCE_TYPES,
    VALID_SUPPRESSION_ACTIONS,
    CapabilitySpec,
    DiscoveryBinding,
    GatewayBinding,
    IntegrationSpec,
    MaterializedCapability,
    Provenance,
    RuntimeMaskRecipe,
    SuppressionRule,
)
from .suppression import apply_suppressions


class RegistryError(ValueError):
    """Raised when registry content is invalid."""


class Registry:
    def __init__(self, repo_root: Path, config_path: Path | None = None, mask_profile: str = "default") -> None:
        self.repo_root = repo_root.resolve()
        self.config_path = config_path or self.repo_root / "config" / "agents.json"
        self.mask_profile = mask_profile

    def load(self) -> AgentCatalog:
        payload = json.loads(self.config_path.read_text(encoding="utf-8"))
        raw_capabilities = payload.get("capabilities", payload.get("tools", []))
        suppression_rules = self._resolve_suppression_rules(payload)
        specs = [self._build_capability_spec(raw) for raw in raw_capabilities]
        specs.extend(discover_injected_capabilities(self.repo_root))
        specs = apply_suppressions(specs, suppression_rules)
        capabilities = [self._materialize_spec(spec) for spec in specs]
        return AgentCatalog(capabilities)

    def runtime_masks(self) -> list[RuntimeMaskRecipe]:
        payload = json.loads(self.config_path.read_text(encoding="utf-8"))
        raw_recipes = payload.get("runtime_masks", [])
        if not isinstance(raw_recipes, list):
            raise RegistryError("field must be a list: runtime_masks")
        recipes: list[RuntimeMaskRecipe] = []
        for item in raw_recipes:
            if not isinstance(item, dict):
                raise RegistryError("runtime mask items must be objects")
            recipes.append(
                RuntimeMaskRecipe(
                    agent=self._require_string(item, "agent"),
                    command=tuple(self._require_string_list(item.get("command", []), "runtime_mask.command")),
                    masks=tuple(self._require_string_list(item.get("masks", []), "runtime_mask.masks")),
                    notes=str(item.get("notes", "")).strip(),
                    verified=bool(item.get("verified", False)),
                )
            )
        return recipes

    def doctor(self) -> DoctorReport:
        return run_doctor(self.load().all(include_suppressed=True))

    def _build_capability_spec(self, raw: dict[str, object]) -> CapabilitySpec:
        try:
            provenance = self._build_provenance(raw.get("provenance", {}))
            gateway = self._build_gateway(raw.get("gateway", {}))
            discovery = self._build_discovery(raw.get("discovery", {}))
            integrations = tuple(self._build_integrations(raw.get("integrations", [])))
            spec = CapabilitySpec(
                id=self._require_string(raw, "id"),
                kind=self._require_string(raw, "kind"),
                title=self._require_string(raw, "title"),
                source=self._require_string(raw, "source"),
                manager=self._require_string(raw, "manager"),
                tags=tuple(self._require_string_list(raw.get("tags", []), "tags")),
                enabled=bool(raw.get("enabled", True)),
                notes=str(raw.get("notes", "")),
                provenance=provenance,
                gateway=gateway,
                discovery=discovery,
                integrations=integrations,
            )
        except KeyError as exc:
            raise RegistryError(f"missing required field: {exc.args[0]}") from exc

        if spec.kind not in VALID_KINDS:
            raise RegistryError(f"unsupported kind: {spec.kind}")

        if spec.manager not in VALID_MANAGERS:
            raise RegistryError(f"unsupported manager: {spec.manager}")

        return spec

    def _materialize_spec(self, spec: CapabilitySpec) -> MaterializedCapability:
        resolved_source = self._resolve_source(spec.source)
        if spec.discovery.kind != "injected":
            self._assert_in_repo(resolved_source, field_name=f"source for {spec.id}")

        return MaterializedCapability(
            spec=spec,
            repo_root=self.repo_root,
            resolved_source=resolved_source,
        )

    def _build_provenance(self, raw: object) -> Provenance:
        if not isinstance(raw, dict):
            raise RegistryError("field must be an object: provenance")
        source_type = self._require_string(raw, "source_type")
        if source_type not in VALID_SOURCE_TYPES:
            raise RegistryError(f"unsupported provenance source_type: {source_type}")
        return Provenance(
            source_type=source_type,
            path=str(raw.get("path", "")).strip(),
            owner=str(raw.get("owner", "")).strip(),
            injected_by=str(raw.get("injected_by", "")).strip(),
            origin=str(raw.get("origin", "")).strip(),
            detail=str(raw.get("detail", "")).strip(),
        )

    def _build_gateway(self, raw: object) -> GatewayBinding:
        if not isinstance(raw, dict):
            raise RegistryError("field must be an object: gateway")
        mode = str(raw.get("mode", "direct")).strip()
        if mode not in VALID_GATEWAY_MODES:
            raise RegistryError(f"unsupported gateway mode: {mode}")
        return GatewayBinding(
            mode=mode,
            entrypoint=str(raw.get("entrypoint", "")).strip(),
            args=tuple(self._require_string_list(raw.get("args", []), "gateway.args")),
            optional=bool(raw.get("optional", False)),
        )

    def _build_discovery(self, raw: object) -> DiscoveryBinding:
        if not raw:
            return DiscoveryBinding()
        if not isinstance(raw, dict):
            raise RegistryError("field must be an object: discovery")
        kind = str(raw.get("kind", "static")).strip()
        if kind not in VALID_DISCOVERY_KINDS:
            raise RegistryError(f"unsupported discovery kind: {kind}")
        return DiscoveryBinding(
            kind=kind,
            pattern=str(raw.get("pattern", "")).strip(),
            via=str(raw.get("via", "")).strip(),
        )

    def _build_integrations(self, raw: object) -> list[IntegrationSpec]:
        if not isinstance(raw, list):
            raise RegistryError("field must be a list: integrations")
        items: list[IntegrationSpec] = []
        for item in raw:
            if not isinstance(item, dict):
                raise RegistryError("integration items must be objects")
            kind = self._require_string(item, "kind")
            if kind not in VALID_INTEGRATION_KINDS:
                raise RegistryError(f"unsupported integration kind: {kind}")
            items.append(
                IntegrationSpec(
                    kind=kind,
                    trigger=self._require_string(item, "trigger"),
                    entrypoint=self._require_string(item, "entrypoint"),
                    args=tuple(self._require_string_list(item.get("args", []), "integration.args")),
                )
            )
        return items

    def _build_suppression_rules(self, raw: object) -> list[SuppressionRule]:
        if not isinstance(raw, list):
            raise RegistryError("field must be a list: suppressions")
        rules: list[SuppressionRule] = []
        for item in raw:
            if not isinstance(item, dict):
                raise RegistryError("suppression items must be objects")
            action = str(item.get("action", "suppress")).strip()
            if action not in VALID_SUPPRESSION_ACTIONS:
                raise RegistryError(f"unsupported suppression action: {action}")
            rules.append(
                SuppressionRule(
                    id=self._require_string(item, "id"),
                    reason=str(item.get("reason", "")).strip(),
                    ids=tuple(self._require_string_list(item.get("ids", []), "suppression.ids")),
                    kinds=tuple(self._require_string_list(item.get("kinds", []), "suppression.kinds")),
                    owners=tuple(self._require_string_list(item.get("owners", []), "suppression.owners")),
                    agents=tuple(self._require_string_list(item.get("agents", []), "suppression.agents")),
                    patterns=tuple(self._require_string_list(item.get("patterns", []), "suppression.patterns")),
                    discoveries=tuple(
                        self._require_string_list(
                            item.get("discoveries", []),
                            "suppression.discoveries",
                        )
                    ),
                    source_prefixes=tuple(
                        self._require_string_list(
                            item.get("source_prefixes", []),
                            "suppression.source_prefixes",
                        )
                    ),
                    enabled=bool(item.get("enabled", True)),
                    action=action,
                )
            )
        return rules

    def _resolve_suppression_rules(self, payload: dict[str, object]) -> list[SuppressionRule]:
        raw_rules = list(payload.get("suppressions", []))
        raw_profiles = payload.get("suppression_profiles", [])
        if not isinstance(raw_profiles, list):
            raise RegistryError("field must be a list: suppression_profiles")
        found_profile = self.mask_profile == "default"
        for profile in raw_profiles:
            if not isinstance(profile, dict):
                raise RegistryError("suppression profile items must be objects")
            if str(profile.get("id", "")).strip() != self.mask_profile:
                continue
            profile_rules = profile.get("suppressions", [])
            if not isinstance(profile_rules, list):
                raise RegistryError("field must be a list: suppression_profiles.suppressions")
            raw_rules.extend(profile_rules)
            found_profile = True
            break
        if not found_profile:
            raise RegistryError(f"unknown mask profile: {self.mask_profile}")
        return self._build_suppression_rules(raw_rules)

    def _assert_in_repo(self, path: Path, *, field_name: str) -> None:
        try:
            path.relative_to(self.repo_root)
        except ValueError as exc:
            raise RegistryError(f"{field_name} escapes repo root: {path}") from exc

    def _resolve_source(self, source: str) -> Path:
        path = Path(source)
        if path.is_absolute():
            return path.resolve()
        return (self.repo_root / source).resolve()

    @staticmethod
    def _require_string(raw: dict[str, object], key: str) -> str:
        value = raw[key]
        if not isinstance(value, str) or not value.strip():
            raise RegistryError(f"field must be a non-empty string: {key}")
        return value.strip()

    @staticmethod
    def _require_string_list(raw: object, key: str) -> list[str]:
        if not isinstance(raw, list):
            raise RegistryError(f"field must be a list: {key}")
        values: list[str] = []
        for item in raw:
            if not isinstance(item, str) or not item.strip():
                raise RegistryError(f"field must contain non-empty strings: {key}")
            values.append(item.strip())
        return values
