<script setup>
import { computed, inject, onBeforeUnmount, ref, watch } from 'vue'
import { Activity, ArrowRight, CalendarDays, ChevronRight, Clock3, Cpu, Flame, History, ImageUp, ScanLine, Video, Wind } from '@lucide/vue'
import { getSummary, getMetrics } from '../services/api'
import { date, percent, reviews, time } from '../services/format'
import EventType from '../EventType.vue'
import EventDetail from '../EventDetail.vue'

const system = inject('system')
const summary = ref(null)
const current = ref(null)
const error = ref('')
const detail = ref(null)
const now = ref(new Date())
const clock = setInterval(() => { now.value = new Date() }, 1000)
onBeforeUnmount(() => clearInterval(clock))
const day = computed(() => now.value.toLocaleDateString('id-ID', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }))
const scores = { precision: 'Precision', recall: 'Recall', f1: 'F1 Score' }
const cards = [
  ['Total Deteksi', ScanLine, 'total', {}],
  ['Deteksi Api', Flame, 'fire', { class_name: 'fire' }],
  ['Deteksi Asap', Wind, 'smoke', { class_name: 'smoke' }],
  ['Belum Ditinjau', Clock3, 'pending', { review_status: 'unreviewed' }],
]

const stats = computed(() => cards.map(([label, icon, color, query]) => {
  const subset = (summary.value?.recent || []).filter(event => Object.entries(query).every(([key, value]) => event[key] === value))
  const points = subset.slice(0, 12).reverse().map(event => event.max_confidence)
  let path = ''
  if (points.length > 1) {
    const step = 96 / (points.length - 1)
    const y = i => 41 - points[i] * 40
    path = 'M0 ' + y(0)
    for (let i = 1; i < points.length; i++) {
      const mid = (i - 0.5) * step
      path += ` C${mid} ${y(i - 1)},${mid} ${y(i)},${i * step} ${y(i)}`
    }
  }
  return { label, icon, color, query, count: summary.value?.counts[color], path }
}))

async function load() {
  error.value = ''
  try {
    summary.value = await getSummary()
  } catch (err) {
    error.value = err.message
  }
}
watch(() => system.refresh, () => {
  load()
  getMetrics().then(result => { current.value = result.current }).catch(() => { current.value = null })
}, { immediate: true })
</script>

<template>
  <section class="hero">
    <div class="hero-date"><CalendarDays :size="16" /> {{ day }} <span></span> {{ time(now) }}</div>
    <h1>Deteksi Kebakaran Hutan</h1>
    <p>Pantau indikasi api dan asap secara langsung dengan AI.</p>
    <div class="d-flex gap-2 flex-wrap">
      <RouterLink to="/live" class="btn btn-success"><Video :size="19" />Mulai Deteksi</RouterLink>
      <RouterLink to="/live?mode=gambar" class="btn glass"><ImageUp :size="18" />Uji Gambar</RouterLink>
    </div>
  </section>

  <div v-if="error" class="alert alert-danger mt-3" role="alert">{{ error }} <button class="text-link" @click="load">Coba lagi</button></div>
  <div class="stat-grid">
    <RouterLink v-for="card in stats" :key="card.color" :to="{ path: '/riwayat', query: card.query }" class="panel stat" :class="card.color">
      <span class="stat-icon"><component :is="card.icon" :size="24"/></span>
      <div><div class="stat-label">{{ card.label }}</div><strong>{{ error ? '—' : card.count ?? '—' }}</strong></div>
      <svg v-if="card.path && !error" viewBox="-1 0 98 43" class="spark" role="img" aria-label="Tren keyakinan hingga 12 kejadian terakhir">
        <title>Keyakinan model pada hingga 12 kejadian terakhir</title>
        <defs><linearGradient :id="card.color" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="currentColor" stop-opacity=".24"/>
          <stop offset="100%" stop-color="currentColor" stop-opacity="0"/>
        </linearGradient></defs>
        <path :d="card.path + ' V43 H0 Z'" :fill="'url(#'+card.color+')'"/>
        <path :d="card.path" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>
      </svg>
    </RouterLink>
  </div>

  <div class="dashboard-grid">
    <section class="panel latest">
      <div class="panel-head">
        <h2><History />Deteksi Terbaru</h2>
        <RouterLink to="/riwayat" class="text-link">Lihat semua <ArrowRight :size="16" /></RouterLink>
      </div>
      <div v-if="!summary?.events.length || error" class="empty">
        <ScanLine :size="32"/>{{ error ? 'Riwayat tidak dapat dimuat.' : summary ? 'Belum ada deteksi yang tercatat.' : 'Memuat riwayat…' }}
      </div>
      <table v-else class="data-table">
        <thead><tr><th>Jenis</th><th>Waktu deteksi</th><th>Keyakinan</th><th>Status</th><th aria-label="Detail"></th></tr></thead>
        <tbody>
          <tr v-for="event in summary.events" :key="event.id" @click="detail.open(event)">
            <td><EventType :name="event.class_name" /></td>
            <td>{{ date(event.last_seen_at) }} <span class="event-time">{{ time(event.last_seen_at) }}</span></td>
            <td class="confidence">{{ percent(event.max_confidence) }}</td>
            <td><span class="status" :class="event.review_status">{{ reviews[event.review_status] }}</span></td>
            <td><button class="row-button" :aria-label="'Detail kejadian ' + event.id"><ChevronRight :size="18"/></button></td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="panel performance">
      <div class="panel-head">
        <h2><Activity />Performa Model</h2>
        <RouterLink to="/evaluasi" class="text-link">Detail <ArrowRight :size="16" /></RouterLink>
      </div>
      <div v-if="current" class="panel-body">
        <div class="model-name"><Cpu :size="20"/> {{ current.model.name }} <span>ONNX · CPU</span></div>
        <div v-for="(label, key) in scores" :key="key" class="score">
          <div class="d-flex justify-content-between">{{ label }} <strong>{{ percent(current.macro[key]) }}</strong></div>
          <div class="track"><div :style="{ width: current.macro[key] * 100 + '%' }"></div></div>
        </div>
        <p class="hint mb-0">Rata-rata makro · {{ current.dataset.images }} gambar uji · Ambang {{ percent(current.method.confidence_threshold) }}</p>
      </div>
      <div v-else class="empty">Metrik model aktif belum tersedia.<RouterLink class="text-link" to="/evaluasi">Lihat arsip evaluasi</RouterLink></div>
    </section>
  </div>
  <EventDetail ref="detail" @changed="load" />
</template>
