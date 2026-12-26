"""Run the construction monitoring workflow from the project root."""

import argparse
import csv
import importlib.util
import logging
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PYTHON_DIR = PROJECT_ROOT / "python"
DATA_DIR = PROJECT_ROOT / "data"
SQL_DIR = PROJECT_ROOT / "SQL"
OUTPUT_DIR = PROJECT_ROOT / "output"
LOG_DIR = PROJECT_ROOT / "logs"
DATABASE_PATH = PROJECT_ROOT / "construction.db"
ENV_PATH = PROJECT_ROOT / ".env"

EXPECTED_PROJECT_COUNT = 35

REQUIRED_OUTPUTS = (
    "jira_api_data.csv",
    "live_jira_project_status.csv",
    "weekly_project_status.csv",
    "project_summary.csv",
    "early_warning_results.csv",
    "python_processing_report.txt",
)

ADDITIONAL_OUTPUTS = (
    "data_validation_report.txt",
    "sql_weekly_analysis.csv",
    "sql_project_summary.csv",
    "sql_early_warning_results.csv",
)

PIPELINE_STAGES = (
    ("Validate historical input data", "validate_data.py"),
    ("Extract live Jira issues", "jira_api_extractor.py"),
    ("Generate Python project outputs", "run_demo.py"),
    ("Create or verify the SQLite schema", "create_database.py"),
    ("Load historical CSV data into SQLite", "load_data.py"),
    ("Run SQL data verification", "run_sql.py"),
    ("Generate SQL weekly analysis", "run_sql_analysis.py"),
    ("Generate SQL project summary", "run_sql_summary.py"),
)

REQUIRED_SCRIPTS = (
    "validate_data.py",
    "jira_connection_test.py",
    "jira_api_extractor.py",
    "run_demo.py",
    "create_database.py",
    "load_data.py",
    "run_sql.py",
    "run_sql_analysis.py",
    "run_sql_summary.py",
)


class PipelineError(RuntimeError):
    """Raised when a pipeline prerequisite, stage, or validation fails."""


def create_logger():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = LOG_DIR / f"run_pipeline_{timestamp}.log"

    logger = logging.getLogger("fde_construction_pipeline")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s"
    )
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info("Pipeline log: %s", log_path)
    return logger


def validate_dependencies():
    modules = {
        "pandas": "pandas",
        "requests": "requests",
        "python-dotenv": "dotenv",
    }
    missing = [
        package
        for package, module in modules.items()
        if importlib.util.find_spec(module) is None
    ]
    if missing:
        raise PipelineError(
            "Missing Python dependencies: "
            + ", ".join(missing)
            + ". Install them with the current interpreter using "
            "'python -m pip install -r requirements.txt'."
        )


def resolve_mapping_path():
    mapping_path = DATA_DIR / "project_mapping.csv"
    if mapping_path.is_file():
        return mapping_path
    raise PipelineError(
        "Project mapping CSV is missing; expected project_mapping.csv "
        "in the data folder."
    )


def validate_environment():
    if not ENV_PATH.is_file():
        raise PipelineError("Project .env file is missing.")

    from dotenv import load_dotenv

    load_dotenv(ENV_PATH, override=False)

    required = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")
    missing = [
        name for name in required
        if not os.environ.get(name, "").strip()
    ]
    if missing:
        raise PipelineError(
            "Jira configuration is incomplete. Missing: "
            + ", ".join(missing)
            + ". Values are not displayed."
        )

    email = os.environ["JIRA_EMAIL"].strip()
    token = os.environ["JIRA_API_TOKEN"].strip()
    if email == "your_atlassian_email" or token == "your_actual_api_token":
        raise PipelineError(
            "Replace the Jira email and token placeholders in .env. "
            "Values are not displayed."
        )

    parsed_url = urlparse(os.environ["JIRA_BASE_URL"].strip())
    if parsed_url.scheme != "https" or not parsed_url.hostname:
        raise PipelineError(
            "JIRA_BASE_URL must be an HTTPS URL. Its value is not displayed."
        )

    project_key = os.environ.get("JIRA_PROJECT_KEY", "KAN").strip()
    if not project_key:
        raise PipelineError(
            "JIRA_PROJECT_KEY is empty. Its value is not displayed."
        )
    os.environ["JIRA_PROJECT_KEY"] = project_key


