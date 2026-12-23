import { defineStore } from 'pinia'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    access: null,
    refresh: null,
    user: null,
    sessionId: 0,
  }),

  getters: {
    isAuthenticated: (state) => Boolean(state.access),
  },

  actions: {
    startSession(tokens) {
      this.sessionId += 1
      this.user = null
      this.rotateTokens(tokens)
    },

    rotateTokens({ access, refresh }) {
      this.access = access
      this.refresh = refresh
    },

    clearSession() {
      this.sessionId += 1
      this.access = null
      this.refresh = null
      this.user = null
    },
  },
})
