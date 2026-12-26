# Over budget, and nobody noticed for three months

Nikhitha Guggilla | Azure Data Engineer

## Project overview

This construction-monitoring demonstration combines weekly expenditure and work
progress, forecasts final cost, and raises sticky early warnings when spend and
progress fall out of balance.

## Dataset and verified snapshot

| Data | Rows | Scope |
|---|---:|---|
| `data/projects.csv` | 35 | P001–P035 |
| `data/project_mapping.csv` | 35 | One ACC and local progress reference per project |
| `data/accounts_costs.csv` | 420 | 12 weekly cost rows per project |
| `data/jira_progress.csv` | 420 | 12 weekly progress rows per project |
| `output/weekly_project_status.csv` | 420 | Python weekly results |
| `output/project_summary.csv` | 35 | Python project summaries |
| `output/early_warning_results.csv` | 2 | P004 and P008 |
| `output/jira_api_data.csv` | 13 | Last recorded Jira REST API extraction |
| `output/live_jira_project_status.csv` | 35 | Project rows with MAPPED/UNMAPPED status |

P001–P010 retain the prior project, cost, progress, and mapping records.
P011–P035 are explicitly synthetic demonstration projects; their budgets,
weekly costs, and historical progress are not actual business records.

The last verified Jira extraction, recorded on 2026-12-27, returned 13 issues:
10 actual construction projects mapped by matching `cp-P001`–`cp-P010` labels,
and 25 projects without a verified issue. P011–P035 are UNMAPPED. Their
`JIRA-011`–`JIRA-035` values are local reference codes, not actual Jira issues.
This is a point-in-time snapshot, not a guarantee of current Jira status or
complete live Jira coverage.
The 10 mapped / 25 unmapped split describes Jira issue availability only; all
35 projects remain in the project, cost/progress, Python, SQL, and reporting
workflows.

## Warning rules and demonstration

- **YELLOW:** budget utilization is at least 70% and progress is at most 50%.
- **RED:** budget utilization is at least 85% and progress is at most 60%.
- Warnings are sticky: a project retains its highest warning level reached.

P004 and P008 demonstrate early warning using their preserved historical
scenarios. At Week 4, each has used 80% of budget while progress is 45%, so the
first warning is YELLOW. Both later become RED at Week 7. Their Week 12
forecasts are 12.94% over budget for P004 and 15.51% for P008, eight weeks
before the assumed Week 12 quarterly report. These are demonstration results,
not alerts derived from Jira.

## Execution workflow

Requirements are `pandas`, `requests`, and `python-dotenv`.

1. From the repository root, install dependencies with
   `python -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and replace every placeholder locally.
   `.env` is ignored by Git; never commit or share its contents.
3. Run `python .\python\run_pipeline.py --dry-run` to check prerequisites and
   review the planned sequence. Preflight still requires `.env`; dry-run writes
   a log but does not call Jira, create backups, or regenerate data outputs.
4. Run `python .\python\run_pipeline.py` for the live workflow.

The master pipeline executes this sequence:

1. Check dependencies, Jira configuration, project files, and project IDs.
2. Run the Jira connection test.
3. Back up existing output files and `construction.db` after the connection
   test succeeds.
4. Validate the historical CSV inputs.
5. Extract Jira issues with the read-only Jira REST API.
6. Generate Python weekly status, summaries, warnings, live status, and report.
7. Create or verify the SQLite schema, then load the CSV inputs.
8. Run SQL data verification, weekly analysis, and project summary.
9. Validate row counts, Jira mapping, forecasts, warnings, and Python/SQL
   consistency.

The extractor is the live-data source; historical progress and local `JIRA-*`
references are never substituted for Jira responses. Do not use
`mock_jira_api.py` for live results. The pipeline does not create Jira issues.

## Power BI

Import the generated CSVs from `output/` and use
[`documentation/powerbi_dashboard_guide.md`](documentation/powerbi_dashboard_guide.md)
and [`documentation/powerbi_dax_measures.md`](documentation/powerbi_dax_measures.md)
for the model, measures, and four-page report design. The existing PBIX file is
present in the repository, but it has not been validated or refreshed against
the expanded 35-project outputs. Do not claim the dashboard is validated until
it is refreshed and checked in Power BI Desktop.

Keep live Jira status separate from the 12-week historical progress data. The
live status table reports 10 mapped and 25 unmapped projects in the last
verified extraction; confirm a fresh extraction before describing current
coverage.

See [`documentation/synthetic_data_scope.md`](documentation/synthetic_data_scope.md)
for data provenance and the boundary between synthetic history and actual Jira
records.
