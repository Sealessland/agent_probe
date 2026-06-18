from __future__ import annotations

from dataclasses import dataclass, field

from .models import MaterializedCapability


@dataclass(slots=True)
class DoctorReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def add_error(self, message: str) -> None:
        self.errors.append(message)

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


def run_doctor(capabilities: list[MaterializedCapability]) -> DoctorReport:
    report = DoctorReport()
    seen_ids: set[str] = set()
    seen_sources: set[str] = set()

    for capability in capabilities:
        capability_id = capability.spec.id
        source_key = str(capability.resolved_source)

        if capability_id in seen_ids:
            report.add_error(f"duplicate capability id: {capability_id}")
        seen_ids.add(capability_id)

        if source_key in seen_sources:
            report.add_warning(f"duplicate source path: {source_key}")
        seen_sources.add(source_key)

        if not capability.resolved_source.exists():
            report.add_error(f"missing source path: {source_key}")

        if not capability.spec.provenance.origin:
            report.add_error(f"missing provenance origin on {capability_id}")

        if len(capability.spec.tags) > 10:
            report.add_warning(f"too many tags on {capability_id}: {len(capability.spec.tags)}")

        if len(capability.spec.integrations) > 5:
            report.add_warning(f"too many integrations on {capability_id}")

        if capability.spec.gateway.mode == "proxy" and not capability.spec.gateway.entrypoint:
            report.add_error(f"proxy gateway missing entrypoint on {capability_id}")

        if (
            capability.spec.kind == "integration"
            and not capability.spec.integrations
            and capability.spec.discovery.kind == "injected"
        ):
            report.add_warning(f"injected integration missing integrations on {capability_id}")

        if capability.spec.discovery.kind == "injected" and not capability.spec.discovery.via:
            report.add_error(f"injected discovery missing via on {capability_id}")

    if len(capabilities) > 80:
        report.add_warning("capability count is high; reduce registration surface")

    return report
