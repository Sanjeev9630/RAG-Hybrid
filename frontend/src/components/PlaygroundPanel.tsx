import { useEffect, useState } from 'react'
import { listPresets } from '../api'
import type { DebugInfo, PresetInfo, RagConfig, SourceChunk } from '../types'

type Props = {
  config: RagConfig
  onChange: (next: RagConfig) => void
  lastDebug: DebugInfo | null
  lastSources: SourceChunk[]
  comparePresetA: string
  comparePresetB: string
  onComparePresetA: (id: string) => void
  onComparePresetB: (id: string) => void
  onRunCompare: () => void
  compareBusy: boolean
}

export function PlaygroundPanel({
  config,
  onChange,
  lastDebug,
  lastSources,
  comparePresetA,
  comparePresetB,
  onComparePresetA,
  onComparePresetB,
  onRunCompare,
  compareBusy,
}: Props) {
  const [presets, setPresets] = useState<PresetInfo[]>([])
  const [activePreset, setActivePreset] = useState('balanced')

  useEffect(() => {
    void listPresets()
      .then((items) => {
        setPresets(items)
      })
      .catch(() => setPresets([]))
  }, [])

  function patch<K extends keyof RagConfig>(key: K, value: RagConfig[K]) {
    setActivePreset('custom')
    onChange({ ...config, [key]: value })
  }

  function applyPreset(presetId: string) {
    const preset = presets.find((p) => p.id === presetId)
    if (!preset) return
    setActivePreset(presetId)
    onChange(preset.config)
  }

  return (
    <aside className="panel panel-right">
      <div className="section-head">
        <h2>Playground</h2>
      </div>

      <label className="field">
        <span>Preset</span>
        <select
          value={activePreset}
          onChange={(e) => {
            if (e.target.value === 'custom') {
              setActivePreset('custom')
              return
            }
            applyPreset(e.target.value)
          }}
        >
          <option value="custom">Custom</option>
          {presets.map((preset) => (
            <option key={preset.id} value={preset.id}>
              {preset.name}
            </option>
          ))}
        </select>
      </label>
      {activePreset !== 'custom' && (
        <p className="muted preset-desc">
          {presets.find((p) => p.id === activePreset)?.description}
        </p>
      )}

      <label className="field">
        <span>Model</span>
        <select value={config.model} onChange={(e) => patch('model', e.target.value)}>
          <option value="gpt-4o-mini">gpt-4o-mini</option>
          <option value="gpt-4o">gpt-4o</option>
          <option value="gpt-4.1-mini">gpt-4.1-mini</option>
        </select>
      </label>

      <label className="field">
        <span>Top-k retrieval ({config.top_k})</span>
        <input
          type="range"
          min={1}
          max={30}
          value={config.top_k}
          onChange={(e) => patch('top_k', Number(e.target.value))}
        />
      </label>

      <label className="field">
        <span>Final context chunks ({config.final_k})</span>
        <input
          type="range"
          min={1}
          max={12}
          value={config.final_k}
          onChange={(e) => patch('final_k', Number(e.target.value))}
        />
      </label>

      <label className="field">
        <span>Temperature ({config.temperature.toFixed(1)})</span>
        <input
          type="range"
          min={0}
          max={1.5}
          step={0.1}
          value={config.temperature}
          onChange={(e) => patch('temperature', Number(e.target.value))}
        />
      </label>

      <label className="field">
        <span>BM25 fusion weight ({config.keyword_boost.toFixed(2)})</span>
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={config.keyword_boost}
          onChange={(e) => patch('keyword_boost', Number(e.target.value))}
          disabled={!config.use_hybrid}
        />
      </label>

      <div className="toggles">
        <label className="toggle">
          <input
            type="checkbox"
            checked={config.use_hybrid}
            onChange={(e) => patch('use_hybrid', e.target.checked)}
          />
          <span>Hybrid BM25 + vector (RRF)</span>
        </label>
        <label className="toggle">
          <input
            type="checkbox"
            checked={config.use_rerank}
            onChange={(e) => patch('use_rerank', e.target.checked)}
          />
          <span>Rerank (CrossEncoder)</span>
        </label>
        <label className="toggle">
          <input
            type="checkbox"
            checked={config.use_cache}
            onChange={(e) => patch('use_cache', e.target.checked)}
          />
          <span>Redis cache</span>
        </label>
      </div>

      <div className="section-head tight">
        <h2>A/B compare</h2>
      </div>
      <p className="muted">Uses the latest question from chat, or type one after clicking Compare.</p>

      <label className="field">
        <span>Config A</span>
        <select value={comparePresetA} onChange={(e) => onComparePresetA(e.target.value)}>
          <option value="__current">Current knobs</option>
          {presets.map((preset) => (
            <option key={`a-${preset.id}`} value={preset.id}>
              {preset.name}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>Config B</span>
        <select value={comparePresetB} onChange={(e) => onComparePresetB(e.target.value)}>
          <option value="__current">Current knobs</option>
          {presets.map((preset) => (
            <option key={`b-${preset.id}`} value={preset.id}>
              {preset.name}
            </option>
          ))}
        </select>
      </label>

      <button
        type="button"
        className="compare-btn"
        onClick={onRunCompare}
        disabled={compareBusy}
      >
        {compareBusy ? 'Comparing…' : 'Run A/B compare'}
      </button>

      <div className="section-head tight">
        <h2>Last retrieval</h2>
      </div>

      {!lastDebug && <p className="muted">Run a query to inspect retrieval.</p>}

      {lastDebug && (
        <div className="debug-card">
          <div className="debug-grid">
            <div>
              <span className="muted">Mode</span>
              <strong>{lastDebug.retrieval_mode || 'vector'}</strong>
            </div>
            <div>
              <span className="muted">Cache</span>
              <strong>{lastDebug.cache_hit ? 'HIT' : 'MISS'}</strong>
            </div>
            <div>
              <span className="muted">Used</span>
              <strong>
                {lastDebug.used_count}/{lastDebug.retrieved_count}
              </strong>
            </div>
            <div>
              <span className="muted">Total</span>
              <strong>{lastDebug.timings_ms.total ?? '—'} ms</strong>
            </div>
          </div>

          <div className="timing-list">
            {Object.entries(lastDebug.timings_ms).map(([key, value]) => (
              <p key={key}>
                <span>{key}</span>
                <span>{value} ms</span>
              </p>
            ))}
          </div>
        </div>
      )}

      <div className="retrieved-list">
        {lastSources.map((source, idx) => (
          <details key={`dbg-${idx}`} className="retrieved-item">
            <summary>
              #{idx + 1} {source.source || 'chunk'}
              {source.score != null ? ` · fused ${source.score.toFixed(3)}` : ''}
              {source.vector_score != null ? ` · v ${source.vector_score.toFixed(3)}` : ''}
              {source.bm25_score != null ? ` · bm25 ${source.bm25_score.toFixed(2)}` : ''}
            </summary>
            <pre>{source.text}</pre>
          </details>
        ))}
      </div>
    </aside>
  )
}
