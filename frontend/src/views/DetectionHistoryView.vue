<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, Download, History, ImageOff, ListFilter, RotateCcw } from '@lucide/vue'
import { exportEventsUrl, getEvents, snapshotUrl } from '../services/api'
import { classes, date, percent, reviews, time } from '../services/format'
import EventType from '../EventType.vue'
import EventDetail from '../EventDetail.vue'

const route = useRoute()
const router = useRouter()
const rows = ref([])
const loading = ref(true)
const error = ref('')
const selected = ref([])
const detail = ref(null)
const records = ref(null)
const filters = reactive({})
const pageSize = 20
const page = ref(0)
const more = ref(false)
const changed = ref(false)
const exportable = computed(() => rows.value.filter(row => row.review_status !== 'unreviewed' && row.snapshot_status === 'available').map(row => row.id))
let request = 0

function localBoundary(value, end = false) {
  if (!value) return
  const d = new Date(value + 'T00:00:00')
  if (!Number.isFinite(d.getTime())) return
  if (end) d.setHours(23, 59, 59, 999)
  // SQLite menyimpan waktu UTC hingga mikrodetik.
  return d.toISOString().replace('.000Z', '+00:00').replace('.999Z', '.999999+00:00')
}

async function load(next = 0) {
  const id = ++request
  const { class_name, review_status, from, to } = route.query
  loading.value = true
  selected.value = []
  error.value = ''
  changed.value = false
  try {
    const result = await getEvents({
      class_name, review_status, from: localBoundary(from), to: localBoundary(to, true),
      limit: pageSize + 1, offset: next * pageSize,
    })
    if (id !== request) return
    if (next && !result.events.length) return load(next - 1)
    rows.value = result.events.slice(0, pageSize)
    more.value = result.events.length > pageSize
    page.value = next
  } catch (err) {
    if (id === request) error.value = err.message
  } finally {
    if (id === request) loading.value = false
  }
}

watch(page, () => records.value?.scrollIntoView({ block: 'start' }), { flush: 'post' })

watch(() => route.query, query => {
  Object.assign(filters, { class_name: '', review_status: '', from: '', to: '' }, query)
  load()
}, { immediate: true })

function apply(reset = false) {
  const query = reset ? {} : Object.fromEntries(Object.entries(filters).filter(([, v]) => v))
  if (router.resolve({ query }).fullPath === route.fullPath) {
    if (reset) Object.assign(filters, { class_name: '', review_status: '', from: '', to: '' })
    load()
  } else router.replace({ query })
}
</script>

