import { ApiError, type ApiClient, type ApiRequestOptions } from '@/shared/api'
import type { EmailInboundDetail, EmailRecord, EmailReplyDraft, EmailTemplate, InboundDetailEnvelope } from './types'
import type { EmailAdminAuth } from './auth'

export interface EmailApi {
  providers(): Promise<EmailRecord>
  accounts(): Promise<EmailRecord[]>; createAccount(payload: EmailRecord): Promise<EmailRecord>; updateAccount(id: string, payload: EmailRecord): Promise<EmailRecord>; accountAction(id: string, action: 'test'|'enable'|'disable'): Promise<EmailRecord>
  inbound(): Promise<EmailRecord[]>; inboundDetail(id: number): Promise<InboundDetailEnvelope>; previewInbound(id: number, payload: EmailRecord): Promise<EmailRecord>; confirmInbound(id: number, payload: EmailRecord, etag: string, key: string): Promise<EmailRecord>
  sendable(): Promise<EmailRecord[]>; decideApproval(id: number, action: 'approve'|'reject', comment: string): Promise<EmailRecord>
  deliveries(): Promise<EmailRecord[]>; queueDelivery(payload: EmailRecord): Promise<EmailRecord>; retryDelivery(id: string): Promise<EmailRecord>
  templates(): Promise<EmailTemplate[]>; createTemplate(payload: EmailRecord, key: string): Promise<EmailTemplate>; updateTemplate(id: string, payload: EmailRecord, hash: string, key: string): Promise<EmailTemplate>; templateAction(id: string, action: 'publish'|'retire', hash: string, key: string): Promise<EmailTemplate>
  drafts(): Promise<EmailReplyDraft[]>; createDraft(payload: EmailRecord, key: string): Promise<EmailReplyDraft>; decideDraft(id: string, decision: 'approve'|'reject', comment: string, key: string): Promise<EmailReplyDraft>; queueDraft(id: string, accountId: string, key: string): Promise<EmailReplyDraft>
}

export function createEmailApi(client: ApiClient, auth: EmailAdminAuth, unauthorized: () => void): EmailApi {
  async function call<T>(path: string, options: ApiRequestOptions = {}, isPublic = false) {
    const headers = new Headers(isPublic ? undefined : auth.headers())
    new Headers(options.headers).forEach((value, key) => headers.set(key, value))
    try {
      return await client.json<T>(path, { ...options, headers })
    } catch (error) {
      if (error instanceof ApiError && (error.status === 401 || error.status === 503)) { auth.clear(); unauthorized() }
      throw error
    }
  }
  const items = async <T>(path: string) => (await call<{items:T[]}>(path)).data.items
  return {
    async providers(){ return (await call<EmailRecord>('/api/email/providers',{},true)).data },
    accounts:()=>items('/api/email/accounts'),
    async createAccount(payload){return (await call<EmailRecord>('/api/email/accounts',{method:'POST',json:payload})).data},
    async updateAccount(id,payload){return (await call<EmailRecord>(`/api/email/accounts/${encodeURIComponent(id)}`,{method:'PATCH',json:payload})).data},
    async accountAction(id,action){return (await call<EmailRecord>(`/api/email/accounts/${encodeURIComponent(id)}/${action}`,{method:'POST'})).data},
    async inbound(){return (await call<{items:EmailRecord[]}>('/api/email/inbound')).data.items},
    async inboundDetail(id){const response=await call<EmailInboundDetail>(`/api/email/inbound/${id}`);return {item:response.data,etag:response.headers.get('etag')??''}},
    async previewInbound(id,payload){return (await call<EmailRecord>(`/api/email/inbound/${id}/review-preview`,{method:'POST',json:payload})).data},
    async confirmInbound(id,payload,etag,key){return (await call<EmailRecord>(`/api/email/inbound/${id}/confirm`,{method:'POST',json:payload,headers:{'If-Match':etag,'Idempotency-Key':key}})).data},
    sendable:()=>items('/api/email/sendable-quotes'),
    async decideApproval(id,action,comment){return (await call<EmailRecord>(`/api/email/approvals/${id}/decision`,{method:'POST',json:{action,comment}})).data},
    deliveries:()=>items('/api/email/deliveries'),
    async queueDelivery(payload){return (await call<EmailRecord>('/api/email/deliveries',{method:'POST',json:payload})).data},
    async retryDelivery(id){return (await call<EmailRecord>(`/api/email/deliveries/${encodeURIComponent(id)}/retry`,{method:'POST'})).data},
    templates:()=>items<EmailTemplate>('/api/email/templates'),
    async createTemplate(payload,key){return (await call<EmailTemplate>('/api/email/templates',{method:'POST',json:payload,headers:{'Idempotency-Key':key}})).data},
    async updateTemplate(id,payload,hash,key){return (await call<EmailTemplate>(`/api/email/templates/${encodeURIComponent(id)}`,{method:'PATCH',json:payload,headers:{'If-Match':hash,'Idempotency-Key':key}})).data},
    async templateAction(id,action,hash,key){return (await call<EmailTemplate>(`/api/email/templates/${encodeURIComponent(id)}/${action}`,{method:'POST',headers:{'If-Match':hash,'Idempotency-Key':key}})).data},
    drafts:()=>items<EmailReplyDraft>('/api/email/reply-drafts'),
    async createDraft(payload,key){return (await call<EmailReplyDraft>('/api/email/reply-drafts',{method:'POST',json:payload,headers:{'Idempotency-Key':key}})).data},
    async decideDraft(id,decision,comment,key){return (await call<EmailReplyDraft>(`/api/email/reply-drafts/${encodeURIComponent(id)}/decision`,{method:'POST',json:{decision,comment},headers:{'Idempotency-Key':key}})).data},
    async queueDraft(id,accountId,key){return (await call<EmailReplyDraft>(`/api/email/reply-drafts/${encodeURIComponent(id)}/queue`,{method:'POST',json:{account_id:accountId},headers:{'Idempotency-Key':key}})).data},
  }
}
