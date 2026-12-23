import os
from pathlib import Path

import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv


# --------------------------------------------------
# 1. LOAD PROJECT ENVIRONMENT VARIABLES
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")

JIRA_BASE_URL = os.getenv("JIRA_BASE_URL", "").strip()
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "").strip()
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "").strip()


# --------------------------------------------------
# 2. VALIDATE CONFIGURATION
# --------------------------------------------------

if not JIRA_BASE_URL or not JIRA_EMAIL or not JIRA_API_TOKEN:
    print("Error: Jira configuration is missing in .env")
    raise SystemExit(1)


# --------------------------------------------------
# 3. TEST JIRA AUTHENTICATION
# --------------------------------------------------

API_URL = JIRA_BASE_URL.rstrip("/") + "/rest/api/3/myself"

print("Connecting to Jira Cloud...")

try:
    response = requests.get(
        API_URL,
        auth=HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN),
        headers={"Accept": "application/json"},
        timeout=30
    )

    print("HTTP Status:", response.status_code)

    if response.status_code == 200:
        user = response.json()

        print("\nJira connection successful!")
        print("Account ID:", user.get("accountId"))
        print("Display Name:", user.get("displayName"))
        print("Active Account:", user.get("active"))

    elif response.status_code == 401:
        print("\nAuthentication failed.")
        print("Check your Jira email and API token.")

    elif response.status_code == 403:
        print("\nAccess forbidden.")
        print("Check your Jira account permissions.")

    else:
        print("\nJira request failed.")
        print("Response:", response.text[:1000])

except requests.exceptions.RequestException as error:
    print("\nConnection error:", error)