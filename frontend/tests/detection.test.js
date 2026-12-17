import { test } from 'node:test'
import assert from 'node:assert/strict'
import { setImmediate } from 'node:timers/promises'
import { effectScope } from 'vue'
import { useCamera } from '../src/composables/useCamera.js'
import { useLiveDetection } from '../src/composables/useLiveDetection.js'

test('leaving while permission is pending releases the camera when it opens', async () => {
  let grant
  let stopped = false
  navigator.mediaDevices = { getUserMedia: () => new Promise(resolve => { grant = resolve }) }
  const scope = effectScope()
  const camera = scope.run(useCamera)
  camera.videoRef.value = {}
  const start = camera.start()
  scope.stop()
  grant({ getTracks: () => [{ stop() { stopped = true } }] })
  await start
  assert.equal(stopped, true)
  assert.equal(camera.status.value, 'idle')
  delete navigator.mediaDevices
})

test('a late response cannot replace the next result or restart a stopped camera', async t => {
  const file = new Blob(['frame'], { type: 'image/jpeg' })
  const canvas = { getContext: () => ({ drawImage() {} }), toBlob: done => done(file) }
  globalThis.document = { createElement: () => canvas }
  t.after(() => { delete globalThis.document })
  const requests = []
  t.mock.method(globalThis, 'fetch', (url, { signal }) =>
    new Promise(resolve => requests.push({ url: new URL(url), signal, resolve })))
  const scope = effectScope()
  const live = scope.run(() => useLiveDetection(
    { value: { videoWidth: 720, videoHeight: 1280 } },
    { frame_interval_ms: 500, max_frame_width: 640, confidence_threshold: 0.25 },
  ))
  live.start()
  await setImmediate()
  assert.deepEqual([canvas.width, canvas.height], [360, 640])
  live.start(file)
  const [camera, preview] = requests
  assert.equal(camera.signal.aborted, true)
  assert.equal(preview.url.searchParams.get('record'), 'false')
  assert.equal(preview.url.searchParams.get('source'), 'image_test')
  preview.resolve(Response.json({ detections: [], inference_ms: 50 }))
  await setImmediate()
  camera.resolve(Response.json({ detections: [{ class_name: 'fire' }], inference_ms: 100 }))
  await setImmediate()
  assert.equal(live.latency.value, 50)
  assert.deepEqual(live.detections.value, [])
  scope.stop()
  assert.equal(preview.signal.aborted, true)
  assert.equal(live.latency.value, null)
})
