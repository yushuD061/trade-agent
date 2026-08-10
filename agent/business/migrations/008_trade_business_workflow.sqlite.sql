PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS task_input_snapshot (
  snapshot_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_id TEXT NOT NULL,
  raw_hash TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  authorization_scope TEXT NOT NULL DEFAULT 'workspace',
  created_at TEXT NOT NULL,
  UNIQUE(task_id,source_type,source_id,raw_hash),
  FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
);
CREATE INDEX IF NOT EXISTS idx_task_input_snapshot ON task_input_snapshot(task_id,created_at);

CREATE TABLE IF NOT EXISTS task_business_entity (
  entity_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  stable_key TEXT,
  display_name TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'candidate',
  data_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(task_id,entity_type,stable_key),
  FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
);

CREATE TABLE IF NOT EXISTS task_field_fact (
  fact_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  entity_id TEXT,
  field_name TEXT NOT NULL,
  raw_value_json TEXT NOT NULL,
  normalized_value_json TEXT NOT NULL,
  source_snapshot_id TEXT,
  source_locator TEXT NOT NULL DEFAULT '',
  authority_level TEXT NOT NULL,
  confidence REAL NOT NULL DEFAULT 0,
  valid_from TEXT,
  valid_until TEXT,
  resolution_status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(task_id) REFERENCES task_instance(task_id),
  FOREIGN KEY(entity_id) REFERENCES task_business_entity(entity_id),
  FOREIGN KEY(source_snapshot_id) REFERENCES task_input_snapshot(snapshot_id)
);
CREATE INDEX IF NOT EXISTS idx_task_field_fact ON task_field_fact(task_id,field_name,resolution_status);

CREATE TABLE IF NOT EXISTS task_uncertainty (
  uncertainty_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  entity_id TEXT,
  field_name TEXT NOT NULL,
  uncertainty_type TEXT NOT NULL,
  impact_level TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  candidates_json TEXT NOT NULL DEFAULT '[]',
  evidence_json TEXT NOT NULL DEFAULT '[]',
  suggested_action TEXT NOT NULL DEFAULT '',
  human_action_id TEXT,
  created_at TEXT NOT NULL,
  resolved_at TEXT,
  FOREIGN KEY(task_id) REFERENCES task_instance(task_id),
  FOREIGN KEY(entity_id) REFERENCES task_business_entity(entity_id),
  FOREIGN KEY(human_action_id) REFERENCES task_human_action(action_id)
);
CREATE INDEX IF NOT EXISTS idx_task_uncertainty ON task_uncertainty(task_id,status,impact_level);

CREATE TABLE IF NOT EXISTS task_monitor_subscription (
  subscription_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  interval_seconds INTEGER NOT NULL,
  cursor_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'active',
  next_run_at TEXT NOT NULL,
  last_run_at TEXT,
  last_result_hash TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(task_id,target_type,target_id),
  FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
);
CREATE INDEX IF NOT EXISTS idx_task_monitor_due ON task_monitor_subscription(status,next_run_at);
