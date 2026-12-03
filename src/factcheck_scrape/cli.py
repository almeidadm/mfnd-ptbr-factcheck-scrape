"""Command-line interface (``factcheck-scrape``) for collection, QA, and export."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .expectations import validate_run
from .exporter import export_frame
from .logging import configure_logging, get_logger
from .quality import analyze_run, evaluate_slas, format_quality_text
from .reparser import reparse_from_raw
from .report import format_report_text, generate_report
from .runner import list_spiders, run_all_spiders, run_spider
from .scheduler import run_schedule
from .utils import generate_run_id


def build_parser() -> argparse.ArgumentParser:
    """Build and return the ``factcheck-scrape`` argument parser with all 8 subcommands."""
    parser = argparse.ArgumentParser(prog="factcheck-scrape")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Executa spiders manualmente")
    run_parser.add_argument("--spider", required=True, help="Nome da spider ou 'all'")
    run_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")
    run_parser.add_argument("--run-id", default=None, help="Run ID (opcional)")
    run_parser.add_argument(
        "--ignore-existing-seen-state",
        action="store_true",
        help="Ignora o estado historico de deduplicacao para permitir uma recolheita completa",
    )
    run_parser.add_argument(
        "--max-parallel",
        type=int,
        default=None,
        help="Maximo de spiders em paralelo (usado com --spider all, default: 4)",
    )
    run_parser.add_argument(
        "--mode",
        choices=["incremental", "backfill"],
        default="incremental",
        help="Modo de deduplicacao (incremental ou backfill)",
    )
    run_parser.add_argument(
        "--ignore-robots",
        action="store_true",
        help="Desativa ROBOTSTXT_OBEY (opt-in; padrao e True)",
    )
    run_parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Limite maximo de itens coletados por spider (CLOSESPIDER_ITEMCOUNT)",
    )

    schedule_parser = subparsers.add_parser("schedule", help="Agenda spiders via APScheduler")
    schedule_parser.add_argument(
        "--config",
        default="configs/schedule.yaml",
        help="Caminho do arquivo de agendamento",
    )
    schedule_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")

    list_parser = subparsers.add_parser("list", help="Lista spiders disponiveis")
    list_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")

    quality_parser = subparsers.add_parser("quality", help="Metricas de qualidade por spider")
    quality_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")
    quality_parser.add_argument(
        "--run-id", default=None, help="Run ID especifico (default: mais recente)"
    )
    quality_parser.add_argument(
        "--json", action="store_true", dest="json_output", help="Saida em formato JSON"
    )
    quality_parser.add_argument(
        "--strict", action="store_true", help="Falha com exit code 1 se violar SLAs"
    )

    reparse_parser = subparsers.add_parser("reparse", help="Re-parseia snapshots raw offline")
    reparse_parser.add_argument("--from-raw", action="store_true", required=True)
    reparse_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")
    reparse_parser.add_argument("--agency", default=None, help="Filtrar por agency_id")
    reparse_parser.add_argument("--run-id", default=None, help="Run ID (opcional)")

    export_parser = subparsers.add_parser("export-frame", help="Exporta snapshot dual-tier")
    export_parser.add_argument("--tier", choices=["open", "internal"], required=True)
    export_parser.add_argument("--version", required=True, help="Ex: frame_v2_20261202")
    export_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")
    export_parser.add_argument("--out-dir", default=None, help="Diretorio de saida")

    validate_parser = subparsers.add_parser("validate", help="Portao de qualidade de dados v2")
    validate_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")
    validate_parser.add_argument("--run-id", default=None, help="Run ID (default: mais recente)")
    validate_parser.add_argument("--suite", default=None, help="Caminho do YAML de expectativas")
    validate_parser.add_argument("--strict", action="store_true", help="Exit code 1 se falhar")
    validate_parser.add_argument("--json", action="store_true", dest="json_output")
    validate_parser.add_argument("--report-out", default=None, help="Salvar relatorio JSON")

    report_parser = subparsers.add_parser("report", help="Relatorio das ultimas execucoes")
    report_parser.add_argument("--data-dir", default="data", help="Diretorio para dados")
    report_parser.add_argument(
        "--count", type=int, default=1, help="Numero de runs recentes a incluir"
    )
    report_parser.add_argument(
        "--json", action="store_true", dest="json_output", help="Saida em formato JSON"
    )

    return parser


def main() -> None:
    """Parse CLI arguments and dispatch the selected subcommand.

    Exits with status code ``1`` when ``--strict`` fails in ``validate`` or ``quality``.
    """
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "list":
        configure_logging("list", Path("logs"))
        logger = get_logger("cli")
        names = list_spiders()
        logger.info("spider_list", spiders=names)
        for name in names:
            print(name)
        return

    if args.command == "schedule":
        data_dir = Path(args.data_dir)
        run_schedule(Path(args.config), data_dir)
        return

    if args.command == "quality":
        import json as json_mod

        from .report import find_latest_runs

        data_dir = Path(args.data_dir)
        if args.run_id:
            run_dir = data_dir / "runs" / args.run_id
        else:
            latest = find_latest_runs(data_dir, count=1)
            if not latest:
                print("No runs found.")
                return
            run_dir = latest[0].parent
        quality = analyze_run(run_dir)
        if args.json_output:
            print(json_mod.dumps(
                {k: v.to_dict() for k, v in quality.items()},
                indent=2,
                ensure_ascii=False,
            ))
        else:
            print(format_quality_text(quality))
        if args.strict:
            violations = evaluate_slas(quality)
            if violations:
                for msg in violations:
                    print(f"SLA VIOLATION: {msg}", file=sys.stderr)
                sys.exit(1)
        return

    if args.command == "reparse":
        import json as json_mod

        summary = reparse_from_raw(
            Path(args.data_dir),
            run_id=args.run_id,
            agency_id=args.agency,
        )
        print(json_mod.dumps(summary, indent=2, ensure_ascii=False))
        return

    if args.command == "export-frame":
        import json as json_mod

        manifest = export_frame(
            data_dir=Path(args.data_dir),
            out_dir=Path(args.out_dir) if args.out_dir else None,
            version=args.version,
            tier=args.tier,
        )
        print(json_mod.dumps(manifest, indent=2, ensure_ascii=False))
        return

    if args.command == "validate":
        import json as json_mod

        from .report import find_latest_runs

        data_dir = Path(args.data_dir)
        if args.run_id:
            run_dir = data_dir / "runs" / args.run_id
        else:
            latest = find_latest_runs(data_dir, count=1)
            if not latest:
                print("No runs found.")
                return
            run_dir = latest[0].parent

        report = validate_run(run_dir, suite_path=args.suite)
        if args.report_out:
            Path(args.report_out).write_text(
                json_mod.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        if args.json_output:
            print(json_mod.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        else:
            print(report.format_text())
        if args.strict and not report.success:
            sys.exit(1)
        return

    if args.command == "report":
        import json as json_mod

        data_dir = Path(args.data_dir)
        reports = generate_report(data_dir, count=args.count)
        if args.json_output:
            print(json_mod.dumps([r.to_dict() for r in reports], indent=2, ensure_ascii=False))
        else:
            print(format_report_text(reports))
        return

    if args.command == "run":
        data_dir = Path(args.data_dir)
        run_id = args.run_id or generate_run_id()
        if args.spider == "all":
            kwargs = dict(
                data_dir=data_dir,
                run_id=run_id,
                ignore_existing_seen_state=args.ignore_existing_seen_state,
                mode=args.mode,
                obey_robots=not args.ignore_robots,
                max_items=args.max_items,
            )
            if args.max_parallel is not None:
                kwargs["max_parallel"] = args.max_parallel
            run_all_spiders(**kwargs)
        else:
            run_spider(
                args.spider,
                data_dir=data_dir,
                run_id=run_id,
                ignore_existing_seen_state=args.ignore_existing_seen_state,
                mode=args.mode,
                obey_robots=not args.ignore_robots,
                max_items=args.max_items,
            )
        return

    parser.print_help()


if __name__ == "__main__":
    main()
