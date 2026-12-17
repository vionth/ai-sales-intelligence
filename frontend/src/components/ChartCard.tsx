import { lazy, Suspense } from 'react'
import type { ChartData } from '../api/datasets'
import { money } from '../format'

// Plotly is large, so it is only downloaded when a chart is shown.
const Chart = lazy(() => import('./Chart'))

export function ChartCard({ chart }: { chart: ChartData }) {
  return (
    <section className="chart">
      <h2>{chart.title}</h2>
      {chart.note && <p>{chart.note}</p>}
      <Suspense fallback={<p>Loading chart…</p>}>
        <Chart figure={chart.figure} />
      </Suspense>
      <details>
        <summary>Show as table</summary>
        <table>
          <tbody>
            {chart.table.map((row) => (
              <tr key={row.label}>
                <th scope="row">{row.label}</th>
                <td>{money(row.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  )
}
