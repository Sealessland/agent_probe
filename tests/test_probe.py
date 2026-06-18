from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from agent_probe.cli import build_parser
from agent_probe.registry import Registry, RegistryError
from agent_probe.tui import ProbeTUI


class RegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_home = os.environ.get("HOME")

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._old_home

    def test_loads_capability_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            os.environ["HOME"] = str(repo / "empty-home")
            (repo / "config").mkdir()
            (repo / "skills").mkdir()
            (repo / "skills" / "tool.md").write_text("x", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "capabilities": [
                            {
                                "id": "tool-a",
                                "kind": "skill",
                                "title": "Tool A",
                                "source": "skills/tool.md",
                                "manager": "project-skill",
                                "tags": ["core"],
                                "enabled": True,
                                "provenance": {
                                    "source_type": "file",
                                    "path": "skills/tool.md",
                                    "owner": "project",
                                    "origin": "project-local-skill"
                                },
                                "gateway": {"mode": "direct"},
                                "discovery": {"kind": "static"},
                                "integrations": []
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            catalog = Registry(repo).load()
            self.assertEqual(len(catalog.all()), 1)
            self.assertEqual(catalog.all()[0].spec.id, "tool-a")

    def test_rejects_repo_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            os.environ["HOME"] = str(repo / "empty-home")
            (repo / "config").mkdir()
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "capabilities": [
                            {
                                "id": "tool-a",
                                "kind": "skill",
                                "title": "Tool A",
                                "source": "../outside.md",
                                "manager": "project-skill",
                                "tags": [],
                                "enabled": True,
                                "provenance": {
                                    "source_type": "file",
                                    "path": "../outside.md",
                                    "owner": "project",
                                    "origin": "project-local-skill"
                                },
                                "gateway": {"mode": "direct"},
                                "discovery": {"kind": "static"},
                                "integrations": []
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(RegistryError):
                Registry(repo).load()

    def test_doctor_flags_missing_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            os.environ["HOME"] = str(repo / "empty-home")
            (repo / "config").mkdir()
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "capabilities": [
                            {
                                "id": "tool-a",
                                "kind": "prompt",
                                "title": "Tool A",
                                "source": "missing.md",
                                "manager": "injected",
                                "tags": ["prompt"],
                                "enabled": True,
                                "provenance": {
                                    "source_type": "file",
                                    "path": "missing.md",
                                    "owner": "project",
                                    "origin": "prompt-injection"
                                },
                                "gateway": {"mode": "direct"},
                                "discovery": {"kind": "static"},
                                "integrations": []
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            report = Registry(repo).doctor()
            self.assertFalse(report.ok)
            self.assertEqual(report.errors, [f"missing source path: {repo / 'missing.md'}"])

    def test_doctor_requires_provenance_origin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            os.environ["HOME"] = str(repo / "empty-home")
            (repo / "config").mkdir()
            (repo / "skills").mkdir()
            (repo / "skills" / "tool.md").write_text("x", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "capabilities": [
                            {
                                "id": "tool-a",
                                "kind": "skill",
                                "title": "Tool A",
                                "source": "skills/tool.md",
                                "manager": "project-skill",
                                "tags": ["core"],
                                "enabled": True,
                                "provenance": {
                                    "source_type": "file",
                                    "path": "skills/tool.md",
                                    "owner": "project",
                                    "origin": ""
                                },
                                "gateway": {"mode": "direct"},
                                "discovery": {"kind": "static"},
                                "integrations": []
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            report = Registry(repo).doctor()
            self.assertFalse(report.ok)
            self.assertIn("missing provenance origin on tool-a", report.errors)

    def test_cli_exposes_tui_command(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["tui"])
        self.assertEqual(args.command, "tui")

    def test_tui_initializes_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            os.environ["HOME"] = str(repo / "empty-home")
            (repo / "config").mkdir()
            (repo / "skills").mkdir()
            (repo / "skills" / "tool.md").write_text("x", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "capabilities": [
                            {
                                "id": "tool-a",
                                "kind": "skill",
                                "title": "Tool A",
                                "source": "skills/tool.md",
                                "manager": "project-skill",
                                "tags": ["core"],
                                "enabled": True,
                                "provenance": {
                                    "source_type": "file",
                                    "path": "skills/tool.md",
                                    "owner": "project",
                                    "origin": "project-local-skill"
                                },
                                "gateway": {"mode": "direct"},
                                "discovery": {"kind": "static"},
                                "integrations": []
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            tui = ProbeTUI(repo)
            tui._reload()
            self.assertEqual(len(tui.items), 1)
            self.assertEqual(tui.items[0].spec.id, "tool-a")

    def test_discovers_injected_rtk_from_user_agents_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            home = repo / "fake-home"
            (repo / "config").mkdir()
            (home / ".codex").mkdir(parents=True)
            injected = home / ".codex" / "RTK.md"
            injected.write_text("# RTK\nAlways prefix shell commands with `rtk`.\n", encoding="utf-8")
            (home / ".codex" / "AGENTS.md").write_text(f"@{injected}\n", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(json.dumps({"capabilities": []}), encoding="utf-8")

            os.environ["HOME"] = str(home)
            catalog = Registry(repo).load()

            self.assertTrue(any(item.spec.id == "injected-rtk" for item in catalog.all()))

    def test_discovers_inline_codegraph_block_from_agents_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            home = repo / "fake-home"
            (repo / "config").mkdir()
            (home / ".codex").mkdir(parents=True)
            (home / ".codex" / "AGENTS.md").write_text(
                "<!-- CODEGRAPH_START -->\nUse codegraph first.\n<!-- CODEGRAPH_END -->\n",
                encoding="utf-8",
            )
            (repo / "config" / "agents.json").write_text(json.dumps({"capabilities": []}), encoding="utf-8")

            os.environ["HOME"] = str(home)
            catalog = Registry(repo).load()

            capability = catalog.get("injected-codegraph")
            self.assertIsNotNone(capability)
            self.assertEqual(capability.spec.discovery.pattern, "CODEGRAPH_START block")

    def test_discovers_multiple_skill_files_with_unique_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            home = repo / "fake-home"
            (repo / "config").mkdir()
            (home / ".claude" / "skills" / "alpha").mkdir(parents=True)
            (home / ".claude" / "skills" / "beta").mkdir(parents=True)
            (home / ".claude" / "skills" / "alpha" / "SKILL.md").write_text("alpha", encoding="utf-8")
            (home / ".claude" / "skills" / "beta" / "SKILL.md").write_text("beta", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(json.dumps({"capabilities": []}), encoding="utf-8")

            os.environ["HOME"] = str(home)
            catalog = Registry(repo).load()
            ids = [item.spec.id for item in catalog.all()]

            self.assertIn("user-claude-skill-alpha-skill", ids)
            self.assertIn("user-claude-skill-beta-skill", ids)

    def test_suppression_hides_capability_by_default_and_keeps_audit_view(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            home = repo / "fake-home"
            (repo / "config").mkdir()
            (home / ".claude" / "skills" / "alpha").mkdir(parents=True)
            (home / ".claude" / "skills" / "alpha" / "SKILL.md").write_text("alpha", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "suppressions": [
                            {
                                "id": "hide-alpha",
                                "reason": "test suppression",
                                "ids": ["user-claude-skill-alpha-skill"]
                            }
                        ],
                        "capabilities": []
                    }
                ),
                encoding="utf-8",
            )

            os.environ["HOME"] = str(home)
            catalog = Registry(repo).load()

            self.assertIsNone(catalog.get("missing"))
            self.assertEqual(catalog.all(), [])
            all_items = catalog.all(include_suppressed=True)
            self.assertEqual(len(all_items), 1)
            self.assertTrue(all_items[0].spec.suppression.suppressed)
            self.assertEqual(all_items[0].spec.suppression.rule_id, "hide-alpha")

    def test_cli_list_supports_include_suppressed(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["list", "--include-suppressed"])
        self.assertTrue(args.include_suppressed)

    def test_native_mask_profile_suppresses_auto_discovered_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            home = repo / "fake-home"
            (repo / "config").mkdir()
            (home / ".codex").mkdir(parents=True)
            injected = home / ".codex" / "RTK.md"
            injected.write_text("# RTK\n", encoding="utf-8")
            (home / ".codex" / "AGENTS.md").write_text(f"@{injected}\n", encoding="utf-8")
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "suppression_profiles": [
                            {
                                "id": "native",
                                "suppressions": [
                                    {
                                        "id": "native-hide-injected",
                                        "discoveries": ["injected"]
                                    }
                                ]
                            }
                        ],
                        "capabilities": []
                    }
                ),
                encoding="utf-8",
            )

            os.environ["HOME"] = str(home)
            catalog = Registry(repo, mask_profile="native").load()

            self.assertEqual(catalog.all(), [])
            all_items = catalog.all(include_suppressed=True)
            self.assertGreaterEqual(len(all_items), 1)
            self.assertTrue(all(item.spec.suppression.suppressed for item in all_items))
            self.assertTrue(
                all(item.spec.suppression.rule_id == "native-hide-injected" for item in all_items)
            )

    def test_runtime_mask_recipes_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            os.environ["HOME"] = str(repo / "empty-home")
            (repo / "config").mkdir()
            (repo / "config" / "agents.json").write_text(
                json.dumps(
                    {
                        "runtime_masks": [
                            {
                                "agent": "claude",
                                "command": ["claude", "--bare"],
                                "masks": ["skills-auto-discovery"],
                                "verified": True
                            }
                        ],
                        "capabilities": []
                    }
                ),
                encoding="utf-8",
            )

            recipes = Registry(repo).runtime_masks()

            self.assertEqual(len(recipes), 1)
            self.assertEqual(recipes[0].agent, "claude")
            self.assertTrue(recipes[0].verified)
