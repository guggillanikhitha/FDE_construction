# Power BI DAX Measures Reference

## FDE Construction Management — Project BC0392

**Status:** Documentation only. Power BI Desktop is not installed in this environment. No `.pbix` file exists.

**Source tables:**
- `Projects` (dimension): `project_id`, `project_name`, `budget`, `start_date`, `end_date`
- `WeeklyStatus` (fact): `project_id`, `week`, `weekly_cost`, `progress_pct`, `cumulative_cost`, `budget_used_pct`, `forecast_final_cost`, `forecast_over_budget_pct`, `warning_status`
- `ProjectSummary` (snapshot): `project_id`, `project_name`, `budget`, `total_cost`, `budget_used_pct`, `latest_progress_pct`, `forecast_final_cost`, `forecast_over_budget_pct`, `latest_warning_status`, `first_warning_week`, `first_warning_status`
- `EarlyWarnings` (snapshot): `project_id`, `first_warning_week`, `first_warning_status`, `latest_warning_status`, `weeks_earlier`, `quarterly_reporting_week`
- `LiveJiraStatus` (snapshot): `project_id`, `issue_key`, `summary`, `status`, `priority`, `labels`, `updated`

---

## 1. Project Count Measures

### Total Projects
```dax
Total Projects = DISTINCTCOUNT(Projects[project_id])
```
Returns 10 for the proof of concept sample.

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
- GREEN Projects: 8
- YELLOW Projects: 0
- RED Projects: 2 (P004, P008)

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
Expected result: 8 (for P004 and P008 combined, each contributes 8; use without aggregation per project for individual values).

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

## 8. Expected Measure Results (Sample Data)

| Measure | Expected Value |
|---------|---------------|
| Total Projects | 10 |
| GREEN Projects | 8 |
| YELLOW Projects | 0 |
| RED Projects | 2 |
| Total Cost (all projects) | 38,100,000 |
| RED Projects | P004, P008 |
| Weeks Earlier Than Quarterly | 8 |

---

## 9. Usage Notes

- All measures reference `ProjectSummary` (project-level snapshot) rather than `WeeklyStatus` (120-row weekly fact) for project-level KPIs, to avoid double-counting across weeks.
- `Weeks Earlier Than Quarterly Report` should be used with `EarlyWarnings` table filtered to the selected project(s).
- `WarningColor` measure is intended for conditional formatting only, not for display as a text value.
- Live Jira table (`LiveJiraStatus`) has no financial measures — it is metadata only (issue status, labels, updated timestamp).
- Do not create measures that derive historical progress from live Jira `status` — all live issues are "To Do".
