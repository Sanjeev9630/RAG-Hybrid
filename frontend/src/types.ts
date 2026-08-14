export type RagConfig = {
  top_k: number
  final_k: number
  use_rerank: boolean
  use_hybrid: boolean
  keyword_boost: number
  model: string
  temperature: number
  use_cache: boolean
}

export type SourceChunk = {
  text: string
  score: number | null
  vector_score?: number | null
  bm25_score?: number | null
  rerank_score: number | null
  source: string | null
  tenant_id: string | null
}

export type DebugInfo = {
  cache_hit: boolean
  timings_ms: Record<string, number>
  config: RagConfig
  retrieved_count: number
  used_count: number
  retrieval_mode?: string
}

export type QueryResponse = {
  answer: string
  sources: SourceChunk[]
  debug: DebugInfo
}

export type DocumentInfo = {
  filename: string
  chunks: number
  tenant_id: string
}

export type PresetInfo = {
  id: string
  name: string
  description: string
  config: RagConfig
}

export type ComparisonStats = {
  source_overlap: number
  shared_sources: number
  unique_to_a: number
  unique_to_b: number
  timing_delta_ms: number | null
  total_compare_ms: number
  answers_identical: boolean
}

export type CompareResponse = {
  query: string
  label_a: string
  label_b: string
  a: QueryResponse
  b: QueryResponse
  comparison: ComparisonStats
}

export type ChatMessage = {
  id: string
  role: 'user' | 'assistant' | 'compare'
  content: string
  sources?: SourceChunk[]
  debug?: DebugInfo
  compare?: CompareResponse
  pending?: boolean
}

export const defaultConfig: RagConfig = {
  top_k: 10,
  final_k: 4,
  use_rerank: false,
  use_hybrid: true,
  keyword_boost: 0.35,
  model: 'gpt-4o-mini',
  temperature: 0.2,
  use_cache: true,
}
