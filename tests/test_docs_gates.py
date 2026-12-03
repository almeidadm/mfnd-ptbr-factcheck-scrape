from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_check_docs():
    spec = importlib.util.spec_from_file_location(
        "check_docs", REPO_ROOT / "scripts" / "check_docs.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_markdown_links_pass_on_repo() -> None:
    cd = _load_check_docs()
    assert cd.check_markdown_links(REPO_ROOT) == []


def test_markdown_links_catches_broken_link_and_anchor(tmp_path: Path) -> None:
    cd = _load_check_docs()
    (tmp_path / "target.md").write_text("# Valid Heading\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "[ok](target.md#valid-heading)\n"
        "[bad_file](missing.md)\n"
        "[bad_anchor](target.md#nonexistent)\n"
        "[ext](https://example.com/nope)\n"
        "```markdown\n[ignored](does-not-exist.md)\n```\n",
        encoding="utf-8",
    )
    errors = cd.check_markdown_links(tmp_path)
    assert len(errors) == 2
    assert any("missing.md" in e for e in errors)
    assert any("target.md#nonexistent" in e for e in errors)


def test_schema_freshness_passes_and_catches_stale(tmp_path: Path) -> None:
    cd = _load_check_docs()
    assert cd.check_schema_freshness(REPO_ROOT) == []

    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "schema.json").write_text('{"stale": true}\n', encoding="utf-8")
    errors = cd.check_schema_freshness(tmp_path)
    assert len(errors) == 1
    assert "out of date" in errors[0]


def test_public_docstrings_100_percent_and_catches_missing(tmp_path: Path) -> None:
    cd = _load_check_docs()
    documented, total, missing = cd.check_public_docstrings()
    assert total > 0
    assert documented == total
    assert missing == []

    pkg = tmp_path / "factcheck_scrape"
    pkg.mkdir()
    (pkg / "sample.py").write_text(
        '"""Module doc."""\n\n'
        "def public_missing():\n    pass\n\n"
        "def _private_ok():\n    pass\n\n"
        "class PublicClass:\n"
        "    def __init__(self):\n        pass\n"
        "    def method_missing(self):\n        pass\n",
        encoding="utf-8",
    )
    doc_cnt, tot_cnt, miss = cd.check_public_docstrings(pkg)
    assert tot_cnt == 4
    assert doc_cnt == 1
    assert len(miss) == 3


def test_citation_passes_and_catches_invalid(tmp_path: Path) -> None:
    cd = _load_check_docs()
    assert cd.check_citation(REPO_ROOT) == []

    (tmp_path / "CITATION.cff").write_text(
        'cff-version: "1.2.0"\n'
        'message: "Cite"\n'
        'title: "Test"\n'
        "type: software\n"
        'version: "2.0.0"\n'
        'date-released: "2026-13-45"\n'
        "license: MIT\n"
        'repository-code: "https://github.com/example/repo"\n'
        "authors:\n"
        '  - family-names: "Doe"\n'
        '    given-names: "Jane"\n'
        '    orcid: "https://orcid.org/bad"\n',
        encoding="utf-8",
    )
    errors = cd.check_citation(tmp_path)
    assert any("date-released" in e for e in errors)
    assert any("orcid" in e for e in errors)


def test_version_alignment_and_citation_drift(tmp_path: Path) -> None:
    import factcheck_scrape

    assert factcheck_scrape.__version__ == "2.0.0"

    cd = _load_check_docs()
    (tmp_path / "CITATION.cff").write_text(
        'cff-version: "1.2.0"\n'
        'message: "Cite"\n'
        'title: "Test"\n'
        "type: software\n"
        'version: "2.0.0"\n'
        'date-released: "2026-12-02"\n'
        "license: MIT\n"
        'repository-code: "https://github.com/example/repo"\n'
        "authors:\n"
        '  - family-names: "Doe"\n'
        '    given-names: "Jane"\n',
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n', encoding="utf-8")
    errors = cd.check_citation(tmp_path)
    assert any("pyproject.toml" in e for e in errors)


def test_co_change_gate_rules() -> None:
    cd = _load_check_docs()
    assert cd.check_co_change(changed_files=["src/factcheck_scrape/cli.py"]) != []
    assert cd.check_co_change(changed_files=["configs/schedule.yaml"]) != []
    assert (
        cd.check_co_change(
            changed_files=["src/factcheck_scrape/cli.py", "docs/reference/cli.md"]
        )
        == []
    )
    assert cd.check_co_change(changed_files=["tests/test_cli.py"]) == []
    assert cd.check_co_change(changed_files=["src/factcheck_scrape/cli.py"], skip=True) == []
