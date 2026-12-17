<script setup>
import { computed, inject, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Activity, Camera, ImageUp, ScanLine, Settings2, Square, Video, VideoOff } from '@lucide/vue'
import { getSettings } from '../services/api'
import { classes, percent, time } from '../services/format'
import { useCamera } from '../composables/useCamera'
import { useLiveDetection } from '../composables/useLiveDetection'
import EventType from '../EventType.vue'

const route = useRoute()
const system = inject('system')
const imageMode = computed(() => route.query.mode === 'gambar')
const options = reactive({})
const settingsError = ref('')
const image = ref('')
const fileInput = ref(null)
const { videoRef, devices, deviceId, status, error, start, stop } = useCamera()
const { detections, latency, fps, processing, lastError, start: analyze, stop: cancel } = useLiveDetection(videoRef, options)
const counts = reactive({ fire: 0, smoke: 0 })
const lastSeen = ref([])
const ready = computed(() => system.ready && !settingsError.value && !!options.frame_interval_ms)
const idle = computed(() => imageMode.value ? !image.value : status.value !== 'ready')
const statusText = computed(() => {
  if (error.value || settingsError.value || lastError.value) return error.value || settingsError.value || lastError.value
  if (system.online === false) return 'Server lokal tidak terhubung.'
  if (system.online && !system.ready) return 'Model belum siap. Periksa diagnostik di Pengaturan.'
  if (!ready.value) return 'Memeriksa sistem…'
  if (status.value === 'requesting') return 'Menunggu izin kamera…'
  if (idle.value) return imageMode.value ? 'Pilih gambar untuk dianalisis.' : 'Kamera belum aktif.'
  if (latency.value == null) return 'Menganalisis gambar…'
  const names = new Set(detections.value.map(item => classes[item.class_name]))
  return names.size ? [...names].join(' dan ') + ' terdeteksi' : 'Tidak ada api atau asap yang terdeteksi pada gambar ini.'
})

watch(() => system.refresh, async () => {
  try {
    Object.assign(options, await getSettings())
    settingsError.value = ''
  } catch (err) {
    settingsError.value = err.message
  }
}, { immediate: true })

watch([status, ready], ([camera, available]) => {
  if (imageMode.value) return
  if (camera === 'requesting') {
    lastSeen.value = []
    counts.fire = counts.smoke = 0
  }
  if (camera === 'ready' && available) analyze()
  else cancel()
})

watch(detections, items => {
  if (!items.length) return
  const at = time(Date.now())
  for (const item of items) counts[item.class_name]++
  lastSeen.value = items.map(item => ({ ...item, at }))
})

function reset() {
  stop()
  cancel()
  if (image.value) URL.revokeObjectURL(image.value)
  image.value = ''
  lastSeen.value = []
  counts.fire = counts.smoke = 0
}
watch(imageMode, reset)
onBeforeUnmount(() => { if (image.value) URL.revokeObjectURL(image.value) })

function selectFile(file) {
  if (!imageMode.value || !ready.value || !file || processing.value) return
  fileInput.value.value = ''
  reset()
  if (!['image/jpeg', 'image/png'].includes(file.type)) {
    error.value = 'Pilih gambar JPG atau PNG.'
    return
  }
  image.value = URL.createObjectURL(file)
  analyze(file)
}

function position(box) {
  return {
    left: box.x_min * 100 + '%', top: box.y_min * 100 + '%',
    width: (box.x_max - box.x_min) * 100 + '%', height: (box.y_max - box.y_min) * 100 + '%',
  }
}
</script>

