<script setup>
import { computed, onMounted, ref } from 'vue'
import { Activity, BookOpen, ChartNoAxesColumn, Images, ScanLine } from '@lucide/vue'
import { artifactUrl, getMetrics } from '../services/api'
import { classes, percent, timestamp } from '../services/format'
import EventType from '../EventType.vue'

const data = ref(null)
const source = ref('')
const loading = ref(true)
const error = ref('')
const sources = computed(() => [
  { key: 'current', label: 'Model aktif', value: data.value?.current },
  { key: 'independent', label: 'Arsip lokal v2', value: data.value?.independent?.available && data.value.independent },
  { key: 'official', label: 'Roboflow v2', value: data.value?.official },
].filter(item => item.value))
const report = computed(() => data.value?.[source.value])
const official = computed(() => source.value === 'official')
const summary = computed(() => official.value ? report.value.metrics : report.value.macro)
const scores = computed(() => [
  ['Precision', 'precision', 'Proporsi prediksi yang benar'],
  ['Recall', 'recall', 'Proporsi objek yang ditemukan'],
  ['F1 Score', official.value ? 'f1_score' : 'f1', 'Keseimbangan precision dan recall'],
  ...(official.value ? [['mAP@50', 'map50', 'Rata-rata AP pada IoU 0,50'], ['mAP@50–95', 'map50_95', 'Rata-rata AP di berbagai IoU']] : []),
])
const artifacts = {
  map_chart: 'mAP per ukuran objek',
  production_metrics: 'F1, precision dan recall menurut ambang',
  ap_by_class: 'Average precision per kelas',
  confusion_matrix_fire: 'Matriks kesalahan api',
  confusion_matrix_smoke: 'Matriks kesalahan asap',
  training_performance: 'Performa per epoch',
  training_losses: 'Loss selama pelatihan',
}

