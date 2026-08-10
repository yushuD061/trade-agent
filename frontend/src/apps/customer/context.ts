import { inject, type InjectionKey } from 'vue'
import type { CustomerApi } from './api'
import type { CustomerRuntime } from './runtime'
export const customerApiKey:InjectionKey<CustomerApi>=Symbol('customer-api')
export const customerRuntimeKey:InjectionKey<CustomerRuntime>=Symbol('customer-runtime')
export function useCustomerServices(){const api=inject(customerApiKey),runtime=inject(customerRuntimeKey);if(!api||!runtime)throw new Error('customer_services_not_provided');return{api,runtime}}
