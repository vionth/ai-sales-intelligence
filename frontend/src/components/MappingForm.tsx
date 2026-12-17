import type { FormEvent } from 'react'
import type { DatasetDetail } from '../api/datasets'

const FIELDS = [
  ['order_date', 'Order date'],
  ['amount', 'Amount'],
  ['quantity', 'Quantity'],
  ['unit_price', 'Unit price'],
  ['order_id', 'Order ID'],
  ['customer_id', 'Customer'],
  ['product', 'Product'],
  ['category', 'Category'],
  ['region', 'Region'],
] as const

type Props = {
  dataset: DatasetDetail
  busy: boolean
  onSubmit: (mapping: Record<string, string>, dateOrder: string) => void
}

export function MappingForm({ dataset, busy, onSubmit }: Props) {
  const initial = dataset.mapping ?? dataset.suggested_mapping

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const chosen = FIELDS.map(([field]) => [field, String(data.get(field))]).filter(([, column]) => column)
    onSubmit(Object.fromEntries(chosen), String(data.get('date_order')))
  }

  return (
    <form className="mapping" onSubmit={handleSubmit}>
      <p>Choose which column holds each value. Order date is required, and so is amount (or quantity and unit price).</p>
      <div className="fields">
        {FIELDS.map(([field, label]) => (
          <label key={field}>
            {label}
            <select name={field} defaultValue={initial[field] ?? ''}>
              <option value="">Not in this file</option>
              {dataset.columns.map((column) => (
                <option key={column}>{column}</option>
              ))}
            </select>
          </label>
        ))}
        <label>
          Dates like 05/01/2026 mean
          <select name="date_order" defaultValue={dataset.date_order}>
            <option value="dmy">5 January (day first)</option>
            <option value="mdy">1 May (month first)</option>
          </select>
        </label>
      </div>
      <button type="submit" disabled={busy}>
        Import data
      </button>
    </form>
  )
}
