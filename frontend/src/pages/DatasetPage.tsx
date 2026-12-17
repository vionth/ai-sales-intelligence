import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { ANALYSES } from '../analyses'
import { getDataset, setMapping } from '../api/datasets'
import { CleaningReport } from '../components/CleaningReport'
import { MappingForm } from '../components/MappingForm'
import { PreviewTable } from '../components/PreviewTable'
import { ReportDownloads } from '../components/ReportDownloads'

export function DatasetPage() {
  const id = Number(useParams().id)
  const queryClient = useQueryClient()
  const { data: dataset, error } = useQuery({ queryKey: ['dataset', id], queryFn: () => getDataset(id) })
  const importData = useMutation({
    mutationFn: (input: { mapping: Record<string, string>; dateOrder: string }) =>
      setMapping(id, input.mapping, input.dateOrder),
    onSuccess: (updated) => {
      // Everything computed from the old rows is now wrong.
      queryClient.removeQueries({ queryKey: ['dataset', id], predicate: (query) => query.queryKey.length > 2 })
      queryClient.setQueryData(['dataset', id], updated)
      queryClient.invalidateQueries({ queryKey: ['datasets'] })
    },
  })

  if (!dataset) return error ? <p role="alert">{error.message}</p> : <p>Loading…</p>

  return (
    <>
      <h1>{dataset.filename}</h1>
      {dataset.status === 'ready' && (
        <nav className="actions">
          <Link to={`/datasets/${id}/dashboard`}>View dashboard</Link>
          <Link to={`/datasets/${id}/assistant`}>Ask your data</Link>
          {ANALYSES.filter(({ module }) => !module || !(module in dataset.unavailable)).map(({ kind, title }) => (
            <Link key={kind} to={`/datasets/${id}/analyses/${kind}`}>
              {title}
            </Link>
          ))}
        </nav>
      )}
      {dataset.status === 'ready' && <ReportDownloads datasetId={id} />}
      {dataset.summary && <CleaningReport summary={dataset.summary} unavailable={dataset.unavailable} />}
      <PreviewTable columns={dataset.columns} rows={dataset.preview} />
      <MappingForm
        key={dataset.id}
        dataset={dataset}
        busy={importData.isPending}
        onSubmit={(mapping, dateOrder) => importData.mutate({ mapping, dateOrder })}
      />
      {importData.error && <p role="alert">{importData.error.message}</p>}
    </>
  )
}
