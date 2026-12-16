"""Read-only local reports. CSV goes to standard output only when requested."""
import argparse
import csv
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data/open-penalty.sqlite"
REPORTS = {
    "laliga": "SELECT * FROM laliga ORDER BY local_date,game_idx,incident_idx",
    "laliga_summary": "SELECT * FROM laliga_summary ORDER BY season",
    "laliga_clubs": "SELECT * FROM laliga_clubs ORDER BY season,club",
    "laliga_takers": "SELECT * FROM laliga_takers ORDER BY records DESC,person_id",
    "laliga_aliases": """SELECT person_id,taker,team,raw_name,season,count(*) AS records
                         FROM laliga WHERE person_id IS NOT NULL AND identity_basis!='correction'
                         GROUP BY person_id,team,raw_name,season ORDER BY person_id,season,team,raw_name""",
    "identity_review": """SELECT event_key,local_date,team,raw_name,taker,person_id,identity_basis,
                          identity_url,rationale FROM laliga WHERE identity_basis IN ('club_season','disputed')
                          ORDER BY identity_basis DESC,local_date,event_key""",
    "identity_decisions": "SELECT * FROM laliga WHERE identity_url IS NOT NULL ORDER BY local_date",
    "laliga_review": "SELECT * FROM laliga WHERE outcome='unknown' ORDER BY local_date,event_key",
    "all_records": "SELECT * FROM all_records ORDER BY local_date,event_key",
    "penalties": "SELECT * FROM penalties ORDER BY local_date,match_id,period,minute,id",
    "review": """SELECT reason, p.* FROM review JOIN penalties p USING(id)
                 ORDER BY reason,local_date,id""",
    "takers": "SELECT * FROM taker_stats ORDER BY attempts DESC,taker_id",
    "keepers": "SELECT * FROM keeper_stats ORDER BY faced DESC,keeper_id",
    "adjudications": """SELECT p.competition,p.local_date,p.home,p.away,p.minute,p.id,
                        e.raw_taker_id,p.taker_id,p.taker,p.keeper,p.foot,p.outcome,
                        a.reason,a.url FROM adjudications a JOIN penalties p ON p.id=a.attempt_id
                        JOIN evidence e ON e.attempt_id=p.id ORDER BY p.local_date,p.id""",
    "summary": """SELECT d.competition,d.season,count(DISTINCT m.id) AS matches,
                  count(DISTINCT a.match_id) AS matches_with_attempts,count(a.id) AS attempts,
                  sum(a.outcome='goal') AS goals,sum(a.outcome='save_inferred') AS inferred_saves,
                  sum(a.outcome='save_confirmed') AS confirmed_saves,
                  sum(a.outcome='woodwork') AS woodwork,sum(a.outcome='off_target') AS off_target,
                  count(e.incident_index) AS schoch_links,count(e.next_keeper_event) AS keeper_events,
                  sum(abs(e.minute_delta)) AS clock_deltas
                  FROM editions d JOIN matches m ON d.id=m.edition_id
                  LEFT JOIN attempts a ON a.match_id=m.id LEFT JOIN evidence e ON e.attempt_id=a.id
                  GROUP BY d.id ORDER BY d.competition,d.season""",
    "sources": "SELECT * FROM sources ORDER BY filename",
}


def main():
    parser = argparse.ArgumentParser(description="Consultar el piloto de Open Penalty")
    parser.add_argument("report", choices=REPORTS)
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args()
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as db:
        cursor = db.execute(REPORTS[args.report])
        headers = [column[0] for column in cursor.description]
        if args.csv:
            writer = csv.writer(sys.stdout)
            writer.writerow(headers)
            writer.writerows(cursor)
        else:
            rows = [headers] + [["—" if v is None else str(v) for v in row] for row in cursor]
            widths = [max(map(len, column)) for column in zip(*rows)]
            for row in rows:
                print("  ".join(v.ljust(w) for v, w in zip(row, widths)).rstrip())


if __name__ == "__main__":
    main()
