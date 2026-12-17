import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { askQuestion, getChat, type ChatMessage } from '../api/datasets'
import { DataTable } from '../components/DataTable'

export function AssistantPage() {
  const id = Number(useParams().id)
  const queryClient = useQueryClient()
  const [question, setQuestion] = useState('')
  const key = ['dataset', id, 'chat']
  const chat = useQuery({ queryKey: key, queryFn: () => getChat(id) })
  const ask = useMutation({
    mutationFn: (text: string) => askQuestion(id, text),
    onSuccess: (message) => {
      queryClient.setQueryData<ChatMessage[]>(key, (earlier = []) => [...earlier, message])
      setQuestion('')
    },
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (question.trim()) ask.mutate(question.trim())
  }

  const error = ask.error ?? chat.error

  return (
    <>
      <h1>Ask your data</h1>
      <p>
        <Link to={`/datasets/${id}`}>Back to the dataset</Link>
      </p>
      <p>The AI writes a database query. The figures come from your data, and your rows are not sent to the AI.</p>
      {chat.data?.map((message) => (
        <article className="answer" key={message.id}>
          <h2>{message.question}</h2>
          <p>{message.explanation}</p>
          {message.columns.length > 0 && <DataTable columns={message.columns} rows={message.rows} />}
          {message.columns.length > 0 && message.rows.length === 0 && <p>No rows matched.</p>}
          {message.truncated && <p>Only the first 200 rows are shown.</p>}
          {message.sql && (
            <details>
              <summary>Query used</summary>
              <pre>{message.sql}</pre>
            </details>
          )}
        </article>
      ))}
      <form className="ask" onSubmit={handleSubmit}>
        <label>
          Your question
          <input
            value={question}
            maxLength={500}
            placeholder="Which region sold the most last month?"
            onChange={(event) => setQuestion(event.target.value)}
          />
        </label>
        <button type="submit" disabled={ask.isPending}>
          {ask.isPending ? 'Thinking…' : 'Ask'}
        </button>
      </form>
      {error && <p role="alert">{error.message}</p>}
    </>
  )
}
