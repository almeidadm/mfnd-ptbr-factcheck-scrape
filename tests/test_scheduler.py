from __future__ import annotations

from pathlib import Path

from apscheduler.triggers.cron import CronTrigger

from factcheck_scrape.runner import list_spiders
from factcheck_scrape.scheduler import load_schedule, schedule_jobs

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_schedule_yaml_covers_all_10_active_spiders() -> None:
    cfg = load_schedule(REPO_ROOT / "configs" / "schedule.yaml")
    jobs = cfg["jobs"]
    assert len(jobs) == 10

    names = [j["name"] for j in jobs]
    assert len(names) == len(set(names))

    spiders = {j["spider"] for j in jobs}
    assert spiders == set(list_spiders())

    for job in jobs:
        assert job["enabled"] is False
        CronTrigger.from_crontab(job["cron"])


def test_schedule_jobs_skips_disabled_and_registers_enabled(tmp_path: Path) -> None:
    default_sched = schedule_jobs(REPO_ROOT / "configs" / "schedule.yaml", tmp_path)
    assert default_sched.get_jobs() == []

    custom = tmp_path / "schedule.yaml"
    custom.write_text(
        'timezone: "America/Sao_Paulo"\n'
        "jobs:\n"
        "  - name: active_job\n"
        "    spider: agencia_lupa\n"
        '    cron: "0 7 * * *"\n'
        "    enabled: true\n"
        "  - name: disabled_job\n"
        "    spider: aos_fatos\n"
        '    cron: "10 7 * * *"\n'
        "    enabled: false\n",
        encoding="utf-8",
    )
    sched = schedule_jobs(custom, tmp_path)
    registered = sched.get_jobs()
    assert len(registered) == 1
    assert registered[0].id == "active_job"
