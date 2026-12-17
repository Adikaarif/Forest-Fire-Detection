import { onScopeDispose, ref } from 'vue'

export function useCamera() {
  const videoRef = ref(null)
  const devices = ref([])
  const deviceId = ref('')
  const status = ref('idle')
  const error = ref('')
  let stream
  let generation = 0

  function stop() {
    generation++
    stream?.getTracks().forEach(track => track.stop())
    stream = null
    if (videoRef.value) videoRef.value.srcObject = null
    status.value = 'idle'
    error.value = ''
  }

  async function start() {
    stop()
    const id = generation
    status.value = 'requesting'
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('Gunakan localhost atau HTTPS untuk mengakses kamera.')
      const video = { width: { ideal: 1280 } }
      if (deviceId.value) video.deviceId = { exact: deviceId.value }
      const media = await navigator.mediaDevices.getUserMedia({ video, audio: false })
      if (id !== generation || !videoRef.value) {
        media.getTracks().forEach(track => track.stop())
        return
      }
      stream = media
      const [track] = media.getVideoTracks()
      track.onended = () => {
        if (id !== generation) return
        stop()
        error.value = 'Koneksi kamera terputus. Sambungkan kamera dan coba lagi.'
        deviceId.value = ''
      }
      videoRef.value.srcObject = media
      await videoRef.value.play()
      if (id !== generation) return
      status.value = 'ready'
      deviceId.value = track.getSettings().deviceId || ''
      const all = await navigator.mediaDevices.enumerateDevices().catch(() => [])
      if (id === generation) devices.value = all.filter(d => d.kind === 'videoinput')
    } catch (err) {
      if (id !== generation) return
      stop()
      deviceId.value = ''
      error.value = ({
        NotAllowedError: 'Izin kamera ditolak. Aktifkan akses kamera di pengaturan situs browser.',
        NotFoundError: 'Kamera tidak ditemukan. Sambungkan kamera lalu coba lagi.',
        NotReadableError: 'Kamera tidak tersedia. Tutup aplikasi lain yang memakai kamera.',
      })[err.name] || err.message
    }
  }

  onScopeDispose(stop)
  return { videoRef, devices, deviceId, status, error, start, stop }
}
