PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS task_archive (
  task_id TEXT PRIMARY KEY,
  archived_at TEXT NOT NULL,
  archived_by TEXT NOT NULL,
  monitor_state_json TEXT NOT NULL DEFAULT '{}',
  FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
);
CREATE INDEX IF NOT EXISTS idx_task_archive_time ON task_archive(archived_at,task_id);

CREATE TABLE IF NOT EXISTS archive_purge_job (
  job_id TEXT PRIMARY KEY,
  object_type TEXT NOT NULL,
  object_id TEXT,
  object_id_hash TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  staging_path TEXT,
  status TEXT NOT NULL,
  deleted_counts_json TEXT NOT NULL DEFAULT '{}',
  error_code TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT,
  CHECK(object_type IN ('conversation','task')),
  CHECK(status IN ('running','completed','cleanup_failed','failed'))
);

CREATE TABLE IF NOT EXISTS archive_purge_audit (
  audit_id TEXT PRIMARY KEY,
  object_type TEXT NOT NULL,
  object_id_hash TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  deleted_counts_json TEXT NOT NULL,
  purged_at TEXT NOT NULL,
  CHECK(object_type IN ('conversation','task'))
);

CREATE TABLE IF NOT EXISTS archive_idempotency (
  scope TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY(scope,idempotency_key)
);
