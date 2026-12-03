from pathlib import Path
from types import SimpleNamespace

import factcheck_scrape.runner as runner_mod
from factcheck_scrape.runner import _run_spider_subprocess, build_settings, run_all_spiders


def test_build_settings_has_rate_limiting():
    settings = build_settings(Path("data"), "test-run")

    assert settings.get("DOWNLOAD_DELAY") == 1.0
    assert settings.get("RANDOMIZE_DOWNLOAD_DELAY") is True
    assert settings.get("CONCURRENT_REQUESTS_PER_DOMAIN") == 2
    assert settings.get("AUTOTHROTTLE_ENABLED") is True
    assert settings.get("AUTOTHROTTLE_START_DELAY") == 1.0
    assert settings.get("AUTOTHROTTLE_MAX_DELAY") == 10.0
    assert settings.get("AUTOTHROTTLE_TARGET_CONCURRENCY") == 1.5


def test_build_settings_has_retry():
    settings = build_settings(Path("data"), "test-run")

    assert settings.get("RETRY_TIMES") == 3
    assert settings.get("RETRY_HTTP_CODES") == [500, 502, 503, 504]


def test_build_settings_robotstxt_obey_false():
    settings = build_settings(Path("data"), "test-run")

    assert settings.get("ROBOTSTXT_OBEY") is True


def test_run_spider_subprocess_forwards_flags(monkeypatch) -> None:
    commands: list[list[str]] = []

    def fake_run(cmd, check=False):
        commands.append(cmd)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(runner_mod.subprocess, "run", fake_run)

    _run_spider_subprocess(
        "agencia_lupa",
        "data",
        "run-1",
        False,
        obey_robots=False,
        max_items=15,
    )
    assert "--ignore-robots" in commands[0]
    assert "--max-items" in commands[0]
    idx = commands[0].index("--max-items")
    assert commands[0][idx + 1] == "15"

    _run_spider_subprocess("agencia_lupa", "data", "run-2", False)
    assert "--ignore-robots" not in commands[1]
    assert "--max-items" not in commands[1]


def test_run_all_spiders_forwards_obey_robots_and_max_items(monkeypatch, tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    calls: list[tuple] = []

    def fake_sub(name, data_dir, run_id, ignore_seen, mode, obey_robots, max_items):
        calls.append((name, obey_robots, max_items))
        return name, 0

    monkeypatch.setattr(runner_mod, "ProcessPoolExecutor", ThreadPoolExecutor)
    monkeypatch.setattr(runner_mod, "list_spiders", lambda: ["agencia_lupa", "aos_fatos"])
    monkeypatch.setattr(runner_mod, "_run_spider_subprocess", fake_sub)
    monkeypatch.setattr(runner_mod, "configure_logging", lambda *a, **kw: None)

    run_all_spiders(tmp_path, "run-all-1", obey_robots=False, max_items=10, max_parallel=1)
    assert sorted(calls) == [("agencia_lupa", False, 10), ("aos_fatos", False, 10)]
