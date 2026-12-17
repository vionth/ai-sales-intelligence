import type { Report } from '../api/datasets'
import { ChartCard } from './ChartCard'
import { DataTable } from './DataTable'

export function ReportView({ report }: { report: Report }) {
  return (
    <>
      {report.summary.map((line) => (
        <p key={line}>{line}</p>
      ))}
      <div className="charts">
        {report.charts.map((chart) => (
          <ChartCard key={chart.id} chart={chart} />
        ))}
      </div>
      {report.tables.map((table) => (
        <DataTable key={table.title} caption={table.title} columns={table.columns} rows={table.rows} />
      ))}
    </>
  )
}
