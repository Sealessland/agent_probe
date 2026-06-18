from __future__ import annotations

import os
from pathlib import Path

from .models import CapabilitySpec, DiscoveryBinding, GatewayBinding, Provenance


def discover_injected_capabilities(repo_root: Path) -> list[CapabilitySpec]:
    specs: list[CapabilitySpec] = []
    home = Path(os.environ.get("HOME", str(Path.home())))
    candidates = [home / ".codex" / "AGENTS.md", repo_root / "AGENTS.md"]

    for agents_file in candidates:
        if not agents_file.exists():
            continue
        specs.extend(_discover_from_agents_file(agents_file))

    specs.extend(_discover_user_overlays(home))
    specs.extend(_discover_project_overlays(repo_root))
    specs = _dedupe_specs(specs)
    return specs


def _discover_user_overlays(home: Path) -> list[CapabilitySpec]:
    roots = [
        home / ".claude",
        home / ".codex",
        home / ".kimi",
        home / ".opencode",
    ]
    specs: list[CapabilitySpec] = []
    for root in roots:
        if root.exists():
            specs.extend(_discover_overlay_root(root, owner="user"))
    return specs


def _discover_project_overlays(repo_root: Path) -> list[CapabilitySpec]:
    roots = [
        repo_root / ".claude",
        repo_root / ".codex",
        repo_root / ".kimi",
        repo_root / ".opencode",
        repo_root / ".agents",
    ]
    specs: list[CapabilitySpec] = []
    for root in roots:
        if root.exists():
            specs.extend(_discover_overlay_root(root, owner="project"))
    return specs


