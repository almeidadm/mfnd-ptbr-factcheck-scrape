"""Automated documentation and quality gates for CI and local verification."""

from __future__ import annotations

import argparse
import ast
import datetime
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Iterable

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]

_SKIP_DIRS = {".git", ".venv", "data", "logs", "build", "dist", "__pycache__"}
_FENCED_BLOCK_RE = re.compile(r"(```.*?```|~~~.*?~~~)", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")
_ORCID_RE = re.compile(r"^https://orcid\.org/\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_CONTRACT_EXACT_PATHS = {
    "src/factcheck_scrape/cli.py",
    "src/factcheck_scrape/schema.py",
    "src/factcheck_scrape/expectations.py",
    "src/factcheck_scrape/quality.py",
    "src/factcheck_scrape/exporter.py",
    "src/factcheck_scrape/runner.py",
    "src/factcheck_scrape/scheduler.py",
    "src/factcheck_scrape/reparser.py",
    "src/factcheck_scrape/raw_archive.py",
    "src/factcheck_scrape/verdict_map.py",
    "src/factcheck_scrape/verdict_map_v1.json",
}
_DOC_ROOT_FILES = {"README.md", "AGENTS.md", "CONTRIBUTING.md", "CHANGELOG.md"}


def _iter_markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*.md")):
        rel_parts = path.relative_to(root).parts
        if any(part in _SKIP_DIRS for part in rel_parts):
            continue
        files.append(path)
    return files


def _github_slug(heading: str) -> str:
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
    cleaned = cleaned.replace("`", "").replace("*", "").replace("_", "")
    cleaned = cleaned.strip().lower()
    out: list[str] = []
    for ch in cleaned:
        if ch in (" ", "-"):
            out.append("-")
        elif ch.isalnum():
            out.append(ch)
    return "".join(out)


def _extract_anchors(md_path: Path) -> set[str]:
    text = _FENCED_BLOCK_RE.sub("", md_path.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    anchors: set[str] = set()
    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if not match:
            continue
        base = _github_slug(match.group(1))
        idx = counts.get(base, 0)
        counts[base] = idx + 1
        anchors.add(base if idx == 0 else f"{base}-{idx}")
    return anchors


def check_markdown_links(root: Path = REPO_ROOT) -> list[str]:
    """Validate relative file links and heading anchors across all Markdown files."""
    resolved_root = root.resolve()
    errors: list[str] = []
    anchor_cache: dict[Path, set[str]] = {}

    for md_file in _iter_markdown_files(resolved_root):
        raw = md_file.read_text(encoding="utf-8")
        cleaned = _INLINE_CODE_RE.sub("", _FENCED_BLOCK_RE.sub("", raw))
        rel_md = md_file.relative_to(resolved_root)

        for match in _MD_LINK_RE.finditer(cleaned):
            href = match.group(1).strip().split()[0].strip("<>")
            if not href or href.startswith(("http://", "https://", "mailto:")):
                continue

            if "#" in href:
                target_part, anchor = href.split("#", 1)
            else:
                target_part, anchor = href, ""

            target = (
                md_file if target_part == "" else (md_file.parent / target_part).resolve()
            )
            try:
                target.relative_to(resolved_root)
            except ValueError:
                errors.append(f"{rel_md}: link escapes repository root -> {href}")
                continue

            if not target.exists():
                errors.append(f"{rel_md}: broken link target -> {href}")
                continue

            if anchor and target.suffix.lower() == ".md":
                if target not in anchor_cache:
                    anchor_cache[target] = _extract_anchors(target)
                if anchor not in anchor_cache[target]:
                    errors.append(f"{rel_md}: missing heading anchor -> {href}")

    return errors


def check_schema_freshness(root: Path = REPO_ROOT) -> list[str]:
    """Verify ``docs/schema.json`` matches ``generate_json_schema()`` byte-for-byte."""
    from jsonschema import Draft202012Validator

    from factcheck_scrape.schema import generate_json_schema

    schema_path = root / "docs" / "schema.json"
    if not schema_path.exists():
        return [
            "docs/schema.json is missing. Regenerate with: "
            'python -c "from factcheck_scrape.schema import write_json_schema; '
            'write_json_schema()"'
        ]

    generated = generate_json_schema()
    Draft202012Validator.check_schema(generated)
    expected = json.dumps(generated, indent=2, ensure_ascii=False) + "\n"
    actual = schema_path.read_text(encoding="utf-8")
    if actual != expected:
        return [
            "docs/schema.json is out of date with src/factcheck_scrape/schema.py. "
            "Regenerate with: "
            'python -c "from factcheck_scrape.schema import write_json_schema; '
            'write_json_schema()"'
        ]
    return []


def _check_class_docstrings(
    cls_node: ast.ClassDef,
    rel_path: Path,
    prefix: str,
) -> tuple[int, list[str]]:
    total = 0
    missing: list[str] = []
    qual = f"{prefix}.{cls_node.name}" if prefix else cls_node.name
    for item in cls_node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not item.name.startswith("_"):
                total += 1
                if not ast.get_docstring(item):
                    missing.append(f"{rel_path}:{item.lineno} {qual}.{item.name}")
        elif isinstance(item, ast.ClassDef) and not item.name.startswith("_"):
            total += 1
            if not ast.get_docstring(item):
                missing.append(f"{rel_path}:{item.lineno} class {qual}.{item.name}")
            sub_total, sub_missing = _check_class_docstrings(item, rel_path, qual)
            total += sub_total
            missing.extend(sub_missing)
    return total, missing


def check_public_docstrings(src_dir: Path | None = None) -> tuple[int, int, list[str]]:
    """Verify 100% AST docstring coverage for modules and public symbols."""
    target_dir = src_dir or (REPO_ROOT / "src" / "factcheck_scrape")
    base_root = target_dir.parent.parent if target_dir.name == "factcheck_scrape" else target_dir
    total = 0
    missing: list[str] = []

    for py_file in sorted(target_dir.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        rel_path = py_file.relative_to(base_root)
        total += 1
        if not ast.get_docstring(tree):
            missing.append(f"{rel_path}: <module>")

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    total += 1
                    if not ast.get_docstring(node):
                        missing.append(f"{rel_path}:{node.lineno} {node.name}")
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                total += 1
                if not ast.get_docstring(node):
                    missing.append(f"{rel_path}:{node.lineno} class {node.name}")
                sub_total, sub_missing = _check_class_docstrings(node, rel_path, "")
                total += sub_total
                missing.extend(sub_missing)

    return total - len(missing), total, missing


def check_citation(root: Path = REPO_ROOT) -> list[str]:
    """Validate ``CITATION.cff`` against CFF 1.2.0 required fields and formats."""
    cff_path = root / "CITATION.cff"
    if not cff_path.exists():
        return ["CITATION.cff is missing"]

    data = yaml.safe_load(cff_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return ["CITATION.cff must parse to a YAML mapping"]

    errors: list[str] = []
    if data.get("cff-version") != "1.2.0":
        errors.append("CITATION.cff: cff-version must be '1.2.0'")

    for key in ("message", "title", "version", "license"):
        val = data.get(key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"CITATION.cff: '{key}' must be a non-empty string")

    if data.get("type") not in {"software", "dataset"}:
        errors.append("CITATION.cff: 'type' must be 'software' or 'dataset'")

    repo_url = data.get("repository-code")
    if not isinstance(repo_url, str) or not repo_url.startswith("https://"):
        errors.append("CITATION.cff: 'repository-code' must start with 'https://'")

    date_released = data.get("date-released")
    if isinstance(date_released, datetime.date) and not isinstance(
        date_released, datetime.datetime
    ):
        pass
    elif isinstance(date_released, str) and _DATE_RE.match(date_released):
        try:
            datetime.date.fromisoformat(date_released)
        except ValueError:
            errors.append("CITATION.cff: 'date-released' is not a valid calendar date")
    else:
        errors.append("CITATION.cff: 'date-released' must be YYYY-MM-DD")

    authors = data.get("authors")
    if not isinstance(authors, list) or not authors:
        errors.append("CITATION.cff: 'authors' must be a non-empty list")
    else:
        for idx, author in enumerate(authors):
            if not isinstance(author, dict):
                errors.append(f"CITATION.cff: authors[{idx}] must be a mapping")
                continue
            has_name = isinstance(author.get("name"), str) and bool(author["name"].strip())
            has_split = (
                isinstance(author.get("family-names"), str)
                and bool(author["family-names"].strip())
                and isinstance(author.get("given-names"), str)
                and bool(author["given-names"].strip())
            )
            if not (has_name or has_split):
                errors.append(
                    f"CITATION.cff: authors[{idx}] needs 'name' or 'family-names' + 'given-names'"
                )
            orcid = author.get("orcid")
            if orcid is not None and (not isinstance(orcid, str) or not _ORCID_RE.match(orcid)):
                errors.append(f"CITATION.cff: authors[{idx}].orcid is invalid: {orcid!r}")

    if "keywords" in data:
        keywords = data["keywords"]
        if not isinstance(keywords, list) or not keywords or any(
            not isinstance(kw, str) or not kw.strip() for kw in keywords
        ):
            errors.append("CITATION.cff: 'keywords' must be a non-empty list of strings")

    pyproject_path = root / "pyproject.toml"
    if pyproject_path.exists():
        pyproject_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        pkg_version = pyproject_data.get("project", {}).get("version")
        cff_version = data.get("version")
        if pkg_version and cff_version and pkg_version != cff_version:
            errors.append(
                f"CITATION.cff: version ({cff_version!r}) != pyproject.toml ({pkg_version!r})"
            )

    init_path = root / "src" / "factcheck_scrape" / "__init__.py"
    if init_path.exists():
        from factcheck_scrape import __version__ as init_version

        cff_version = data.get("version")
        if cff_version and init_version != cff_version:
            errors.append(
                f"CITATION.cff: version ({cff_version!r}) != __init__.py ({init_version!r})"
            )

    return errors


def _is_contract_sensitive(path_str: str) -> bool:
    if path_str in _CONTRACT_EXACT_PATHS:
        return True
    if path_str.startswith("src/factcheck_scrape/spiders/") and path_str.endswith(".py"):
        return True
    if path_str.startswith("configs/") and path_str.endswith((".yaml", ".yml", ".json")):
        return True
    return False


def _is_documentation_path(path_str: str) -> bool:
    if path_str in _DOC_ROOT_FILES:
        return True
    return path_str.startswith("docs/") and path_str.endswith(".md")


def check_co_change(
    *,
    changed_files: Iterable[str] | None = None,
    base: str | None = None,
    head: str = "HEAD",
    skip: bool = False,
    root: Path = REPO_ROOT,
) -> list[str]:
    """Ensure contract-sensitive changes include documentation updates."""
    if skip or os.environ.get("SKIP_DOCS_COCHANGE", "").lower() == "true":
        return []

    if changed_files is None:
        if not base:
            return ["co-change requires --base <ref> or --files <path ...>"]
        proc = subprocess.run(
            ["git", "-C", str(root), "diff", "--name-only", f"{base}...{head}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return [f"git diff failed: {proc.stderr.strip()}"]
        files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    else:
        files = [f.strip() for f in changed_files if f.strip()]

    sensitive = [f for f in files if _is_contract_sensitive(f)]
    if not sensitive:
        return []

    has_docs = any(_is_documentation_path(f) for f in files)
    if has_docs:
        return []

    joined = ", ".join(sorted(sensitive))
    return [
        "Contract-sensitive files changed without documentation updates: "
        f"{joined}. Update corresponding docs in docs/, README.md, AGENTS.md, "
        "or CHANGELOG.md (or apply PR label 'skip-docs-check' for internal-only refactors)."
    ]


def _run_and_report(label: str, errors: list[str]) -> bool:
    if errors:
        print(f"[FAIL] {label}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return False
    print(f"[OK] {label}")
    return True


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for automated documentation and quality gates."""
    parser = argparse.ArgumentParser(description="Automated documentation and quality gates")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("links", help="Check Markdown relative links and anchors")
    subparsers.add_parser("schema", help="Check docs/schema.json freshness")
    subparsers.add_parser("docstrings", help="Check 100% AST public docstring coverage")
    subparsers.add_parser("citation", help="Validate CITATION.cff metadata")

    co_parser = subparsers.add_parser("co-change", help="Check PR docs co-change gate")
    co_parser.add_argument("--base", default=None, help="Base git ref/SHA")
    co_parser.add_argument("--head", default="HEAD", help="Head git ref/SHA")
    co_parser.add_argument("--files", nargs="*", default=None, help="Explicit changed files list")
    co_parser.add_argument("--skip", action="store_true", help="Skip co-change check")

    subparsers.add_parser("all", help="Run links, schema, docstrings, and citation checks")

    args = parser.parse_args(argv)

    if args.command == "links":
        return 0 if _run_and_report("Markdown links", check_markdown_links()) else 1

    if args.command == "schema":
        return 0 if _run_and_report("Schema freshness", check_schema_freshness()) else 1

    if args.command == "docstrings":
        documented, total, missing = check_public_docstrings()
        pct = (documented / total * 100.0) if total else 100.0
        print(f"AST public docstrings: {documented}/{total} ({pct:.1f}%)")
        return 0 if _run_and_report("Public docstrings", missing) else 1

    if args.command == "citation":
        return 0 if _run_and_report("CITATION.cff", check_citation()) else 1

    if args.command == "co-change":
        if args.skip or os.environ.get("SKIP_DOCS_COCHANGE", "").lower() == "true":
            print("[SKIP] Docs co-change gate skipped.")
            return 0
        errs = check_co_change(
            changed_files=args.files,
            base=args.base,
            head=args.head,
            skip=args.skip,
        )
        return 0 if _run_and_report("Docs co-change", errs) else 1

    if args.command == "all":
        ok = True
        ok &= _run_and_report("Markdown links", check_markdown_links())
        ok &= _run_and_report("Schema freshness", check_schema_freshness())
        documented, total, missing = check_public_docstrings()
        pct = (documented / total * 100.0) if total else 100.0
        print(f"AST public docstrings: {documented}/{total} ({pct:.1f}%)")
        ok &= _run_and_report("Public docstrings", missing)
        ok &= _run_and_report("CITATION.cff", check_citation())
        return 0 if ok else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
