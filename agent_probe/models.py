from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path


VALID_KINDS = {"prompt", "skill", "integration", "bundle"}
VALID_MANAGERS = {"injected", "project-skill", "integration", "catalog"}
VALID_SOURCE_TYPES = {"file", "directory", "config", "command"}
VALID_GATEWAY_MODES = {"direct", "proxy", "optional"}
VALID_INTEGRATION_KINDS = {"bootstrap", "sync", "generator", "workflow"}
VALID_DISCOVERY_KINDS = {"static", "injected"}
VALID_SUPPRESSION_ACTIONS = {"suppress"}


@dataclass(slots=True, frozen=True)
class Provenance:
    source_type: str
    path: str = ""
    owner: str = ""
    injected_by: str = ""
    origin: str = ""
    detail: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class GatewayBinding:
    mode: str = "direct"
    entrypoint: str = ""
    args: tuple[str, ...] = field(default_factory=tuple)
    optional: bool = False

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["args"] = list(self.args)
        return data


@dataclass(slots=True, frozen=True)
class DiscoveryBinding:
    kind: str = "static"
    pattern: str = ""
    via: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class Suppression:
    suppressed: bool = False
    rule_id: str = ""
    reason: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class SuppressionRule:
    id: str
    reason: str = ""
    ids: tuple[str, ...] = field(default_factory=tuple)
    kinds: tuple[str, ...] = field(default_factory=tuple)
    owners: tuple[str, ...] = field(default_factory=tuple)
    agents: tuple[str, ...] = field(default_factory=tuple)
    patterns: tuple[str, ...] = field(default_factory=tuple)
    discoveries: tuple[str, ...] = field(default_factory=tuple)
    source_prefixes: tuple[str, ...] = field(default_factory=tuple)
    enabled: bool = True
    action: str = "suppress"


@dataclass(slots=True, frozen=True)
class RuntimeMaskRecipe:
    agent: str
    command: tuple[str, ...]
    masks: tuple[str, ...] = field(default_factory=tuple)
    notes: str = ""
    verified: bool = False

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["command"] = list(self.command)
        data["masks"] = list(self.masks)
        return data


@dataclass(slots=True, frozen=True)
class IntegrationSpec:
    kind: str
    trigger: str
    entrypoint: str
    args: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["args"] = list(self.args)
        return data


@dataclass(slots=True, frozen=True)
class CapabilitySpec:
    id: str
    kind: str
    title: str
    source: str
    manager: str
    tags: tuple[str, ...] = field(default_factory=tuple)
    enabled: bool = True
    notes: str = ""
    provenance: Provenance = field(default_factory=lambda: Provenance(source_type="file"))
    gateway: GatewayBinding = field(default_factory=GatewayBinding)
    discovery: DiscoveryBinding = field(default_factory=DiscoveryBinding)
    suppression: Suppression = field(default_factory=Suppression)
    integrations: tuple[IntegrationSpec, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["tags"] = list(self.tags)
        data["provenance"] = self.provenance.to_dict()
        data["gateway"] = self.gateway.to_dict()
        data["discovery"] = self.discovery.to_dict()
        data["suppression"] = self.suppression.to_dict()
        data["integrations"] = [integration.to_dict() for integration in self.integrations]
        return data


@dataclass(slots=True, frozen=True)
class MaterializedCapability:
    spec: CapabilitySpec
    repo_root: Path
    resolved_source: Path

    def to_dict(self) -> dict[str, object]:
        data = self.spec.to_dict()
        data["resolved_source"] = str(self.resolved_source)
        return data
