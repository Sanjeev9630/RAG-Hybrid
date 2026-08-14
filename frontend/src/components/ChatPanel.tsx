import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { ChatMessage, CompareResponse } from '../types'

type Props = {
  messages: ChatMessage[]
  busy: boolean
  onSend: (text: string) => void
}

function CompareCard({ compare }: { compare: CompareResponse }) {
  const { comparison, a, b, label_a, label_b } = compare
  return (
    <div className="compare-result">
      <div className="compare-stats">
        <span>overlap {(comparison.source_overlap * 100).toFixed(0)}%</span>
        <span>shared {comparison.shared_sources}</span>
        <span>Δ time {comparison.timing_delta_ms ?? '—'} ms</span>
        <span>{comparison.answers_identical ? 'same answer' : 'different answers'}</span>
      </div>
      <div className="compare-grid">
        <div className="compare-col">
          <h3>{label_a}</h3>
          <p className="msg-meta">
            {a.debug.retrieval_mode || 'vector'} · {a.debug.timings_ms.total ?? '—'} ms ·{' '}
            {a.debug.used_count}/{a.debug.retrieved_count} chunks
          </p>
          <div className="bubble-body">{a.answer}</div>
        </div>
        <div className="compare-col">
          <h3>{label_b}</h3>
          <p className="msg-meta">
            {b.debug.retrieval_mode || 'vector'} · {b.debug.timings_ms.total ?? '—'} ms ·{' '}
            {b.debug.used_count}/{b.debug.retrieved_count} chunks
          </p>
          <div className="bubble-body">{b.answer}</div>
        </div>
      </div>
    </div>
  )
}

export function ChatPanel({ messages, busy, onSend }: Props) {
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  function submit(e: FormEvent) {
    e.preventDefault()
    const text = input.trim()
    if (!text || busy) return
    setInput('')
    onSend(text)
  }

  return (
    <section className="panel panel-center">
      <header className="chat-header">
        <div>
          <h1>Ask your documents</h1>
          <p>Answers are grounded in retrieved chunks. Tune retrieval on the right.</p>
        </div>
      </header>

      <div className="chat-thread">
        {messages.length === 0 && (
          <div className="empty-chat">
            <p>Upload a document, then ask something specific.</p>
            <p className="muted">Try presets or A/B compare on the right.</p>
          </div>
        )}

        {messages.map((msg) => (
          <article key={msg.id} className={`bubble ${msg.role}`}>
            <p className="bubble-role">
              {msg.role === 'user' ? 'You' : msg.role === 'compare' ? 'A/B Compare' : 'DocAI'}
            </p>

            {msg.role === 'compare' && msg.compare ? (
              <CompareCard compare={msg.compare} />
            ) : (
              <div className="bubble-body">{msg.content || (msg.pending ? 'Thinking…' : '')}</div>
            )}

            {msg.sources && msg.sources.length > 0 && (
              <div className="citations">
                <p className="citations-label">Sources</p>
                {msg.sources.map((source, idx) => (
                  <details key={`${msg.id}-src-${idx}`} className="citation">
                    <summary>
                      {(source.source || 'chunk') +
                        (source.score != null ? ` · ${source.score.toFixed(3)}` : '')}
                    </summary>
                    <pre>{source.text}</pre>
                  </details>
                ))}
              </div>
            )}

            {msg.debug && msg.role === 'assistant' && (
              <p className="msg-meta">
                {msg.debug.retrieval_mode || 'vector'} ·{' '}
                {msg.debug.cache_hit ? 'cache hit' : 'fresh'} ·{' '}
                {msg.debug.used_count}/{msg.debug.retrieved_count} chunks ·{' '}
                {msg.debug.timings_ms.total ?? '—'} ms
              </p>
            )}
          </article>
        ))}
        <div ref={bottomRef} />
      </div>

      <form className="composer" onSubmit={submit}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a question about your uploaded docs…"
          rows={2}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              submit(e)
            }
          }}
        />
        <button type="submit" disabled={busy || !input.trim()}>
          {busy ? 'Running…' : 'Ask'}
        </button>
      </form>
    </section>
  )
}
