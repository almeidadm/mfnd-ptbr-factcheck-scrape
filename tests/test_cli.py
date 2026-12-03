import sys

import factcheck_scrape.cli as cli_mod
from factcheck_scrape.cli import build_parser, main


def test_cli_parse_run():
    parser = build_parser()
    args = parser.parse_args(["run", "--spider", "reuters_fact_check"])
    assert args.command == "run"
    assert args.spider == "reuters_fact_check"


def test_cli_parse_run_with_ignore_existing_seen_state():
    parser = build_parser()
    args = parser.parse_args(["run", "--spider", "observador", "--ignore-existing-seen-state"])

    assert args.command == "run"
    assert args.spider == "observador"
    assert args.ignore_existing_seen_state is True


def test_cli_run_all_forwards_max_items_and_ignore_robots(monkeypatch) -> None:
    captured: dict = {}

    def fake_run_all_spiders(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(cli_mod, "run_all_spiders", fake_run_all_spiders)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "factcheck-scrape",
            "run",
            "--spider",
            "all",
            "--max-items",
            "15",
            "--ignore-robots",
            "--max-parallel",
            "2",
        ],
    )
    main()
    assert captured["obey_robots"] is False
    assert captured["max_items"] == 15
    assert captured["max_parallel"] == 2


def test_cli_run_all_defaults(monkeypatch) -> None:
    captured: dict = {}

    def fake_run_all_spiders(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(cli_mod, "run_all_spiders", fake_run_all_spiders)
    monkeypatch.setattr(sys, "argv", ["factcheck-scrape", "run", "--spider", "all"])
    main()
    assert captured["obey_robots"] is True
    assert captured["max_items"] is None
