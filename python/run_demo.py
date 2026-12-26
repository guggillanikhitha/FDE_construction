from pathlib import Path
from datetime import datetime

import pandas as pd


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"


# --------------------------------------------------
# 2. BUILD WEEKLY PROJECT STATUS
# --------------------------------------------------

def build_weekly_status(projects, mapping, costs, progress):

    # Map accounts cost codes to project IDs
    cost_data = costs.merge(
        mapping,
        on="accounts_project_code",
        how="left",
        validate="many_to_one"
    )

    # Map Jira codes to project IDs
    progress_data = progress.merge(
        mapping,
        on="jira_project_code",
        how="left",
        validate="many_to_one"
    )

    # Combine weekly cost and progress data
    weekly = cost_data.merge(
        progress_data[["project_id", "week", "progress_pct"]],
        on=["project_id", "week"],
        how="inner",
        validate="one_to_one"
    )

    # Add project details
    weekly = weekly.merge(
        projects,
        on="project_id",
        how="left",
        validate="many_to_one"
    )

    weekly = weekly.sort_values(
        ["project_id", "week"]
    ).reset_index(drop=True)

    # Calculate cumulative cost
    weekly["cumulative_cost"] = (
        weekly.groupby("project_id")["weekly_cost"].cumsum()
    )

    # Calculate budget usage percentage
    weekly["budget_used_pct"] = (
        weekly["cumulative_cost"] / weekly["budget"] * 100
    )

    # Calculate estimated final cost
    weekly["forecast_final_cost"] = (
        weekly["cumulative_cost"] /
        (weekly["progress_pct"] / 100).replace(0, float("nan"))
    )

    # Calculate forecast budget overrun percentage
    weekly["forecast_over_budget_pct"] = (
        (weekly["forecast_final_cost"] / weekly["budget"]) - 1
    ) * 100

    # Generate warning status
    weekly["warning_status"] = "GREEN"

    for project_id, group in weekly.groupby("project_id"):

        current_status = "GREEN"

        for index in group.index:

            budget_used = weekly.loc[index, "budget_used_pct"]
            progress_pct = weekly.loc[index, "progress_pct"]

            if budget_used >= 85 and progress_pct <= 60:
                current_status = "RED"

            elif (
                budget_used >= 70
                and progress_pct <= 50
                and current_status != "RED"
            ):
                current_status = "YELLOW"

            weekly.loc[index, "warning_status"] = current_status

    return weekly


# --------------------------------------------------
# 3. BUILD PROJECT SUMMARY
# --------------------------------------------------

def build_project_summary(weekly):

    summary = []

    for project_id, group in weekly.groupby("project_id"):

        group = group.sort_values("week")

        latest = group.iloc[-1]

        warning_rows = group[
            group["warning_status"] != "GREEN"
        ]

        if not warning_rows.empty:
            first_warning_week = int(warning_rows.iloc[0]["week"])
            first_warning_status = warning_rows.iloc[0]["warning_status"]
        else:
            first_warning_week = None
            first_warning_status = "GREEN"

        summary.append({
            "project_id": project_id,
            "project_name": latest["project_name"],
            "budget": latest["budget"],
            "total_cost": latest["cumulative_cost"],
            "budget_used_pct": latest["budget_used_pct"],
            "latest_progress_pct": latest["progress_pct"],
            "forecast_final_cost": latest["forecast_final_cost"],
            "forecast_over_budget_pct": latest["forecast_over_budget_pct"],
            "latest_warning_status": latest["warning_status"],
            "first_warning_week": first_warning_week,
            "first_warning_status": first_warning_status
        })

    return pd.DataFrame(summary)


# --------------------------------------------------
# 4. BUILD EARLY WARNING RESULTS
# --------------------------------------------------

def build_early_warning_results(summary):

    warnings = summary[
        summary["first_warning_week"].notna()
    ].copy()

    warnings["first_warning_week"] = (
        warnings["first_warning_week"].astype(int)
    )

    # Compare against the assumed quarterly reporting week
    warnings["quarterly_reporting_week"] = 12

    warnings["weeks_earlier"] = (
        warnings["quarterly_reporting_week"]
        - warnings["first_warning_week"]
    )

    return warnings


def build_live_jira_status(jira_api_path, projects):

    jira_df = pd.read_csv(jira_api_path)

    construction_df = jira_df[
        jira_df["construction_project_id"].notna()
    ].copy()

    project_ids = set(projects["project_id"])
    invalid_projects = sorted(
        set(construction_df["construction_project_id"]) - project_ids
    )
    if invalid_projects:
        raise ValueError(
            "Jira data contains labels for unknown construction projects: "
            + ", ".join(invalid_projects)
        )

    missing_projects = sorted(
        project_ids - set(construction_df["construction_project_id"])
    )

    duplicate_counts = (
        construction_df["construction_project_id"]
        .value_counts()
    )
    duplicate_projects = sorted(
        duplicate_counts[duplicate_counts > 1].index.tolist()
    )
    if duplicate_projects:
        raise ValueError(
            "Multiple Jira issues map to the same construction project: "
            + ", ".join(duplicate_projects)
        )

    live = projects[
        ["project_id", "project_name", "budget"]
    ].merge(
        construction_df,
        left_on="project_id",
        right_on="construction_project_id",
        how="left",
        validate="one_to_one",
    )
    live["jira_mapping_status"] = live["issue_key"].notna().map(
        {True: "MAPPED", False: "UNMAPPED"}
    )

    live = live[
        [
            "project_id",
            "project_name",
            "issue_key",
            "summary",
            "issue_type",
            "status",
            "status_category",
            "priority",
            "labels",
            "updated",
            "budget",
            "jira_mapping_status",
        ]
    ].sort_values("project_id").reset_index(drop=True)

    return live, missing_projects, duplicate_projects


