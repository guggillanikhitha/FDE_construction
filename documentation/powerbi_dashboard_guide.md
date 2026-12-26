# Power BI Dashboard Implementation Guide

## FDE Construction Management — Project BC0392

**Status:** A `.pbix` file is present, but it has not been refreshed or validated against the expanded 35-project outputs. This guide describes a proposed model and report workflow; it does not certify the PBIX.

**Purpose:** Step-by-step instructions for building the Power BI dashboard from the existing validated output CSV files.

**Source data (do not modify):**
- `output/weekly_project_status.csv` — weekly cost vs progress for 35 projects × 12 weeks (420 rows)
- `output/project_summary.csv` — latest project-level summary (35 rows)
- `output/early_warning_results.csv` — early warning projects P004 and P008 (2 rows)
- `output/live_jira_project_status.csv` — 35 project rows; verified Jira mappings are marked `MAPPED`, remaining projects `UNMAPPED`
- `output/jira_api_data.csv` — last recorded actual Jira REST API extraction (13 issues); never use historical progress as a live Jira substitute

The last verified extraction returned 10 mapped construction projects and 25
unmapped projects. Treat those counts as a dated snapshot, not current Jira
coverage.

---

## 1. CSV Import Steps

1. Open Power BI Desktop.
2. Select **Get Data** → **Text/CSV**.
3. Navigate to the repository's `output/` folder.
4. Import each of the four CSV files:
   - `weekly_project_status.csv`
   - `project_summary.csv`
   - `early_warning_results.csv`
   - `live_jira_project_status.csv`
5. In the **Navigator**, select each file and click **Transform Data** to confirm column types:
   - `week`: Whole Number
   - `weekly_cost`, `budget`, `cumulative_cost`, `forecast_final_cost`: Fixed Decimal Number
   - `budget_used_pct`, `progress_pct`, `forecast_over_budget_pct`: Fixed Decimal Number
   - `project_id`, `issue_key`, `status`, `warning_status`, `labels`, `jira_mapping_status`: Text
   - `updated`: Date/Time
6. Click **Close & Apply** to load all four tables into the model.

---

## 2. Data Model (Star Schema)

### Tables

| Table | Role | Rows | Primary Key |
|-------|------|------|-------------|
| `Projects` | Dimension | 35 | `project_id` |
| `WeeklyStatus` | Fact | 420 | (`project_id`, `week`) |
| `ProjectSummary` | Snapshot fact | 35 | `project_id` |
| `EarlyWarnings` | Snapshot fact | 2 | `project_id` |
| `LiveJiraStatus` | Snapshot fact | 35 | `project_id` |

### `Projects` Dimension

Create a 35-row `Projects` dimension from `data/projects.csv` using:
- `project_id`
- `project_name`
- `budget`
- `start_date`
- `end_date`

Merge `latest_warning_status` from `project_summary.csv` into this dimension by
`project_id` so status slicers and warning-count measures have that column.
Keep project-level cost and forecast measures in `ProjectSummary`.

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

**Purpose:** High-level project health overview for all 35 projects.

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

Warnings are sticky at the highest level reached: a later improvement does not
lower a project's warning level in this demonstration.

---

### Page 2 — Weekly Progress & Spending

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

**Note:** P001–P010 retain the existing historical data. P011–P035 use explicitly synthetic demonstration cost and progress history; neither is represented as live Jira progress.

---

### Page 3 — Project Risk & Forecast Analysis

**Purpose:** Show forecasts, budget utilization, and early-warning risk across all 35 projects.

**Slicers:**
- `Projects[project_id]` (multi-select)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| Forecast vs Budget | Column Chart | X: `Projects[project_id]`, Y: `ProjectSummary[budget]` and `ProjectSummary[forecast_final_cost]` |
| Budget Utilization % | Bar Chart | X: `Projects[project_id]`, Y: `Budget Utilization` measure |
| Forecast Over Budget % | Bar Chart | X: `Projects[project_id]`, Y: `Forecast Over Budget %` measure |
| Forecast Table | Table | `Projects[project_id]`, `Projects[project_name]`, `Projects[budget]`, `ProjectSummary[total_cost]`, `ProjectSummary[forecast_final_cost]`, `ProjectSummary[forecast_over_budget_pct]`, `Projects[latest_warning_status]` |
| Early Warning Table | Table | `EarlyWarnings[project_id]`, `Projects[project_name]`, `EarlyWarnings[first_warning_week]`, `EarlyWarnings[first_warning_status]`, `EarlyWarnings[latest_warning_status]`, `EarlyWarnings[weeks_earlier]` |

