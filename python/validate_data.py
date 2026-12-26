from pathlib import Path
import pandas as pd
import sys

from run_demo import (
    build_early_warning_results,
    build_project_summary,
    build_weekly_status,
)

# ------------------------------------------------
# 1. Define project folder locations
# ------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)

# ------------------------------------------------
# 2. Define input CSV files
# ------------------------------------------------

files = {
    "projects": DATA_DIR / "projects.csv",
    "mapping": DATA_DIR / "project_mapping.csv",
    "costs": DATA_DIR / "accounts_costs.csv",
    "progress": DATA_DIR / "jira_progress.csv"
}

errors = []
results = []


def check(condition, success_message, failure_message):
    """Record a validation result."""
    if condition:
        results.append(("PASS", success_message))
    else:
        results.append(("FAIL", failure_message))
        errors.append(failure_message)


# ------------------------------------------------
# 3. Check whether all files exist
# ------------------------------------------------

for name, path in files.items():
    check(
        path.exists(),
        f"{path.name} exists",
        f"{path.name} is missing: {path}"
    )

if errors:
    for status, message in results:
        print(f"[{status}] {message}")
    sys.exit(1)


# ------------------------------------------------
# 4. Read the four CSV files
# ------------------------------------------------

try:
    projects = pd.read_csv(files["projects"])
    mapping = pd.read_csv(files["mapping"])
    costs = pd.read_csv(files["costs"])
    progress = pd.read_csv(files["progress"])

except Exception as exc:
    print(f"[FAIL] Could not read CSV files: {exc}")
    sys.exit(1)


# ------------------------------------------------
# 5. Check required columns
# ------------------------------------------------

required_columns = {
    "projects": {
        "project_id", "project_name", "budget",
        "start_date", "end_date"
    },
    "mapping": {
        "project_id", "accounts_project_code",
        "jira_project_code"
    },
    "costs": {
        "accounts_project_code", "week", "weekly_cost"
    },
    "progress": {
        "jira_project_code", "week", "progress_pct"
    }
}

dataframes = {
    "projects": projects,
    "mapping": mapping,
    "costs": costs,
    "progress": progress
}

for name, required in required_columns.items():
    missing = required - set(dataframes[name].columns)

    check(
        not missing,
        f"{name}.csv has all required columns",
        f"{name}.csv is missing columns: {missing}"
    )


# Stop if required columns are missing
if errors:
    for status, message in results:
        print(f"[{status}] {message}")
    sys.exit(1)


# ------------------------------------------------
# 6. Check record counts
# ------------------------------------------------

expected_project_ids = {
    f"P{number:03d}"
    for number in range(1, 36)
}

check(
    len(projects) == len(expected_project_ids),
    "Exactly 35 projects found",
    f"Expected 35 projects, found {len(projects)}"
)

check(
    len(mapping) == len(projects),
    "Every project has one mapping row",
    f"Expected {len(projects)} mappings, found {len(mapping)}"
)

check(
    len(costs) == len(projects) * 12,
    "Exactly 12 Accounts cost records per project",
    f"Expected {len(projects) * 12} cost records, found {len(costs)}"
)

check(
    len(progress) == len(projects) * 12,
    "Exactly 12 Jira progress records per project",
    f"Expected {len(projects) * 12} progress records, found {len(progress)}"
)


# ------------------------------------------------
# 7. Check for missing values
# ------------------------------------------------

for name, df in dataframes.items():
    check(
        not df.isnull().any().any(),
        f"{name}.csv contains no missing values",
        f"{name}.csv contains missing values"
    )


# ------------------------------------------------
# 8. Check project IDs and mappings
# ------------------------------------------------

check(
    projects["project_id"].is_unique,
    "Project IDs are unique",
    "Duplicate project IDs found"
)

check(
    set(projects["project_id"]) == expected_project_ids,
    "Project IDs cover P001 through P035",
    "Project IDs do not exactly cover P001 through P035"
)

check(
    mapping["project_id"].is_unique,
    "Mapping project IDs are unique",
    "Duplicate project IDs found in mapping"
)

check(
    set(projects["project_id"]) == set(mapping["project_id"]),
    "Every project has a mapping",
    "Project IDs do not match between projects and mapping"
)