def validate_project_files():
    required_data = (
        DATA_DIR / "projects.csv",
        resolve_mapping_path(),
        DATA_DIR / "accounts_costs.csv",
        DATA_DIR / "jira_progress.csv",
    )
    missing_data = [path.name for path in required_data if not path.is_file()]
    missing_scripts = [
        name for name in REQUIRED_SCRIPTS
        if not (PYTHON_DIR / name).is_file()
    ]
    required_sql = (
        "schema.sql",
        "verify_data.sql",
        "weekly_analysis.sql",
        "project_summary.sql",
    )
    missing_sql = [
        name for name in required_sql
        if not (SQL_DIR / name).is_file()
    ]

    if missing_data or missing_scripts or missing_sql:
        details = []
        if missing_data:
            details.append("data files: " + ", ".join(missing_data))
        if missing_scripts:
            details.append("Python scripts: " + ", ".join(missing_scripts))
        if missing_sql:
            details.append("SQL files: " + ", ".join(missing_sql))
        raise PipelineError("Required project files are missing (" + "; ".join(details) + ").")
    return read_expected_project_ids()


def preflight(logger):
    if not PROJECT_ROOT.is_dir():
        raise PipelineError("Could not detect the project root.")

    validate_dependencies()
    validate_environment()
    project_ids = validate_project_files()

    logger.info("Project root and required files validated.")
    logger.info("Python dependencies and Jira configuration validated; values suppressed.")
    logger.info("Project master contains %d projects.", len(project_ids))
    return project_ids


def output_files_to_regenerate():
    return [OUTPUT_DIR / name for name in ADDITIONAL_OUTPUTS + REQUIRED_OUTPUTS]


def existing_output_files():
    if not OUTPUT_DIR.is_dir():
        return []
    return sorted(path for path in OUTPUT_DIR.iterdir() if path.is_file())


def create_backups(logger):
    output_files = existing_output_files()
    has_database = DATABASE_PATH.is_file()
    if not output_files and not has_database:
        logger.info("No existing output files or database require backup.")
        return None

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_root = PROJECT_ROOT / "backups" / f"pipeline_{timestamp}"
    backup_root.mkdir(parents=True, exist_ok=False)

    if output_files:
        backup_output_dir = backup_root / "output"
        backup_output_dir.mkdir()
        for source in output_files:
            shutil.copy2(source, backup_output_dir / source.name)
        logger.info(
            "Backed up %d existing output files to %s.",
            len(output_files),
            backup_output_dir,
        )

    if has_database:
        backup_database = backup_root / DATABASE_PATH.name
        with sqlite3.connect(str(DATABASE_PATH)) as source:
            with sqlite3.connect(str(backup_database)) as destination:
                source.backup(destination)
        logger.info("Backed up the existing SQLite database.")

    return backup_root