**Key finding to highlight:**
- P004 (Hospital Extension): Week 4 spend is 80% and progress is 45%; first YELLOW is Week 4, later RED is Week 7, and final forecast is 12.94% over budget.
- P008 (Bridge Construction): Week 4 spend is 80% and progress is 45%; first YELLOW is Week 4, later RED is Week 7, and final forecast is 15.51% over budget.
- Both demonstrations warn eight weeks before the assumed Week 12 quarterly report. These warnings use historical progress data, not live Jira status.

---

### Page 4 — Live Jira Project Status

**Purpose:** Show current Jira issue metadata separately from historical sample progress.

**Slicers:**
- `Projects[project_id]` (multi-select)
- `LiveJiraStatus[status]` (multi-select)

**Visuals:**

| Visual | Type | Fields |
|--------|------|--------|
| Live Jira Projects Table | Table | `LiveJiraStatus[project_id]`, `Projects[project_name]`, `LiveJiraStatus[jira_mapping_status]`, `LiveJiraStatus[issue_key]`, `LiveJiraStatus[summary]`, `LiveJiraStatus[issue_type]`, `LiveJiraStatus[status]`, `LiveJiraStatus[priority]`, `LiveJiraStatus[labels]`, `LiveJiraStatus[updated]` |
| Issue Count by Status | Column Chart | X: `LiveJiraStatus[status]`, Y: Count of `LiveJiraStatus[issue_key]` |
| Issue Count by Priority | Column Chart | X: `LiveJiraStatus[priority]`, Y: Count of `LiveJiraStatus[issue_key]` |
| Jira Mapping Coverage | Cards | Last verified snapshot: 10 `MAPPED`, 25 `UNMAPPED`; refresh before presenting as current |

**Text box (required disclaimer):**
"Live Jira status is a current-point-in-time snapshot. A project is MAPPED only when an actual Jira issue with the matching cp-P### label is returned by the REST API. UNMAPPED rows have blank issue keys and statuses. Live Jira status does not represent historical weekly progress."

---

## 6. Honest Disclosures

| Item | Status |
|------|--------|
| Power BI Desktop validation | Not performed against the expanded 35-project outputs |
| `.pbix` file exists | Yes, but it has not been refreshed or validated against the expanded outputs |
| Live Jira provides weekly progress | No — Jira supplies current issue status only; weekly progress remains historical project data |
| 8-week early warning from live Jira | No — demonstrated by historical progress data (P004/P008 flagged Week 4) |
| Historical progress derivable from live Jira | No — must not claim this |

**Key message:** The P004/P008 warning scenarios use historical progress data. P011–P035 cost and progress rows are synthetic demonstration data. Jira coverage is reported separately and must distinguish mapped from unmapped projects.

---

## 7. Data Provenance and Refresh

- P001–P010 project, cost, and historical-progress records retain their original values.
- P011–P035 are illustrative synthetic projects; their historical cost/progress values are not real financial or Jira records.
- `JIRA-011`–`JIRA-035` are local historical-progress reference codes only. They are not actual Jira issues.
- Refresh the live Jira snapshot only from `jira_api_extractor.py`; do not infer Jira issues from these local reference codes.
- The last verified Jira snapshot was recorded on 2026-12-27: 13 issues, 10 mapped construction projects, and 25 unmapped projects. Re-extract before reporting current coverage.

---

## 8. Refresh and 35-Project Scope

- Import the refreshed weekly, summary, early-warning, and live Jira CSVs, then use **Refresh** in Power BI.
- The project dimension, weekly fact, summaries, and risk visuals scale to 35 IDs without changing their existing column names.
- Jira labels use `cp-P001` through `cp-P035`; only labels verified in the live API extraction count as mapped.
- The PBIX was not updated as part of the data expansion. Refresh and verify all 35 project rows and the 10/25 Jira mapping coverage in Power BI Desktop before claiming dashboard compatibility.
