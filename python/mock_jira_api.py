from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, request

app = Flask(__name__)

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_DIR / "data" / "jira_progress.csv"


@app.route("/api/jira/progress", methods=["GET"])
def get_jira_progress():

    if not DATA_FILE.exists():
        return jsonify({
            "error": "Jira progress data file not found"
        }), 404

    df = pd.read_csv(DATA_FILE)

    project_code = request.args.get("project_code")
    week = request.args.get("week")

    if project_code:
        df = df[
            df["jira_project_code"] == project_code
        ]

    if week:
        try:
            df = df[df["week"] == int(week)]
        except ValueError:
            return jsonify({
                "error": "Week must be a number"
            }), 400

    records = df.to_dict(orient="records")

    return jsonify({
        "source": "Mock Jira REST API",
        "total_records": len(records),
        "data": records
    })


@app.route("/health", methods=["GET"])
def health_check():

    return jsonify({
        "status": "API is running",
        "service": "Mock Jira REST API"
    })


if __name__ == "__main__":

    print("Starting Mock Jira REST API...")
    print("API endpoint: http://127.0.0.1:5000/api/jira/progress")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )