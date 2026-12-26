import os
from pathlib import Path

import pandas as pd
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "output"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "jira_api_data.csv"
PROJECTS_FILE = PROJECT_DIR / "data" / "projects.csv"


# --------------------------------------------------
# 2. LOAD ENVIRONMENT VARIABLES
# --------------------------------------------------

load_dotenv(PROJECT_DIR / ".env")

JIRA_BASE_URL = os.getenv("JIRA_BASE_URL", "").strip()
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "").strip()
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "").strip()
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "KAN").strip()


# --------------------------------------------------
# 3. VALIDATE CONFIGURATION
# --------------------------------------------------

if not all([
    JIRA_BASE_URL,
    JIRA_EMAIL,
    JIRA_API_TOKEN,
    JIRA_PROJECT_KEY
]):
    raise ValueError("Missing Jira configuration in .env file")


# --------------------------------------------------
# 4. JIRA API CONFIGURATION
# --------------------------------------------------

API_URL = (
    JIRA_BASE_URL.rstrip("/")
    + "/rest/api/3/search/jql"
)

AUTH = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)

HEADERS = {
    "Accept": "application/json"
}

JQL_QUERY = (
    f'project = "{JIRA_PROJECT_KEY}" '
    'ORDER BY created DESC'
)

FIELDS = [
    "summary",
    "issuetype",
    "status",
    "assignee",
    "priority",
    "labels",
    "created",
    "updated",
    "resolutiondate",
    "duedate"
]


# --------------------------------------------------
# 5. EXTRACT ALL JIRA ISSUES
# --------------------------------------------------

def extract_jira_issues():

    print("Connecting to Jira Cloud...")
    print(f"Project Key: {JIRA_PROJECT_KEY}")

    all_issues = []
    next_page_token = None

    while True:

        params = {
            "jql": JQL_QUERY,
            "maxResults": 100,
            "fields": ",".join(FIELDS)
        }

        if next_page_token:
            params["nextPageToken"] = next_page_token

        response = requests.get(
            API_URL,
            auth=AUTH,
            headers=HEADERS,
            params=params,
            timeout=30
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"Jira API failed: HTTP {response.status_code}\n"
                f"Response: {response.text[:1000]}"
            )

        data = response.json()

        issues = data.get("issues", [])

        all_issues.extend(issues)

        print(
            f"Retrieved {len(issues)} issues. "
            f"Total: {len(all_issues)}"
        )

        next_page_token = data.get("nextPageToken")

        if not next_page_token:
            break

    return all_issues


# --------------------------------------------------
# 6. TRANSFORM JIRA ISSUE DATA
# --------------------------------------------------

def transform_jira_issues(issues):

    records = []

    for issue in issues:

        fields = issue.get("fields", {})

        assignee = fields.get("assignee")
        priority = fields.get("priority")
        status = fields.get("status")
        issue_type = fields.get("issuetype")
        labels = fields.get("labels") or []

        construction_project_id = None

        for label in labels:
            if isinstance(label, str) and label.startswith("cp-"):
                construction_project_id = label[3:]
                break

        record = {
            "issue_key": issue.get("key"),

            "summary": fields.get("summary"),

            "issue_type": (
                issue_type.get("name")
                if issue_type else None
            ),

            "status": (
                status.get("name")
                if status else None
            ),

            "status_category": (
                status.get("statusCategory", {}).get("name")
                if status else None
            ),

            "assignee": (
                assignee.get("displayName")
                if assignee else None
            ),

            "priority": (
                priority.get("name")
                if priority else None
            ),

            "labels": ", ".join(labels),

            "construction_project_id": construction_project_id,

            "created": fields.get("created"),

            "updated": fields.get("updated"),

            "resolution_date": fields.get("resolutiondate"),

            "due_date": fields.get("duedate")
        }

        records.append(record)

    return pd.DataFrame(
        records,
        columns=[
            "issue_key",
            "summary",
            "issue_type",
            "status",
            "status_category",
            "assignee",
            "priority",
            "labels",
            "construction_project_id",
            "created",
            "updated",
            "resolution_date",
            "due_date",
        ],
    )


# --------------------------------------------------
# 7. SAVE DATA TO CSV
# --------------------------------------------------

def save_to_csv(df):

    df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8"
    )

    print("\nCSV file generated successfully!")
    print("Output file:", OUTPUT_FILE)


# --------------------------------------------------
# 8. MAIN EXECUTION
# --------------------------------------------------

def main():

    projects_df = pd.read_csv(
        PROJECTS_FILE,
        dtype={"project_id": str},
    )
    project_ids = set(projects_df["project_id"].dropna())

    issues = extract_jira_issues()

    print("\nJira extraction completed successfully!")
    print("Total records:", len(issues))

    if not issues:
        print("No Jira issues found for this project.")
        save_to_csv(transform_jira_issues(issues))
        return

    df = transform_jira_issues(issues)

    DEFAULT_ISSUES = {"KAN-1", "KAN-2", "KAN-3"}

    construction_df = df[
        ~df["issue_key"].isin(DEFAULT_ISSUES)
    ].copy()

    mapped_df = construction_df[
        construction_df["construction_project_id"].notna()
    ]

    missing_label_df = construction_df[
        construction_df["construction_project_id"].isna()
    ]

    invalid_label_df = construction_df[
        construction_df["construction_project_id"].notna()
        & ~construction_df["construction_project_id"].isin(project_ids)
    ]

    mapped_projects = set(mapped_df["construction_project_id"])
    projects_without_issues = sorted(project_ids - mapped_projects)

    print("\nJIRA CONSTRUCTION PROJECT VALIDATION")
    print("=" * 80)
    print(f"Total issues retrieved: {len(df)}")
    print(f"Construction issues analysed: {len(construction_df)}")
    print(f"Construction projects in master: {len(project_ids)}")
    print(f"Successfully mapped issues: {len(mapped_df)}")
    print(f"Construction projects with Jira issues: {len(mapped_projects)}")
    print(f"Issues missing construction labels: {len(missing_label_df)}")
    print(f"Issues with invalid project labels: {len(invalid_label_df)}")
    print(f"Projects without Jira issues: {len(projects_without_issues)}")

    print("\nSuccessfully mapped issues:")
    if mapped_df.empty:
        print("None")
    else:
        for _, row in mapped_df.iterrows():
            print(
                f"- {row['issue_key']}: "
                f"{row['construction_project_id']} "
                f"({row['status']})"
            )

    print("\nIssues missing construction labels:")
    if missing_label_df.empty:
        print("None")
    else:
        for _, row in missing_label_df.iterrows():
            print(f"- {row['issue_key']}: {row['summary']}")

    print("\nIssues with invalid project labels:")
    if invalid_label_df.empty:
        print("None")
    else:
        for _, row in invalid_label_df.iterrows():
            print(
                f"- {row['issue_key']}: "
                f"{row['construction_project_id']}"
            )

    print("\nConstruction projects without Jira issues:")
    if not projects_without_issues:
        print("None")
    else:
        for project_id in projects_without_issues:
            print(f"- {project_id}")

    print("\nExcluded default Jira issues:")
    for issue_key in sorted(DEFAULT_ISSUES):
        print(f"- {issue_key}")

    save_to_csv(df)

    print("\nPreview:")
    print(df.head(10).to_string(index=False))


if __name__ == "__main__":
    main()