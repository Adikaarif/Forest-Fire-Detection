import { createRouter, createWebHistory } from 'vue-router'
import DashboardView from '../views/DashboardView.vue'
import LiveDetectionView from '../views/LiveDetectionView.vue'
import ModelEvaluationView from '../views/ModelEvaluationView.vue'
import DetectionHistoryView from '../views/DetectionHistoryView.vue'
import SettingsView from '../views/SettingsView.vue'

export default createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', name: 'dashboard', component: DashboardView, meta: { title: 'Dashboard' } },
    { path: '/live', name: 'live', component: LiveDetectionView, meta: { title: 'Deteksi Langsung' } },
    { path: '/evaluasi', name: 'evaluation', component: ModelEvaluationView, meta: { title: 'Evaluasi Model' } },
    { path: '/riwayat', name: 'history', component: DetectionHistoryView, meta: { title: 'Riwayat Deteksi' } },
    { path: '/pengaturan', name: 'settings', component: SettingsView, meta: { title: 'Pengaturan' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})
