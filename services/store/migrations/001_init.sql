CREATE TABLE users (
  id text PRIMARY KEY,
  email text NOT NULL UNIQUE,
  hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE profiles (
  user_id text PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  skills jsonb NOT NULL DEFAULT '[]',
  hours_per_week int NOT NULL CHECK (hours_per_week >= 0),
  weeks_available int NOT NULL CHECK (weeks_available >= 1),
  team_size int NOT NULL CHECK (team_size >= 1),
  compute text NOT NULL CHECK (compute IN ('laptop','free_gpu','paid')),
  goal text NOT NULL CHECK (goal IN ('startup','portfolio','course_project')),
  interests jsonb NOT NULL DEFAULT '[]',
  version int NOT NULL DEFAULT 1,           -- bumps on every real change; part of cache keys
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ideas (
  id text PRIMARY KEY,
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title text NOT NULL,
  source text NOT NULL CHECK (source IN ('own','generated')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE idea_versions (
  idea_id text NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
  version int NOT NULL CHECK (version >= 1),
  text text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (idea_id, version)
);

CREATE TABLE runs (
  id text PRIMARY KEY,
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('discover','validate')),
  idea_id text REFERENCES ideas(id) ON DELETE SET NULL,
  status text NOT NULL DEFAULT 'running'
    CHECK (status IN ('running','waiting_approval','done','failed','stopped')),
  created_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz
);

CREATE TABLE verdicts (
  id bigserial PRIMARY KEY,
  idea_id text NOT NULL,
  version int NOT NULL,
  run_id text REFERENCES runs(id) ON DELETE SET NULL,
  verdict text NOT NULL CHECK (verdict IN ('GO','PIVOT','NO-GO','INSUFFICIENT_EVIDENCE')),
  stability text CHECK (stability IN ('STABLE','BORDERLINE')),
  score double precision,
  confidence double precision,
  rubric_version text,
  profile_version int,
  payload jsonb NOT NULL,                  -- full M11 verdict JSON
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (idea_id, version) REFERENCES idea_versions(idea_id, version) ON DELETE CASCADE
);

CREATE TABLE dimension_scores (
  verdict_id bigint NOT NULL REFERENCES verdicts(id) ON DELETE CASCADE,
  dimension text NOT NULL
    CHECK (dimension IN ('demand_pain','competition','differentiation','feasibility','risk','learning')),
  score double precision NOT NULL CHECK (score BETWEEN 0 AND 5),
  conf double precision NOT NULL CHECK (conf BETWEEN 0 AND 1),
  evidence jsonb NOT NULL DEFAULT '[]',
  PRIMARY KEY (verdict_id, dimension)
);

CREATE TABLE approvals (
  id bigserial PRIMARY KEY,
  run_id text NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  action text NOT NULL,
  cost_usd double precision NOT NULL DEFAULT 0,
  decision text NOT NULL DEFAULT 'pending' CHECK (decision IN ('pending','approved','declined')),
  created_at timestamptz NOT NULL DEFAULT now(),
  decided_at timestamptz
);

CREATE TABLE traces_index (
  run_id text PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
  cost_usd double precision NOT NULL DEFAULT 0,
  latency_ms int NOT NULL DEFAULT 0,
  status text NOT NULL DEFAULT 'running',
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE conversations (
  idea_id text PRIMARY KEY REFERENCES ideas(id) ON DELETE CASCADE,
  turns jsonb NOT NULL DEFAULT '[]',
  updated_at timestamptz NOT NULL DEFAULT now()
);
