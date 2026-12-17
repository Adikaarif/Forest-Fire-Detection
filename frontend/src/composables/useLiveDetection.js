import { onScopeDispose, ref } from 'vue'
import { detectFrame } from '../services/api.js'

export function useLiveDetection(videoRef, options) {
  const detections = ref([])
  const latency = ref(null)
  const fps = ref(0)
  const lastError = ref('')
  const processing = ref(false)
  const canvas = document.createElement('canvas')
  let timer, controller

  function captureBlob() {
    const video = videoRef.value
    const scale = Math.min(1, options.max_frame_width / Math.max(video.videoWidth, video.videoHeight))
    const w = Math.round(video.videoWidth * scale)
    const h = Math.round(video.videoHeight * scale)
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w
      canvas.height = h
    }
    canvas.getContext('2d').drawImage(video, 0, 0, w, h)
    return new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.9))
  }

  function stop() {
    clearTimeout(timer)
    controller?.abort()
    processing.value = false
    lastError.value = ''
    detections.value = []
    latency.value = null
    fps.value = 0
  }

  function start(file = null) {
    stop()
    controller = new AbortController()
    const { signal } = controller
    let since = performance.now()
    let frames = 0

    async function tick() {
      const started = performance.now()
      processing.value = true
      try {
        const blob = file || await captureBlob()
        if (signal.aborted) return
        if (!blob) throw new Error('Gagal membaca gambar kamera.')
        const result = await detectFrame(blob, options.confidence_threshold, signal, !!file)
        if (signal.aborted) return
        detections.value = result.detections
        latency.value = result.inference_ms
        lastError.value = ''
        frames++
        const now = performance.now()
        if (!file && now - since >= 2000) {
          fps.value = (frames * 1000 / (now - since)).toFixed(1)
          frames = 0
          since = now
        }
      } catch (err) {
        if (signal.aborted) return
        lastError.value = err.message
        detections.value = []
        latency.value = null
        fps.value = 0
      }
      processing.value = false
      if (!file) {
        const wait = lastError.value ? 2000 : Math.max(0, options.frame_interval_ms - (performance.now() - started))
        timer = setTimeout(tick, wait)
      }
    }
    tick()
  }

  onScopeDispose(stop)
  return { detections, latency, fps, processing, lastError, start, stop }
}
