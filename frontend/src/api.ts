import type {
  CompareResponse,
  DocumentInfo,
  PresetInfo,
  QueryResponse,
  RagConfig,
} from './types'

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function readError(res: Response): Promise<string> {
  try {
    const data = await res.json()
    return data.detail || data.error || JSON.stringify(data)
  } catch {
    return res.statusText || 'Request failed'
  }
}

export async function healthCheck(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/health`)
    return res.ok
  } catch {
    return false
  }
}

export async function listDocuments(tenantId: string): Promise<DocumentInfo[]> {
  const res = await fetch(
    `${API_BASE}/documents?tenant_id=${encodeURIComponent(tenantId)}`,
  )
  if (!res.ok) throw new Error(await readError(res))
  const data = await res.json()
  return data.documents || []
}

export async function deleteDocument(
  tenantId: string,
  filename: string,
): Promise<void> {
  const url = new URL(`${API_BASE}/documents`)
  url.searchParams.set('tenant_id', tenantId)
  url.searchParams.set('filename', filename)
  const res = await fetch(url, { method: 'DELETE' })
  if (!res.ok) throw new Error(await readError(res))
}

export async function ingestDocument(params: {
  file: File
  tenantId: string
  chunkSize: number
  chunkOverlap: number
}): Promise<{ chunks: number; filename: string }> {
  const form = new FormData()
  form.append('file', params.file)
  form.append('tenant_id', params.tenantId)
  form.append('chunk_size', String(params.chunkSize))
  form.append('chunk_overlap', String(params.chunkOverlap))

  const res = await fetch(`${API_BASE}/ingest`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

export async function listPresets(): Promise<PresetInfo[]> {
  const res = await fetch(`${API_BASE}/presets`)
  if (!res.ok) throw new Error(await readError(res))
  const data = await res.json()
  return data.presets || []
}

export async function compareConfigs(params: {
  query: string
  tenantId: string
  configA: RagConfig
  configB: RagConfig
  labelA?: string
  labelB?: string
}): Promise<CompareResponse> {
  const res = await fetch(`${API_BASE}/compare`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query: params.query,
      tenant_id: params.tenantId,
      config_a: params.configA,
      config_b: params.configB,
      label_a: params.labelA || 'A',
      label_b: params.labelB || 'B',
    }),
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

export async function queryDocs(params: {
  query: string
  tenantId: string
  config: RagConfig
}): Promise<QueryResponse> {
  const res = await fetch(`${API_BASE}/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query: params.query,
      tenant_id: params.tenantId,
      config: params.config,
    }),
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

const META_MARKER = '[[DOC_AI_META]]'

export async function queryDocsStream(params: {
  query: string
  tenantId: string
  config: RagConfig
  onToken: (token: string) => void
}): Promise<QueryResponse> {
  const res = await fetch(`${API_BASE}/query-stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query: params.query,
      tenant_id: params.tenantId,
      config: params.config,
    }),
  })

  if (!res.ok) throw new Error(await readError(res))
  if (!res.body) throw new Error('No response body')

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let answer = ''
  let meta: Partial<QueryResponse> | null = null

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const markerIndex = buffer.indexOf(META_MARKER)
    if (markerIndex >= 0) {
      const before = buffer.slice(0, markerIndex)
      if (before) {
        answer += before
        params.onToken(before)
      }
      const metaRaw = buffer.slice(markerIndex + META_MARKER.length)
      try {
        meta = JSON.parse(metaRaw)
      } catch {
        // wait for more if incomplete — usually arrives in one chunk
        buffer = buffer.slice(markerIndex)
        continue
      }
      buffer = ''
      break
    }

    // Stream safely: keep a small tail in case marker is split across chunks
    if (buffer.length > META_MARKER.length) {
      const emit = buffer.slice(0, buffer.length - META_MARKER.length)
      answer += emit
      params.onToken(emit)
      buffer = buffer.slice(buffer.length - META_MARKER.length)
    }
  }

  if (buffer && !meta) {
    const markerIndex = buffer.indexOf(META_MARKER)
    if (markerIndex >= 0) {
      const before = buffer.slice(0, markerIndex)
      if (before) {
        answer += before
        params.onToken(before)
      }
      meta = JSON.parse(buffer.slice(markerIndex + META_MARKER.length))
    } else {
      answer += buffer
      params.onToken(buffer)
    }
  }

  return {
    answer: answer.trimEnd(),
    sources: meta?.sources || [],
    debug: meta?.debug || {
      cache_hit: false,
      timings_ms: {},
      config: params.config,
      retrieved_count: 0,
      used_count: 0,
    },
  }
}
