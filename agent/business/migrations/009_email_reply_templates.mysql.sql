CREATE TABLE IF NOT EXISTS ops_email_template (
  template_id CHAR(36) PRIMARY KEY, template_key VARCHAR(96) NOT NULL,
  locale VARCHAR(16) NOT NULL, version INT NOT NULL, status VARCHAR(16) NOT NULL,
  subject_template VARCHAR(998) NOT NULL, body_template MEDIUMTEXT NOT NULL,
  placeholders_json JSON NOT NULL, content_hash CHAR(64) NOT NULL,
  created_by VARCHAR(128) NOT NULL, created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL, published_at DATETIME(6), retired_at DATETIME(6),
  UNIQUE KEY uk_email_template_version(template_key,locale,version),
  KEY idx_email_template_lookup(template_key,locale,status,version),
  CONSTRAINT ck_email_template_status CHECK(status IN ('draft','published','retired'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ops_email_reply_draft (
  reply_draft_id CHAR(36) PRIMARY KEY, email_id BIGINT UNSIGNED NOT NULL,
  template_id CHAR(36) NOT NULL, template_version INT NOT NULL, draft_version INT NOT NULL,
  classification VARCHAR(64) NOT NULL, intent_summary VARCHAR(1000) NOT NULL,
  variable_snapshot_json JSON NOT NULL, unresolved_placeholders_json JSON NOT NULL,
  recipient VARCHAR(320) NOT NULL, recipient_source VARCHAR(16) NOT NULL,
  subject_snapshot VARCHAR(998) NOT NULL, body_snapshot MEDIUMTEXT NOT NULL,
  in_reply_to VARCHAR(512) NOT NULL, references_json JSON NOT NULL,
  attachment_manifest_json JSON NOT NULL, business_context_hash CHAR(64) NOT NULL,
  render_hash CHAR(64) NOT NULL, status VARCHAR(32) NOT NULL,
  created_by VARCHAR(128) NOT NULL, created_at DATETIME(6) NOT NULL, updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uk_email_reply_version(email_id,draft_version),
  KEY idx_email_reply_draft(email_id,status,draft_version),
  CONSTRAINT fk_email_reply_inbound FOREIGN KEY(email_id) REFERENCES ops_inbound_email(email_id),
  CONSTRAINT fk_email_reply_template FOREIGN KEY(template_id) REFERENCES ops_email_template(template_id),
  CONSTRAINT ck_email_reply_status CHECK(status IN ('draft','waiting_review','approved','rejected','superseded','queued'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ops_email_reply_approval (
  approval_id CHAR(36) PRIMARY KEY, reply_draft_id CHAR(36) NOT NULL,
  draft_version INT NOT NULL, render_hash CHAR(64) NOT NULL,
  status VARCHAR(16) NOT NULL, reviewer VARCHAR(128) NOT NULL,
  comment VARCHAR(1000) NOT NULL, idempotency_key VARCHAR(128) NOT NULL UNIQUE,
  created_at DATETIME(6) NOT NULL, decided_at DATETIME(6) NOT NULL,
  CONSTRAINT fk_email_reply_approval_draft FOREIGN KEY(reply_draft_id) REFERENCES ops_email_reply_draft(reply_draft_id),
  CONSTRAINT ck_email_reply_approval_status CHECK(status IN ('approved','rejected','superseded'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ops_email_reply_idempotency (
  scope VARCHAR(255) NOT NULL, idempotency_key VARCHAR(128) NOT NULL,
  payload_hash CHAR(64) NOT NULL, response_json JSON NOT NULL,
  created_at DATETIME(6) NOT NULL, PRIMARY KEY(scope,idempotency_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE ops_email_delivery DROP FOREIGN KEY fk_email_delivery_quote;
ALTER TABLE ops_email_delivery DROP FOREIGN KEY fk_email_delivery_approval;
ALTER TABLE ops_email_delivery MODIFY quote_id BIGINT UNSIGNED NULL;
ALTER TABLE ops_email_delivery MODIFY quote_version INT NULL;
ALTER TABLE ops_email_delivery MODIFY approval_key BIGINT UNSIGNED NULL;
ALTER TABLE ops_email_delivery ADD COLUMN source_type VARCHAR(32) NOT NULL DEFAULT 'quote_legacy';
ALTER TABLE ops_email_delivery ADD COLUMN reply_draft_id CHAR(36) NULL;
ALTER TABLE ops_email_delivery ADD COLUMN references_json JSON NOT NULL DEFAULT (JSON_ARRAY());
ALTER TABLE ops_email_delivery ADD COLUMN attachment_manifest_json JSON NOT NULL DEFAULT (JSON_ARRAY());
ALTER TABLE ops_email_delivery ADD KEY idx_email_delivery_reply(reply_draft_id);
ALTER TABLE ops_email_delivery ADD CONSTRAINT fk_email_delivery_reply
  FOREIGN KEY(reply_draft_id) REFERENCES ops_email_reply_draft(reply_draft_id);

UPDATE ops_email_delivery SET status='stale',
  last_error_code='email_legacy_migrated_no_resend'
WHERE source_type='quote_legacy' AND status IN ('pending','sending','retry_wait');
