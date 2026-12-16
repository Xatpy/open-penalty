-- Additive canonical v2 schema (E2: OP-02.01 to OP-02.08).
-- Never modifies or drops v1 tables/views; runs in parallel and supports parity checks and rollback.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS v2_competitions (
  competition_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  country TEXT NOT NULL,
  gender TEXT NOT NULL CHECK(gender IN ('male','female','mixed')),
  kind TEXT NOT NULL CHECK(kind IN ('club_league','club_cup','national_tournament','friendly'))
);

CREATE TABLE IF NOT EXISTS v2_editions (
  edition_id TEXT PRIMARY KEY,
  competition_id TEXT NOT NULL REFERENCES v2_competitions,
  season TEXT NOT NULL,
  timezone TEXT NOT NULL,
  expected_matches INTEGER,
  UNIQUE(competition_id, season)
);

CREATE TABLE IF NOT EXISTS v2_teams (
  team_id TEXT PRIMARY KEY,
  canonical_name TEXT NOT NULL,
  country TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('club','national_team'))
);

CREATE TABLE IF NOT EXISTS v2_team_aliases (
  source_system TEXT NOT NULL,
  external_key TEXT NOT NULL,
  team_id TEXT NOT NULL REFERENCES v2_teams,
  valid_from TEXT,
  valid_to TEXT,
  PRIMARY KEY(source_system, external_key)
);

CREATE TABLE IF NOT EXISTS v2_fixtures (
  fixture_id TEXT PRIMARY KEY,
  edition_id TEXT NOT NULL REFERENCES v2_editions,
  local_date TEXT NOT NULL,
  home_team_id TEXT NOT NULL REFERENCES v2_teams,
  away_team_id TEXT NOT NULL REFERENCES v2_teams,
  home_goals INTEGER NOT NULL,
  away_goals INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('played','postponed','cancelled','scheduled','administrative','unknown')),
  has_events INTEGER NOT NULL CHECK(has_events IN (0,1)),
  score_complete INTEGER NOT NULL CHECK(score_complete IN (0,1)),
  correction_url TEXT,
  CHECK(home_team_id <> away_team_id),
  UNIQUE(edition_id, local_date, home_team_id, away_team_id)
);
CREATE INDEX IF NOT EXISTS v2_fixtures_edition_date ON v2_fixtures(edition_id, local_date);

CREATE TABLE IF NOT EXISTS v2_fixture_sources (
  fixture_id TEXT NOT NULL REFERENCES v2_fixtures,
  source_system TEXT NOT NULL,
  external_key TEXT NOT NULL,
  PRIMARY KEY(source_system, external_key)
);

CREATE TABLE IF NOT EXISTS v2_people (
  person_id TEXT PRIMARY KEY,
  display_name TEXT NOT NULL CHECK(length(trim(display_name)) > 0),
  wyscout_id INTEGER UNIQUE,
  primary_role TEXT NOT NULL CHECK(primary_role IN ('taker','GK','both','unknown'))
);

CREATE TABLE IF NOT EXISTS v2_person_roles (
  person_id TEXT NOT NULL REFERENCES v2_people,
  role TEXT NOT NULL CHECK(role IN ('taker','keeper','emergency_keeper')),
  PRIMARY KEY(person_id, role)
);

CREATE TABLE IF NOT EXISTS v2_person_external_ids (
  source_system TEXT NOT NULL,
  external_id TEXT NOT NULL,
  person_id TEXT NOT NULL REFERENCES v2_people,
  PRIMARY KEY(source_system, external_id)
);

CREATE TABLE IF NOT EXISTS v2_awards (
  award_id TEXT PRIMARY KEY,
  fixture_id TEXT NOT NULL REFERENCES v2_fixtures,
  attacking_team_id TEXT NOT NULL REFERENCES v2_teams,
  defending_team_id TEXT NOT NULL REFERENCES v2_teams,
  context TEXT NOT NULL CHECK(context IN ('open_play','extra_time','shootout')),
  period TEXT NOT NULL CHECK(period IN ('1H','HT','2H','ET1','ET_HT','ET2','P')),
  raw_clock TEXT NOT NULL,
  base_minute INTEGER NOT NULL,
  added_minute INTEGER NOT NULL DEFAULT 0,
  award_status TEXT NOT NULL CHECK(award_status IN ('executed','revoked_var','annulled','unknown')),
  CHECK(attacking_team_id <> defending_team_id)
);
CREATE INDEX IF NOT EXISTS v2_awards_fixture ON v2_awards(fixture_id);

