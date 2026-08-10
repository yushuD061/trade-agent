export type EmailTab = 'accounts' | 'inbound' | 'sendable' | 'deliveries' | 'templates' | 'drafts'
export type EmailRecord = Record<string, unknown>

export interface EmailInboundDetail extends EmailRecord {
  email_id: number
  subject?: string
  sender_masked?: string
  text_body?: string
  status?: string
  attachments?: Array<Record<string, unknown>>
}

export interface EmailTemplate extends EmailRecord {
  template_id: string
  template_key: string
  locale: string
  subject_template: string
  body_template: string
  placeholders?: unknown[]
  status: string
  content_hash: string
}

export interface EmailReplyDraft extends EmailRecord {
  draft_id: string
  email_id: number
  subject?: string
  body?: string
  status: string
}

export interface InboundDetailEnvelope {
  item: EmailInboundDetail
  etag: string
}
