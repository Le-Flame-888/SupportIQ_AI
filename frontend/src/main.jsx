import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')
const requestTimeout = 60_000
const questionLimit = 1000
const defaultAbstention = "L'information demandée n'est pas disponible dans la documentation fournie."

function sourceLink(value) {
  if (!value) return null
  try {
    const url = new URL(value)
    return ['https:', 'http:'].includes(url.protocol) ? url.href : null
  } catch {
    return null
  }
}

function AnswerText({ text }) {
  const blocks = []
  for (const line of text.split(/\r?\n/)) {
    const [prose, ...items] = line.split('•')
    if (prose.trim() || items.length === 0) {
      const previous = blocks.at(-1)
      if (previous?.lines) previous.lines.push(prose)
      else blocks.push({ lines: [prose] })
    }
    const bullets = items.map((item) => item.trim()).filter(Boolean)
    if (bullets.length) {
      const previous = blocks.at(-1)
      if (previous?.items) previous.items.push(...bullets)
      else blocks.push({ items: bullets })
    }
  }

  return (
    <div className="mt-5 space-y-3 wrap-break-word leading-7" dir="auto">
      {blocks.map((block, index) => block.items ? (
        <ul key={index} className="list-disc space-y-1 ps-6">
          {block.items.map((item, itemIndex) => <li key={itemIndex}>{item}</li>)}
        </ul>
      ) : block.lines.some((line) => line.trim()) && (
        <p key={index} className="whitespace-pre-wrap">{block.lines.join('\n').trim()}</p>
      ))}
    </div>
  )
}

function Answer({ result }) {
  const abstained = result.abstained === true || (
    result.abstained == null && result.citations.length === 0 && (
      result.answer.trim() === defaultAbstention || /ne permettent pas de r\u00e9pondre/iu.test(result.answer)
    )
  )
  const citations = abstained ? [] : result.citations
  const badge = abstained
    ? { label: 'Abstained', color: 'bg-amber-100 text-amber-900' }
    : result.abstained === false
      ? { label: 'Grounded', color: 'bg-emerald-100 text-emerald-900' }
      : { label: citations.length ? 'Sources cited' : 'Grounding status unavailable', color: 'bg-slate-100 text-slate-700' }

  return (
    <section aria-labelledby="answer-title" className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="answer-title" className="text-xl font-semibold">Answer</h2>
        <span className={`rounded-full px-3 py-1 text-sm font-medium ${badge.color}`}>{badge.label}</span>
      </div>
      <p className="mt-2 text-sm text-slate-600" dir="auto">{result.question}</p>
      <AnswerText text={result.answer} />
      {citations.length > 0 && (
        <details className="mt-6 border-t border-slate-200 pt-4">
          <summary className="cursor-pointer font-medium">Citations ({citations.length})</summary>
          <ul className="mt-4 space-y-3">
            {citations.map((citation) => {
              const url = sourceLink(citation.source_url)
              const metadata = [
                Number.isInteger(citation.chunk_id) ? `Chunk ${citation.chunk_id}` : null,
                citation.doc_type,
                citation.doc_version,
                citation.captured_at,
              ].filter(Boolean).join(' · ')
              return (
                <li key={citation.chunk_id} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  {url ? (
                    <a className="font-medium text-orange-800 underline underline-offset-2" href={url} target="_blank" rel="noopener noreferrer">
                      {citation.source_title}
                    </a>
                  ) : <p className="font-medium">{citation.source_title}</p>}
                  {citation.heading && <p className="mt-1 text-sm" dir="auto">{citation.heading}</p>}
                  {metadata && <p className="mt-2 text-sm text-slate-600">{metadata}</p>}
                </li>
              )
            })}
          </ul>
        </details>
      )}
    </section>
  )
}

function App() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  async function ask(text) {
    if (!text || loading) return
    setLoading(true)
    setError(null)
    setResult(null)
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), requestTimeout)
    try {
      const response = await fetch(`${apiBase}/api/v1/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: text, top_k: 3 }),
        signal: controller.signal,
      })
      if (!response.ok) {
        const details = await response.json().catch(() => null)
        if (response.status === 503 && details?.code === 'BACKEND_UNREACHABLE') {
          throw new Error('Could not reach FastAPI. Start the backend on port 8000 and retry.')
        }
        throw new Error(`The request failed (HTTP ${response.status}).`)
      }
      const payload = await response.json()
      if (typeof payload?.question !== 'string' || typeof payload.answer !== 'string' || !Array.isArray(payload.citations)) {
        throw new Error('The server returned an unexpected response.')
      }
      setResult(payload)
    } catch (failure) {
      const message = controller.signal.aborted
        ? 'The request timed out.'
        : failure instanceof TypeError
          ? 'Could not reach the backend. Check that it is running.'
          : failure instanceof SyntaxError
            ? 'The server returned an unexpected response.'
            : failure.message
      setError({ message, question: text })
    } finally {
      clearTimeout(timer)
      setLoading(false)
    }
  }

  return (
    <main className="mx-auto grid max-w-3xl gap-6 px-4 py-10 sm:px-8 sm:py-16">
      <header>
        <p className="font-semibold text-orange-800">SupportIQ</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">Orange Money help</h1>
      </header>
      <form onSubmit={(event) => { event.preventDefault(); ask(question.trim()) }} className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8">
        <label htmlFor="question" className="block font-semibold">Your question</label>
        <textarea
          id="question"
          dir="auto"
          rows={4}
          maxLength={questionLimit}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask in French or Darija"
          className="mt-3 block w-full resize-y rounded-xl border border-slate-300 p-3 leading-6 placeholder:text-slate-500"
        />
        <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
          <button type="submit" disabled={loading || !question.trim()} className="rounded-lg bg-orange-700 px-5 py-2.5 font-semibold text-white enabled:hover:bg-orange-800 disabled:opacity-50">
            {loading ? 'Sending…' : 'Ask SupportIQ'}
          </button>
          <span className="text-sm tabular-nums text-slate-600">{question.length}/{questionLimit}</span>
        </div>
      </form>
      <div role="status" aria-busy={loading} className={loading || result ? '' : 'sr-only'}>
        {loading && <p className="text-slate-600">Looking up your question…</p>}
        {result && <Answer result={result} />}
      </div>
      {error && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-red-200 bg-red-50 p-4 text-red-950">
          <p role="alert">{error.message}</p>
          <button type="button" onClick={() => ask(error.question)} className="rounded-lg border border-red-700 px-3 py-2 font-medium hover:bg-red-100">Retry</button>
        </div>
      )}
    </main>
  )
}

createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>)
