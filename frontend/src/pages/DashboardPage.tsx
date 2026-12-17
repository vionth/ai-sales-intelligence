import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { getCharts, getKpis, type Kpis } from '../api/datasets'
import { ChartCard } from '../components/ChartCard'
import { count, day, money } from '../format'

function figures(kpis: Kpis): [string, string][] {
  const all: [string, string | null][] = [
    [kpis.returns < 0 ? 'Net revenue' : 'Revenue', money(kpis.revenue)],
    ['Orders', kpis.orders === null ? null : count(kpis.orders)],
    ['Average order value', kpis.average_order_value === null ? null : money(kpis.average_order_value)],
    ['Customers', kpis.customers === null ? null : count(kpis.customers)],
    ['Returns', kpis.returns < 0 ? money(kpis.returns) : null],
    ['Sales rows', count(kpis.rows)],
  ]
  return all.filter((entry): entry is [string, string] => entry[1] !== null)
}

export function DashboardPage() {
  const id = Number(useParams().id)
  // Keyed under the dataset, so importing again discards both.
  const kpis = useQuery({ queryKey: ['dataset', id, 'kpis'], queryFn: () => getKpis(id) })
  const charts = useQuery({ queryKey: ['dataset', id, 'charts'], queryFn: () => getCharts(id) })
  const error = kpis.error ?? charts.error

  return (
    <>
      <h1>Dashboard</h1>
      <p>
        <Link to={`/datasets/${id}`}>Back to the dataset</Link>
      </p>
      {error && <p role="alert">{error.message}</p>}
      {!error && !(kpis.data && charts.data) && <p>Loading…</p>}
      {kpis.data && (
        <>
          <p>{`${day(kpis.data.date_from)} to ${day(kpis.data.date_to)}`}</p>
          <dl className="kpis">
            {figures(kpis.data).map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <div className="charts">
        {charts.data?.map((chart) => <ChartCard key={chart.id} chart={chart} />)}
      </div>
    </>
  )
}