async function load() {
  loading.value = true
  try {
    data.value = await getMetrics()
    source.value = sources.value[0]?.key
    error.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <div class="page-intro">
    <div><h1>Evaluasi Model</h1><p>Bandingkan kemampuan model dalam mengenali api dan asap pada gambar uji.</p></div>
  </div>
  <div v-if="loading" class="empty">Memuat metrik…</div>
  <div v-else-if="error" class="alert alert-danger" role="alert">{{ error }} <button class="text-link" @click="load">Coba lagi</button></div>
  <div v-else-if="!report" class="panel empty">Belum ada hasil evaluasi yang tersedia.</div>
  <div v-else class="stack">
    <div class="sources" role="group" aria-label="Sumber evaluasi">
      <button v-for="item in sources" :key="item.key" class="btn" :aria-pressed="source === item.key" :class="source === item.key ? 'btn-success' : 'btn-outline-secondary'" @click="source = item.key">{{ item.label }}</button>
    </div>
    <p v-if="!data.current" class="alert alert-warning mb-0">Model aktif belum memiliki evaluasi yang cocok. Angka berikut berasal dari arsip.</p>
    <section class="panel">
      <div class="panel-head">
        <h2><Activity/>{{ official ? 'Metrik resmi Roboflow' : 'Rata-rata makro' }}</h2>
        <span class="hint">{{ official ? 'Semua kelas' : report.dataset.images + ' gambar uji' }} · Ambang {{ percent(official ? report.confidence_threshold : report.method.confidence_threshold) }}</span>
      </div>
      <div class="panel-body">
        <div class="score-grid">
          <div v-for="[label, key, description] in scores" :key="key">
            <h3>{{ label }}</h3>
            <strong>{{ percent(summary[key]) }}</strong>
            <div class="track"><div :style="{width: summary[key] * 100 + '%'}"></div></div>
            <p class="hint mt-2">{{ description }}</p>
          </div>
        </div>
        <p class="hint mt-4 text-break">{{ official ? report.source : report.model.name }} · {{ official ? report.model_id : report.model.model_id }}</p>
      </div>
    </section>
    <template v-if="!official">
      <section class="panel">
        <div class="panel-head">
          <h2><ChartNoAxesColumn/>Hasil per Kelas</h2>
          <span class="hint">{{ report.dataset.name }} · IoU {{ percent(report.method.iou_threshold) }}</span>
        </div>
        <div class="table-responsive">
          <table class="data-table">
            <thead><tr><th>Kelas</th><th>Benar</th><th>Prediksi salah</th><th>Terlewat</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead>
            <tbody>
              <tr v-for="(values, name) in { ...report.per_class, micro: report.micro }" :key="name">
                <td><strong v-if="name === 'micro'">Mikro</strong><EventType v-else :name="name"/></td>
                <td>{{ values.tp }}</td><td>{{ values.fp }}</td><td>{{ values.fn }}</td>
                <td>{{ percent(values.precision) }}</td><td>{{ percent(values.recall) }}</td><td><strong>{{ percent(values.f1) }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="report.before_nms" class="hint border-top p-3 px-sm-4">{{ report.method.description }}</p>
      </section>
      <section v-if="report.before_nms" class="panel">
        <div class="panel-head"><h2><ScanLine/>Pengaruh Penyaringan Duplikat</h2></div>
        <div class="panel-body">
          <p>Jika dua kotak sejenis saling tumpang tindih di atas IoU {{ percent(report.method.nms_iou) }}, model mempertahankan kotak dengan keyakinan lebih tinggi. Kotak api dan asap tetap terpisah.</p>
          <div class="comparison">
            <div v-for="(label, key) in {fp: 'Prediksi salah', fn: 'Objek terlewat', f1: 'F1 makro'}" :key="key">
              <div class="hint">{{ label }} · sebelum → sesudah</div>
              <strong>{{ key === 'f1' ? percent(report.before_nms.macro.f1) : report.before_nms.micro[key] }} → {{ key === 'f1' ? percent(report.macro.f1) : report.micro[key] }}</strong>
            </div>
          </div>
        </div>
      </section>
      <section class="dashboard-grid">
        <div class="panel">
          <div class="panel-head"><h2>Matriks Kesalahan</h2></div>
          <div class="table-responsive">
            <table class="data-table">
              <thead><tr><th>Label asli</th><th>Prediksi api</th><th>Prediksi asap</th><th>Terlewat</th></tr></thead>
              <tbody>
                <tr v-for="(row, i) in report.confusion_matrix.matrix" :key="i">
                  <td>{{ classes[report.confusion_matrix.rows[i]] || 'Latar' }}</td>
                  <td v-for="(value, j) in row" :key="j" :class="{ 'text-success fw-bold': i === j }">{{ value }}</td>
                  <td>{{ report.confusion_matrix.false_negative[report.confusion_matrix.rows[i]] ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="hint px-4 py-3 border-top">Baris menunjukkan anotasi asli. Latar berarti model menandai area yang tidak cocok dengan objek berlabel.</p>
        </div>
        <div class="panel panel-body">
          <h2 class="mb-3">Metode Pengujian</h2>
          <div class="hint">
            <p>{{ report.validation.images }} gambar validasi · {{ report.dataset.images }} gambar uji</p>
            <p>Label asli · {{ report.dataset.ground_truth_boxes.fire }} api dan {{ report.dataset.ground_truth_boxes.smoke }} asap</p>
            <p>{{ report.method.confidence_source }}</p>
            <p>{{ report.method.matching }}</p>
            <p>{{ report.evaluator.library }} {{ report.evaluator.version }} · {{ timestamp(report.generated_at) }}</p>
          </div>
        </div>
      </section>
    </template>
    <template v-else>
      <div class="row g-3">
        <div class="col-lg-6">
          <div class="panel h-100">
            <div class="panel-head"><h2>mAP per Ukuran Objek</h2></div>
            <div class="table-responsive"><table class="data-table">
              <thead><tr><th>Ukuran</th><th>mAP@50</th><th>mAP@75</th><th>mAP@50–95</th></tr></thead>
              <tbody><tr v-for="(title, size) in {small:'Kecil',medium:'Sedang',large:'Besar'}" :key="size">
                <td>{{ title }}</td><td v-for="key in ['map50', 'map75', 'map50_95']" :key="key">{{ percent(report.size_breakdown[size][key]) }}</td>
              </tr></tbody>
            </table></div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="panel h-100">
            <div class="panel-head"><h2>AP per Kelas</h2></div>
            <div class="table-responsive"><table class="data-table">
              <thead><tr><th>Kelas</th><th>AP@50</th><th>Precision</th><th>Recall</th></tr></thead>
              <tbody><tr v-for="(values, name) in report.per_class" :key="name">
                <td><EventType :name="name"/></td><td>{{ percent(values.ap50) }}</td><td>{{ percent(values.precision) }}</td><td>{{ percent(values.recall) }}</td>
              </tr></tbody>
            </table></div>
            <p class="hint px-4 py-3">Tanda — berarti metrik per kelas tidak dilaporkan.</p>
          </div>
        </div>
      </div>
      <section class="panel">
        <div class="panel-head"><h2><Images/>Grafik Roboflow</h2></div>
        <div class="panel-body row g-3">
          <div v-for="(label, key) in artifacts" :key="key" class="col-lg-6">
            <h3 class="mb-2">{{ label }}</h3>
            <a v-if="report.artifacts[key]" :href="artifactUrl(report.artifacts[key])" target="_blank" rel="noopener"><img loading="lazy" class="img-fluid rounded border" :src="artifactUrl(report.artifacts[key])" :alt="label"/></a>
            <p v-else class="hint">Grafik belum tersedia.</p>
          </div>
        </div>
      </section>
    </template>
    <details class="panel panel-body">
      <summary><BookOpen :size="18" class="me-2"/>Cara membaca hasil</summary>
      <p>Precision = TP / (TP + FP). Recall = TP / (TP + FN). F1 = 2 × precision × recall / (precision + recall). TP adalah deteksi benar, FP prediksi salah, dan FN objek terlewat.</p>
      <p>Rata-rata makro memberi bobot yang sama untuk api dan asap. Rata-rata mikro menggabungkan hitungan kedua kelas sebelum menghitung skor.</p>
      <p>IoU mengukur luas irisan dua kotak dibagi luas gabungannya. Pengujian lokal memasangkan prediksi dengan satu label sekelas pada IoU minimal 50%. Ambang keyakinan yang lebih tinggi dapat mengurangi deteksi salah sekaligus melewatkan objek.</p>
      <p>Roboflow melaporkan metrik agregat dan mAP pada beberapa ambang IoU. Evaluasi lokal memakai satu ambang IoU. Bandingkan perubahan pada model, metode, dan dataset yang sama.</p>
    </details>
  </div>
</template>

<style scoped>
.sources { display: flex; flex-wrap: wrap; gap: 8px; }
.sources button { font-size: 13px; }
.score-grid, .comparison { display: grid; gap: 24px; grid-template-columns: repeat(auto-fit,minmax(176px,1fr)); }
.score-grid strong { display: block; margin: 8px 0 14px; font-size: 29px; letter-spacing: -1px; }
.score-grid h3 { color: var(--muted); }
.comparison { margin-top: 18px; }
.comparison strong { font-size: 17px; }
.table-responsive { border-radius: 0 0 17px 17px; }
.data-table { white-space: nowrap; }
summary { font-weight: 700; }
details p, .hint p + p { margin-top: 10px; }
@media(max-width: 540px) {
  .sources .btn { padding: 8px; font-size: 11px; }
  .score-grid { gap: 16px; }
  .score-grid strong { margin: 0; font-size: 20px; }
  .score-grid h3 { float: right; font-size: 13px; }
  .track { margin-top: 5px; }
}
</style>
