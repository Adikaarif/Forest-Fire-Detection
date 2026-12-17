<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { Cpu, ExternalLink, HardDrive, RotateCcw, Save, SlidersHorizontal } from '@lucide/vue'
import { getModel, getSettings, updateSettings } from '../services/api'
import { percent } from '../services/format'

const defaults = {
  confidence_threshold: 0.25, frame_interval_ms: 500, max_frame_width: 640,
  snapshot_storage_enabled: true, snapshot_jpeg_quality: 85, snapshot_max_storage_mb: 1024,
}
const form = reactive({ ...defaults })
const model = ref(null)
const loading = ref(true)
const saving = ref(false)
const message = ref('')
const error = ref('')
const used = computed(() => (form.snapshot_storage_bytes || 0) / 1048576)
const full = computed(() => used.value >= form.snapshot_max_storage_mb)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [settings, info] = await Promise.all([getSettings(), getModel()])
    Object.assign(form, settings)
    model.value = info
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function save() {
  saving.value = true
  message.value = error.value = ''
  try {
    const { snapshot_storage_bytes, ...settings } = form
    Object.assign(form, await updateSettings(settings))
    message.value = 'Pengaturan tersimpan. Perubahan berlaku pada deteksi berikutnya.'
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

function reset() {
  Object.assign(form, defaults)
  message.value = 'Nilai awal dipulihkan. Klik Simpan untuk menerapkannya.'
  error.value = ''
}
onMounted(load)
</script>

<template>
  <div class="page-intro">
    <div><h1>Pengaturan</h1><p>Sesuaikan sensitivitas model, kamera, dan penyimpanan lokal.</p></div>
  </div>
  <div v-if="loading" class="panel empty">Memuat pengaturan…</div>
  <div v-else-if="!model" class="alert alert-danger" role="alert">{{ error }} <button class="text-link" @click="load">Coba lagi</button></div>
  <div v-else class="dashboard-grid">
    <form class="stack" @submit.prevent="save" @input="message = ''">
      <section class="panel">
        <div class="panel-head"><h2><SlidersHorizontal/>Deteksi dan Kamera</h2></div>
        <fieldset class="panel-body stack" :disabled="saving">
          <div>
            <label for="threshold" class="form-label">Ambang keyakinan <output>{{ percent(form.confidence_threshold) }}</output></label>
            <input id="threshold" v-model.number="form.confidence_threshold" class="form-range" type="range" min="0.05" max="0.95" step="0.01" :aria-valuetext="percent(form.confidence_threshold)" />
            <p class="hint">Nilai rendah menampilkan lebih banyak prediksi. Nilai tinggi bisa menyaring deteksi yang salah sekaligus melewatkan objek.</p>
          </div>
          <div class="row g-3">
            <div class="col-sm-6">
              <label for="interval" class="form-label">Interval kamera (ms)</label>
              <input id="interval" class="form-control" type="number" min="200" max="5000" v-model.number="form.frame_interval_ms" required/>
              <p class="hint mt-1">500 ms menargetkan 2 frame per detik.</p>
            </div>
            <div class="col-sm-6">
              <label for="width" class="form-label">Sisi terpanjang frame (px)</label>
              <input id="width" class="form-control" type="number" min="320" max="1280" v-model.number="form.max_frame_width" required/>
              <p class="hint mt-1">320–1280 px. Gambar besar membebani CPU.</p>
            </div>
          </div>
        </fieldset>
      </section>
      <section class="panel">
        <div class="panel-head"><h2><HardDrive/>Penyimpanan Bukti</h2></div>
        <fieldset class="panel-body stack" :disabled="saving">
          <div class="form-check form-switch">
            <input id="storage" v-model="form.snapshot_storage_enabled" class="form-check-input" type="checkbox" />
            <label for="storage" class="form-check-label">Simpan gambar asli dan hasil deteksi untuk setiap kejadian</label>
          </div>
          <div v-if="form.snapshot_storage_enabled" class="row g-3">
            <div class="col-sm-7">
              <label for="quality" class="form-label">Kualitas JPEG <output>{{ form.snapshot_jpeg_quality }}%</output></label>
              <input id="quality" v-model.number="form.snapshot_jpeg_quality" type="range" class="form-range mt-2" min="50" max="100" />
            </div>
            <div class="col-sm-5">
              <label for="limit" class="form-label">Batas penyimpanan (MB)</label>
              <input id="limit" v-model.number="form.snapshot_max_storage_mb" type="number" min="50" max="10240" class="form-control" required />
            </div>
          </div>
          <div>
            <div class="track mb-2"><div :style="{width: Math.min(100, used / form.snapshot_max_storage_mb * 100) + '%'}"></div></div>
            <p class="hint" :class="{ 'text-danger': full }">Terpakai {{ used.toLocaleString('id-ID', {maximumFractionDigits: 2}) }} dari {{ form.snapshot_max_storage_mb }} MB. {{ full ? 'Batas tercapai. Gambar baru tidak dapat disimpan.' : 'Gambar tidak dihapus otomatis.' }}</p>
          </div>
        </fieldset>
      </section>
      <div v-if="error || message" role="status" class="alert mb-0" :class="error ? 'alert-danger' : 'alert-success'">{{ error || message }}</div>
      <div class="d-flex flex-wrap gap-2">
        <button class="btn btn-success" :disabled="saving"><Save :size="17"/>{{ saving ? 'Menyimpan…' : 'Simpan' }}</button>
        <button type="button" class="btn btn-outline-secondary" :disabled="saving" @click="reset"><RotateCcw :size="16"/>Pulihkan nilai awal</button>
      </div>
    </form>
    <section class="panel align-self-start">
      <div class="panel-head"><h2><Cpu/>Diagnostik Sistem</h2></div>
      <div class="panel-body stack">
        <div class="d-flex justify-content-between align-items-center gap-2">
          <strong>{{ model.name }}</strong>
          <span class="status" :class="model.loaded ? 'confirmed' : 'offline'">{{ model.loaded ? 'Model siap' : 'Belum siap' }}</span>
        </div>
        <p v-if="model.error" class="alert alert-danger mb-0 text-break">{{ model.error }}</p>
        <div><p class="hint">ID model</p><span class="text-break">{{ model.model_id }}</span></div>
        <div><p class="hint">Runtime</p>{{ model.runtime }}</div>
        <div>Perangkat <strong class="float-end">{{ model.device }}</strong></div>
        <div>Waktu muat <strong class="float-end">{{ model.load_time_ms == null ? '—' : Math.round(model.load_time_ms) + ' ms' }}</strong></div>
        <div class="border-top pt-3">
          <p class="hint mb-2">Inferensi berjalan di perangkat ini. Gambar kamera diproses oleh server lokal.</p>
          <a class="text-link" href="http://127.0.0.1:8000/docs" target="_blank" rel="noopener">Dokumentasi API <ExternalLink :size="14"/></a>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.form-label { width: 100%; }
output { float: right; color: var(--accent); font-size: 15px; }
.form-check-input { font-size: 17px; margin-top: 0; }
.form-switch { padding-left: 44px; }
</style>
