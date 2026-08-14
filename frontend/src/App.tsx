import { useCallback, useEffect, useState } from 'react'
import {
  compareConfigs,
  deleteDocument,
  ingestDocument,
  listDocuments,
  listPresets,
  queryDocsStream,
} from './api'
import { ChatPanel } from './components/ChatPanel'
import { DocumentsPanel } from './components/DocumentsPanel'
import { PlaygroundPanel } from './components/PlaygroundPanel'
import {
  defaultConfig,
  type ChatMessage,
  type DebugInfo,
  type DocumentInfo,
  type PresetInfo,
  type RagConfig,
  type SourceChunk,
} from './types'

function uid() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

export default function App() {
  const [tenantId, setTenantId] = useState('playground-demo')
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [docsLoading, setDocsLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [chunkSize, setChunkSize] = useState(500)
  const [chunkOverlap, setChunkOverlap] = useState(50)
  const [config, setConfig] = useState<RagConfig>(defaultConfig)
  const [presets, setPresets] = useState<PresetInfo[]>([])
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [busy, setBusy] = useState(false)
  const [compareBusy, setCompareBusy] = useState(false)
  const [lastDebug, setLastDebug] = useState<DebugInfo | null>(null)
  const [lastSources, setLastSources] = useState<SourceChunk[]>([])
  const [comparePresetA, setComparePresetA] = useState('vector_only')
  const [comparePresetB, setComparePresetB] = useState('precise')
  const [error, setError] = useState<string | null>(null)

  const refreshDocs = useCallback(async () => {
    if (!tenantId.trim()) return
    setDocsLoading(true)
    setError(null)
    try {
      const docs = await listDocuments(tenantId.trim())
      setDocuments(docs)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load documents')
    } finally {
      setDocsLoading(false)
    }
  }, [tenantId])

  useEffect(() => {
    void listPresets()
      .then(setPresets)
      .catch(() => setPresets([]))
  }, [])

  useEffect(() => {
    const handle = window.setTimeout(() => {
      void refreshDocs()
    }, 300)
    return () => window.clearTimeout(handle)
  }, [refreshDocs])

  function resolveCompareConfig(presetId: string): { label: string; config: RagConfig } {
    if (presetId === '__current') {
      return { label: 'Current', config }
    }
    const preset = presets.find((p) => p.id === presetId)
    if (preset) {
      return { label: preset.name, config: preset.config }
    }
    return { label: presetId, config }
  }

  async function handleUpload(file: File) {
    setUploading(true)
    setError(null)
    try {
      await ingestDocument({
        file,
        tenantId: tenantId.trim(),
        chunkSize,
        chunkOverlap,
      })
      await refreshDocs()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  async function handleDelete(filename: string) {
    setError(null)
    try {
      await deleteDocument(tenantId.trim(), filename)
      await refreshDocs()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
    }
  }

  async function handleSend(text: string) {
    const userMsg: ChatMessage = { id: uid(), role: 'user', content: text }
    const assistantId = uid()
    setMessages((prev) => [
      ...prev,
      userMsg,
      { id: assistantId, role: 'assistant', content: '', pending: true },
    ])
    setBusy(true)
    setError(null)

    try {
      const result = await queryDocsStream({
        query: text,
        tenantId: tenantId.trim(),
        config,
        onToken: (token) => {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId
                ? { ...msg, content: msg.content + token, pending: true }
                : msg,
            ),
          )
        },
      })

      setLastDebug(result.debug)
      setLastSources(result.sources)
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantId
            ? {
                ...msg,
                content: result.answer || msg.content,
                sources: result.sources,
                debug: result.debug,
                pending: false,
              }
            : msg,
        ),
      )
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Query failed'
      setError(message)
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantId
            ? { ...msg, content: `Error: ${message}`, pending: false }
            : msg,
        ),
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleCompare() {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user')
    const query = lastUser?.content?.trim()
    if (!query) {
      setError('Ask a question in chat first, then run A/B compare.')
      return
    }

    const sideA = resolveCompareConfig(comparePresetA)
    const sideB = resolveCompareConfig(comparePresetB)
    const compareId = uid()

    setCompareBusy(true)
    setBusy(true)
    setError(null)
    setMessages((prev) => [
      ...prev,
      {
        id: compareId,
        role: 'compare',
        content: `Comparing ${sideA.label} vs ${sideB.label}…`,
        pending: true,
      },
    ])

    try {
      const result = await compareConfigs({
        query,
        tenantId: tenantId.trim(),
        configA: sideA.config,
        configB: sideB.config,
        labelA: sideA.label,
        labelB: sideB.label,
      })

      setLastDebug(result.a.debug)
      setLastSources(result.a.sources)
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === compareId
            ? {
                ...msg,
                content: `${sideA.label} vs ${sideB.label}`,
                compare: result,
                pending: false,
              }
            : msg,
        ),
      )
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Compare failed'
      setError(message)
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === compareId
            ? { ...msg, content: `Error: ${message}`, pending: false }
            : msg,
        ),
      )
    } finally {
      setCompareBusy(false)
      setBusy(false)
    }
  }

  return (
    <div className="app-shell">
      {error && (
        <div className="toast" role="alert">
          <span>{error}</span>
          <button type="button" onClick={() => setError(null)}>
            Dismiss
          </button>
        </div>
      )}

      <DocumentsPanel
        tenantId={tenantId}
        onTenantChange={setTenantId}
        documents={documents}
        loading={docsLoading}
        uploading={uploading}
        chunkSize={chunkSize}
        chunkOverlap={chunkOverlap}
        onChunkSizeChange={setChunkSize}
        onChunkOverlapChange={setChunkOverlap}
        onUpload={handleUpload}
        onDelete={handleDelete}
        onRefresh={() => void refreshDocs()}
      />

      <ChatPanel
        messages={messages}
        busy={busy}
        onSend={(text) => void handleSend(text)}
      />

      <PlaygroundPanel
        config={config}
        onChange={setConfig}
        lastDebug={lastDebug}
        lastSources={lastSources}
        comparePresetA={comparePresetA}
        comparePresetB={comparePresetB}
        onComparePresetA={setComparePresetA}
        onComparePresetB={setComparePresetB}
        onRunCompare={() => void handleCompare()}
        compareBusy={compareBusy}
      />
    </div>
  )
}
