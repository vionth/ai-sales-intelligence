import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { listDatasets, uploadDataset } from '../api/datasets'

export function HomePage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const datasets = useQuery({ queryKey: ['datasets'], queryFn: listDatasets })
  const upload = useMutation({
    mutationFn: uploadDataset,
    onSuccess: (dataset) => {
      queryClient.setQueryData(['dataset', dataset.id], dataset)
      queryClient.invalidateQueries({ queryKey: ['datasets'] })
      navigate(`/datasets/${dataset.id}`)
    },
  })

  return (
    <>
      <h1>Your datasets</h1>
      <div className="upload">
        <label>
          Sales file
          <input
            type="file"
            aria-describedby="upload-help"
            accept=".csv,.xlsx"
            disabled={upload.isPending}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) upload.mutate(file)
              event.target.value = ''
            }}
          />
        </label>
        <small id="upload-help">CSV or Excel, up to 20 MB</small>
      </div>
      {upload.isPending && <p>Uploading…</p>}
      {upload.error && <p role="alert">{upload.error.message}</p>}
      {datasets.error && <p role="alert">{datasets.error.message}</p>}
      {datasets.data?.length === 0 && <p>No datasets yet. Upload a file to start.</p>}
      <ul className="datasets">
        {datasets.data?.map((dataset) => (
          <li key={dataset.id}>
            <Link to={`/datasets/${dataset.id}`}>{dataset.filename}</Link>
            <span>{dataset.status === 'ready' ? 'Imported' : 'Needs column mapping'}</span>
          </li>
        ))}
      </ul>
    </>
  )
}
