export type KnowledgeClassification = 'internal' | 'public'

export interface KnowledgeDocument {
  document_id: string
  original_name: string
  content_type: string
  classification: KnowledgeClassification
  status: string
  parse_status: string
  chunk_status: string
  index_status: string
  last_error_code?: string | null
  pages?: number | null
  text_chars?: number
  size_bytes?: number
  parent_count?: number
  child_count?: number
  indexed_count?: number
  image_count?: number
  ocr_image_count?: number
  ocr_no_text_count?: number
  needs_ocr?: boolean
  review_type?: string | null
  review_approval_eligible?: boolean
  parse_warnings?: string[]
  [key: string]: unknown
}

export interface KnowledgeListResponse {
  items: KnowledgeDocument[]
  total: number
  offset: number
  limit: number
  summary: Record<string, number>
}

export interface KnowledgeChunk {
  text: string
  block_type?: string
  page_start?: number
  page_end?: number
  section_path?: string[]
}

export interface KnowledgeChunksPreview {
  parents: KnowledgeChunk[]
  children: KnowledgeChunk[]
  parent_count: number
  child_count: number
}

export interface KnowledgeImage {
  image_id: string
  image_index: number
  source_kind: string
  page_number?: number | null
  ocr_status: string
  ocr_text?: string | null
  ocr_confidence?: number | null
}

export interface KnowledgeImagesPreview {
  items: KnowledgeImage[]
  image_count: number
  ocr_image_count: number
}
