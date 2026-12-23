-- ==================================================
-- WEEKLY CONSTRUCTION COST AND PROGRESS ANALYSIS
-- ==================================================

WITH combined_data AS (

    SELECT
        p.project_id,
        p.project_name,
        p.budget,
        c.week,
        c.weekly_cost,
        j.progress_pct

    FROM projects p

    INNER JOIN projects_mapping m
        ON p.project_id = m.project_id

    INNER JOIN accounts_costs c
        ON m.accounts_project_code = c.accounts_project_code

    INNER JOIN jira_progress j
        ON m.jira_project_code = j.jira_project_code
        AND c.week = j.week
),

cumulative_data AS (

    SELECT
        *,
        SUM(weekly_cost) OVER (
            PARTITION BY project_id
            ORDER BY week
            ROWS BETWEEN UNBOUNDED PRECEDING
            AND CURRENT ROW
        ) AS cumulative_cost

    FROM combined_data
),

forecast_data AS (

    SELECT
        *,
        (cumulative_cost / budget) * 100
            AS budget_used_pct,

        cumulative_cost /
            NULLIF(progress_pct / 100.0, 0)
            AS forecast_final_cost

    FROM cumulative_data
),

warning_data AS (

    SELECT
        *,
        ((forecast_final_cost / budget) - 1) * 100
            AS forecast_over_budget_pct,

        CASE
            WHEN budget_used_pct >= 85
                 AND progress_pct <= 60
                THEN 2

            WHEN budget_used_pct >= 70
                 AND progress_pct <= 50
                THEN 1

            ELSE 0
        END AS raw_warning_level

    FROM forecast_data
),

sticky_warnings AS (

    SELECT
        *,
        MAX(raw_warning_level) OVER (
            PARTITION BY project_id
            ORDER BY week
            ROWS BETWEEN UNBOUNDED PRECEDING
            AND CURRENT ROW
        ) AS warning_level

    FROM warning_data
)

SELECT
    project_id,
    project_name,
    week,
    budget,
    weekly_cost,
    cumulative_cost,
    progress_pct,
    budget_used_pct,
    forecast_final_cost,
    forecast_over_budget_pct,

    CASE warning_level
        WHEN 2 THEN 'RED'
        WHEN 1 THEN 'YELLOW'
        ELSE 'GREEN'
    END AS warning_status

FROM sticky_warnings

ORDER BY project_id, week;