# --------------------------------------------------
# 5. MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\nStarting Construction Cost & Progress Analysis...\n")

    # Read input CSV files
    projects = pd.read_csv(DATA_DIR / "projects.csv")
    mapping = pd.read_csv(DATA_DIR / "project_mapping.csv")
    costs = pd.read_csv(DATA_DIR / "accounts_costs.csv")
    progress = pd.read_csv(DATA_DIR / "jira_progress.csv")

    # Build weekly status
    weekly = build_weekly_status(
        projects,
        mapping,
        costs,
        progress
    )

    # Build project summary
    summary = build_project_summary(weekly)

    # Build early warning results
    early_warnings = build_early_warning_results(summary)

    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Save output files
    weekly.to_csv(
        OUTPUT_DIR / "weekly_project_status.csv",
        index=False
    )

    summary.to_csv(
        OUTPUT_DIR / "project_summary.csv",
        index=False
    )

    early_warnings.to_csv(
        OUTPUT_DIR / "early_warning_results.csv",
        index=False,
    )

    # Build supplementary live Jira project status
    jira_api_path = OUTPUT_DIR / "jira_api_data.csv"
    live_jira = None

    if jira_api_path.exists():

        live_jira, missing_projects, duplicate_projects = (
            build_live_jira_status(jira_api_path, projects)
        )

        live_jira.to_csv(
            OUTPUT_DIR / "live_jira_project_status.csv",
            index=False,
        )

        print("\nLIVE JIRA PROJECT STATUS")
        print("=" * 80)
        mapped_count = int(
            (live_jira["jira_mapping_status"] == "MAPPED").sum()
        )
        unmapped_count = int(
            (live_jira["jira_mapping_status"] == "UNMAPPED").sum()
        )
        print(f"Construction projects mapped to Jira: {mapped_count}")
        print(f"Construction projects without Jira mapping: {unmapped_count}")
        if unmapped_count:
            print("WARNING: Jira coverage is incomplete.")
        print(
            f"Output saved to: {OUTPUT_DIR / 'live_jira_project_status.csv'}"
        )
        print(live_jira.to_string(index=False))

    # Create processing report
    report_path = OUTPUT_DIR / "python_processing_report.txt"

    with open(report_path, "w", encoding="utf-8") as report:

        report.write("CONSTRUCTION COST & PROGRESS ANALYSIS\n")
        report.write("=" * 50 + "\n\n")

        report.write(
            f"Execution date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        )

        report.write("Execution status: SUCCESS\n\n")

        report.write("INPUT SUMMARY\n")
        report.write("-" * 50 + "\n")
        report.write(f"Projects processed: {len(projects)}\n")
        report.write(f"Cost records processed: {len(costs)}\n")
        report.write(f"Progress records processed: {len(progress)}\n")
        report.write(f"Weekly records generated: {len(weekly)}\n\n")

        report.write("EARLY WARNING RESULTS\n")
        report.write("-" * 50 + "\n")
        report.write(f"Projects flagged: {len(early_warnings)}\n")

        for _, row in early_warnings.iterrows():

            report.write(
                f"{row['project_id']} - "
                f"{row['project_name']}: "
                f"{row['first_warning_status']} warning "
                f"at Week {row['first_warning_week']}, "
                f"{row['weeks_earlier']} weeks earlier "
                f"than the assumed Week 12 quarterly report.\n"
            )

        if live_jira is not None:
            mapped_count = int(
                (live_jira["jira_mapping_status"] == "MAPPED").sum()
            )
            unmapped_count = int(
                (live_jira["jira_mapping_status"] == "UNMAPPED").sum()
            )
            report.write("\nLIVE JIRA MAPPING COVERAGE\n")
            report.write("-" * 50 + "\n")
            report.write(f"Projects with verified Jira issues: {mapped_count}\n")
            report.write(f"Projects without verified Jira issues: {unmapped_count}\n")

        report.write("\nOUTPUT FILES\n")
        report.write("-" * 50 + "\n")
        report.write("1. weekly_project_status.csv\n")
        report.write("2. project_summary.csv\n")
        report.write("3. early_warning_results.csv\n")
        report.write("4. python_processing_report.txt\n")

        if jira_api_path.exists():
            report.write("5. jira_api_data.csv\n")
            report.write("6. live_jira_project_status.csv\n")

        report.write("\nINTEGRATION NOTE\n")
        report.write("-" * 50 + "\n")
        report.write(
            "Historical cost and progress calculations use CSV input files. "
            "Live Jira status uses jira_api_data.csv when it is available. "
            "Azure Data Factory and Power BI are planned for later stages.\n"
        )

    # Display results in PowerShell
    print("PROJECT SUMMARY")
    print("=" * 80)
    print(summary.to_string(index=False))

    print("\nEARLY WARNING RESULTS")
    print("=" * 80)
    print(early_warnings.to_string(index=False))

    print("\nExecution completed successfully.")
    print(f"Output folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()