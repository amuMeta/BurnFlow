const API_BASE = 'http://localhost:8002/api'

async function requestJson(url, options = {}) {
  const response = await fetch(url, options)
  const contentType = response.headers.get('content-type') || ''
  const payload = contentType.includes('application/json') ? await response.json() : null

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.precheck?.issues?.[0] || '请求失败')
  }

  return payload
}

export async function fetchSystemStatus() {
  return requestJson(`${API_BASE}/system-status`)
}

export async function fetchLastGeneration() {
  return requestJson(`${API_BASE}/last-generation`)
}

export async function fetchGenerationLogs(limit = 50) {
  return requestJson(`${API_BASE}/generation-logs?limit=${limit}`)
}

export async function precheckFile(file, customer) {
  const formData = new FormData()
  formData.append('source_file', file)
  formData.append('customer', customer)
  return requestJson(`${API_BASE}/precheck`, {
    method: 'POST',
    body: formData,
  })
}

export async function generateOrders(file, customer) {
  const formData = new FormData()
  formData.append('source_file', file)
  formData.append('customer', customer)
  return requestJson(`${API_BASE}/generate`, {
    method: 'POST',
    body: formData,
  })
}

export async function fetchHistory({ workOrderQuery = '', dateQuery = '' }) {
  const params = new URLSearchParams()
  if (workOrderQuery) params.set('work_order_query', workOrderQuery)
  if (dateQuery) params.set('date_query', dateQuery)
  return requestJson(`${API_BASE}/history?${params.toString()}`)
}

export function buildDownloadUrl(fileName) {
  return `${API_BASE}/download/${encodeURIComponent(fileName)}`
}

export function buildZipUrl(fileNames) {
  const params = new URLSearchParams({ file_names: fileNames.join(',') })
  return `${API_BASE}/download-zip?${params.toString()}`
}