<template>
  <div class="page-intro">
    <div>
      <h1>{{ imageMode ? 'Uji Gambar' : 'Deteksi Langsung' }}</h1>
      <p>{{ imageMode ? 'Analisis gambar secara lokal tanpa menyimpan hasilnya ke riwayat.' : 'Gunakan kamera perangkat untuk memantau api dan asap secara langsung.' }}</p>
    </div>
    <div class="switcher">
      <RouterLink to="/live" :class="{ chosen: !imageMode }"><Video :size="17"/>Kamera</RouterLink>
      <RouterLink to="/live?mode=gambar" :class="{ chosen: imageMode }"><ImageUp :size="17"/>Gambar</RouterLink>
    </div>
  </div>
  <div class="dashboard-grid">
    <section class="panel preview">
      <div class="screen" :class="{ upload: imageMode && idle }" @dragover.prevent @drop.prevent="selectFile($event.dataTransfer.files[0])">
        <div v-show="!idle" class="frame">
          <img v-if="imageMode && image" :src="image" alt="Gambar uji"/>
          <video v-else-if="!imageMode" ref="videoRef" autoplay muted playsinline></video>
          <div v-for="(item, i) in detections" :key="i" class="box" :class="item.class_name" :style="position(item.bbox)">
            <span>{{ classes[item.class_name] }} {{ percent(item.confidence) }}</span>
          </div>
        </div>
        <div v-if="idle" class="standby">
          <component :is="imageMode ? ImageUp : VideoOff" :size="40" />
          <strong>{{ imageMode ? 'Pilih atau seret gambar ke sini' : 'Kamera nonaktif' }}</strong>
          <span>{{ imageMode ? 'Gunakan format JPG atau PNG' : 'Izinkan akses kamera saat diminta oleh browser.' }}</span>
          <button v-if="imageMode" class="btn btn-success mt-2" :disabled="!ready" @click="fileInput.click()">Pilih gambar</button>
        </div>
      </div>
      <input v-if="imageMode" hidden ref="fileInput" type="file" accept="image/jpeg,image/png" @change="selectFile($event.target.files[0])"/>
      <div v-if="!imageMode || image" class="controls">
        <template v-if="imageMode">
          <button class="btn btn-success" :disabled="!ready || processing" @click="fileInput.click()"><ImageUp :size="17"/>Ganti gambar</button>
          <button v-if="image" class="btn btn-outline-secondary" @click="reset">Bersihkan</button>
        </template>
        <template v-else>
          <select v-model="deviceId" class="form-select" aria-label="Pilih kamera" :disabled="status === 'requesting'" @change="status === 'ready' && start()">
            <option value="">Kamera utama</option>
            <option v-for="(device, i) in devices" :key="device.deviceId" :value="device.deviceId">{{ device.label || 'Kamera ' + (i + 1) }}</option>
          </select>
          <button v-if="status === 'idle'" class="btn btn-success" :disabled="!ready" @click="start"><Camera :size="18"/>Mulai Kamera</button>
          <button v-else class="btn btn-outline-danger" @click="stop"><Square :size="15"/>{{ status === 'ready' ? 'Hentikan Kamera' : 'Batal' }}</button>
        </template>
      </div>
      <div v-if="!imageMode || image || error || !ready" class="feedback" role="status" :class="{ danger: error || settingsError || lastError || system.online === false, detected: detections.length }">
        <Activity :size="18" />{{ statusText }}
      </div>
    </section>
    <div class="stack">
      <section class="panel">
        <div class="panel-head"><h2><ScanLine />{{ imageMode ? 'Hasil Analisis' : 'Sesi Kamera' }}</h2></div>
        <div class="panel-body">
          <div class="d-flex gap-5">
            <div v-for="(_, name) in classes" :key="name"><EventType :name="name"/><strong class="fs-3">{{ counts[name] }}</strong></div>
          </div>
          <p v-if="!imageMode" class="hint mt-2">Jumlah kotak prediksi sejak sesi dimulai. Objek yang sama bisa muncul di beberapa frame.</p>
          <div class="results">
            <h3>{{ imageMode ? 'Objek terdeteksi' : 'Deteksi terakhir' }}</h3>
            <p v-if="!lastSeen.length" class="hint mt-2">Belum ada objek yang terdeteksi.</p>
            <div v-for="(item, i) in lastSeen" :key="i" class="d-flex align-items-center justify-content-between mt-3">
              <EventType :name="item.class_name"/>{{ percent(item.confidence) }}<span v-if="!imageMode" class="hint">{{ item.at }}</span>
            </div>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><h2><Settings2/>Detail Deteksi</h2><RouterLink to="/pengaturan" class="text-link">Atur</RouterLink></div>
        <div class="panel-body settings">
          <div>Ambang keyakinan <strong>{{ percent(options.confidence_threshold) }}</strong></div>
          <div v-if="!imageMode">Interval kamera <strong>{{ options.frame_interval_ms || '—' }} ms</strong></div>
          <div v-if="!imageMode">Sisi terpanjang <strong>{{ options.max_frame_width || '—' }} px</strong></div>
          <div>Waktu inferensi <strong>{{ latency == null ? '—' : Math.round(latency) + ' ms' }}</strong></div>
          <div v-if="!imageMode">Frame per detik <strong>{{ fps || '—' }}</strong></div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.switcher { display: flex; gap: 4px; background: #e7eeeb; padding: 4px; border-radius: 12px; }
.switcher a { display: flex; align-items: center; gap: 7px; padding: 9px 14px; font-weight: 650; font-size: 13px; color: #526763; border-radius: 9px; }
.switcher .chosen { background: white; color: var(--accent); box-shadow: 0 2px 4px #163c2912; }
.preview { padding: 16px; align-self: start; }
.screen { background: #0c211c; display: grid; place-items: center; border-radius: 12px; min-height: clamp(300px, 34vw, 500px); overflow: hidden; }
.standby { color: #bfd6cf; display: grid; gap: 12px; place-items: center; font-size: 13px; padding: 12px; text-align: center; }
.standby strong { font-size: 18px; color: white; }
.screen.upload { border: 2px dashed #a9d4c4; background: #f4fbf8; }
.upload .standby { color: var(--muted); }
.upload strong { color: var(--ink); }
.upload .lucide { color: var(--accent); }
.upload ~ .feedback { margin-top: 16px; }
.frame { position: relative; max-width: 100%; min-width: 0; }
.frame img, .frame video { display: block; max-width: 100%; max-height: 65vh; }
.box { position: absolute; border: 2px solid var(--color); }
.box span { position: absolute; left: -2px; top: -2px; font-size: 12px; font-weight: 750; padding: 3px 6px; white-space: nowrap; color: #101c19; background: var(--color); }
.box.fire { --color: #ff905a; }
.box.smoke { --color: #80caff; }
.controls { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin: 16px 0; }
.controls select { flex: 1 1 190px; min-width: 0; }
.feedback { padding: 13px; display: flex; gap: 10px; align-items: center; border-radius: 10px; background: var(--surface); font-weight: 600; font-size: 13px; }
.feedback.detected { background: #fff3dc; color: #945100; }
.feedback.danger { background: #fff0ec; color: #a13723; }
.results { border-top: 1px solid var(--line); padding-top: 18px; margin-top: 18px; }
.settings { display: grid; gap: 14px; font-size: 13px; }
.settings div { display: flex; justify-content: space-between; }
</style>
