import {
  createMemoryHistory,
  createRouter,
  createWebHistory,
  type RouterHistory,
} from 'vue-router'

import EntryView from './views/EntryView.vue'
import ProductView from './views/ProductView.vue'

export function createMarketingRouter(history: RouterHistory = createWebHistory()) {
  return createRouter({
    history,
    routes: [
      { path: '/product', component: ProductView },
      { path: '/:pathMatch(.*)*', component: EntryView },
    ],
  })
}

export function createMarketingTestHistory() {
  return createMemoryHistory()
}
