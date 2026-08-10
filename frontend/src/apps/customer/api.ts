import type { ApiClient, ApiRequestOptions } from '@/shared/api'
import type { CustomerConversation, CustomerMessage, CustomerSession, CustomerTask } from './types'

export interface CustomerApi {
  session(): Promise<CustomerSession>; register(email:string,password:string,locale:string):Promise<CustomerSession>; login(email:string,password:string,locale:string):Promise<CustomerSession>; logout():Promise<void>
  publicConfig():Promise<{sales_email:string}>; conversations():Promise<CustomerConversation[]>; createConversation(title:string):Promise<CustomerConversation>; messages(id:string):Promise<CustomerMessage[]>; deleteConversation(id:string,version:number,key:string):Promise<unknown>
  tasks(conversationId:string):Promise<CustomerTask[]>; task(id:string):Promise<{item:CustomerTask,etag:string}>; taskEvents(id:string,after?:number):Promise<Array<Record<string,unknown>>>; command(id:string,command:'pause'|'resume'|'cancel'|'retry',etag:string,key:string):Promise<CustomerTask>; instruction(id:string,content:string,key:string):Promise<CustomerTask>; decision(id:string,actionId:string,decision:string,comment:string,key:string):Promise<CustomerTask>; artifactUrl(id:string,artifactId:string):string
}

function csrfToken(){const value=document.cookie.split('; ').find(item=>item.startsWith('nanoclaw_customer_csrf='))?.split('=').slice(1).join('=');return value?decodeURIComponent(value):''}
export function createCustomerApi(client:ApiClient):CustomerApi{
  async function call<T>(path:string, options:ApiRequestOptions={}){const headers=new Headers(options.headers);const method=(options.method??'GET').toUpperCase();if(!['GET','HEAD'].includes(method)){const csrf=csrfToken();if(csrf)headers.set('X-CSRF-Token',csrf)}return (await client.json<T>(path,{...options,headers})).data}
  return {
    session:()=>call<CustomerSession>('/api/customer/auth/session'),
    register:(email,password,locale)=>call<CustomerSession>('/api/customer/auth/register',{method:'POST',json:{email,password,locale}}),
    login:(email,password,locale)=>call<CustomerSession>('/api/customer/auth/login',{method:'POST',json:{email,password,locale}}),
    async logout(){await call('/api/customer/auth/logout',{method:'POST'})},
    publicConfig:()=>call('/api/public/config'),
    async conversations(){return (await call<{items:CustomerConversation[]}>('/api/customer/conversations?limit=100')).items},
    createConversation:title=>call<CustomerConversation>('/api/customer/conversations',{method:'POST',json:{title}}),
    async messages(id){return (await call<{items:CustomerMessage[]}>(`/api/customer/conversations/${encodeURIComponent(id)}/messages?limit=200`)).items},
    deleteConversation:(id,version,key)=>call(`/api/customer/conversations/${encodeURIComponent(id)}?version=${version}`,{method:'DELETE',headers:{'Idempotency-Key':key}}),
    async tasks(conversationId){return (await call<{items:CustomerTask[]}>(`/api/customer/tasks?conversation_id=${encodeURIComponent(conversationId)}`)).items},
    async task(id){const result=await client.json<CustomerTask>(`/api/customer/tasks/${encodeURIComponent(id)}`);return {item:result.data,etag:result.headers.get('etag')??result.data.etag??''}},
    async taskEvents(id,after=0){return (await call<{items:Array<Record<string,unknown>>}>(`/api/customer/tasks/${encodeURIComponent(id)}/events?after_sequence=${after}`)).items},
    command:(id,command,etag,key)=>call(`/api/customer/tasks/${encodeURIComponent(id)}/commands/${command}`,{method:'POST',headers:{'If-Match':etag,'Idempotency-Key':key}}),
    instruction:(id,content,key)=>call(`/api/customer/tasks/${encodeURIComponent(id)}/instructions`,{method:'POST',json:{content,changes:{}},headers:{'Idempotency-Key':key}}),
    decision:(id,actionId,decision,comment,key)=>call(`/api/customer/tasks/${encodeURIComponent(id)}/actions/${encodeURIComponent(actionId)}/decision`,{method:'POST',json:{decision,comment,data:{}},headers:{'Idempotency-Key':key}}),
    artifactUrl:(id,artifactId)=>`/api/customer/tasks/${encodeURIComponent(id)}/artifacts/${encodeURIComponent(artifactId)}`,
  }
}
