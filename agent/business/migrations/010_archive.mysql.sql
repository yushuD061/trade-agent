CREATE TABLE IF NOT EXISTS task_archive (
  task_id CHAR(36) PRIMARY KEY,
  archived_at DATETIME(6) NOT NULL,
  archived_by VARCHAR(128) NOT NULL,
  monitor_state_json JSON NOT NULL,
  KEY idx_task_archive_time(archived_at,task_id),
  CONSTRAINT fk_task_archive_task FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS archive_purge_job (
  job_id CHAR(36) PRIMARY KEY,
  object_type VARCHAR(16) NOT NULL,
  object_id VARCHAR(255),
  object_id_hash CHAR(64) NOT NULL,
  actor_id VARCHAR(128) NOT NULL,
  staging_path TEXT,
  status VARCHAR(32) NOT NULL,
  deleted_counts_json JSON NOT NULL,
  error_code VARCHAR(128),
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  completed_at DATETIME(6),
  KEY idx_archive_purge_job(status,updated_at),
  CONSTRAINT ck_archive_purge_job_type CHECK(object_type IN ('conversation','task')),
  CONSTRAINT ck_archive_purge_job_status CHECK(status IN ('running','completed','cleanup_failed','failed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS archive_purge_audit (
  audit_id CHAR(36) PRIMARY KEY,
  object_type VARCHAR(16) NOT NULL,
  object_id_hash CHAR(64) NOT NULL,
  actor_id VARCHAR(128) NOT NULL,
  deleted_counts_json JSON NOT NULL,
  purged_at DATETIME(6) NOT NULL,
  KEY idx_archive_purge_audit(purged_at,object_type),
  CONSTRAINT ck_archive_purge_audit_type CHECK(object_type IN ('conversation','task'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS archive_idempotency (
  scope VARCHAR(255) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  payload_hash CHAR(64) NOT NULL,
  response_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL,
  PRIMARY KEY(scope,idempotency_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