check(
    mapping["accounts_project_code"].is_unique,
    "Accounts project codes are unique in mapping",
    "Duplicate Accounts codes found in mapping"
)

check(
    mapping["jira_project_code"].is_unique,
    "Jira project codes are unique in mapping",
    "Duplicate Jira codes found in mapping"
)


# ------------------------------------------------
# 9. Check weekly records and duplicate records
# ------------------------------------------------

check(
    not costs.duplicated(
        ["accounts_project_code", "week"]
    ).any(),
    "No duplicate Accounts project/week records",
    "Duplicate Accounts project/week records found"
)

check(
    not progress.duplicated(
        ["jira_project_code", "week"]
    ).any(),
    "No duplicate Jira project/week records",
    "Duplicate Jira project/week records found"
)

accounts_codes = set(mapping["accounts_project_code"])
jira_codes = set(mapping["jira_project_code"])

check(
    set(costs["accounts_project_code"]) == accounts_codes,
    "Accounts codes match the mapping table",
    "Accounts codes do not match the mapping table"
)

check(
    set(progress["jira_project_code"]) == jira_codes,
    "Jira codes match the mapping table",
    "Jira codes do not match the mapping table"
)

for code in accounts_codes:
    weeks = set(
        costs.loc[
            costs["accounts_project_code"] == code, "week"
        ]
    )
    check(
        weeks == set(range(1, 13)),
        f"{code} has all 12 cost weeks",
        f"{code} does not have exactly weeks 1-12"
    )

for code in jira_codes:
    weeks = set(
        progress.loc[
            progress["jira_project_code"] == code, "week"
        ]
    )
    check(
        weeks == set(range(1, 13)),
        f"{code} has all 12 progress weeks",
        f"{code} does not have exactly weeks 1-12"
    )


# ------------------------------------------------
# 10. Check numeric values
# ------------------------------------------------

costs["week"] = pd.to_numeric(costs["week"], errors="coerce")
costs["weekly_cost"] = pd.to_numeric(
    costs["weekly_cost"], errors="coerce"
)

progress["week"] = pd.to_numeric(
    progress["week"], errors="coerce"
)
progress["progress_pct"] = pd.to_numeric(
    progress["progress_pct"], errors="coerce"
)

projects["budget"] = pd.to_numeric(
    projects["budget"], errors="coerce"
)

check(
    costs[["week", "weekly_cost"]].notna().all().all(),
    "Accounts numeric values are valid",
    "Invalid numeric values found in Accounts data"
)

check(
    progress[["week", "progress_pct"]].notna().all().all(),
    "Jira numeric values are valid",
    "Invalid numeric values found in Jira data"
)

check(
    projects["budget"].notna().all(),
    "All project budgets are numeric",
    "Invalid project budget values found"
)

check(
    (costs["weekly_cost"] >= 0).all(),
    "No negative weekly costs",
    "Negative weekly costs found"
)

check(
    (projects["budget"] > 0).all(),
    "All project budgets are positive",
    "Zero or negative project budget found"
)

check(
    projects["project_id"].astype(str).str.strip().ne("").all(),
    "Project IDs are not blank",
    "Blank project IDs found"
)

check(
    mapping["project_id"].astype(str).str.strip().ne("").all(),
    "Mapping project IDs are not blank",
    "Blank mapping project IDs found"
)

check(
    progress["progress_pct"].between(0, 100).all(),
    "Progress values are between 0 and 100",
    "Progress values outside the 0-100 range found"
)


# ------------------------------------------------
# 11. Check progress does not decrease
# ------------------------------------------------

progress_sorted = progress.sort_values(
    ["jira_project_code", "week"]
)

progress_change = (
    progress_sorted.groupby("jira_project_code")["progress_pct"]
    .diff()
)

check(
    (progress_change.dropna() >= 0).all(),
    "Project progress never decreases",
    "A decrease in cumulative project progress was found"
)


# ------------------------------------------------
# 12. Check cumulative costs and the planted warning cases
# ------------------------------------------------

costs_with_mapping = costs.merge(
    mapping[["project_id", "accounts_project_code"]],
    on="accounts_project_code",
    how="left",
    validate="many_to_one",
)

