"""CLI entrypoint for swiftui-ship-gate with Text, JSON, and SARIF 2.1.0 outputs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .rules import scan_project


def to_sarif(report: dict[str, Any]) -> dict[str, Any]:
    rules_map: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    for f in report["findings"]:
        rid = f["rule_id"]
        if rid not in rules_map:
            rules_map[rid] = {
                "id": rid,
                "shortDescription": {"text": f"{rid} ({f['guideline']})"},
                "help": {"text": f["remediation"]},
            }
        result: dict[str, Any] = {
            "ruleId": rid,
            "level": "error" if f["severity"] == "error" else "warning",
            "message": {"text": f"[{f['guideline']}] {f['message']}"},
        }
        if f["file"]:
            result["locations"] = [{
                "physicalLocation": {
                    "artifactLocation": {"uri": f["file"]},
                    "region": {"startLine": max(1, int(f["line"]))},
                }
            }]
        results.append(result)

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "swiftui-ship-gate",
                    "version": __version__,
                    "informationUri": "https://github.com/tj-nova-ltd/swiftui-ship-gate",
                    "rules": list(rules_map.values()),
                }
            },
            "results": results,
        }],
    }


def format_text(report: dict[str, Any]) -> str:
    lines = [
        f"swiftui-ship-gate v{__version__} — {report['project']} ({report['swiftFilesScanned']} Swift files scanned)",
        "=" * 68,
    ]
    for p in report["passed"]:
        lines.append(f"  [PASS]  {p}")
    for f in report["findings"]:
        tag = "[ERROR]" if f["severity"] == "error" else "[WARN] "
        loc = f" ({f['file']}:{f['line']})" if f["file"] else ""
        lines.append(f"  {tag} {f['rule_id']} [{f['guideline']}]{loc}: {f['message']}")
        lines.append(f"          Fix: {f['remediation']}")
    lines.append("-" * 68)
    lines.append(
        f"Result: {report['status']} ({report['errorCount']} error(s), {report['warnCount']} warning(s))"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="swiftui-ship-gate",
        description="Catch App Store rejections and SwiftUI defects in 2 seconds before Xcode archive.",
    )
    ap.add_argument("project_dir", help="Path to iOS SwiftUI project root")
    ap.add_argument("--format", choices=["text", "json", "sarif"], default="text", help="Report output format")
    ap.add_argument("--ignore", action="append", default=[], help="Rule ID to suppress (repeatable)")
    ap.add_argument("--strict", action="store_true", help="Exit 1 on warnings as well as errors")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    target = Path(args.project_dir)
    if not target.is_dir():
        print(f"Error: project directory not found: {target}", file=sys.stderr)
        return 2

    report = scan_project(target, ignored_rules=set(args.ignore))
    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif args.format == "sarif":
        print(json.dumps(to_sarif(report), indent=2, ensure_ascii=False))
    else:
        print(format_text(report))

    if report["errorCount"] > 0:
        return 1
    if args.strict and report["warnCount"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
