# Power BI Dashboard Implementation Guide

## FDE Construction Management — Project BC0392

**Status:** Documentation only. Power BI Desktop is not installed in this environment. No `.pbix` file exists and no `.pbix` file is claimed or created here.

**Purpose:** Step-by-step instructions for building the Power BI dashboard from the existing validated output CSV files.

**Source data (do not modify):**
- `output/weekly_project_status.csv` — weekly cost vs progress for 10 projects × 12 weeks (120 rows)
- `output/project_summary.csv` — latest project-level summary (10 rows)
- `output/early_warning_results.csv` — early warning projects P004 and P008 (2 rows)
- `output/live_jira_project_status.csv` — live Jira issue metadata snapshot (10 rows)

---

## 1. CSV Import Steps

1. Open Power BI Desktop.
2. Select **Get Data** → **Text/CSV**.
3. Navigate to `C:\FDE_Construction_Project\output\`.
4. Import each of the four CSV files:
   - `weekly_project_status.csv`
   - `project_summary.csv`
   - `early_warning_results.csv`
   - `live_jira_project_status.csv`
5. In the **Navigator**, select each file and click **Transform Data** to confirm column types:
   - `week`: Whole Number
   - `weekly_cost`, `budget`, `cumulative_cost`, `forecast_final_cost`: Fixed Decimal Number
   - `budget_used_pct`, `progress_pct`, `forecast_over_budget_pct`: Fixed Decimal Number
   - `project_id`, `issue_key`, `status`, `warning_status`, `labels`: Text
   - `updated`: Date/Time
6. Click **Close & Apply** to load all four tables into the model.

---

## 2. Data Model (Star Schema)

### Tables

| Table | Role | Rows | Primary Key |
|-------|------|------|-------------|
| `Projects` | Dimension | 10 | `project_id` |
| `WeeklyStatus` | Fact | 120 | (`project_id`, `week`) |
| `ProjectSummary` | Snapshot fact | 10 | `project_id` |
| `EarlyWarnings` | Snapshot fact | 2 | `project_id` |
| `LiveJiraStatus` | Snapshot fact | 10 | `issue_key` |

### `Projects` Dimension (build from `project_summary.csv`)

Create a `Projects` dimension table from `project_summary.csv` using these columns:
- `project_id`
- `project_name`
- `budget`
- `start_date`
- `end_date`

Alternatively, create a new table in Power Query referencing `project_summary.csv` and selecting only these dimension columns.

### Relationships (single direction, one-to-many)

| From Table | From Column | To Table | To Column | Cardinality | Cross Filter |
|------------|-------------|----------|-----------|-------------|--------------|
| `Projects` | `project_id` | `WeeklyStatus` | `project_id` | One to Many | Single |
| `Projects` | `project_id` | `ProjectSummary` | `project_id` | One to One | Single |
| `Projects` | `project_id` | `EarlyWarnings` | `project_id` | One to One | Single |
| `Projects` | `project_id` | `LiveJiraStatus` | `project_id` | One to One | Single |

**Rules:**
- All relationships are **single-direction** cross filter (from dimension to fact).
- No bidirectional relationships.
- No fact-to-fact relationships.
- `LiveJiraStatus` is not related to `WeeklyStatus` directly — they share `project_id` via `Projects` only.
- Live Jira status is kept **separate** from historical weekly progress.

---

## 3. DAX Measures

Create these measures in the `Projects` table (or a dedicated `Measures` table).

### Total Projects
```dax
Total Projects = DISTINCTCOUNT(Projects[project_id])
```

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

### Total Cost
```dax
Total Cost = SUM(WeeklyStatus[cumulative_cost])
```
*Note: Use `WeeklyStatus[cumulative_cost]` filtered to the latest week per project, or use `SUM(ProjectSummary[total_cost])` for the project-level snapshot.*

### Budget Utilization
```dax
Budget Utilization =
DIVIDE(
    SUM(ProjectSummary[total_cost]),
    SUM(ProjectSummary[budget])
)
```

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

### Weeks Earlier Than Quarterly Report
```dax
Weeks Earlier Than Quarterly Report =
SUM(EarlyWarnings[weeks_earlier])
```
*Note: Returns 8 for P004 and P008, blank for GREEN projects.*

---

## 4. Conditional Formatting for Warning Status

Apply to the `latest_warning_status` column in tables/matrix visuals:

| Value | Fill Color | Font Color | Meaning |
|-------|------------|------------|---------|
| GREEN | `#00B000` (green) | White | On track |
| YELLOW | `#FFC000` (amber) | Black | Caution |
| RED | `#FF0000` (red) | White | Critical |

