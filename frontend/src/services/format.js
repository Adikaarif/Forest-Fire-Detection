export const classes = { fire: 'Api', smoke: 'Asap' }
export const reviews = { unreviewed: 'Belum ditinjau', confirmed: 'Dikonfirmasi', false_positive: 'Salah deteksi' }

const percentFormat = new Intl.NumberFormat('id-ID', { style: 'percent', maximumFractionDigits: 2 })
export const percent = value => value == null ? '—' : percentFormat.format(value)
export const date = value => new Date(value).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
export const time = value => new Date(value).toLocaleTimeString('id-ID', { hour12: false }).replaceAll('.', ':')
export const timestamp = value => value ? date(value) + ', ' + time(value) : '—'
