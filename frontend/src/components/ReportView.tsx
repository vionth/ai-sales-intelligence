import type { Report } from '../api/datasets'
import { ChartCard } from './ChartCard'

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
        <div className="preview" key={table.title}>
          <table>
            <caption>{table.title}</caption>
            <thead>
              <tr>
                {table.columns.map((column) => (
                  <th key={column}>{column}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, index) => (
                <tr key={index}>
                  {row.map((cell, position) => (
                    <td key={position}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </>
  )
}