def run_script(script_name, logger):
    script_path = PYTHON_DIR / script_name
    command = [sys.executable, str(script_path)]
    logger.info("Starting %s.", script_name)

    completed = subprocess.run(
        command,
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    combined_output = completed.stdout + "\n" + completed.stderr
    if script_name == "jira_connection_test.py":
        if "Jira connection successful!" not in combined_output:
            status_match = re.search(
                r"HTTP Status:\s*(\d{3})",
                combined_output,
            )
            status = (
                f"HTTP {status_match.group(1)}"
                if status_match
                else "no successful response"
            )
            logger.error(
                "Jira connection test failed (%s); child output suppressed.",
                status,
            )
            raise PipelineError("Jira connection test did not succeed.")
        logger.info("Jira connection test succeeded (HTTP 200).")
        return

    if completed.returncode != 0:
        status_match = re.search(
            r"Jira API failed: HTTP\s*(\d{3})",
            combined_output,
        )
        suffix = (
            f"; Jira API HTTP {status_match.group(1)}"
            if status_match
            else ""
        )
        logger.error(
            "%s failed with exit code %d%s; child output suppressed.",
            script_name,
            completed.returncode,
            suffix,
        )
        raise PipelineError(
            f"{script_name} failed with exit code {completed.returncode}."
        )

    logger.info("Completed %s.", script_name)


def read_csv(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise PipelineError(f"Required output is missing or empty: {path.name}")

    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise PipelineError(f"CSV output has no header: {path.name}")
        return reader.fieldnames, list(reader)


def read_expected_project_ids():
    fields, rows = read_csv(DATA_DIR / "projects.csv")
    if "project_id" not in fields:
        raise PipelineError("projects.csv is missing project_id.")

    ids = [(row.get("project_id") or "").strip() for row in rows]
    project_ids = set(ids)
    if (
        len(rows) != EXPECTED_PROJECT_COUNT
        or len(project_ids) != EXPECTED_PROJECT_COUNT
        or "" in project_ids
        or project_ids
        != {f"P{i:03d}" for i in range(1, EXPECTED_PROJECT_COUNT + 1)}
    ):
        raise PipelineError(
            "projects.csv must contain unique project IDs P001 through P035."
        )
    return project_ids


def validate_jira_api_file(logger, expected_project_ids):
    path = OUTPUT_DIR / "jira_api_data.csv"
    fields, rows = read_csv(path)
    required = {
        "issue_key",
        "labels",
        "construction_project_id",
        "status",
    }
    if not required.issubset(fields) or not rows:
        raise PipelineError("Jira API CSV does not contain the required issue data.")

    api_by_key = {}
    project_counts = {}
    for row in rows:
        issue_key = (row.get("issue_key") or "").strip()
        if not issue_key or issue_key in api_by_key:
            raise PipelineError("Jira API CSV contains a missing or duplicate issue key.")
        api_by_key[issue_key] = row

        project_id = (row.get("construction_project_id") or "").strip()
        if not project_id:
            continue
        if project_id not in expected_project_ids:
            raise PipelineError("Jira API CSV contains an invalid construction project ID.")
        label_set = {
            label.strip()
            for label in (row.get("labels") or "").split(",")
        }
        if f"cp-{project_id}" not in label_set:
            raise PipelineError("Jira API label does not match its project ID.")
        if not (row.get("status") or "").strip():
            raise PipelineError("A mapped Jira issue has no current status.")
        project_counts[project_id] = project_counts.get(project_id, 0) + 1

    duplicates = sorted(
        project_id
        for project_id, count in project_counts.items()
        if count > 1
    )
    if duplicates:
        raise PipelineError(
            "More than one Jira issue maps to a construction project: "
            + ", ".join(duplicates)
        )

    mapped_project_ids = set(project_counts)
    unmapped_count = len(expected_project_ids) - len(mapped_project_ids)
    logger.info(
        "Validated jira_api_data.csv: %d issues; %d projects mapped, %d unmapped.",
        len(rows),
        len(mapped_project_ids),
        unmapped_count,
    )
    if unmapped_count:
        logger.warning(
            "Jira coverage is incomplete: %d of %d projects have no verified issue.",
            unmapped_count,
            len(expected_project_ids),
        )
    return rows, api_by_key, mapped_project_ids


def validate_outputs(logger, expected_project_ids):
    api_rows, api_by_key, mapped_project_ids = validate_jira_api_file(
        logger,
        expected_project_ids,
    )
    csv_outputs = (
        "live_jira_project_status.csv",
        "weekly_project_status.csv",
        "project_summary.csv",
        "early_warning_results.csv",
    )
    output_data = {}
    row_counts = {}
    for name in csv_outputs:
        fields, rows = read_csv(OUTPUT_DIR / name)
        output_data[name] = (fields, rows)
        row_counts[name] = len(rows)

    live_fields, live_rows = output_data["live_jira_project_status.csv"]
    live_required = {
        "project_id",
        "issue_key",
        "labels",
        "status",
        "jira_mapping_status",
    }
    if not live_required.issubset(live_fields):
        raise PipelineError("Live Jira status CSV is missing required columns.")
    live_ids = [row.get("project_id", "").strip() for row in live_rows]
    if (
        len(live_rows) != len(expected_project_ids)
        or set(live_ids) != expected_project_ids
        or len(set(live_ids)) != len(expected_project_ids)
    ):
        raise PipelineError(
            "Live Jira status must contain exactly one row per project."
        )

    live_mapped_ids = set()
    live_unmapped_ids = set()
    for row in live_rows:
        project_id = row["project_id"].strip()
        issue_key = (row.get("issue_key") or "").strip()
        status = (row.get("status") or "").strip()
        labels = (row.get("labels") or "").strip()
        mapping_status = (row.get("jira_mapping_status") or "").strip()
        if mapping_status == "MAPPED":
            source = api_by_key.get(issue_key)
            if (
                not issue_key
                or source is None
                or source.get("construction_project_id") != project_id
                or source.get("status") != status
                or source.get("labels") != row.get("labels")
            ):
                raise PipelineError(
                    "Mapped live status does not match its extracted Jira issue."
                )
            live_mapped_ids.add(project_id)
        elif mapping_status == "UNMAPPED":
            if issue_key or status or labels:
                raise PipelineError(
                    "Unmapped projects must not contain fabricated Jira fields."
                )
            live_unmapped_ids.add(project_id)
        else:
            raise PipelineError("Unknown Jira mapping status in live output.")

    if live_mapped_ids != mapped_project_ids:
        raise PipelineError(
            "Live mapping coverage does not match verified API labels."
        )
    if live_unmapped_ids != expected_project_ids - mapped_project_ids:
        raise PipelineError("Live unmapped project rows are inconsistent.")

    weekly_rows = output_data["weekly_project_status.csv"][1]
    summary_rows = output_data["project_summary.csv"][1]
    early_rows = output_data["early_warning_results.csv"][1]
    summary_ids = {row.get("project_id", "").strip() for row in summary_rows}
    weekly_ids = {row.get("project_id", "").strip() for row in weekly_rows}
    if (
        len(weekly_rows) != len(expected_project_ids) * 12
        or weekly_ids != expected_project_ids
    ):
        raise PipelineError("Weekly status must contain 12 rows for every project.")
    if (
        len(summary_rows) != len(expected_project_ids)
        or summary_ids != expected_project_ids
    ):
        raise PipelineError("Project summary must contain every project.")

    weekly_by_project = {}
    cumulative_costs = {}
    warning_states = {}
    seen_weeks = set()
    try:
        ordered_weekly_rows = sorted(
            weekly_rows,
            key=lambda row: (
                row.get("project_id", ""),
                int(row.get("week", "")),
            ),
        )
    except (TypeError, ValueError) as error:
        raise PipelineError("Weekly output contains an invalid week number.") from error
    for row in ordered_weekly_rows:
        project_id = (row.get("project_id") or "").strip()
        try:
            week = int(row["week"])
            weekly_cost = float(row["weekly_cost"])
            budget = float(row["budget"])
            progress_pct = float(row["progress_pct"])
            actual_cumulative = float(row["cumulative_cost"])
            actual_budget_used = float(row["budget_used_pct"])
        except (KeyError, TypeError, ValueError) as error:
            raise PipelineError(
                "Weekly output contains invalid numeric data."
            ) from error
        if (
            budget <= 0
            or weekly_cost < 0
            or not 0 <= progress_pct <= 100
        ):
            raise PipelineError(
                f"Invalid budget, cost, or progress for {project_id}, week {week}."
            )

        key = (project_id, week)
        if not project_id or key in seen_weeks:
            raise PipelineError(
                "Weekly output contains a blank project ID or duplicate project/week."
            )
        seen_weeks.add(key)

        expected_cumulative = cumulative_costs.get(project_id, 0.0) + weekly_cost
        cumulative_costs[project_id] = expected_cumulative
        expected_budget_used = expected_cumulative / budget * 100
        if not math.isclose(actual_cumulative, expected_cumulative, rel_tol=1e-10):
            raise PipelineError(
                f"Cumulative expenditure is inconsistent for {project_id}, week {week}."
            )
        if not math.isclose(actual_budget_used, expected_budget_used, rel_tol=1e-10):
            raise PipelineError(
                f"Budget utilization is inconsistent for {project_id}, week {week}."
            )

        if progress_pct == 0:
            forecast = None
            forecast_over_budget = None
        else:
            forecast = expected_cumulative / (progress_pct / 100)
            forecast_over_budget = (forecast / budget - 1) * 100
        for column, expected in (
            ("forecast_final_cost", forecast),
            ("forecast_over_budget_pct", forecast_over_budget),
        ):
            actual_text = (row.get(column) or "").strip()
            if expected is None:
                if actual_text:
                    raise PipelineError(
                        f"{column} should be blank at zero progress."
                    )
                continue
            try:
                actual = float(actual_text)
            except ValueError as error:
                raise PipelineError(
                    f"{column} contains invalid numeric data."
                ) from error
            if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-7):
                raise PipelineError(
                    f"{column} is inconsistent for {project_id}, week {week}."
                )

        current_warning = warning_states.get(project_id, "GREEN")
        if expected_budget_used >= 85 and progress_pct <= 60:
            current_warning = "RED"
        elif (
            expected_budget_used >= 70
            and progress_pct <= 50
            and current_warning != "RED"
        ):
            current_warning = "YELLOW"
        warning_states[project_id] = current_warning
        if row.get("warning_status") != current_warning:
            raise PipelineError(
                f"Sticky warning status is inconsistent for {project_id}, week {week}."
            )
        weekly_by_project.setdefault(project_id, []).append(row)

    if any(
        [int(row["week"]) for row in rows] != list(range(1, 13))
        for rows in weekly_by_project.values()
    ):
        raise PipelineError(
            "Weekly status must contain exactly weeks 1 through 12 per project."
        )

    summary_by_id = {
        row["project_id"].strip(): row
        for row in summary_rows
        if row.get("project_id")
    }
    for project_id, rows in weekly_by_project.items():
        latest = rows[-1]
        summary = summary_by_id[project_id]
        for summary_column, weekly_column in (
            ("total_cost", "cumulative_cost"),
            ("budget_used_pct", "budget_used_pct"),
            ("latest_progress_pct", "progress_pct"),
            ("forecast_final_cost", "forecast_final_cost"),
            ("forecast_over_budget_pct", "forecast_over_budget_pct"),
        ):
            summary_value = (summary.get(summary_column) or "").strip()
            weekly_value = (latest.get(weekly_column) or "").strip()
            if not summary_value or not weekly_value:
                if summary_value != weekly_value:
                    raise PipelineError(
                        f"Project summary {summary_column} differs for {project_id}."
                    )
                continue
            try:
                values_match = math.isclose(
                    float(summary_value),
                    float(weekly_value),
                    rel_tol=1e-10,
                    abs_tol=1e-7,
                )
            except ValueError as error:
                raise PipelineError(
                    f"Project summary {summary_column} is not numeric for {project_id}."
                ) from error
            if not values_match:
                raise PipelineError(
                    f"Project summary {summary_column} differs for {project_id}."
                )
        if summary.get("latest_warning_status") != latest.get("warning_status"):
            raise PipelineError(
                f"Latest warning summary differs for {project_id}."
            )
        warning_rows = [
            row for row in rows
            if row.get("warning_status") != "GREEN"
        ]
        if warning_rows:
            first_warning = warning_rows[0]
            try:
                summary_first_week = int(float(summary["first_warning_week"]))
            except (KeyError, TypeError, ValueError) as error:
                raise PipelineError(
                    f"First warning week is invalid for {project_id}."
                ) from error
            if (
                summary_first_week != int(first_warning["week"])
                or summary.get("first_warning_status")
                != first_warning["warning_status"]
            ):
                raise PipelineError(
                    f"First warning summary differs for {project_id}."
                )
        elif (
            (summary.get("first_warning_week") or "").strip()
            or summary.get("first_warning_status") != "GREEN"
        ):
            raise PipelineError(
                f"Unexpected first warning in project summary for {project_id}."
            )

    warning_ids = {row.get("project_id", "").strip() for row in early_rows}
    if warning_ids != {"P004", "P008"} or len(early_rows) != 2:
        raise PipelineError(
            "Early warning output must contain only P004 and P008."
        )
    for row in early_rows:
        project_id = row["project_id"]
        expected_forecast = {"P004": 12.94, "P008": 15.51}[project_id]
        if (
            int(float(row["first_warning_week"])) != 4
            or row["first_warning_status"] != "YELLOW"
            or row["latest_warning_status"] != "RED"
            or abs(float(row["forecast_over_budget_pct"]) - expected_forecast) >= 0.01
        ):
            raise PipelineError(
                f"Critical warning scenario changed for {project_id}."
            )

    report_path = OUTPUT_DIR / "python_processing_report.txt"
    if not report_path.is_file() or report_path.stat().st_size == 0:
        raise PipelineError("Python processing report is missing or empty.")
    report_text = report_path.read_text(encoding="utf-8")
    if "Execution status: SUCCESS" not in report_text:
        raise PipelineError("Python processing report does not report success.")
    if (
        "Projects with verified Jira issues:" not in report_text
        or "Projects without verified Jira issues:" not in report_text
    ):
        raise PipelineError("Processing report is missing Jira coverage counts.")
    row_counts["python_processing_report.txt"] = len(report_text.splitlines())

    additional_csv_data = {}
    for name in ADDITIONAL_OUTPUTS:
        path = OUTPUT_DIR / name
        if not path.is_file() or path.stat().st_size == 0:
            raise PipelineError(f"Expected processing output is missing or empty: {name}")
        if path.suffix.lower() == ".csv":
            fields, rows = read_csv(path)
            additional_csv_data[name] = (fields, rows)
            row_counts[name] = len(rows)

    sql_weekly_fields, sql_weekly_rows = additional_csv_data[
        "sql_weekly_analysis.csv"
    ]
    sql_weekly_required = {
        "project_id",
        "week",
        "weekly_cost",
        "cumulative_cost",
        "progress_pct",
        "budget_used_pct",
        "forecast_final_cost",
        "forecast_over_budget_pct",
        "warning_status",
    }
    if not sql_weekly_required.issubset(sql_weekly_fields):
        raise PipelineError("SQL weekly analysis is missing required columns.")
    sql_weekly_by_key = {}
    for row in sql_weekly_rows:
        try:
            key = (row["project_id"].strip(), int(row["week"]))
        except (KeyError, AttributeError, TypeError, ValueError) as error:
            raise PipelineError(
                "SQL weekly analysis contains an invalid project/week key."
            ) from error
        if key in sql_weekly_by_key:
            raise PipelineError("SQL weekly analysis has duplicate project/week rows.")
        sql_weekly_by_key[key] = row
    if set(sql_weekly_by_key) != seen_weeks:
        raise PipelineError(
            "SQL weekly analysis does not match the Python project/week records."
        )

    weekly_by_key = {
        (row["project_id"].strip(), int(row["week"])): row
        for row in ordered_weekly_rows
    }
    for key, sql_row in sql_weekly_by_key.items():
        python_row = weekly_by_key[key]
        for column in (
            "weekly_cost",
            "cumulative_cost",
            "progress_pct",
            "budget_used_pct",
            "forecast_final_cost",
            "forecast_over_budget_pct",
        ):
            try:
                sql_value = float(sql_row[column])
                python_value = float(python_row[column])
            except (KeyError, TypeError, ValueError) as error:
                raise PipelineError(
                    f"SQL/Python weekly {column} value is invalid for {key[0]}, week {key[1]}."
                ) from error
            if not math.isclose(
                sql_value,
                python_value,
                rel_tol=1e-10,
                abs_tol=1e-7,
            ):
                raise PipelineError(
                    f"SQL/Python weekly {column} differs for {key[0]}, week {key[1]}."
                )
        if sql_row["warning_status"] != python_row["warning_status"]:
            raise PipelineError(
                f"SQL/Python warning status differs for {key[0]}, week {key[1]}."
            )

    sql_summary_fields, sql_summary_rows = additional_csv_data[
        "sql_project_summary.csv"
    ]
    sql_summary_required = {
        "project_id",
        "total_cost",
        "budget_used_pct",
        "latest_progress_pct",
        "forecast_final_cost",
        "forecast_over_budget_pct",
        "latest_warning_status",
        "first_warning_week",
        "first_warning_status",
    }
    if not sql_summary_required.issubset(sql_summary_fields):
        raise PipelineError("SQL project summary is missing required columns.")
    sql_summary_by_id = {
        row.get("project_id", "").strip(): row for row in sql_summary_rows
    }
    if (
        len(sql_summary_rows) != len(expected_project_ids)
        or set(sql_summary_by_id) != expected_project_ids
    ):
        raise PipelineError("SQL project summary must contain every project once.")

    for project_id, sql_row in sql_summary_by_id.items():
        python_row = summary_by_id[project_id]
        for column in (
            "total_cost",
            "budget_used_pct",
            "latest_progress_pct",
            "forecast_final_cost",
            "forecast_over_budget_pct",
        ):
            try:
                sql_value = float(sql_row[column])
                python_value = float(python_row[column])
            except (KeyError, TypeError, ValueError) as error:
                raise PipelineError(
                    f"SQL/Python summary {column} is invalid for {project_id}."
                ) from error
            if not math.isclose(
                sql_value,
                python_value,
                rel_tol=1e-10,
                abs_tol=0.0051,
            ):
                raise PipelineError(
                    f"SQL/Python summary {column} differs for {project_id}."
                )
        for column in ("latest_warning_status", "first_warning_status"):
            if sql_row[column] != python_row[column]:
                raise PipelineError(
                    f"SQL/Python summary {column} differs for {project_id}."
                )
        sql_first_week = (sql_row.get("first_warning_week") or "").strip()
        python_first_week = (
            python_row.get("first_warning_week") or ""
        ).strip()
        if bool(sql_first_week) != bool(python_first_week):
            raise PipelineError(
                f"SQL/Python first warning week differs for {project_id}."
            )
        if sql_first_week and not math.isclose(
            float(sql_first_week),
            float(python_first_week),
            abs_tol=1e-10,
        ):
            raise PipelineError(
                f"SQL/Python first warning week differs for {project_id}."
            )

    sql_early_rows = additional_csv_data["sql_early_warning_results.csv"][1]
    sql_early_ids = {row.get("project_id", "").strip() for row in sql_early_rows}
    if len(sql_early_rows) != 2 or sql_early_ids != {"P004", "P008"}:
        raise PipelineError(
            "SQL early warning output must contain only P004 and P008."
        )

    row_counts["jira_api_data.csv"] = len(api_rows)
    logger.info(
        "Jira project coverage: %d mapped, %d unmapped.",
        len(live_mapped_ids),
        len(live_unmapped_ids),
    )
    for name, count in row_counts.items():
        logger.info("Validated output %s: %d rows.", name, count)
    logger.info("All required output and project-mapping checks passed.")


def show_dry_run(logger, expected_project_ids):
    logger.info("DRY RUN ONLY: no child script, Jira request, backup, or output write was performed.")
    logger.info("Planned execution sequence:")
    logger.info("  0. Preflight for %d project IDs and required dependencies.", len(expected_project_ids))
    logger.info("  1. Run jira_connection_test.py (live Jira authentication check).")
    logger.info("  2. Back up every existing output file and the database, if present.")
    for number, (description, script_name) in enumerate(PIPELINE_STAGES, start=3):
        logger.info("  %d. %s (%s).", number, description, script_name)
    logger.info("  11. Validate the six required outputs and SQL outputs.")

    logger.info("Required outputs that may be regenerated:")
    for name in REQUIRED_OUTPUTS:
        logger.info("  %s", name)
    logger.info("Additional outputs that may be regenerated:")
    for name in ADDITIONAL_OUTPUTS:
        logger.info("  %s", name)

    current_files = existing_output_files()
    if current_files:
        logger.info(
            "Current output files to back up before an approved run: %s",
            ", ".join(path.name for path in current_files),
        )
    else:
        logger.info("No current output files require backup.")
    if DATABASE_PATH.is_file():
        logger.info("Existing construction.db will also be backed up.")
    else:
        logger.info("No existing construction.db was found; the SQL stages will create it.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the FDE Construction Project monitoring workflow."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate prerequisites and show the plan without running child scripts.",
    )
    args = parser.parse_args(argv)

    logger = create_logger()
    try:
        project_ids = preflight(logger)
        if args.dry_run:
            show_dry_run(logger, project_ids)
            return 0

        run_script("jira_connection_test.py", logger)
        backup_root = create_backups(logger)
        if backup_root:
            logger.info("Timestamped backup location: %s", backup_root)

        for _, script_name in PIPELINE_STAGES:
            run_script(script_name, logger)
            if script_name == "jira_api_extractor.py":
                validate_jira_api_file(logger, project_ids)

        validate_outputs(logger, project_ids)
        logger.info("FDE Construction Project pipeline completed successfully.")
        return 0
    except PipelineError as error:
        logger.error("Pipeline stopped: %s", error)
        return 1
    finally:
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)


if __name__ == "__main__":
    raise SystemExit(main())
