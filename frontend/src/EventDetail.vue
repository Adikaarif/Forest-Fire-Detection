<script setup>
import { computed, ref } from 'vue'
import { Check, Download, Trash2, X, CircleX } from '@lucide/vue'
import { deleteSnapshot, snapshotUrl, updateEventReview } from './services/api'
import { classes, percent, reviews, timestamp } from './services/format'
import EventType from './EventType.vue'

const dialog = ref(null)
const item = ref(null)
const note = ref('')
const busy = ref(false)
const error = ref('')
const message = ref('')
const emit = defineEmits(['changed'])
const pictures = { original: 'Gambar asli', annotated: 'Hasil deteksi' }
const boxes = computed(() => {
  try { return JSON.parse(item.value.snapshot_detections || '[]') } catch { return [] }
})

function open(event) {
  item.value = event
  note.value = event.review_note || ''
  message.value = error.value = ''
  dialog.value.showModal()
  dialog.value.scrollTop = 0
}
defineExpose({ open })

async function save(status) {
  if (!status && !window.confirm('Hapus kedua gambar bukti secara permanen? Data kejadian tetap tersimpan.')) return
  busy.value = true
  error.value = message.value = ''
  try {
    const updated = status ? await updateEventReview(item.value.id, status, note.value.trim() || null) : await deleteSnapshot(item.value.id)
    Object.assign(item.value, updated)
    message.value = status ? 'Hasil tinjauan tersimpan.' : 'Gambar bukti telah dihapus.'
    emit('changed')
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <dialog ref="dialog" aria-labelledby="detail-heading" class="panel" @cancel="busy && $event.preventDefault()">
    <template v-if="item">
      <div class="panel-head">
        <h2 id="detail-heading">Detail kejadian #{{ item.id }}</h2>
        <button class="icon-button" aria-label="Tutup" :disabled="busy" @click="dialog.close()"><X :size="18"/></button>
      </div>
      <div class="panel-body stack">
        <div class="d-flex flex-wrap gap-3 align-items-center">
          <EventType :name="item.class_name" /><strong>{{ percent(item.max_confidence) }}</strong>
          <span class="status" :class="item.review_status">{{ reviews[item.review_status] }}</span>
          <span class="hint ms-auto">{{ item.source === 'webcam' ? 'Kamera' : 'Gambar uji' }} · {{ item.detection_count }} observasi</span>
        </div>
        <div class="row g-2">
          <div class="col-sm-6"><div class="hint">Pertama terlihat</div>{{ timestamp(item.first_seen_at) }}</div>
          <div class="col-sm-6"><div class="hint">Terakhir terlihat</div>{{ timestamp(item.last_seen_at) }}</div>
        </div>
        <template v-if="item.snapshot_status === 'available'">
          <div class="row g-3">
            <div v-for="(label, kind) in pictures" :key="kind" class="col-sm-6">
              <a :href="snapshotUrl(item.id, kind)" target="_blank" rel="noopener"><img :src="snapshotUrl(item.id, kind)" :alt="label" /></a>
              <a :href="snapshotUrl(item.id, kind, true)" class="text-link mt-1"><Download :size="15"/>Unduh {{ label.toLowerCase() }}</a>
            </div>
          </div>
          <details class="hint">
            <summary>{{ item.snapshot_object_count }} objek dalam gambar · {{ timestamp(item.snapshot_timestamp) }}</summary>
            <div v-for="(box, i) in boxes" :key="i">{{ classes[box.class_name] }} {{ percent(box.confidence) }} · [{{ Object.values(box.bbox).map(n => n.toFixed(3)).join(', ') }}]</div>
          </details>
        </template>
        <p v-else class="hint bg-light p-3 rounded">
          {{ item.snapshot_status === 'deleted' ? 'Gambar bukti telah dihapus.' : item.snapshot_status === 'failed' ? 'Gagal menyimpan gambar. Periksa ruang penyimpanan dan izin folder.' : 'Gambar belum tersedia. Jika penyimpanan aktif, gambar disimpan saat kejadian berakhir.' }}
        </p>
        <div>
          <label class="form-label" for="note">Catatan tinjauan (opsional)</label>
          <textarea id="note" class="form-control" v-model="note" maxlength="1000" rows="2" :disabled="busy"></textarea>
        </div>
        <div v-if="error || message" role="status" class="alert mb-0" :class="error ? 'alert-danger' : 'alert-success'">{{ error || message }}</div>
        <div class="d-flex gap-2 flex-wrap">
          <button class="btn btn-success" :disabled="busy" @click="save('confirmed')"><Check :size="17"/>Konfirmasi</button>
          <button class="btn btn-outline-secondary" :disabled="busy" @click="save('false_positive')"><CircleX :size="17"/>Salah deteksi</button>
          <button v-if="item.snapshot_status === 'available'" class="btn btn-outline-danger ms-auto" :disabled="busy" @click="save(null)"><Trash2 :size="16"/>Hapus bukti</button>
        </div>
      </div>
    </template>
  </dialog>
</template>

<style scoped>
dialog { padding: 0; width: min(840px, 94vw); max-height: 91dvh; margin: auto; }
dialog::backdrop { background: #051f1ab3; backdrop-filter: blur(3px); }
:global(body:has(dialog[open])) { overflow: hidden; }
img { width: 100%; max-height: 32vh; object-fit: contain; border-radius: 10px; background: var(--surface); }
</style>
