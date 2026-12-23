import { createRouter } from 'vue-router'

import DashboardView from '../views/DashboardView.vue'
import HomeView from '../views/HomeView.vue'
import LoginView from '../views/LoginView.vue'
import LotDetailView from '../views/LotDetailView.vue'
import ProfileView from '../views/ProfileView.vue'
import ReportDetailView from '../views/ReportDetailView.vue'
import ReportFormView from '../views/ReportFormView.vue'
import ReportListView from '../views/ReportListView.vue'
import SecomView from '../views/SecomView.vue'
import SignupView from '../views/SignupView.vue'
import WaferDetailView from '../views/WaferDetailView.vue'
import WaferListView from '../views/WaferListView.vue'

export function createAppRouter(history, auth) {
  const router = createRouter({
    history,
    routes: [
      { path: '/', name: 'home', component: HomeView },
      { path: '/guide', name: 'guide', component: () => import('../views/GuideView.vue') },
      { path: '/dashboard', name: 'dashboard', component: DashboardView },
      { path: '/lots/:id', name: 'lot-detail', component: LotDetailView, props: true },
      { path: '/login', name: 'login', component: LoginView },
      { path: '/signup', name: 'signup', component: SignupView },
      { path: '/users/:username', name: 'profile', component: ProfileView, props: true },
      { path: '/wafers', name: 'wafers', component: WaferListView },
      { path: '/wafers/:id', name: 'wafer-detail', component: WaferDetailView, props: true },
      { path: '/reports', name: 'reports', component: ReportListView },
      {
        path: '/reports/new',
        name: 'report-new',
        component: ReportFormView,
        meta: { requiresAuth: true },
      },
      { path: '/reports/:id', name: 'report-detail', component: ReportDetailView, props: true },
      {
        path: '/reports/:id/edit',
        name: 'report-edit',
        component: ReportFormView,
        props: true,
        meta: { requiresAuth: true },
      },
      {
        path: '/analytics/secom',
        name: 'secom',
        component: SecomView,
        meta: { requiresAuth: true },
      },
    ],
  })

  router.beforeEach((to) => {
    if (auth.user && (to.name === 'login' || to.name === 'signup')) {
      return { name: 'profile', params: { username: auth.user.username } }
    }
    if (to.meta.requiresAuth && !auth.isAuthenticated) {
      return { name: 'login', query: { redirect: to.fullPath } }
    }
  })

  return router
}
