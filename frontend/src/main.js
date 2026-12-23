import { createPinia } from 'pinia'
import { createApp } from 'vue'
import { createWebHistory } from 'vue-router'

import App from './App.vue'
import { apiKey, createApi } from './api/client.js'
import { createAppRouter } from './router/index.js'
import { useAuthStore } from './stores/auth.js'
import './style.css'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)

const auth = useAuthStore(pinia)
const router = createAppRouter(createWebHistory(import.meta.env.BASE_URL), auth)
const api = createApi({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1',
  auth,
  onExpired: () => {
    const current = router.currentRoute.value
    if (current.name !== 'login') {
      return router.replace({ name: 'login', query: { redirect: current.fullPath } })
    }
  },
})

app.provide(apiKey, api)
app.use(router)
app.mount('#app')