costs_with_mapping = costs_with_mapping.merge(
    projects[["project_id", "budget"]],
    on="project_id",
    how="left",
    validate="many_to_one",
)

costs_with_mapping = costs_with_mapping.sort_values(
    ["project_id", "week"]
)
costs_with_mapping["cumulative_cost"] = (
    costs_with_mapping.groupby("project_id")["weekly_cost"].cumsum()
)

check(
    (
        costs_with_mapping["cumulative_cost"]
        <= costs_with_mapping["budget"]
    ).all(),
    "Cumulative costs remain within project budgets",
    "Cumulative costs exceed a project budget"
)

week4_progress = progress.merge(
    mapping[["project_id", "jira_project_code"]],
    on="jira_project_code",
    how="left",
    validate="many_to_one",
)
week4_progress = week4_progress[week4_progress["week"] == 4].set_index(
    "project_id"
)

for project_id, expected_forecast in {
    "P004": 12.94,
    "P008": 15.51,
}.items():
    budget = projects.loc[
        projects["project_id"] == project_id, "budget"
    ].iloc[0]
    actual_spend_pct = (
        costs_with_mapping.loc[
            (costs_with_mapping["project_id"] == project_id)
            & (costs_with_mapping["week"] <= 4),
            "weekly_cost",
        ].sum()
        / budget
        * 100
    )
    check(
        abs(actual_spend_pct - 80) < 0.01,
        f"{project_id} has spent 80% of budget by Week 4",
        f"{project_id} expected 80% spend by Week 4, found {actual_spend_pct:.2f}%"
    )

    actual_progress = week4_progress.loc[project_id, "progress_pct"]
    check(
        actual_progress == 45,
        f"{project_id} has 45% progress at Week 4",
        f"{project_id} expected 45% progress at Week 4, found {actual_progress}"
    )

calculated_weekly = build_weekly_status(
    projects,
    mapping,
    costs,
    progress,
)
calculated_summary = build_project_summary(calculated_weekly)
calculated_warnings = build_early_warning_results(calculated_summary)
warning_project_ids = set(calculated_warnings["project_id"])

check(
    warning_project_ids == {"P004", "P008"},
    "Only P004 and P008 trigger early warnings",
    f"Unexpected warning projects: {sorted(warning_project_ids)}"
)

for project_id, expected_forecast in {
    "P004": 12.94,
    "P008": 15.51,
}.items():
    summary_row = calculated_summary.loc[
        calculated_summary["project_id"] == project_id
    ].iloc[0]
    check(
        int(summary_row["first_warning_week"]) == 4
        and summary_row["first_warning_status"] == "YELLOW"
        and summary_row["latest_warning_status"] == "RED",
        f"{project_id} warns YELLOW at Week 4 and later becomes RED",
        f"{project_id} warning status or timing changed"
    )
    check(
        abs(
            summary_row["forecast_over_budget_pct"]
            - expected_forecast
        ) < 0.01,
        f"{project_id} final forecast matches {expected_forecast:.2f}%",
        (
            f"{project_id} expected {expected_forecast:.2f}% over budget, "
            f"found {summary_row['forecast_over_budget_pct']:.2f}%"
        )
    )


# ------------------------------------------------
# 13. Display and save validation results
# ------------------------------------------------

print("\n======================================")
print("FDE CONSTRUCTION DATA VALIDATION")
print("======================================\n")

for status, message in results:
    print(f"[{status}] {message}")

passed = sum(status == "PASS" for status, _ in results)
failed = sum(status == "FAIL" for status, _ in results)

print("\n======================================")
print(f"Total checks : {len(results)}")
print(f"Passed       : {passed}")
print(f"Failed       : {failed}")
print("======================================")

report_path = OUTPUT_DIR / "data_validation_report.txt"

with open(report_path, "w", encoding="utf-8") as report:
    report.write("FDE Construction Data Validation\n\n")
    for status, message in results:
        report.write(f"[{status}] {message}\n")

    report.write(f"\nPassed: {passed}\nFailed: {failed}\n")

print(f"\nReport saved to: {report_path}")

if failed:
    sys.exit(1)

print("\nSUCCESS: All validation checks passed!")