-- ==========================================
-- PROJECT LEVEL EARLY WARNING SUMMARY
-- ==========================================

WITH combined_data AS (

    SELECT
        p.project_id,
        p.project_name,
        p.budget,
        c.week,
        c.weekly_cost,
        j.progress_pct

    FROM projects p

    JOIN projects_mapping m
        ON p.project_id = m.project_id

    JOIN accounts_costs c
        ON m.accounts_project_code = c.accounts_project_code

    JOIN jira_progress j
        ON m.jira_project_code = j.jira_project_code
        AND c.week = j.week
),

cumulative_data AS (

    SELECT *,
        SUM(weekly_cost) OVER (
            PARTITION BY project_id
            ORDER BY week
        ) AS cumulative_cost

    FROM combined_data
),

forecast_data AS (

    SELECT *,
        cumulative_cost * 100.0 / budget
            AS budget_used_pct,

        cumulative_cost /
            NULLIF(progress_pct / 100.0, 0)
            AS forecast_final_cost

    FROM cumulative_data
),

warning_data AS (

    SELECT *,
        ((forecast_final_cost / budget) - 1) * 100
            AS forecast_over_budget_pct,

        CASE
            WHEN budget_used_pct >= 85
                 AND progress_pct <= 60 THEN 2

            WHEN budget_used_pct >= 70
                 AND progress_pct <= 50 THEN 1

            ELSE 0
        END AS raw_warning_level

    FROM forecast_data
),

sticky_warnings AS (

    SELECT *,
        MAX(raw_warning_level) OVER (
            PARTITION BY project_id
            ORDER BY week
        ) AS warning_level

    FROM warning_data
),

latest_data AS (

    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY project_id
            ORDER BY week DESC
        ) AS row_num

    FROM sticky_warnings
),

first_warning AS (

    SELECT
        project_id,
        MIN(
            CASE
                WHEN warning_level > 0 THEN week
            END
        ) AS first_warning_week

    FROM sticky_warnings
    GROUP BY project_id
)

SELECT
    l.project_id,
    l.project_name,
    l.budget,
    l.cumulative_cost AS total_cost,
    ROUND(l.budget_used_pct, 2) AS budget_used_pct,
    l.progress_pct AS latest_progress_pct,
    ROUND(l.forecast_final_cost, 2) AS forecast_final_cost,
    ROUND(l.forecast_over_budget_pct, 2)
        AS forecast_over_budget_pct,

    CASE l.warning_level
        WHEN 2 THEN 'RED'
        WHEN 1 THEN 'YELLOW'
        ELSE 'GREEN'
    END AS latest_warning_status,

    f.first_warning_week,

    CASE
        WHEN f.first_warning_week IS NULL THEN 'GREEN'
        WHEN w.warning_level = 2 THEN 'RED'
        ELSE 'YELLOW'
    END AS first_warning_status,

    12 AS quarterly_reporting_week,

    CASE
        WHEN f.first_warning_week IS NOT NULL
        THEN 12 - f.first_warning_week
        ELSE NULL
    END AS weeks_earlier

FROM latest_data l

LEFT JOIN first_warning f
    ON l.project_id = f.project_id

LEFT JOIN sticky_warnings w
    ON f.project_id = w.project_id
    AND f.first_warning_week = w.week

WHERE l.row_num = 1

ORDER BY l.project_id;