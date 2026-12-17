import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Navigate, useParams } from 'react-router'
import { ANALYSES } from '../analyses'
import { getAnalysis, runAnalysis } from '../api/datasets'
import { ReportView } from '../components/ReportView'

export function AnalysisPage() {
  const params = useParams()
  const id = Number(params.id)
  const analysis = ANALYSES.find((entry) => entry.kind === params.kind)
  const kind = analysis?.kind ?? ''
  const queryClient = useQueryClient()
  // Keyed under the dataset, so importing again discards the result.
  const key = ['dataset', id, 'analysis', kind]
  const saved = useQuery({ queryKey: key, queryFn: () => getAnalysis(id, kind), enabled: analysis !== undefined })
  const run = useMutation({
    mutationFn: () => runAnalysis(id, kind),
    onSuccess: (result) => queryClient.setQueryData(key, result),
  })

  if (!analysis) return <Navigate to={`/datasets/${id}`} replace />
  const error = run.error ?? saved.error

  return (
    <>
      <h1>{analysis.title}</h1>
      <p>
        <Link to={`/datasets/${id}`}>Back to the dataset</Link>
      </p>
      <p>
        <button type="button" disabled={run.isPending || saved.isPending} onClick={() => run.mutate()}>
          {run.isPending ? 'Working…' : `${saved.data ? 'Run again' : `Run ${analysis.title.toLowerCase()}`}`}
        </button>
      </p>
      {error && <p role="alert">{error.message}</p>}
      {saved.data && <ReportView report={saved.data.report} />}
    </>
  )
}
