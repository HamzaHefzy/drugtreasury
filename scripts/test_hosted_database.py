#!/usr/bin/env python3
"""Run the hosted SQL contract in a fresh local QA database, never a live URL.

Usage: python3 scripts/test_hosted_database.py --container drugtreasury-postgres-qa
Requires the explicitly named, running local Docker postgres:17 QA container.
Does not read .env files, connection URLs, hosted credentials, or private records.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = (
    "0000_clinic_workspace.sql",
    "0001_internal_privileges.sql",
    "0002_canonical_financial_records.sql",
    "0003_retained_import_sources.sql",
    "0004_clinic_follow_up_tasks.sql",
    "0005_financial_intake_privacy.sql",
)
FIXTURES = {
    "cases": "pilot_cases.csv",
    "quotes": "pilot_quotes.csv",
    "outcomes": "pilot_outcomes.csv",
    "invoice": "variance_demo.json",
    "underpayments": "underpayment_review.json",
    "rebates": "rebate_tracker.json",
}
ALLOWED_CONTAINER = "drugtreasury-postgres-qa"


def run(args: list[str], content: str | None = None, timeout: int = 45) -> str:
    result = subprocess.run(
        args, input=content, text=True, capture_output=True, timeout=timeout, check=False
    )
    if result.returncode:
        # These commands access only local bootstrap SQL and synthetic fixtures.
        raise RuntimeError((result.stderr or result.stdout).strip() or "Local database command failed")
    return result.stdout.strip()


def psql(container: str, database: str, content: str) -> str:
    return run(
        ["docker", "exec", "-i", container, "psql", "--no-psqlrc", "--no-password",
         "--host=/var/run/postgresql", "--port=5432", "--username=postgres",
         f"--dbname={database}", "--tuples-only", "--no-align", "--quiet",
         "--set=ON_ERROR_STOP=1"],
        content,
    )


def fixture_settings() -> dict[str, str]:
    """Rebuild the six dt.fixture_* settings from current synthetic repo files."""
    settings = {}
    for kind, filename in FIXTURES.items():
        path = ROOT / "fixtures" / filename
        if path.suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as handle:
                payload = list(csv.DictReader(handle))
            if kind == "outcomes":
                for row in payload:
                    value = row["collections_complete"].lower()
                    if value not in ("true", "false"):
                        raise ValueError("Outcome fixture requires true/false collections_complete")
                    row["collections_complete"] = value == "true"
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        content = json.dumps(payload, ensure_ascii=True, allow_nan=False)
        # SQL dollar quoting is not interpolation. Refuse a delimiter collision.
        if "$fixture$" in content:
            raise ValueError("Fixture contains reserved SQL dollar-quote delimiter")
        settings[kind] = f"select set_config('dt.fixture_{kind}',$fixture${content}$fixture$,true);"
    return settings


def canonical_tests() -> str:
    sql = (ROOT / "hosted/tests/database/canonical.sql").read_text(encoding="utf-8")
    settings = fixture_settings()
    seen = set()

    def replace(match: re.Match[str]) -> str:
        kind = match.group(1)
        seen.add(kind)
        return settings[kind]

    sql = re.sub(
        r"^select set_config\('dt\.fixture_(cases|quotes|outcomes|invoice|underpayments|rebates)'[^\n]*$",
        replace, sql, flags=re.MULTILINE,
    )
    if seen != set(FIXTURES):
        raise ValueError("canonical.sql must initialize all six dt.fixture_* settings inside its transaction")
    return sql


def migration_warning() -> str | None:
    path = ROOT / "hosted/drizzle/migrations/meta/_journal.json"
    journal = json.loads(path.read_text(encoding="utf-8"))
    registered = {entry["tag"] for entry in journal.get("entries", [])}
    missing = [Path(name).stem for name in MIGRATIONS if Path(name).stem not in registered]
    if missing:
        return "Drizzle journal omits " + ", ".join(missing) + "; SQL tests apply explicit files, not deployment history."
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True, choices=[ALLOWED_CONTAINER],
                        help="Explicit local QA container; arbitrary hosts, URLs and databases are unsupported")
    args = parser.parse_args()
    if shutil.which("docker") is None:
        parser.error("Docker is required for this disposable local test")

    created = False
    status = 1
    database = "dt_canonical_qa_" + uuid.uuid4().hex
    try:
        # Refuse remote Docker daemons as well as remote PostgreSQL endpoints.
        docker_host = os.environ.get('DOCKER_HOST', '')
        if docker_host and not docker_host.startswith('unix://'):
            raise ValueError('Only a local Unix-socket Docker daemon is permitted')
        context_host = run(['docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'])
        if not context_host.startswith('unix://'):
            raise ValueError('The selected Docker context must use a local Unix socket')
        # Inspect only nonsecret properties, never container environment variables.
        info = run(["docker", "inspect", "--format", "{{.Config.Image}} {{.State.Running}}", args.container])
        image, running = info.rsplit(" ", 1)
        if running != "true" or not re.fullmatch(r"(?:docker\.io/library/)?postgres:17(?:\.\d+)?(?:-[A-Za-z0-9.-]+)?", image):
            raise ValueError("Expected the running local postgres:17 QA container")
        # A Unix socket inside that container prevents PGHOST or a URL redirect.
        version = psql(args.container, "postgres", "show server_version_num;")
        if not version.isdigit() or not 170000 <= int(version) < 180000:
            raise ValueError("This contract runner requires PostgreSQL 17")

        files = [("bootstrap.sql", (ROOT / "hosted/tests/database/bootstrap.sql").read_text(encoding="utf-8"))]
        files.extend((name, (ROOT / "hosted/drizzle/migrations" / name).read_text(encoding="utf-8")) for name in MIGRATIONS)
        tests = canonical_tests()  # Fail before database creation if fixture wiring drifts.
        warning = migration_warning()
        if warning:
            print("Release warning: " + warning, flush=True)

        print(f"Creating disposable local database {database}", flush=True)
        # No IF NOT EXISTS and no caller-selected name: never reuse an existing DB.
        psql(args.container, "postgres", f'create database "{database}";')
        created = True
        for label, sql in files:
            psql(args.container, database, sql)
            print(f"Applied {label}", flush=True)
        output = psql(args.container, database, tests)
        if "Canonical database contract tests passed." not in output:
            raise RuntimeError("SQL contract did not report completion")
        print("PASS: PostgreSQL 17 canonical contract, current synthetic fixtures, two authenticated principals.", flush=True)
        status = 0
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr, flush=True)
        status = 1
    finally:
        if created:
            try:
                # This name was generated and successfully created by this run only.
                psql(args.container, "postgres", f'drop database "{database}" with (force);')
                print(f"Removed disposable database {database}", flush=True)
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                print(f"Cleanup failed for this run's disposable database {database}: {exc}", file=sys.stderr)
                # A cleanup failure is a failed run, even if contract assertions passed.
                status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