<template>
  <div class="page-intro">
    <div><h1>Riwayat Deteksi</h1><p>Tinjau kejadian, periksa bukti, dan unduh hasil yang sudah diverifikasi.</p></div>
    <a v-if="selected.length" class="btn btn-success" :href="exportEventsUrl(selected)"><Download :size="18"/>Unduh {{ selected.length }} bukti (.zip)</a>
  </div>
  <form class="panel filters" @submit.prevent="apply()">
    <div><label class="form-label" for="kind">Jenis deteksi</label>
      <select id="kind" class="form-select" v-model="filters.class_name"><option value="">Semua jenis</option><option v-for="(name, key) in classes" :key="key" :value="key">{{ name }}</option></select>
    </div>
    <div><label class="form-label" for="review">Status tinjauan</label>
      <select id="review" class="form-select" v-model="filters.review_status"><option value="">Semua status</option><option v-for="(name, key) in reviews" :key="key" :value="key">{{ name }}</option></select>
    </div>
    <div><label class="form-label" for="from">Dari tanggal</label><input id="from" class="form-control" type="date" v-model="filters.from" :max="filters.to" /></div>
    <div><label class="form-label" for="to">Sampai tanggal</label><input id="to" class="form-control" type="date" v-model="filters.to" :min="filters.from" /></div>
    <div class="d-flex gap-2">
      <button class="btn btn-success" :disabled="loading"><ListFilter :size="17"/>Terapkan</button>
      <button type="button" class="btn btn-outline-secondary" @click="apply(true)"><RotateCcw :size="15"/>Reset</button>
    </div>
  </form>
  <div ref="records" class="panel records">
    <div class="panel-head">
      <h2><History/>Daftar Kejadian</h2>
      <button class="text-link" :disabled="loading" @click="load(page)"><RotateCcw :size="15"/>Perbarui</button>
    </div>
    <div v-if="loading || error || !rows.length" class="empty" role="status">
      {{ loading ? 'Memuat riwayat…' : error || 'Tidak ada kejadian yang sesuai.' }}
      <RouterLink v-if="!loading && !error" to="/live" class="text-link">Buka deteksi langsung</RouterLink>
    </div>
    <template v-else>
      <table class="data-table">
        <thead><tr>
          <th><input type="checkbox" :disabled="!exportable.length" :checked="!!exportable.length && exportable.length === selected.length" :indeterminate="selected.length > 0 && selected.length < exportable.length" aria-label="Pilih semua bukti yang bisa diunduh" @change="selected = $event.target.checked ? exportable.slice() : []"/></th>
          <th>Bukti</th><th>Jenis</th><th>Terakhir terlihat</th><th>Keyakinan</th><th>Observasi</th><th>Status</th><th>Detail</th>
        </tr></thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id" @click="detail.open(row)">
            <td @click.stop><input v-model="selected" type="checkbox" :value="row.id" :disabled="!exportable.includes(row.id)" :aria-label="'Pilih bukti ' + row.id"/></td>
            <td>
              <img v-if="row.snapshot_status === 'available'" loading="lazy" :src="snapshotUrl(row.id, 'annotated')" alt="Bukti deteksi"/>
              <ImageOff v-else :size="20" class="text-secondary" aria-label="Tanpa gambar"/>
            </td>
            <td><EventType :name="row.class_name" /></td>
            <td>{{ date(row.last_seen_at) }} <span class="event-time">{{ time(row.last_seen_at) }}</span></td>
            <td class="confidence">{{ percent(row.max_confidence) }}</td>
            <td>{{ row.detection_count }}</td>
            <td><span class="status" :class="row.review_status">{{ reviews[row.review_status] }}</span></td>
            <td><button class="row-button" :aria-label="'Detail kejadian ' + row.id"><ChevronRight :size="18"/></button></td>
          </tr>
        </tbody>
      </table>
      <div class="pager">
        <span class="hint">Halaman {{ page + 1 }} · {{ rows.length }} kejadian</span>
        <div class="d-flex gap-2">
          <button class="icon-button" :disabled="!page" aria-label="Halaman sebelumnya" @click="load(page - 1)"><ChevronLeft :size="17"/></button>
          <button class="icon-button" :disabled="!more" aria-label="Halaman berikutnya" @click="load(page + 1)"><ChevronRight :size="17"/></button>
        </div>
      </div>
    </template>
  </div>
  <p class="hint mt-3">Pilih kejadian untuk meninjau bukti. Unduhan ZIP tersedia untuk kejadian yang sudah ditinjau dan memiliki gambar. Observasi menghitung berapa kali model mendeteksi kelas tersebut dalam satu kejadian.</p>
  <EventDetail ref="detail" @changed="changed = true" @close="changed && load(page)" />
</template>

<style scoped>
.filters { display: grid; grid-template-columns: 1fr 1.1fr 1fr 1fr auto; gap: 16px; align-items: end; padding: 20px; margin-bottom: var(--gap); }
.filters > div { min-width: 0; }
.records { overflow: hidden; }
.records img { width: 70px; height: 44px; object-fit: cover; border-radius: 7px; }
.records input { width: 16px; height: 16px; vertical-align: middle; }
button:disabled, input:disabled { opacity: .45; cursor: default; }
.pager { padding: 15px 24px; display: flex; justify-content: space-between; border-top: 1px solid var(--line); align-items: center; }
@media(max-width: 1020px) {
  .filters { grid-template-columns: repeat(2,minmax(0,1fr)); padding: 16px; gap: 12px; }
}
@media(max-width: 800px) {
  .records thead { position: absolute; clip-path: inset(50%); }
  .records tr { display: grid; grid-template-columns: 20px 56px 1fr auto 25px; align-items: center; gap: 6px; padding: 14px; border-bottom: 1px solid var(--line); }
  .records td { border: none; padding: 0 !important; font-size: 12px; }
  .records img { width: 50px; }
  td:is(:nth-child(1),:nth-child(2),:last-child) { grid-row: 1 / 3; }
  td:last-child { grid-column: 5; }
  td:nth-child(4) { grid-row: 2; grid-column: 3; }
  td:nth-child(5) { text-align: right; }
  td:nth-child(6) { display: none; }
  .status { font-size: 10px; padding: 5px; gap: 4px; float: right; }
}
@media(max-width: 400px) {
  .records tr { grid-template-columns: 20px 1fr auto 25px; }
  td:nth-child(2) { display: none; }
  td:nth-child(4) { grid-column: 2; }
  td:last-child { grid-column: 4; }
}
</style>
