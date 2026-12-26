# Power BI DAX Measures Reference

## FDE Construction Management — Project BC0392

**Status:** A `.pbix` file is present, but these measures and the report have not been validated in Power BI Desktop against the expanded 35-project outputs.

**Source tables:**
- `Projects` (dimension): `project_id`, `project_name`, `budget`, `start_date`, `end_date`, `latest_warning_status` (merged from `ProjectSummary` by `project_id`)
- `WeeklyStatus` (fact): `project_id`, `week`, `weekly_cost`, `progress_pct`, `cumulative_cost`, `budget_used_pct`, `forecast_final_cost`, `forecast_over_budget_pct`, `warning_status`
- `ProjectSummary` (snapshot): `project_id`, `project_name`, `budget`, `total_cost`, `budget_used_pct`, `latest_progress_pct`, `forecast_final_cost`, `forecast_over_budget_pct`, `latest_warning_status`, `first_warning_week`, `first_warning_status`
- `EarlyWarnings` (snapshot): `project_id`, `first_warning_week`, `first_warning_status`, `latest_warning_status`, `weeks_earlier`, `quarterly_reporting_week`
- `LiveJiraStatus` (snapshot): `project_id`, `jira_mapping_status`, `issue_key`, `summary`, `status`, `priority`, `labels`, `updated`

---

## 1. Project Count Measures

### Total Projects
```dax
Total Projects = DISTINCTCOUNT(Projects[project_id])
```
Returns 35 for the expanded project master.

---

## 2. Warning Count Measures

### GREEN Projects
```dax
GREEN Projects =
COUNTROWS(
    FILTER(
        Projects,
        Projects[latest_warning_status] = "GREEN"
    )
)
```

### YELLOW Projects
```dax
YELLOW Projects =
COUNTROWS(
    FILTER(
        Projects,
        Projects[latest_warning_status] = "YELLOW"
    )
)
```

### RED Projects
```dax
RED Projects =
COUNTROWS(
    FILTER(
        Projects,
        Projects[latest_warning_status] = "RED"
    )
)
```

**Expected results (sample data):**
- GREEN Projects: 33
- YELLOW Projects: 0
- RED Projects: 2 (P004, P008)
- The expanded synthetic demonstration set should report 33 GREEN, 0 YELLOW, and 2 RED.

These are expected results from the generated CSV snapshot, not verified
Power BI visual results.

---

## 3. Financial Measures

### Total Cost
```dax
Total Cost = SUM(ProjectSummary[total_cost])
```
Returns the latest cumulative cost per project.

### Budget Utilization
```dax
Budget Utilization =
DIVIDE(
    SUM(ProjectSummary[total_cost]),
    SUM(ProjectSummary[budget])
)
```
Format as percentage.

### Forecast Final Cost
```dax
Forecast Final Cost = SUM(ProjectSummary[forecast_final_cost])
```

### Forecast Over Budget %
```dax
Forecast Over Budget % =
DIVIDE(
    SUM(ProjectSummary[forecast_final_cost]) - SUM(ProjectSummary[budget]),
    SUM(ProjectSummary[budget])
)
```
Format as percentage.

---

## 4. Warning Meaning Measure

### Warning Meaning
```dax
Warning Meaning =
SWITCH(
    SELECTEDVALUE(Projects[latest_warning_status]),
    "GREEN", "On track — spend and progress aligned.",
    "YELLOW", "Caution — high spend (≥70% budget) with low progress (≤50%).",
    "RED", "Critical — very high spend (≥85% budget) with low progress (≤60%).",
    "Unknown"
)
```
Use in table tooltips or as a standalone column.
The warning level is sticky at the highest level reached.

---

## 5. Warning Color Measure (for Conditional Formatting)

### Warning Color
```dax
WarningColor =
SWITCH(
    SELECTEDVALUE(Projects[latest_warning_status]),
    "GREEN", "#00B000",
    "YELLOW", "#FFC000",
    "RED", "#FF0000",
    "#808080"
)
```
Apply this measure to **Background color** and **Font color** of the `latest_warning_status` column via "Format by field".

---

## 6. Early Warning Measure

### Weeks Earlier Than Quarterly Report
```dax
Weeks Earlier Than Quarterly Report =
SUM(EarlyWarnings[weeks_earlier])
```
Expected result: 16 summed across both warnings; each project contributes 8 weeks individually.

---

## 7. Weekly Fact Measures (Optional)

### Total Weekly Cost
```dax
Total Weekly Cost = SUM(WeeklyStatus[weekly_cost])
```

### Total Cumulative Cost
```dax
Total Cumulative Cost = SUM(WeeklyStatus[cumulative_cost])
```

### Average Progress %
```dax
Average Progress % = AVERAGE(WeeklyStatus[progress_pct])
```

---

## 8. Jira Mapping Coverage Measures

### Mapped Jira Projects
```dax
Mapped Jira Projects =
CALCULATE(
    DISTINCTCOUNT(LiveJiraStatus[project_id]),
    LiveJiraStatus[jira_mapping_status] = "MAPPED"
)
```

### Unmapped Jira Projects
```dax
Unmapped Jira Projects =
CALCULATE(
    DISTINCTCOUNT(LiveJiraStatus[project_id]),
    LiveJiraStatus[jira_mapping_status] = "UNMAPPED"
)
```

### Jira Mapping Coverage %
```dax
Jira Mapping Coverage % =
DIVIDE([Mapped Jira Projects], [Total Projects])
```

The live Jira table has one row per project. For an `UNMAPPED` row, `issue_key` and Jira status fields are blank; do not count it as a Jira issue.

For the last verified Jira snapshot (2026-12-27), expected counts are 10
`MAPPED`, 25 `UNMAPPED`, and 28.57% coverage. Re-extract before treating these
as current Jira values.

---

## 9. Expected Measure Results (Expanded Demonstration Data)

| Measure | Expected Value |
|---------|---------------|
| Total Projects | 35 |
| GREEN Projects | 33 |
| YELLOW Projects | 0 |
| RED Projects | 2 |
| Mapped Jira Projects (last verified snapshot) | 10 |
| Unmapped Jira Projects (last verified snapshot) | 25 |
| Jira Mapping Coverage (last verified snapshot) | 28.57% |
| Total Cost (all projects) | Recalculate from the refreshed ProjectSummary table |
| RED Projects | P004, P008 |
| Weeks Earlier Than Quarterly (sum across both warnings) | 16 |

---

## 10. Usage Notes

- All measures reference `ProjectSummary` (project-level snapshot) rather than `WeeklyStatus` (420-row weekly fact) for project-level KPIs, to avoid double-counting across weeks.
- `Weeks Earlier Than Quarterly Report` should be used with `EarlyWarnings` table filtered to the selected project(s).
- `WarningColor` measure is intended for conditional formatting only, not for display as a text value.
- Live Jira table (`LiveJiraStatus`) has no financial measures — it is metadata only, with explicit mapped/unmapped coverage.
- Do not derive historical weekly progress from live Jira `status`; use the historical progress fact.
