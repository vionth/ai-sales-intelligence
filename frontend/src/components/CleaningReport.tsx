import type { Summary } from '../api/datasets'

const REASONS = {
  empty: 'empty',
  total_row: 'total line, not a sale',
  duplicate: 'exact duplicate',
  bad_date: 'unreadable date',
  bad_amount: 'unreadable amount',
} as const

const rows = (count: number) => `${count.toLocaleString()} ${count === 1 ? 'row' : 'rows'}`

export function CleaningReport({ summary, unavailable }: { summary: Summary; unavailable: Record<string, string> }) {
  return (
    <section className="report">
      <h2>
        {summary.rows_imported.toLocaleString()} of {rows(summary.rows_read)} imported
      </h2>
      <ul>
        {Object.entries(REASONS).map(([key, reason]) => {
          const count = summary.removed[key as keyof typeof REASONS]
          return count > 0 && <li key={key}>{`${rows(count)} removed: ${reason}`}</li>
        })}
        {summary.duplicates_kept > 0 && (
          <li>{`${rows(summary.duplicates_kept)} look repeated but were kept, because there is no order ID`}</li>
        )}
        {summary.negative_amounts > 0 && (
          <li>{`${rows(summary.negative_amounts)} with a negative amount, counted as returns`}</li>
        )}
      </ul>
      {Object.keys(unavailable).length > 0 && (
        <>
          <h3>Not available for this file</h3>
          <ul>
            {Object.entries(unavailable).map(([module, why]) => (
              <li key={module}>{`${module}: ${why}`}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
