import { defineStore } from 'pinia'
import { createMutationAttempt } from '../../mutation'
import type { EmailApi } from './api'
import type { EmailInboundDetail, EmailRecord, EmailReplyDraft, EmailTab, EmailTemplate } from './types'

export const useEmailStore = defineStore('workspace-email', {
  state: () => ({
    tab: 'accounts' as EmailTab, locked: false, loading: false, error: null as string|null,
    providers: {} as EmailRecord, accounts: [] as EmailRecord[], inbound: [] as EmailRecord[], sendable: [] as EmailRecord[], deliveries: [] as EmailRecord[], templates: [] as EmailTemplate[], drafts: [] as EmailReplyDraft[],
    detail: null as EmailInboundDetail|null, detailEtag: '', reviewPayload: {} as EmailRecord, preview: null as EmailRecord|null,
  }),
  actions: {
    async load(api: EmailApi) {
      this.loading = true
      try {
        const [providers, accounts, inbound, sendable, deliveries, templates, drafts] = await Promise.all([
          api.providers(), api.accounts(), api.inbound(), api.sendable(), api.deliveries(), api.templates(), api.drafts(),
        ])
        Object.assign(this, { providers, accounts, inbound, sendable, deliveries, templates, drafts, error: null, locked: false })
      } catch (error) { this.error = error instanceof Error ? error.message : 'email_load_failed' }
      finally { this.loading = false }
    },
    async openInbound(api: EmailApi, id: number) { const result=await api.inboundDetail(id);this.detail=result.item;this.detailEtag=result.etag;this.reviewPayload={};this.preview=null },
    setReviewPayload(payload: EmailRecord){this.reviewPayload=payload;this.preview=null},
    async previewInbound(api: EmailApi){if(!this.detail)return;this.preview=await api.previewInbound(this.detail.email_id,this.reviewPayload)},
    async confirmInbound(api: EmailApi){if(!this.detail||!this.preview?.confirmable)return;const attempt=createMutationAttempt(this.reviewPayload);await api.confirmInbound(this.detail.email_id,attempt.payload,this.detailEtag,attempt.idempotencyKey);this.detail=null;this.preview=null;this.inbound=await api.inbound();this.sendable=await api.sendable()},
    async saveAccount(api: EmailApi,payload:EmailRecord,id?:string){const result=id?await api.updateAccount(id,payload):await api.createAccount(payload);this.accounts=await api.accounts();return result},
    async accountAction(api:EmailApi,id:string,action:'test'|'enable'|'disable'){await api.accountAction(id,action);this.accounts=await api.accounts()},
    async decideApproval(api:EmailApi,id:number,action:'approve'|'reject',comment=''){await api.decideApproval(id,action,comment);this.sendable=await api.sendable()},
    async queueDelivery(api:EmailApi,payload:EmailRecord){await api.queueDelivery(payload);this.deliveries=await api.deliveries()},
    async retryDelivery(api:EmailApi,id:string){await api.retryDelivery(id);this.deliveries=await api.deliveries()},
    async saveTemplate(api:EmailApi,payload:EmailRecord,current?:EmailTemplate){const attempt=createMutationAttempt(payload);if(current)await api.updateTemplate(current.template_id,payload,current.content_hash,attempt.idempotencyKey);else await api.createTemplate(payload,attempt.idempotencyKey);this.templates=await api.templates()},
    async templateAction(api:EmailApi,item:EmailTemplate,action:'publish'|'retire'){const attempt=createMutationAttempt({action});await api.templateAction(item.template_id,action,item.content_hash,attempt.idempotencyKey);this.templates=await api.templates()},
    async createDraft(api:EmailApi,payload:EmailRecord){const attempt=createMutationAttempt(payload);await api.createDraft(payload,attempt.idempotencyKey);this.drafts=await api.drafts()},
    async decideDraft(api:EmailApi,id:string,decision:'approve'|'reject',comment=''){const attempt=createMutationAttempt({decision,comment});await api.decideDraft(id,decision,comment,attempt.idempotencyKey);this.drafts=await api.drafts()},
    async queueDraft(api:EmailApi,id:string,accountId:string){const attempt=createMutationAttempt({account_id:accountId});await api.queueDraft(id,accountId,attempt.idempotencyKey);this.drafts=await api.drafts();this.deliveries=await api.deliveries()},
  },
})
