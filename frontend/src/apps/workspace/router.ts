import {
  createMemoryHistory,
  createRouter,
  createWebHistory,
  type RouterHistory,
} from 'vue-router'

import EntryView from './views/EntryView.vue'

export function createWorkspaceRouter(
  history: RouterHistory = createWebHistory(),
) {
  return createRouter({
    history,
    routes: [{ path: '/:pathMatch(.*)*', component: EntryView }],
  })
}

export function createWorkspaceTestHistory() {
  return createMemoryHistory()
}
