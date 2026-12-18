import argparse
import json
from pathlib import Path

from softmage.doctor import doctor_report, format_doctor, format_status
from softmage.installer import init_project, install_project, uninstall_dry_run, uninstall_project
from softmage.validator import validate_project


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="softmage")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "install", "doctor", "validate", "status", "benchmark", "uninstall"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--path", type=Path, default=Path.cwd())
        if command == "doctor":
            sub.add_argument("--json", action="store_true", dest="as_json")
        if command == "uninstall":
            sub.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = args.path.resolve()
    try:
        if args.command == "init":
            created = init_project(root)
            print("Created: " + (", ".join(created) if created else "nothing; project already initialized"))
            return 0
        if args.command == "install":
            report = doctor_report(root)
            prerequisites = {check["name"]: check for check in report["checks"]}
            failures = [
                prerequisites[name]["detail"]
                for name in ("operating_system", "python", "git", "opencode")
                if prerequisites[name]["status"] != "PASS"
            ]
            if failures:
                print("Installation prerequisites failed: " + "; ".join(failures))
                return 1
            approved = False
            if (root / "opencode.jsonc").exists():
                approved = input("Merge SoftMage settings into existing opencode.jsonc after backup? [y/N] ").strip().lower() == "y"
            if not approved and (root / "opencode.jsonc").exists():
                print("Installation cancelled; existing configuration was not changed.")
                return 1
            created = install_project(root, approved=approved)
            print("Configured project-scoped OpenCode plugins and policies.")
            print("OpenCode will fetch the pinned plugin sources when it loads the configuration.")
            print("Created/backed up: " + (", ".join(created) if created else "no files"))
            return 0
        if args.command == "validate":
            issues = validate_project(root)
            print("Validation passed." if not issues else "\n".join(f"FAIL: {issue}" for issue in issues))
            return 0 if not issues else 1
        if args.command in ("doctor", "status"):
            report = doctor_report(root)
            if args.command == "status":
                print(format_status(root, report))
            elif args.as_json:
                print(json.dumps(report, indent=2))
            else:
                print(format_doctor(report))
            return 1 if any(check["status"] == "FAIL" for check in report["checks"]) else 0
        if args.command == "uninstall":
            files = uninstall_dry_run(root)
            if args.dry_run:
                print("Would remove SoftMage-managed files: " + (", ".join(files) if files else "none"))
                return 0
            if input("Remove only unchanged SoftMage-managed files and settings? [y/N] ").strip().lower() != "y":
                print("Uninstall cancelled.")
                return 1
            removed = uninstall_project(root, approved=True)
            print("Removed: " + (", ".join(removed) if removed else "nothing"))
            return 0
        if args.command == "benchmark":
            print("Benchmark orchestration is deferred to Phase 2.")
            return 2
    except (OSError, ValueError, PermissionError) as error:
        print(f"FAIL: {error}")
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
