from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .registry import Registry, RegistryError
from .tui import run_tui


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-probe",
        description="Observe and manage project-local agent capabilities.",
    )
    parser.add_argument(
        "--repo-root",
        default=str(Path.cwd()),
        help="Repository root containing config/agents.json",
    )
    parser.add_argument(
        "--mask-profile",
        default="default",
        help="Suppression profile to apply, for example default or native",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List registered capabilities")
    list_parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    list_parser.add_argument("--enabled-only", action="store_true", help="Show only enabled capabilities")
    list_parser.add_argument("--include-suppressed", action="store_true", help="Include suppressed capabilities")

    show_parser = subparsers.add_parser("show", help="Show one registered capability")
    show_parser.add_argument("capability_id", help="Registered capability id")

    doctor_parser = subparsers.add_parser("doctor", help="Validate registrations")
    doctor_parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")

    gateway_parser = subparsers.add_parser("gateway", help="Show gateway-facing exposure")
    gateway_parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    gateway_parser.add_argument("--enabled-only", action="store_true", help="Show only enabled capabilities")
    gateway_parser.add_argument("--include-suppressed", action="store_true", help="Include suppressed capabilities")

    runtime_masks_parser = subparsers.add_parser("runtime-masks", help="Show runtime mask recipes")
    runtime_masks_parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")

    subparsers.add_parser("tui", help="Launch terminal UI")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    registry = Registry(repo_root=Path(args.repo_root), mask_profile=args.mask_profile)

    try:
        if args.command == "list":
            catalog = registry.load()
            if args.json:
                print(
                    catalog.to_json(
                        enabled_only=args.enabled_only,
                        include_suppressed=args.include_suppressed,
                    )
                )
                return 0

            rows = catalog.summary_rows(
                enabled_only=args.enabled_only,
                include_suppressed=args.include_suppressed,
            )
            if not rows:
                print("No capabilities registered.")
                return 0

            print("ID\tKIND\tMANAGER\tDISCOVERY\tGATEWAY\tSOURCE")
            for row in rows:
                print("\t".join(row))
            return 0

        if args.command == "show":
            catalog = registry.load()
            capability = catalog.get(args.capability_id)
            if capability is None:
                print(f"Capability not found: {args.capability_id}", file=sys.stderr)
                return 1
            print(json.dumps(capability.to_dict(), indent=2, ensure_ascii=True))
            return 0

        if args.command == "doctor":
            report = registry.doctor()
            if args.json:
                print(
                    json.dumps(
                        {"ok": report.ok, "errors": report.errors, "warnings": report.warnings},
                        indent=2,
                        ensure_ascii=True,
                    )
                )
                return 0 if report.ok else 1

            status = "ok" if report.ok else "failed"
            print(f"Doctor: {status}")
            if report.errors:
                print("Errors:")
                for error in report.errors:
                    print(f"- {error}")
            if report.warnings:
                print("Warnings:")
                for warning in report.warnings:
                    print(f"- {warning}")
            return 0 if report.ok else 1

        if args.command == "gateway":
            catalog = registry.load()
            payload = []
            for capability in catalog.all(
                enabled_only=args.enabled_only,
                include_suppressed=args.include_suppressed,
            ):
                payload.append(
                    {
                        "id": capability.spec.id,
                        "title": capability.spec.title,
                        "kind": capability.spec.kind,
                        "gateway": capability.spec.gateway.to_dict(),
                        "provenance": capability.spec.provenance.to_dict(),
                        "integrations": [item.to_dict() for item in capability.spec.integrations],
                    }
                )

            if args.json:
                print(json.dumps(payload, indent=2, ensure_ascii=True))
                return 0

            if not payload:
                print("No gateway capabilities registered.")
                return 0

            for item in payload:
                print(
                    f"{item['id']}\t{item['kind']}\t{item['gateway']['mode']}\t"
                    f"{item['provenance']['origin']}"
                )
            return 0

        if args.command == "runtime-masks":
            recipes = registry.runtime_masks()
            if args.json:
                print(json.dumps([recipe.to_dict() for recipe in recipes], indent=2, ensure_ascii=True))
                return 0
            if not recipes:
                print("No runtime mask recipes registered.")
                return 0
            print("AGENT\tVERIFIED\tCOMMAND\tMASKS")
            for recipe in recipes:
                print(
                    f"{recipe.agent}\t{str(recipe.verified).lower()}\t"
                    f"{' '.join(recipe.command)}\t{','.join(recipe.masks)}"
                )
            return 0

        if args.command == "tui":
            return run_tui(Path(args.repo_root), mask_profile=args.mask_profile)
    except (RegistryError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"Registry error: {exc}", file=sys.stderr)
        return 1

    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
