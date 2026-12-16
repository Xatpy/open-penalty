PRAGMA foreign_keys = ON;

CREATE TABLE sources (
  filename TEXT PRIMARY KEY, url TEXT NOT NULL, credit TEXT NOT NULL,
  license TEXT NOT NULL, sha256 TEXT NOT NULL CHECK(length(sha256)=64)
);
CREATE TABLE editions (
  id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL, competition TEXT NOT NULL,
  season TEXT NOT NULL, archive TEXT NOT NULL, timezone TEXT NOT NULL,
  schoch TEXT NOT NULL REFERENCES sources, config_sha256 TEXT NOT NULL,
  UNIQUE(competition_id, season)
);
CREATE TABLE teams (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE players (id INTEGER PRIMARY KEY, name TEXT NOT NULL, full_name TEXT NOT NULL);
CREATE TABLE matches (
  id INTEGER PRIMARY KEY, edition_id INTEGER NOT NULL REFERENCES editions,
  local_date TEXT NOT NULL, home_id INTEGER NOT NULL REFERENCES teams,
  away_id INTEGER NOT NULL REFERENCES teams, home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL,
  schoch_index INTEGER NOT NULL, CHECK(home_id<>away_id),
  UNIQUE(edition_id,local_date,home_id,away_id), UNIQUE(edition_id,schoch_index)
);
CREATE TABLE zones (
  tag INTEGER PRIMARY KEY, target TEXT NOT NULL, height TEXT NOT NULL, side TEXT NOT NULL
);
CREATE TABLE attempts (
  id INTEGER PRIMARY KEY, match_id INTEGER NOT NULL REFERENCES matches,
  team_id INTEGER NOT NULL REFERENCES teams, taker_id INTEGER NOT NULL REFERENCES players,
  keeper_id INTEGER REFERENCES players, keeper_method TEXT NOT NULL
    CHECK(keeper_method IN ('lineup+event','lineup','emergency+event','unknown')),
  keeper_direction TEXT CHECK(keeper_direction IN ('left','center','right')),
  period TEXT NOT NULL CHECK(period IN ('1H','2H')), seconds REAL NOT NULL CHECK(seconds>=0),
  minute INTEGER NOT NULL, foot TEXT CHECK(foot IN ('left','right')),
  zone_tag INTEGER NOT NULL REFERENCES zones,
  outcome TEXT NOT NULL CHECK(outcome IN ('goal','save_confirmed','save_inferred','woodwork','off_target','not_scored')),
  CHECK((keeper_id IS NULL)=(keeper_method='unknown')), CHECK(taker_id<>keeper_id), UNIQUE(id,match_id)
);
CREATE INDEX attempts_taker ON attempts(taker_id);
CREATE INDEX attempts_keeper ON attempts(keeper_id);
CREATE INDEX attempts_match ON attempts(match_id);
CREATE TABLE evidence (
  attempt_id INTEGER PRIMARY KEY, match_id INTEGER NOT NULL REFERENCES matches,
  incident_index INTEGER, schoch_name TEXT, schoch_clock TEXT,
  minute_delta INTEGER CHECK(abs(minute_delta)<=1),
  score_increment INTEGER CHECK(score_increment=1), next_keeper_event INTEGER UNIQUE,
  tags TEXT NOT NULL, raw_taker_id INTEGER NOT NULL,
  CHECK((incident_index IS NULL)=(schoch_name IS NULL)
    AND (incident_index IS NULL)=(schoch_clock IS NULL)
    AND (incident_index IS NULL)=(minute_delta IS NULL)), UNIQUE(match_id,incident_index),
  FOREIGN KEY(attempt_id,match_id) REFERENCES attempts(id,match_id)
);
CREATE TABLE adjudications (
  attempt_id INTEGER PRIMARY KEY REFERENCES attempts, reason TEXT NOT NULL, url TEXT NOT NULL
);
CREATE VIEW penalties AS
SELECT a.id, d.competition, d.season, m.local_date, h.name AS home, v.name AS away,
       t.name AS team, a.period,a.minute,e.schoch_clock,e.minute_delta,
       p.name AS taker,k.name AS keeper,a.keeper_method,a.keeper_direction,a.foot,
       z.side AS provider_side,z.height,z.target,a.outcome,a.match_id,a.taker_id,a.keeper_id
FROM attempts a JOIN matches m ON a.match_id=m.id JOIN editions d ON d.id=m.edition_id
JOIN teams h ON h.id=m.home_id JOIN teams v ON v.id=m.away_id JOIN teams t ON t.id=a.team_id
JOIN players p ON p.id=a.taker_id LEFT JOIN players k ON k.id=a.keeper_id
JOIN zones z ON z.tag=a.zone_tag JOIN evidence e ON e.attempt_id=a.id;
CREATE VIEW review AS
SELECT id, 'clock_delta' AS reason FROM penalties WHERE minute_delta<>0
UNION ALL SELECT id,'keeper_'||keeper_method FROM penalties WHERE keeper_method IN ('unknown','lineup')
UNION ALL SELECT id,'outcome_unknown' FROM penalties WHERE outcome='not_scored';
CREATE VIEW taker_stats AS
SELECT competition,season,taker_id,taker,count(*) AS attempts,
       sum(outcome='goal') AS goals,round(100.0*sum(outcome='goal')/count(*),1) AS goal_pct,
       sum(provider_side='left') AS provider_left,sum(provider_side='center') AS provider_center,
       sum(provider_side='right') AS provider_right
FROM penalties GROUP BY competition,season,taker_id,taker;
CREATE VIEW keeper_stats AS
SELECT competition,season,keeper_id,keeper,count(*) AS faced,
       sum(outcome='goal') AS conceded,sum(outcome='save_inferred') AS inferred_saves,
       sum(outcome='save_confirmed') AS confirmed_saves,sum(keeper_method='lineup') AS lineup_only,count(keeper_direction) AS movements_known
FROM penalties WHERE keeper_id IS NOT NULL GROUP BY competition,season,keeper_id,keeper;

-- Historical observations can lack a canonical player, a keeper or even a result.
CREATE TABLE es_seasons (
  season TEXT PRIMARY KEY, source TEXT UNIQUE NOT NULL REFERENCES sources,
  config_sha256 TEXT NOT NULL
);
CREATE TABLE es_fixtures (
  season TEXT NOT NULL REFERENCES es_seasons, game_idx INTEGER NOT NULL,
  local_date TEXT NOT NULL, home TEXT NOT NULL, away TEXT NOT NULL,
  home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL,
  has_events INTEGER NOT NULL, score_complete INTEGER NOT NULL, correction_url TEXT,
  PRIMARY KEY(season,game_idx), UNIQUE(season,home,away), CHECK(home<>away)
);
CREATE TABLE es_observations (
  season TEXT NOT NULL, game_idx INTEGER NOT NULL, incident_idx INTEGER NOT NULL,
  team TEXT NOT NULL, raw_name TEXT NOT NULL, clock TEXT NOT NULL, minute INTEGER NOT NULL,
  method TEXT NOT NULL CHECK(method IN ('paired','score_event','goals_csv','score_balance','unknown','pass')),
  goal_row INTEGER UNIQUE, attempt_id INTEGER UNIQUE REFERENCES attempts, reference_url TEXT,
  PRIMARY KEY(season,game_idx,incident_idx),
  FOREIGN KEY(season,game_idx) REFERENCES es_fixtures,
  CHECK((method='paired')=(attempt_id IS NOT NULL)),
  CHECK((method='goals_csv')=(goal_row IS NOT NULL))
);
CREATE VIEW laliga_original AS
SELECT coalesce('wy:'||o.attempt_id,'es:'||o.season||':'||o.game_idx||':'||o.incident_idx) AS event_key,
       o.season,f.local_date,f.home,f.away,o.team,o.clock,o.minute,o.raw_name,
       coalesce(p.taker,o.raw_name) AS taker,p.taker_id,p.keeper,p.keeper_id,p.foot,
       p.provider_side,p.height,p.target,p.keeper_direction,
       coalesce(p.outcome,CASE WHEN o.method IN ('score_event','goals_csv') THEN 'goal_inferred'
            WHEN o.method='score_balance' THEN 'not_scored_inferred' ELSE o.method END) AS outcome,
       o.method,o.attempt_id,s.source,o.game_idx,o.incident_idx,o.goal_row,o.reference_url
FROM es_observations o JOIN es_fixtures f USING(season,game_idx)
JOIN es_seasons s USING(season) LEFT JOIN penalties p ON p.id=o.attempt_id;
CREATE TABLE identity_inputs (filename TEXT PRIMARY KEY, sha256 TEXT NOT NULL);
CREATE TABLE es_people (
  person_id TEXT PRIMARY KEY CHECK(person_id GLOB 'OP[0-9][0-9][0-9][0-9][0-9]'),
  display_name TEXT NOT NULL CHECK(length(trim(display_name))>0),
  wyscout_id INTEGER UNIQUE REFERENCES players, goal_alias TEXT
);
CREATE TABLE es_attributions (
  season TEXT NOT NULL, game_idx INTEGER NOT NULL, incident_idx INTEGER NOT NULL,
  person_id TEXT REFERENCES es_people,
  basis TEXT NOT NULL CHECK(basis IN ('wyscout','confirmation','correction','goal_log','club_season','disputed')),
  supporting_goal_row INTEGER UNIQUE, identity_url TEXT, rationale TEXT,
  PRIMARY KEY(season,game_idx,incident_idx),
  FOREIGN KEY(season,game_idx,incident_idx) REFERENCES es_observations,
  CHECK((person_id IS NULL)=(basis='disputed')),
  CHECK((identity_url IS NOT NULL)=(basis IN ('confirmation','correction','disputed'))),
  CHECK(basis!='goal_log' OR supporting_goal_row IS NOT NULL)
);
CREATE INDEX es_person_events ON es_attributions(person_id);
CREATE VIEW laliga AS
SELECT l.event_key,l.season,l.local_date,l.home,l.away,l.team,l.clock,l.minute,l.raw_name,
       p.display_name AS taker,l.taker_id,l.keeper,l.keeper_id,l.foot,l.provider_side,
       l.height,l.target,l.keeper_direction,l.outcome,l.method,l.attempt_id,l.source,
       l.game_idx,l.incident_idx,l.goal_row,l.reference_url,
       a.person_id,a.basis AS identity_basis,a.supporting_goal_row,a.identity_url,a.rationale
FROM laliga_original l JOIN es_attributions a USING(season,game_idx,incident_idx)
LEFT JOIN es_people p ON p.person_id=a.person_id;
CREATE VIEW laliga_takers AS
SELECT l.person_id,p.display_name,p.wyscout_id,min(local_date) AS first_seen,max(local_date) AS last_seen,
       count(*) AS records,count(DISTINCT season) AS seasons,count(DISTINCT team) AS clubs,
       sum(outcome IN ('goal','goal_inferred')) AS goals_including_inferred,
       sum(outcome='pass') AS passes,sum(outcome='unknown') AS unknown_outcomes,
       sum(identity_basis='club_season') AS context_only
FROM laliga l JOIN es_people p USING(person_id) GROUP BY l.person_id;
CREATE VIEW laliga_summary AS
WITH coverage AS (
  SELECT season,count(*) AS matches,sum(has_events) AS with_events,sum(score_complete) AS score_complete
  FROM es_fixtures GROUP BY season
)
SELECT season,matches,with_events,score_complete,count(event_key) AS records,
       sum(outcome IN ('goal','goal_inferred')) AS goals_including_inferred,
       sum(outcome IN ('not_scored_inferred','woodwork','save_inferred','save_confirmed','off_target')) AS non_goals,
       sum(outcome='unknown') AS unknown,sum(outcome='pass') AS passes,count(keeper_id) AS with_keeper
FROM coverage LEFT JOIN laliga USING(season) GROUP BY season;
CREATE VIEW all_records AS
SELECT 'LaLiga' AS competition,event_key,season,local_date,home,away,team,clock,taker,keeper,
       outcome,method,foot,provider_side,height,person_id,identity_basis FROM laliga
UNION ALL
SELECT competition,'wy:'||id,season,local_date,home,away,team,coalesce(schoch_clock,cast(minute AS TEXT)),
       taker,keeper,outcome,'paired',foot,provider_side,height,NULL,NULL FROM penalties p
WHERE NOT EXISTS (SELECT 1 FROM es_observations o WHERE o.attempt_id=p.id);
CREATE VIEW laliga_clubs AS
WITH schedule AS (
  SELECT season,game_idx,home AS club,has_events FROM es_fixtures
  UNION ALL SELECT season,game_idx,away,has_events FROM es_fixtures
), coverage AS (
  SELECT season,club,count(*) AS matches,sum(has_events) AS with_events
  FROM schedule GROUP BY season,club
)
SELECT c.season,c.club,c.matches,c.with_events,
       count(l.event_key) AS records,
       count(CASE WHEN l.outcome IN ('goal','goal_inferred') THEN 1 END) AS goals_including_inferred,
       count(CASE WHEN l.outcome='unknown' THEN 1 END) AS unknown,
       count(CASE WHEN l.outcome='pass' THEN 1 END) AS passes
FROM coverage c LEFT JOIN laliga l ON l.season=c.season AND l.team=c.club
GROUP BY c.season,c.club;
