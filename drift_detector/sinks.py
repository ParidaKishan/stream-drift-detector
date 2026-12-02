# alerts -> sqlite + a jsonl file (jsonl is nicer to tail -f while it runs)
import json
import sqlite3
from pathlib import Path


class AlertStore:
    def __init__(self, db="results/alerts.db", log="results/alerts.jsonl"):
        Path(db).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(db)
        self.con.execute("CREATE TABLE IF NOT EXISTS alerts (run_id TEXT, event_index INTEGER, "
                         "feature TEXT, test TEXT, severity TEXT, value REAL, detail TEXT)")
        self.log = open(log, "a")

    def write(self, run_id, alert):
        d = alert.to_dict()
        self.con.execute("INSERT INTO alerts VALUES (?,?,?,?,?,?,?)",
                         [run_id, d["event_index"], d["feature"], d["test"], d["severity"], d["value"], d["detail"]])
        self.log.write(json.dumps({"run_id": run_id, **d}) + "\n")

    def close(self):
        self.con.commit()
        self.con.close()
        self.log.close()
