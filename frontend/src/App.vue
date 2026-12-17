<script setup>
import { onBeforeUnmount, onMounted, provide, reactive, ref, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { ChartNoAxesColumn, History, LayoutDashboard, Menu, RefreshCw, Settings, Video, X, ShieldCheck } from '@lucide/vue'
import { getHealth } from './services/api'
import mark from './assets/mark.svg'

const route = useRoute()
const nav = [
  ['/', 'Dashboard', LayoutDashboard],
  ['/live', 'Deteksi Live', Video],
  ['/riwayat', 'Riwayat', History],
  ['/evaluasi', 'Evaluasi', ChartNoAxesColumn],
  ['/pengaturan', 'Pengaturan', Settings],
]
const open = ref(false)
const checking = ref(false)
const system = reactive({ online: null, ready: false, refresh: 0 })
provide('system', system)
let timer

async function check(manual = false) {
  if (checking.value) return
  checking.value = true
  const { online, data } = await getHealth()
  const recovered = online && system.online === false
  if (manual || recovered || (online && system.online && route.name === 'dashboard')) system.refresh++
  system.online = online
  system.ready = data?.model_loaded === true
  checking.value = false
}

watchEffect(() => {
  const title = route.name === 'live' && route.query.mode === 'gambar' ? 'Uji Gambar' : route.meta.title
  document.title = title + ' · ForestWatch'
  open.value = false
})
onMounted(() => {
  check()
  timer = setInterval(() => { if (!document.hidden) check() }, 30000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <a href="#main" class="visually-hidden-focusable">Ke konten utama</a>
  <header class="site-header" @keydown.esc="open = false">
    <div class="wrap topbar">
      <RouterLink to="/" class="brand" @click="open = false"><img :src="mark" alt="" width="39" height="39">Forest<span>Watch</span></RouterLink>
      <nav id="navigation" :class="{ open }" aria-label="Menu utama">
        <RouterLink v-for="[to, label, icon] in nav" :key="to" :to="to" @click="open = false">
          <component :is="icon" :size="18" />{{ label }}
        </RouterLink>
      </nav>
      <div class="tools">
        <RouterLink to="/pengaturan" class="status" :class="system.online === null ? 'neutral' : !system.online ? 'offline' : !system.ready ? 'unreviewed' : 'confirmed'" title="Lihat status sistem">
          {{ system.online === null ? 'Memeriksa' : !system.online ? 'Server offline' : system.ready ? 'Sistem Online' : 'Model belum siap' }}
        </RouterLink>
        <button class="icon-button" aria-label="Periksa ulang status sistem" title="Periksa ulang status sistem" :disabled="checking" @click="check(true)">
          <RefreshCw :class="{ spinning: checking }" :size="17"/>
        </button>
        <button class="icon-button menu-button" aria-controls="navigation" :aria-expanded="open" aria-label="Menu" @click="open = !open">
          <component :is="open ? X : Menu" :size="20"/>
        </button>
      </div>
    </div>
  </header>
  <main id="main" class="wrap" @click="open = false">
    <RouterView />
  </main>
  <footer class="wrap">
    <ShieldCheck :size="17" /> Prototipe akademik. Verifikasi hasil secara langsung. Tanpa deteksi, area belum tentu aman.
  </footer>
</template>
