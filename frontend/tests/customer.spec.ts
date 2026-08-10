import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { ApiClient } from '@/shared/api'
import { createCustomerApi } from '@/apps/customer/api'
import { useCustomerStore } from '@/apps/customer/store'

const result=<T>(data:T,headers:HeadersInit={})=>({data,headers:new Headers(headers),status:200,response:new Response()})
describe('customer portal API and store',()=>{
 beforeEach(()=>{setActivePinia(createPinia());document.cookie='nanoclaw_customer_csrf=csrf-test;path=/'})
 it('uses credential-safe CSRF headers for mutations and keeps session credential out of state',async()=>{const json=vi.fn(async()=>result({conversation_id:'c',title:'RFQ',version:1}));const api=createCustomerApi({json} as unknown as ApiClient);await api.createConversation('RFQ');const calls=json.mock.calls as unknown as Array<[string,{headers:Headers}]>;expect(calls[0][1].headers.get('x-csrf-token')).toBe('csrf-test');expect(useCustomerStore().$state).not.toHaveProperty('token')})
 it('preserves task ETag and idempotency for customer commands',async()=>{const json=vi.fn(async()=>result({task_id:'t',conversation_id:'c',status:'paused'}));const api=createCustomerApi({json} as unknown as ApiClient);await api.command('t','pause','"customer-task-1"','command-key');const calls=json.mock.calls as unknown as Array<[string,{headers:Headers}]>;expect(calls[0][1].headers.get('if-match')).toBe('"customer-task-1"');expect(calls[0][1].headers.get('idempotency-key')).toBe('command-key')})
 it('isolates selected customer task by active conversation',()=>{const store=useCustomerStore();store.setActiveConversation('one');store.setTasks('one',[{task_id:'one-task',conversation_id:'one',status:'running'}]);store.setActiveConversation('two');store.setTasks('two',[{task_id:'two-task',conversation_id:'two',status:'paused'}]);expect(store.activeTask?.task_id).toBe('two-task');expect(store.tasks.one[0].task_id).toBe('one-task')})
})
