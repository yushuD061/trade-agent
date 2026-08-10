CREATE TABLE IF NOT EXISTS task_input_snapshot (
  snapshot_id CHAR(36) PRIMARY KEY, task_id CHAR(36) NOT NULL,
  source_type VARCHAR(32) NOT NULL, source_id VARCHAR(255) NOT NULL,
  raw_hash CHAR(64) NOT NULL, metadata_json JSON NOT NULL,
  authorization_scope VARCHAR(128) NOT NULL, created_at DATETIME(6) NOT NULL,
  UNIQUE KEY uk_task_input(task_id,source_type,source_id,raw_hash),
  KEY idx_task_input_snapshot(task_id,created_at),
  CONSTRAINT fk_task_input_task FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_business_entity (
  entity_id CHAR(36) PRIMARY KEY, task_id CHAR(36) NOT NULL,
  entity_type VARCHAR(64) NOT NULL, stable_key VARCHAR(255), display_name VARCHAR(255) NOT NULL,
  status VARCHAR(32) NOT NULL, data_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL, updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uk_task_entity(task_id,entity_type,stable_key),
  CONSTRAINT fk_task_entity_task FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_field_fact (
  fact_id CHAR(36) PRIMARY KEY, task_id CHAR(36) NOT NULL, entity_id CHAR(36),
  field_name VARCHAR(128) NOT NULL, raw_value_json JSON NOT NULL,
  normalized_value_json JSON NOT NULL, source_snapshot_id CHAR(36),
  source_locator VARCHAR(512) NOT NULL, authority_level VARCHAR(32) NOT NULL,
  confidence DECIMAL(5,4) NOT NULL, valid_from DATETIME(6), valid_until DATETIME(6),
  resolution_status VARCHAR(32) NOT NULL, created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL, KEY idx_task_field_fact(task_id,field_name,resolution_status),
  CONSTRAINT fk_task_fact_task FOREIGN KEY(task_id) REFERENCES task_instance(task_id),
  CONSTRAINT fk_task_fact_entity FOREIGN KEY(entity_id) REFERENCES task_business_entity(entity_id),
  CONSTRAINT fk_task_fact_snapshot FOREIGN KEY(source_snapshot_id) REFERENCES task_input_snapshot(snapshot_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_uncertainty (
  uncertainty_id CHAR(36) PRIMARY KEY, task_id CHAR(36) NOT NULL, entity_id CHAR(36),
  field_name VARCHAR(128) NOT NULL, uncertainty_type VARCHAR(32) NOT NULL,
  impact_level VARCHAR(16) NOT NULL, status VARCHAR(32) NOT NULL,
  candidates_json JSON NOT NULL, evidence_json JSON NOT NULL,
  suggested_action VARCHAR(255) NOT NULL, human_action_id CHAR(36),
  created_at DATETIME(6) NOT NULL, resolved_at DATETIME(6),
  KEY idx_task_uncertainty(task_id,status,impact_level),
  CONSTRAINT fk_task_uncertainty_task FOREIGN KEY(task_id) REFERENCES task_instance(task_id),
  CONSTRAINT fk_task_uncertainty_entity FOREIGN KEY(entity_id) REFERENCES task_business_entity(entity_id),
  CONSTRAINT fk_task_uncertainty_action FOREIGN KEY(human_action_id) REFERENCES task_human_action(action_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_monitor_subscription (
  subscription_id CHAR(36) PRIMARY KEY, task_id CHAR(36) NOT NULL,
  target_type VARCHAR(32) NOT NULL, target_id VARCHAR(255) NOT NULL,
  interval_seconds INT UNSIGNED NOT NULL, cursor_json JSON NOT NULL,
  status VARCHAR(32) NOT NULL, next_run_at DATETIME(6) NOT NULL,
  last_run_at DATETIME(6), last_result_hash CHAR(64),
  created_at DATETIME(6) NOT NULL, updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uk_task_monitor(task_id,target_type,target_id),
  KEY idx_task_monitor_due(status,next_run_at),
  CONSTRAINT fk_task_monitor_task FOREIGN KEY(task_id) REFERENCES task_instance(task_id)
) ENGINE=InnoDB;
