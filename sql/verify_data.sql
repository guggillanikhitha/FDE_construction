-- 1. Check project records
SELECT COUNT(*) AS total_projects
FROM projects;

-- 2. Check project mappings
SELECT COUNT(*) AS total_mappings
FROM projects_mapping;

-- 3. Check weekly cost records
SELECT COUNT(*) AS total_cost_records
FROM accounts_costs;

-- 4. Check weekly progress records
SELECT COUNT(*) AS total_progress_records
FROM jira_progress;

-- 5. Display project details
SELECT *
FROM projects;

-- 6. Display project code mappings
SELECT *
FROM projects_mapping;

-- 7. Check weekly cost data
SELECT *
FROM accounts_costs
ORDER BY accounts_project_code, week
LIMIT 10;

-- 8. Check weekly progress data
SELECT *
FROM jira_progress
ORDER BY jira_project_code, week
LIMIT 10;