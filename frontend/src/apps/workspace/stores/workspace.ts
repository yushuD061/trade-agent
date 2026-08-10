import { defineStore } from 'pinia'

import type { WorkspaceView } from '../types'

export const workspaceViews: WorkspaceView[] = ['chat', 'rates', 'knowledge', 'email', 'trade', 'archive']

export const useWorkspaceStore = defineStore('workspace-shell', {
  state: () => ({
    activeView: 'chat' as WorkspaceView,
    mobileSidebarOpen: false,
    railCollapsed: true,
    search: '',
    sidebarCollapsed: false,
  }),
  actions: {
    closeMobileSidebar() {
      this.mobileSidebarOpen = false
    },
    initialize() {
      this.railCollapsed = localStorage.getItem('nanoclaw-rail-collapsed') !== '0'
      this.sidebarCollapsed = localStorage.getItem('nanoclaw-workspace-collapsed') === '1'
    },
    openMobileSidebar() {
      this.mobileSidebarOpen = true
    },
    setActiveView(view: WorkspaceView) {
      this.activeView = view
      if (view !== 'chat') this.mobileSidebarOpen = false
    },
    setSearch(search: string) {
      this.search = search
    },
    toggleRail() {
      this.railCollapsed = !this.railCollapsed
      localStorage.setItem('nanoclaw-rail-collapsed', this.railCollapsed ? '1' : '0')
    },
    toggleSidebar() {
      this.sidebarCollapsed = !this.sidebarCollapsed
      localStorage.setItem('nanoclaw-workspace-collapsed', this.sidebarCollapsed ? '1' : '0')
    },
  },
})
