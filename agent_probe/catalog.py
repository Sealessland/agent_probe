from __future__ import annotations

import json

from .models import MaterializedCapability


class AgentCatalog:
    def __init__(self, capabilities: list[MaterializedCapability]) -> None:
        self._capabilities = capabilities
        self._by_id = {capability.spec.id: capability for capability in capabilities}

    def all(
        self,
        *,
        enabled_only: bool = False,
        include_suppressed: bool = False,
    ) -> list[MaterializedCapability]:
        capabilities = list(self._capabilities)
        if enabled_only:
            capabilities = [capability for capability in capabilities if capability.spec.enabled]
        if not include_suppressed:
            capabilities = [
                capability for capability in capabilities if not capability.spec.suppression.suppressed
            ]
        return capabilities

    def get(self, capability_id: str) -> MaterializedCapability | None:
        return self._by_id.get(capability_id)

    def to_json(
        self,
        *,
        enabled_only: bool = False,
        include_suppressed: bool = False,
    ) -> str:
        payload = [
            capability.to_dict()
            for capability in self.all(
                enabled_only=enabled_only,
                include_suppressed=include_suppressed,
            )
        ]
        return json.dumps(payload, indent=2, ensure_ascii=True)

    def summary_rows(
        self,
        *,
        enabled_only: bool = False,
        include_suppressed: bool = False,
    ) -> list[tuple[str, str, str, str, str, str]]:
        rows = []
        for capability in self.all(
            enabled_only=enabled_only,
            include_suppressed=include_suppressed,
        ):
            rows.append(
                (
                    capability.spec.id,
                    capability.spec.kind,
                    capability.spec.manager,
                    capability.spec.discovery.kind,
                    capability.spec.gateway.mode,
                    self._display_source(capability),
                )
            )
        return rows

    @staticmethod
    def _display_source(capability: MaterializedCapability) -> str:
        try:
            return str(capability.resolved_source.relative_to(capability.repo_root))
        except ValueError:
            return str(capability.resolved_source)
