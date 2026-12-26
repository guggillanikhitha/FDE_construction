# Synthetic Demonstration Data Scope

## Dataset size

The expanded input set contains 35 projects, 35 mapping rows, 420 weekly cost
records, and 420 weekly progress records (12 weeks per project). Python outputs
contain 420 weekly status rows, 35 project summaries, and two early-warning
rows. These counts describe the generated files, not a Power BI validation.

## Project master

P001-P010 retain their pre-expansion project, cost, progress, and mapping values.
P011-P035 are illustrative projects; their project names are prefixed with
`Synthetic Demonstration -` and their budgets are synthetic.

## Historical cost and progress

The P011-P035 rows in `accounts_costs.csv` and `jira_progress.csv` are synthetic
demonstration history. Each project has 12 weekly observations. Synthetic cost
weights are 4%, 4%, 5%, 5%, 5%, 5%, 6%, 6%, 6%, 5%, 5%, and 4% of budget
(60% total). Synthetic progress increases monotonically from 5% to 60%.
These values keep the demonstration projects below the existing warning
thresholds.

Warning rules are YELLOW when budget utilization is at least 70% and progress
is at most 50%, and RED when utilization is at least 85% and progress is at
most 60%. Warnings are sticky at the highest level reached.

P004 and P008 retain the validated warning demonstrations: each is at 80% of
budget and 45% progress at Week 4, first warns YELLOW in Week 4, and becomes
RED in Week 7. Their Week 12 forecasts are 12.94% and 15.51% over budget,
respectively, eight weeks before the assumed Week 12 quarterly report. These
are historical-data demonstrations, not Jira-derived progress alerts.

## Jira identity and coverage

`JIRA-011` through `JIRA-035` in the project mapping and historical progress
files are local reference codes only. They do not identify actual Jira issues.
Only Jira issues retrieved from the Jira REST API and carrying a matching
`cp-P###` label may populate live Jira fields. The last verified extraction,
recorded 2026-12-27, contained 13 actual API issue rows: 10 construction
projects were mapped and 25 projects remained unmapped. This is a point-in-time
snapshot; do not claim the Jira state is current without a new extraction.
Projects without a verified issue remain in
`live_jira_project_status.csv` with `jira_mapping_status=UNMAPPED` and blank
Jira issue/status fields.
The 10 mapped / 25 unmapped split describes Jira issue availability only; all
35 projects remain in the historical inputs and processing outputs.