def _discover_overlay_root(root: Path, *, owner: str) -> list[CapabilitySpec]:
    specs: list[CapabilitySpec] = []
    agent_name = root.name.lstrip(".")

    overlay_files = [
        (root / "CLAUDE.md", "prompt", "agent-memory"),
        (root / "AGENTS.md", "prompt", "agent-instructions"),
        (root / "RTK.md", "prompt", "agent-instructions"),
        (root / "mcp.json", "integration", "mcp-config"),
        (root / "settings.json", "integration", "agent-settings"),
        (root / "settings.local.json", "integration", "agent-settings"),
        (root / "config.toml", "integration", "agent-config"),
    ]

    for path, kind, pattern in overlay_files:
        if path.exists():
            specs.append(_build_overlay_spec(path, kind=kind, pattern=pattern, owner=owner, agent_name=agent_name))

    specs.extend(
        _build_overlay_spec(path, kind="prompt", pattern="slash-command", owner=owner, agent_name=agent_name)
        for path in sorted((root / "commands").glob("**/*.md"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="skill", pattern="skill", owner=owner, agent_name=agent_name)
        for path in sorted((root / "skills").glob("*/SKILL.md"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="prompt", pattern="skill-memory", owner=owner, agent_name=agent_name)
        for path in sorted((root / "skills").glob("*/CLAUDE.md"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="integration", pattern="skill-settings", owner=owner, agent_name=agent_name)
        for path in sorted((root / "skills").glob("*/settings.json"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="integration", pattern="skill-mcp-config", owner=owner, agent_name=agent_name)
        for path in sorted((root / "skills").glob("*/.mcp.json"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="bundle", pattern="plugin-config", owner=owner, agent_name=agent_name)
        for path in sorted((root / "plugins").glob("*.json"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="prompt", pattern="prompt-file", owner=owner, agent_name=agent_name)
        for path in sorted((root / "prompts").glob("*.md"))
    )
    specs.extend(
        _build_overlay_spec(path, kind="integration", pattern="rule-file", owner=owner, agent_name=agent_name)
        for path in sorted((root / "rules").glob("*.rules"))
    )

    return specs


def _build_overlay_spec(
    path: Path,
    *,
    kind: str,
    pattern: str,
    owner: str,
    agent_name: str,
) -> CapabilitySpec:
    resolved = path.resolve()
    descriptor = _path_descriptor(resolved)
    capability_id = _capability_id(f"{owner}-{agent_name}-{pattern}-{descriptor}")
    title = f"{owner} {agent_name} {pattern} {descriptor}"
    discovery_kind = "injected" if owner == "user" or resolved.is_absolute() else "static"
    return CapabilitySpec(
        id=capability_id,
        kind=kind,
        title=title,
        source=str(resolved),
        manager="injected" if kind == "prompt" else "integration",
        tags=("non-native", agent_name, pattern),
        enabled=True,
        notes="Auto-discovered non-native agent overlay.",
        provenance=Provenance(
            source_type="file",
            path=str(resolved),
            owner=owner,
            injected_by=agent_name,
            origin="non-native-overlay",
            detail=f"Discovered {pattern} under {path.parent}",
        ),
        gateway=GatewayBinding(
            mode="proxy" if kind in {"prompt", "skill"} else "optional",
            entrypoint=f"cat {resolved}",
            args=(),
            optional=kind not in {"prompt", "skill"},
        ),
        discovery=DiscoveryBinding(
            kind=discovery_kind,
            pattern=pattern,
            via=str(path.parent),
        ),
        integrations=(),
    )


def _discover_from_agents_file(agents_file: Path) -> list[CapabilitySpec]:
    specs: list[CapabilitySpec] = []
    text = agents_file.read_text(encoding="utf-8")
    lines = text.splitlines()

    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("@/"):
            continue

        injected_path = Path(stripped[1:]).resolve()
        if not injected_path.exists():
            continue

        stem = injected_path.stem.lower().replace("_", "-")
        capability_id = _capability_id(f"injected-{stem}")
        owner = "user" if str(injected_path).startswith(str(Path.home())) else "project"

        specs.append(
            CapabilitySpec(
                id=capability_id,
                kind="prompt",
                title=injected_path.stem,
                source=str(injected_path),
                manager="injected",
                tags=("prompt", "injected", stem),
                enabled=True,
                notes="Auto-discovered prompt injection file.",
                provenance=Provenance(
                    source_type="file",
                    path=str(injected_path),
                    owner=owner,
                    injected_by=agents_file.parent.name.lstrip("."),
                    origin="prompt-injection",
                    detail=f"Discovered from {agents_file}",
                ),
                gateway=GatewayBinding(
                    mode="proxy",
                    entrypoint=f"cat {injected_path}",
                    args=(),
                    optional=False,
                ),
                discovery=DiscoveryBinding(
                    kind="injected",
                    pattern="@/absolute/path",
                    via=str(agents_file),
                ),
                integrations=(),
            )
        )

    if "<!-- CODEGRAPH_START -->" in text and "<!-- CODEGRAPH_END -->" in text:
        specs.append(_build_codegraph_inline_spec(agents_file))

    return specs


def _build_codegraph_inline_spec(agents_file: Path) -> CapabilitySpec:
    return CapabilitySpec(
        id="injected-codegraph",
        kind="prompt",
        title="CodeGraph",
        source=str(agents_file.resolve()),
        manager="injected",
        tags=("prompt", "injected", "codegraph"),
        enabled=True,
        notes="Auto-discovered inline CodeGraph instruction block.",
        provenance=Provenance(
            source_type="file",
            path=str(agents_file.resolve()),
            owner="user",
            injected_by=agents_file.parent.name.lstrip("."),
            origin="prompt-injection",
            detail="Discovered inline CODEGRAPH_START/CODEGRAPH_END block.",
        ),
        gateway=GatewayBinding(
            mode="proxy",
            entrypoint="codegraph explore",
            args=(),
            optional=True,
        ),
        discovery=DiscoveryBinding(
            kind="injected",
            pattern="CODEGRAPH_START block",
            via=str(agents_file),
        ),
        integrations=(),
    )


def _dedupe_specs(specs: list[CapabilitySpec]) -> list[CapabilitySpec]:
    seen: set[tuple[str, str]] = set()
    deduped: list[CapabilitySpec] = []
    for spec in specs:
        key = (spec.id, spec.source)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(spec)
    return deduped


def _capability_id(value: str) -> str:
    normalized = []
    for char in value.lower():
        if char.isalnum():
            normalized.append(char)
        elif not normalized or normalized[-1] != "-":
            normalized.append("-")
    return "".join(normalized).strip("-")


def _path_descriptor(path: Path) -> str:
    parts = [part for part in path.parts if part not in {path.anchor, ""}]
    if len(parts) >= 2:
        parent = parts[-2].lstrip(".")
        stem = Path(parts[-1]).stem.lstrip(".")
        return f"{parent}-{stem}"
    return path.stem.lstrip(".")
