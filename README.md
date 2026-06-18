# agent-probe

**See every hidden layer your coding agent is running with. Mask what you do not trust. Keep the rest auditable.**

`agent-probe` is a zero-dependency TUI and CLI for auditing the non-native behavior around AI coding agents: prompt injections, skills, slash commands, MCP configs, rules, plugins, local settings, project overlays, and runtime mask recipes.

Modern coding agents are no longer just one binary and one prompt. They accumulate local instructions, project skills, user skills, MCP servers, hooks, plugins, prompt files, slash commands, and hidden startup context. That is powerful, but it also makes the environment hard to reason about.

`agent-probe` gives that environment a control plane.

## Why This Exists

Coding agents are becoming operating environments. The problem is that most of their behavior is configured outside the obvious CLI invocation.

You might think you are running a clean `claude`, `codex`, `kimi`, or `opencode` session, but the actual runtime can be shaped by:

- `AGENTS.md`, `CLAUDE.md`, and other startup instruction files
- prompt-injected files like `@/path/to/RTK.md`
- inline instruction blocks such as CodeGraph rules
- user-level and project-level skills
- MCP server configs
- slash commands
- local settings and rule files
- plugin metadata
- prompt bundles
- tool-specific home directories

`agent-probe` finds those overlays, gives each one provenance, and lets you decide what should be exposed, masked, or kept only for audit.

## What It Does

- Discovers non-native agent overlays across user and project scopes.
- Normalizes every discovered item into one capability catalog.
- Preserves provenance: owner, source path, injected-by agent, discovery pattern, and origin.
- Provides a TUI for interactive inspection.
- Provides CLI and JSON output for automation.
- Supports suppression policies so noisy or risky overlays can be masked from active views.
- Supports a `native` mask profile for a near-clean manager view.
- Tracks runtime mask recipes for different coding agents.
- Runs without a daemon, database, package install, or background sync.

## Current Agent Coverage

`agent-probe` currently scans overlay roots for:

- Claude Code: `.claude`
- Codex: `.codex`
- Kimi Code: `.kimi`
- OpenCode: `.opencode`
- generic project agent overlays: `.agents`

It does not treat the base CLI binary as the interesting object. The target is everything around the binary that changes behavior.

## Discovery Surface

`agent-probe` discovers:

- `AGENTS.md`
- `CLAUDE.md`
- `RTK.md`
- inline `CODEGRAPH_START` / `CODEGRAPH_END` blocks
- slash commands under `commands/**/*.md`
- skills under `skills/*/SKILL.md`
- skill-local `CLAUDE.md`
- skill-local `settings.json`
- skill-local `.mcp.json`
- user and project `mcp.json`
- `settings.json`
- `settings.local.json`
- `config.toml`
- plugin metadata under `plugins/*.json`
- prompt files under `prompts/*.md`
- rule files under `rules/*.rules`

## Quick Start

Run the TUI:

```bash
python3 -m agent_probe tui
```

List active capabilities:

```bash
python3 -m agent_probe list
```

Audit everything, including suppressed capabilities:

```bash
python3 -m agent_probe list --include-suppressed
```

Show one capability with full provenance:

```bash
python3 -m agent_probe show injected-codegraph
```

Check catalog health:

```bash
python3 -m agent_probe doctor
```

Show gateway-facing exposure:

```bash
python3 -m agent_probe gateway
```

Emit JSON:

```bash
python3 -m agent_probe list --json
```

## TUI

The TUI is built on Python's standard-library `curses`, so it works without installing a UI framework.

Keys:

- `j` / `k` or arrow keys: move
- `g` / `G`: jump to top or bottom
- `r`: reload catalog and doctor status
- `s`: toggle suppressed capabilities
- `q`: quit

The left pane shows the capability catalog. The right pane shows provenance, gateway, discovery, suppression, and integration metadata.

## Masking

Discovery and exposure are separate.

`agent-probe` can still detect an overlay while hiding it from the default manager and gateway views. Suppressed capabilities remain visible in audit mode.

Default view:

```bash
python3 -m agent_probe list
```

Audit view:

```bash
python3 -m agent_probe list --include-suppressed
```

Native manager profile:

```bash
python3 -m agent_probe --mask-profile native list
```

The `native` profile suppresses auto-discovered injected overlays from active manager views while preserving the full audit trail:

```bash
python3 -m agent_probe --mask-profile native list --include-suppressed
```

Suppression rules live in `config/agents.json` and can match:

- `ids`
- `kinds`
- `owners`
- `agents`
- `patterns`
- `discoveries`
- `source_prefixes`

## Runtime Mask Recipes

Manager masking controls what `agent-probe` exposes. Runtime masking depends on the coding agent.

Show known recipes:

```bash
python3 -m agent_probe runtime-masks
```

Current recipes:

- Claude Code: `claude --bare`
- Kimi Code: `kimi --skills-dir <empty-dir>`
- OpenCode: `opencode --pure`
- Codex: `CODEX_HOME=<empty-dir> codex`

Claude Code has been tested in this environment: a default Claude request saw the CodeGraph startup instruction, while `claude --bare` did not.

## Example Output

Active manager view under the native profile:

```text
ID                      KIND         MANAGER         DISCOVERY   GATEWAY   SOURCE
openspec-propose        skill        project-skill   static      direct    .codex/skills/openspec-propose/SKILL.md
openspec-explore-prompt prompt       injected        static      proxy     .kimi/skills/openspec-explore/SKILL.md
openspec-bootstrap      integration  integration     static      optional  openspec/config.yaml
```

Full audit view can still include user-level overlays such as:

```text
injected-rtk
injected-codegraph
user-claude-mcp-config-claude-mcp
user-codex-rule-file-rules-default
user-kimi-skill-react-frontend-skill
user-opencode-slash-command-commands-opsx-propose
```

## Data Model

Every capability has:

- `id`: stable identifier
- `kind`: `prompt`, `skill`, `integration`, or `bundle`
- `title`: human-readable name
- `source`: source file or directory
- `manager`: owner surface such as `injected`, `project-skill`, `integration`, or `catalog`
- `tags`: discovery labels
- `enabled`: active flag
- `provenance`: owner, origin, source path, and injected-by agent
- `discovery`: discovery kind, pattern, and source
- `gateway`: exposure mode and entrypoint
- `suppression`: mask status, rule id, and reason
- `integrations`: optional workflow hooks

## Design Principles

- No daemon.
- No database.
- No hidden writes during discovery.
- No dependency on agent vendor APIs.
- No execution of discovered overlays.
- File-based policy.
- Provenance first.
- Suppression without deletion.
- Auditability over magic.

## Project Layout

```text
agent-probe/
├── agent_probe/
│   ├── catalog.py
│   ├── cli.py
│   ├── discovery.py
│   ├── doctor.py
│   ├── models.py
│   ├── registry.py
│   ├── suppression.py
│   └── tui.py
├── config/
│   └── agents.json
├── tests/
│   └── test_probe.py
├── LICENSE
└── README.md
```

## Development

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

Run health check:

```bash
python3 -m agent_probe doctor --json
```

Run the TUI:

```bash
python3 -m agent_probe tui
```

## Roadmap

- More runtime mask adapters.
- Risk scoring for overlays.
- Better TUI filtering by kind, agent, owner, and warning state.
- Exportable audit reports.
- Optional project bootstrap integrations.
- Policy templates for clean-room agent sessions.

## License

MIT. See [LICENSE](LICENSE).