CREATE TABLE IF NOT EXISTS v2_executions (
  execution_id TEXT PRIMARY KEY,
  award_id TEXT NOT NULL REFERENCES v2_awards,
  ordinal INTEGER NOT NULL DEFAULT 1 CHECK(ordinal >= 1),
  legacy_event_key TEXT UNIQUE NOT NULL,
  taker_person_id TEXT REFERENCES v2_people,
  taker_raw_name TEXT NOT NULL,
  taker_identity_basis TEXT,
  keeper_person_id TEXT REFERENCES v2_people,
  keeper_role TEXT NOT NULL CHECK(keeper_role IN ('gk','emergency_gk','unknown')),
  keeper_method TEXT NOT NULL,
  keeper_status TEXT NOT NULL,
  foot TEXT CHECK(foot IN ('left','right')),
  provider_side TEXT CHECK(provider_side IN ('left','center','right')),
  canonical_ball_side TEXT CHECK(canonical_ball_side IN ('left','center','right')),
  height TEXT CHECK(height IN ('low','center','high')),
  target TEXT,
  keeper_direction TEXT CHECK(keeper_direction IN ('left','center','right')),
  execution_type TEXT NOT NULL CHECK(execution_type IN ('direct_shot','indirect_pass','other')),
  is_valid INTEGER NOT NULL CHECK(is_valid IN (0,1)),
  exclusion_reason TEXT,
  outcome TEXT NOT NULL,
  outcome_method TEXT NOT NULL,
  UNIQUE(award_id, ordinal)
);
CREATE INDEX IF NOT EXISTS v2_exec_taker ON v2_executions(taker_person_id);
CREATE INDEX IF NOT EXISTS v2_exec_keeper ON v2_executions(keeper_person_id);

CREATE TABLE IF NOT EXISTS v2_legacy_keys (
  legacy_key TEXT PRIMARY KEY,
  execution_id TEXT NOT NULL REFERENCES v2_executions,
  key_system TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS v2_field_observations (
  observation_id TEXT PRIMARY KEY,
  execution_id TEXT NOT NULL REFERENCES v2_executions,
  field_name TEXT NOT NULL,
  source_id TEXT NOT NULL,
  raw_value TEXT,
  normalized_value TEXT,
  perspective TEXT,
  method TEXT NOT NULL,
  evidence_url TEXT,
  status TEXT NOT NULL CHECK(status IN ('active','superseded','conflict','withdrawn'))
);
CREATE INDEX IF NOT EXISTS v2_obs_exec_field ON v2_field_observations(execution_id, field_name);
CREATE INDEX IF NOT EXISTS v2_obs_source ON v2_field_observations(source_id);

CREATE TABLE IF NOT EXISTS v2_review_items (
  review_id INTEGER PRIMARY KEY AUTOINCREMENT,
  execution_id TEXT NOT NULL REFERENCES v2_executions,
  severity TEXT NOT NULL CHECK(severity IN ('high','medium','low')),
  category TEXT NOT NULL,
  reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','in_review','resolved','reopened')),
  UNIQUE(execution_id, category, reason)
);
CREATE INDEX IF NOT EXISTS v2_review_status ON v2_review_items(status, severity);

CREATE VIEW IF NOT EXISTS v2_attempts_view AS
SELECT
  e.execution_id,
  e.legacy_event_key AS event_key,
  c.competition_id,
  c.name AS competition,
  ed.edition_id,
  ed.season,
  f.fixture_id,
  f.local_date,
  ht.canonical_name AS home,
  at.canonical_name AS away,
  f.home_goals,
  f.away_goals,
  att.canonical_name AS team,
  def.canonical_name AS defending_team,
  a.context,
  a.period,
  a.raw_clock AS clock,
  a.base_minute,
  a.added_minute,
  e.ordinal,
  e.taker_person_id,
  COALESCE(tp.display_name, e.taker_raw_name) AS taker,
  e.taker_raw_name AS raw_name,
  e.taker_identity_basis AS identity_basis,
  e.keeper_person_id,
  kp.display_name AS keeper,
  e.keeper_role,
  e.keeper_method,
  e.keeper_status,
  e.foot,
  e.provider_side,
  e.canonical_ball_side,
  e.height,
  e.target,
  e.keeper_direction,
  e.execution_type,
  e.is_valid,
  e.exclusion_reason,
  e.outcome,
  e.outcome_method
FROM v2_executions e
JOIN v2_awards a ON a.award_id = e.award_id
JOIN v2_fixtures f ON f.fixture_id = a.fixture_id
JOIN v2_editions ed ON ed.edition_id = f.edition_id
JOIN v2_competitions c ON c.competition_id = ed.competition_id
JOIN v2_teams ht ON ht.team_id = f.home_team_id
JOIN v2_teams at ON at.team_id = f.away_team_id
JOIN v2_teams att ON att.team_id = a.attacking_team_id
JOIN v2_teams def ON def.team_id = a.defending_team_id
LEFT JOIN v2_people tp ON tp.person_id = e.taker_person_id
LEFT JOIN v2_people kp ON kp.person_id = e.keeper_person_id;

CREATE VIEW IF NOT EXISTS v2_review_summary AS
SELECT
  execution_id,
  count(*) AS issue_count,
  group_concat(category || ':' || reason, '; ') AS issues,
  min(CASE severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END) AS max_severity_rank
FROM v2_review_items
WHERE status IN ('open', 'reopened')
GROUP BY execution_id;
