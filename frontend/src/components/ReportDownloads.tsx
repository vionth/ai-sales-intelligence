import { useMutation } from '@tanstack/react-query'
import { apiDownload } from '../api/client'

const FORMATS = [
  { format: 'pdf', label: 'Download PDF report' },
  { format: 'xlsx', label: 'Download Excel report' },
]

export function ReportDownloads({ datasetId }: { datasetId: number }) {
  const download = useMutation({
    mutationFn: (format: string) =>
      apiDownload(`/api/datasets/${datasetId}/report?format=${format}`, `sales-report-${datasetId}.${format}`),
  })

  return (
    <div className="actions">
      {FORMATS.map(({ format, label }) => (
        <button key={format} type="button" disabled={download.isPending} onClick={() => download.mutate(format)}>
          {label}
        </button>
      ))}
      {download.error && <p role="alert">{download.error.message}</p>}
    </div>
  )
}