**Steps:**
1. Select the table/matrix visual.
2. In the Format pane, expand **Cell elements**.
3. Select the `latest_warning_status` column.
4. Turn on **Background color** → **Format by field**.
5. Create a measure `WarningColor`:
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
6. Set **Background color** to `WarningColor`.
7. Turn on **Font color** → **Format by field** → `WarningColor`.

---

## 5. Dashboard Pages

### Page 1 — Executive Summary

**Purpose:** High-level project health overview for all 10 projects.

**Slicers:**
- `Projects[project_id]` (multi-select)
- `Projects[latest_warning_status]` (multi-select)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| KPI Card | Card | `Total Projects` |
| KPI Card | Card | `GREEN Projects` |
| KPI Card | Card | `YELLOW Projects` |
| KPI Card | Card | `RED Projects` |
| Project Health Table | Table | `Projects[project_id]`, `Projects[project_name]`, `Projects[budget]`, `ProjectSummary[total_cost]`, `ProjectSummary[budget_used_pct]`, `ProjectSummary[latest_progress_pct]`, `Projects[latest_warning_status]`, `ProjectSummary[forecast_over_budget_pct]`, `Warning Meaning` |
| Warning Legend | Text box | Static text explaining GREEN/YELLOW/RED |

**Conditional formatting:** Apply `WarningColor` to `Projects[latest_warning_status]`.

**Text box content:**
- GREEN — On track: spend and progress aligned.
- YELLOW — Caution: high spend (≥70% budget) with low progress (≤50%).
- RED — Critical: very high spend (≥85% budget) with low progress (≤60%).

---

### Page 2 — Weekly Cost vs Progress

**Purpose:** Show weekly expenditure and construction progress trends per project.

**Slicers:**
- `Projects[project_id]` (multi-select)
- `WeeklyStatus[week]` (slicer or range 1–12)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| Cumulative Cost Trend | Line Chart | X: `WeeklyStatus[week]`, Y: `WeeklyStatus[cumulative_cost]`, Legend: `Projects[project_id]` |
| Progress Trend | Line Chart | X: `WeeklyStatus[week]`, Y: `WeeklyStatus[progress_pct]`, Legend: `Projects[project_id]` |
| Weekly Cost | Column Chart | X: `WeeklyStatus[week]`, Y: `WeeklyStatus[weekly_cost]`, Legend: `Projects[project_id]` |
| Cost vs Progress Scatter | Scatter Chart | X: `WeeklyStatus[progress_pct]`, Y: `WeeklyStatus[budget_used_pct]`, Size: `WeeklyStatus[weekly_cost]`, Color: `Projects[latest_warning_status]`, Legend: `Projects[project_id]` |

**Note:** All data is from validated sample historical data. Live Jira statuses (all "To Do") are not used as historical progress.

---

### Page 3 — Forecast & Budget

**Purpose:** Show forecast final cost, budget utilization, and over-run percentages.

**Slicers:**
- `Projects[project_id]` (multi-select)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| Forecast vs Budget | Column Chart | X: `Projects[project_id]`, Y: `ProjectSummary[budget]` and `ProjectSummary[forecast_final_cost]` |
| Budget Utilization % | Bar Chart | X: `Projects[project_id]`, Y: `Budget Utilization` measure |
| Forecast Over Budget % | Bar Chart | X: `Projects[project_id]`, Y: `Forecast Over Budget %` measure |
| Forecast Table | Table | `Projects[project_id]`, `Projects[project_name]`, `Projects[budget]`, `ProjectSummary[total_cost]`, `ProjectSummary[forecast_final_cost]`, `ProjectSummary[forecast_over_budget_pct]`, `Projects[latest_warning_status]` |

---

### Page 4 — Early Warning Analysis

