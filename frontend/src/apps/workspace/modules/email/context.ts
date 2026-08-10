import { inject, type InjectionKey } from 'vue'
import type { EmailAdminAuth } from './auth'
import type { EmailApi } from './api'
export const emailApiKey: InjectionKey<EmailApi> = Symbol('email-api')
export const emailAuthKey: InjectionKey<EmailAdminAuth> = Symbol('email-auth')
export function useEmailServices(){const api=inject(emailApiKey),auth=inject(emailAuthKey);if(!api||!auth)throw new Error('email_services_not_provided');return{api,auth}}
