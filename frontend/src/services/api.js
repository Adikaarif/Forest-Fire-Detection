const BASE = import.meta.env?.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1'

async function readJson(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

function errorMessage(body, status) {
  const detail = body?.detail
  if (detail?.message) return detail.message
  if (typeof detail === 'string') return detail
  return `Permintaan gagal (HTTP ${status}).`
}

async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, options).catch((err) => {
    if (err.name === 'AbortError') throw err
    throw new Error('Tidak dapat terhubung ke server lokal. Periksa koneksi lalu coba lagi.')
  })
  const body = await readJson(response)
  if (!response.ok) throw new Error(errorMessage(body, response.status))
  return body
}

export async function getHealth() {
  try {
    const response = await fetch(`${BASE}/health`, { signal: AbortSignal.timeout(6000) })
    const data = await readJson(response)
    return { online: !!data?.backend, data }
  } catch {
    return { online: false, data: null }
  }
}

export const getModel = () => request('/model')
export const getMetrics = () => request('/metrics')
export const getSummary = () => request('/events/summary')

export const artifactUrl = (name) =>
  `${BASE}/metrics/artifact/${encodeURIComponent(name)}`

export function getEvents(params = {}) {
  const query = new URLSearchParams(
    Object.entries(params).filter(([, value]) => value !== '' && value != null),
  ).toString()
  return request(`/events${query ? `?${query}` : ''}`)
}

export function updateEventReview(id, reviewStatus, reviewNote = null) {
  return request(`/events/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ review_status: reviewStatus, review_note: reviewNote }),
  })
}

export const snapshotUrl = (id, kind, download = false) =>
  `${BASE}/events/${id}/snapshot/${kind}${download ? '?download=true' : ''}`

export async function deleteSnapshot(id) {
  return request(`/events/${id}/snapshot`, { method: 'DELETE' })
}

export const exportEventsUrl = (ids) => `${BASE}/events/export?ids=${encodeURIComponent(ids.join(','))}`

export const getSettings = () => request('/settings')

export function updateSettings(payload) {
  return request('/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function detectFrame(blob, threshold, signal, preview = false) {
  const form = new FormData()
  form.append('file', blob, blob.name || 'frame.jpg')
  const query = new URLSearchParams()
  if (threshold != null) query.set('confidence_threshold', threshold)
  if (preview) {
    query.set('source', 'image_test')
    query.set('record', 'false')
  }
  return request(`/detections/frame?${query}`, { method: 'POST', body: form, signal })
}
