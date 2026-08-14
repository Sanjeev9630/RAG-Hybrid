import { useRef, useState } from 'react'
import type { DocumentInfo } from '../types'

type Props = {
  tenantId: string
  onTenantChange: (value: string) => void
  documents: DocumentInfo[]
  loading: boolean
  uploading: boolean
  chunkSize: number
  chunkOverlap: number
  onChunkSizeChange: (value: number) => void
  onChunkOverlapChange: (value: number) => void
  onUpload: (file: File) => Promise<void>
  onDelete: (filename: string) => Promise<void>
  onRefresh: () => void
}

export function DocumentsPanel({
  tenantId,
  onTenantChange,
  documents,
  loading,
  uploading,
  chunkSize,
  chunkOverlap,
  onChunkSizeChange,
  onChunkOverlapChange,
  onUpload,
  onDelete,
  onRefresh,
}: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragOver, setDragOver] = useState(false)

  async function handleFiles(files: FileList | null) {
    if (!files?.length) return
    await onUpload(files[0])
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <aside className="panel panel-left">
      <div className="brand-block">
        <p className="brand">DocAI</p>
        <p className="brand-sub">RAG Playground</p>
      </div>

      <label className="field">
        <span>Workspace / tenant</span>
        <input
          value={tenantId}
          onChange={(e) => onTenantChange(e.target.value)}
          placeholder="playground-demo"
        />
      </label>

      <div
        className={`dropzone ${dragOver ? 'active' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          void handleFiles(e.dataTransfer.files)
        }}
        onClick={() => inputRef.current?.click()}
      >
        <strong>{uploading ? 'Uploading…' : 'Drop PDF / TXT / MD'}</strong>
        <span>or click to browse</span>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown"
          hidden
          onChange={(e) => void handleFiles(e.target.files)}
        />
      </div>

      <div className="field-row">
        <label className="field">
          <span>Chunk size</span>
          <input
            type="number"
            min={100}
            max={4000}
            value={chunkSize}
            onChange={(e) => onChunkSizeChange(Number(e.target.value))}
          />
        </label>
        <label className="field">
          <span>Overlap</span>
          <input
            type="number"
            min={0}
            max={1000}
            value={chunkOverlap}
            onChange={(e) => onChunkOverlapChange(Number(e.target.value))}
          />
        </label>
      </div>

      <div className="section-head">
        <h2>Documents</h2>
        <button type="button" className="ghost-btn" onClick={onRefresh} disabled={loading}>
          Refresh
        </button>
      </div>

      <div className="doc-list">
        {loading && <p className="muted">Loading…</p>}
        {!loading && documents.length === 0 && (
          <p className="muted">No documents in this workspace yet.</p>
        )}
        {documents.map((doc) => (
          <div key={doc.filename} className="doc-item">
            <div>
              <p className="doc-name">{doc.filename}</p>
              <p className="muted">{doc.chunks} chunks</p>
            </div>
            <button
              type="button"
              className="ghost-btn danger"
              onClick={() => void onDelete(doc.filename)}
            >
              Delete
            </button>
          </div>
        ))}
      </div>
    </aside>
  )
}
