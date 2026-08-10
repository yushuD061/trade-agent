import {
  createMemoryHistory,
  createRouter,
  createWebHistory,
  type RouterHistory,
} from 'vue-router'

import EntryView from './views/EntryView.vue'

export function createCustomerRouter(history: RouterHistory = createWebHistory()) {
  return createRouter({
    history,
    routes: [{ path: '/:pathMatch(.*)*', component: EntryView }],
  })
}

export function createCustomerTestHistory() {
  return createMemoryHistory()
}
