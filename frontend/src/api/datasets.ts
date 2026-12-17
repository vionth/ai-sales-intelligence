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
  removed: { empty: number; duplicate: number; bad_date: number; bad_amount: number }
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