**Purpose:** Demonstrate that warnings appear 8 weeks earlier than the Week 12 quarterly report.

**Slicers:**
- None required (or `Projects[project_id]`)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| Early Warning Table | Table | `EarlyWarnings[project_id]`, `Projects[project_name]`, `EarlyWarnings[first_warning_week]`, `EarlyWarnings[first_warning_status]`, `EarlyWarnings[latest_warning_status]`, `EarlyWarnings[weeks_earlier]` |
| Weeks Earlier KPI | Card | `Weeks Earlier Than Quarterly Report` |
| Warning Week vs Quarterly | Column Chart | X: `EarlyWarnings[project_id]`, Y: `EarlyWarnings[first_warning_week]` |
| Red Projects Table | Table | `Projects[project_id]`, `Projects[project_name]`, `ProjectSummary[forecast_over_budget_pct]` filtered to RED |

**Key finding to highlight:**
- P004 (Hospital Extension): First YELLOW at Week 4, RED at Week 7 → 8 weeks earlier than Week 12 quarterly report.
- P008 (Bridge Construction): First YELLOW at Week 4, RED at Week 7 → 8 weeks earlier than Week 12 quarterly report.

**Text box:** "Early-warning proof uses validated sample historical data (jira_progress.csv). Live Jira API issues are all currently 'To Do' and do not provide historical weekly progress."

---

### Page 5 — Live Jira Status

**Purpose:** Show current Jira issue metadata separately from historical sample progress.

**Slicers:**
- `Projects[project_id]` (multi-select)
- `LiveJiraStatus[status]` (multi-select)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| Live Jira Issues Table | Table | `LiveJiraStatus[project_id]`, `Projects[project_name]`, `LiveJiraStatus[issue_key]`, `LiveJiraStatus[summary]`, `LiveJiraStatus[issue_type]`, `LiveJiraStatus[status]`, `LiveJiraStatus[priority]`, `LiveJiraStatus[labels]`, `LiveJiraStatus[updated]` |
| Issue Count by Status | Column Chart | X: `LiveJiraStatus[status]`, Y: Count of `LiveJiraStatus[issue_key]` |
| Issue Count by Priority | Column Chart | X: `LiveJiraStatus[priority]`, Y: Count of `LiveJiraStatus[issue_key]` |

**Text box (required disclaimer):**
"Live Jira status is a current-point-in-time snapshot. All construction issues (KAN-5 through KAN-14) are currently 'To Do'. This table shows live Jira issue metadata only — it does not represent historical weekly progress. Historical weekly progress comes from validated sample data."

---

## 6. Honest Disclosures

| Item | Status |
|------|--------|
| Power BI Desktop installed | Not installed in this environment — must be installed on the presentation machine |
| `.pbix` file exists | No — must be created from scratch using this guide |
| Live Jira provides weekly progress | No — all 10 construction issues are "To Do"; no weekly progress from API |
| 8-week early warning from live Jira | No — proven from sample historical data (P004/P008 flagged Week 4) |
| Historical progress derivable from live Jira | No — must not claim this |

**Key message:** The 8-week-early-warning target is demonstrated using the validated sample historical data (P004/P008 flagged YELLOW at Week 4 and RED at Week 7, which is 8 weeks before the Week 12 quarterly report). Live Jira data provides current issue metadata only and is shown separately on Page 5.

---

## 7. Files to Preserve (Do Not Modify)

- `data/projects.csv`
- `data/projects_mapping.csv`
- `data/accounts_costs.csv`
- `data/jira_progress.csv`
- `output/weekly_project_status.csv`
- `output/project_summary.csv`
- `output/early_warning_results.csv`
- `output/live_jira_project_status.csv`
- `python/run_demo.py`
- `python/jira_api_extractor.py`
- `sql/weekly_analysis.sql`
- `sql/project_summary.sql`
- `construction.db`

---

## 8. Scalability to 35 Projects

- Extend `projects.csv` with P011–P035.
- Extend `projects_mapping.csv` with corresponding ACC/JIRA codes.
- Jira labels use convention `cp-P001` through `cp-P035` within the same KAN project (no new Jira projects needed).
- Re-run `run_demo.py` and the Jira extractor, then refresh Power BI.
