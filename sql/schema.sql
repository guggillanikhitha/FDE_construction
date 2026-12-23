-- ==========================================
-- CONSTRUCTION COST & PROGRESS DATABASE
-- ==========================================

PRAGMA foreign_keys = ON;

-- 1. PROJECT MASTER TABLE

CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    project_name TEXT NOT NULL,
    budget REAL NOT NULL CHECK (budget > 0),
    start_date TEXT,
    end_date TEXT
);


-- 2. PROJECT CODE MAPPING TABLE

CREATE TABLE IF NOT EXISTS projects_mapping (
    project_id TEXT PRIMARY KEY,
    accounts_project_code TEXT NOT NULL UNIQUE,
    jira_project_code TEXT NOT NULL UNIQUE,

    FOREIGN KEY (project_id)
        REFERENCES projects(project_id)
);


-- 3. ACCOUNTS COST TABLE

CREATE TABLE IF NOT EXISTS accounts_costs (
    accounts_project_code TEXT NOT NULL,
    week INTEGER NOT NULL,
    weekly_cost REAL NOT NULL CHECK (weekly_cost >= 0),

    PRIMARY KEY (accounts_project_code, week),

    FOREIGN KEY (accounts_project_code)
        REFERENCES projects_mapping(accounts_project_code)
);


-- 4. JIRA PROGRESS TABLE

CREATE TABLE IF NOT EXISTS jira_progress (
    jira_project_code TEXT NOT NULL,
    week INTEGER NOT NULL,
    progress_pct REAL NOT NULL
        CHECK (progress_pct >= 0 AND progress_pct <= 100),

    PRIMARY KEY (jira_project_code, week),

    FOREIGN KEY (jira_project_code)
        REFERENCES projects_mapping(jira_project_code)
);


-- ==========================================
-- DATABASE INDEXES
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_costs_week
ON accounts_costs(week);

CREATE INDEX IF NOT EXISTS idx_progress_week
ON jira_progress(week);