import { apiFetch } from './client'

export type Dataset = {
  id: number
  filename: string
  status: 'uploaded' | 'ready'
  row_count: number
  created_at: string
}

export type Summary = {
  rows_read: number
  rows_imported: number
  removed: { empty: number; total_row: number; duplicate: number; bad_date: number; bad_amount: number }
  duplicates_kept: number
  negative_amounts: number
}

export type DatasetDetail = Dataset & {
  columns: string[]
  preview: Record<string, string>[]
  suggested_mapping: Record<string, string>
  mapping: Record<string, string> | null
  date_order: 'dmy' | 'mdy'
  summary: Summary | null
  unavailable: Record<string, string>
}

export const listDatasets = () => apiFetch<Dataset[]>('/api/datasets')

export const getDataset = (id: number) => apiFetch<DatasetDetail>(`/api/datasets/${id}`)

export function uploadDataset(file: File) {
  const body = new FormData()
  body.append('file', file)
  return apiFetch<DatasetDetail>('/api/datasets', { method: 'POST', body })
}

export const setMapping = (id: number, mapping: Record<string, string>, dateOrder: string) =>
  apiFetch<DatasetDetail>(`/api/datasets/${id}/mapping`, {
    method: 'POST',
    body: JSON.stringify({ mapping, date_order: dateOrder }),
  })

export type Kpis = {
  revenue: number
  returns: number
  rows: number
  orders: number | null
  average_order_value: number | null
  customers: number | null
  date_from: string
  date_to: string
}

export type ChartData = {
  id: string
  title: string
  note: string | null
  figure: { data: object[]; layout: object }
  table: { label: string; value: number }[]
}

export const getKpis = (id: number) => apiFetch<Kpis>(`/api/datasets/${id}/dashboard`)

export const getCharts = (id: number) => apiFetch<ChartData[]>(`/api/datasets/${id}/charts`)

export type Report = {
  summary: string[]
  charts: ChartData[]
  tables: { title: string; columns: string[]; rows: string[][] }[]
}

export type Analysis = { id: number; type: string; created_at: string; report: Report }

export const getAnalysis = (id: number, kind: string) =>
  apiFetch<Analysis | null>(`/api/datasets/${id}/analyses/${kind}`)

export const runAnalysis = (id: number, kind: string) =>
  apiFetch<Analysis>(`/api/datasets/${id}/analyses/${kind}`, { method: 'POST' })

export type ChatMessage = {
  id: number
  question: string
  sql: string | null
  explanation: string
  columns: string[]
  rows: string[][]
  truncated: boolean
}

export const getChat = (id: number) => apiFetch<ChatMessage[]>(`/api/datasets/${id}/chat`)

export const askQuestion = (id: number, question: string) =>
  apiFetch<ChatMessage>(`/api/datasets/${id}/chat`, { method: 'POST', body: JSON.stringify({ question }) })
