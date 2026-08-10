PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS ops_email_template (
  template_id TEXT PRIMARY KEY,
  template_key TEXT NOT NULL,
  locale TEXT NOT NULL DEFAULT 'en',
  version INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  subject_template TEXT NOT NULL,
  body_template TEXT NOT NULL,
  placeholders_json TEXT NOT NULL DEFAULT '[]',
  content_hash TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  published_at TEXT,
  retired_at TEXT,
  UNIQUE(template_key,locale,version),
  CHECK(status IN ('draft','published','retired'))
);
CREATE INDEX IF NOT EXISTS idx_email_template_lookup ON ops_email_template(template_key,locale,status,version);

CREATE TABLE IF NOT EXISTS ops_email_reply_draft (
  reply_draft_id TEXT PRIMARY KEY,
  email_id INTEGER NOT NULL,
  template_id TEXT NOT NULL,
  template_version INTEGER NOT NULL,
  draft_version INTEGER NOT NULL,
  classification TEXT NOT NULL DEFAULT 'quotation_reply',
  intent_summary TEXT NOT NULL DEFAULT '',
  variable_snapshot_json TEXT NOT NULL,
  unresolved_placeholders_json TEXT NOT NULL,
  recipient TEXT NOT NULL,
  recipient_source TEXT NOT NULL,
  subject_snapshot TEXT NOT NULL,
  body_snapshot TEXT NOT NULL,
  in_reply_to TEXT NOT NULL,
  references_json TEXT NOT NULL DEFAULT '[]',
  attachment_manifest_json TEXT NOT NULL DEFAULT '[]',
  business_context_hash TEXT NOT NULL,
  render_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(email_id,draft_version),
  FOREIGN KEY(email_id) REFERENCES ops_inbound_email(email_id),
  FOREIGN KEY(template_id) REFERENCES ops_email_template(template_id),
  CHECK(status IN ('draft','waiting_review','approved','rejected','superseded','queued'))
);
CREATE INDEX IF NOT EXISTS idx_email_reply_draft ON ops_email_reply_draft(email_id,status,draft_version);

CREATE TABLE IF NOT EXISTS ops_email_reply_approval (
  approval_id TEXT PRIMARY KEY,
  reply_draft_id TEXT NOT NULL,
  draft_version INTEGER NOT NULL,
  render_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  reviewer TEXT NOT NULL,
  comment TEXT NOT NULL DEFAULT '',
  idempotency_key TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  decided_at TEXT NOT NULL,
  FOREIGN KEY(reply_draft_id) REFERENCES ops_email_reply_draft(reply_draft_id),
  CHECK(status IN ('approved','rejected','superseded'))
);

CREATE TABLE IF NOT EXISTS ops_email_reply_idempotency (
  scope TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY(scope,idempotency_key)
);
