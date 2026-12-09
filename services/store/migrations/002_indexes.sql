CREATE INDEX ideas_user_created_idx ON ideas (user_id, created_at DESC);
CREATE INDEX verdicts_idea_version_idx ON verdicts (idea_id, version, created_at DESC);
CREATE INDEX runs_user_idx ON runs (user_id, created_at DESC);
CREATE INDEX approvals_run_idx ON approvals (run_id);
