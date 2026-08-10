import { defineStore } from 'pinia'

export const useMarketingStore = defineStore('marketing-bootstrap', {
  state: () => ({ entryName: 'Marketing entry' }),
})
