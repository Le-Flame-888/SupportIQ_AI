import { StrictMode, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { EyeTracker } from './components/EyeTracker'
import GreetingPreloader from './components/ui/components-preloaders-greetings'
import { ShiningText } from './components/ui/shining-text'

const apiBase = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const maxQuestionLength = 1000
const supportGreetings = [
  { text: 'Bonjour', language: 'French' },
  { text: 'مرحبا', language: 'Darija / Arabic' },
  { text: 'Salam', language: 'Arabizi' },
  { text: 'Azul', language: 'Amazigh' },
  { text: 'Hello', language: 'English' },
]

function Icon({ name, className = 'size-4' }) {
  const props = {
    'aria-hidden': true,
    className,
    fill: 'none',
    stroke: 'currentColor',
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    strokeWidth: 1.8,
    viewBox: '0 0 24 24',
  }

  if (name === 'send') {
    return (
      <svg {...props}>
        <path d="M5 12h14" />
        <path d="m12 5 7 7-7 7" />
      </svg>
    )
  }

  if (name === 'plus') {
    return (
      <svg {...props}>
        <path d="M12 5v14" />
        <path d="M5 12h14" />
      </svg>
    )
  }

  if (name === 'rotate') {
    return (
      <svg {...props}>
        <path d="M20 7v5h-5" />
        <path d="M4.93 9A8 8 0 0 1 19 7l1 5" />
        <path d="M4 17v-5h5" />
        <path d="M19.07 15A8 8 0 0 1 5 17l-1-5" />
      </svg>
    )
  }

  if (name === 'external') {
    return (
      <svg {...props}>
        <path d="M14 4h6v6" />
        <path d="m20 4-9 9" />
        <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
      </svg>
    )
  }

  return (
    <svg {...props}>
      <path d="m9 18 6-6-6-6" />
    </svg>
  )
}

function sourceLink(value) {
  try {
    const url = new URL(value)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch {
    return null
  }
}

function AnswerText({ text }) {
  const blocks = []
  let paragraph = []
  let listItems = []

  function flushParagraph() {
    if (paragraph.length) {
      blocks.push({ type: 'paragraph', text: paragraph.join(' ') })
      paragraph = []
    }
  }

  function flushList() {
    if (listItems.length) {
      blocks.push({ type: 'list', items: listItems })
      listItems = []
    }
  }

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line) {
      flushParagraph()
      flushList()
      continue
    }

    const bullet = line.match(/^(?:[•*-]|\d+[.)])\s+(.+)$/)
    if (bullet) {
      flushParagraph()
      listItems.push(bullet[1])
      continue
    }

    const inlineBullets = line.split(/\s*•\s*/)
    if (inlineBullets.length > 1) {
      flushParagraph()
      flushList()
      if (inlineBullets[0]) {
        blocks.push({ type: 'paragraph', text: inlineBullets[0] })
      }
      blocks.push({ type: 'list', items: inlineBullets.slice(1).filter(Boolean) })
      continue
    }

    flushList()
    paragraph.push(line)
  }

  flushParagraph()
  flushList()

  return (
    <div className="answer-body">
      {blocks.map((block, index) =>
        block.type === 'list' ? (
          <ul key={`list-${index}`}>
            {block.items.map((item, itemIndex) => (
              <li dir="auto" key={`${index}-${itemIndex}`}>
                {item}
              </li>
            ))}
          </ul>
        ) : (
          <p dir="auto" key={`paragraph-${index}`}>
            {block.text}
          </p>
        ),
      )}
    </div>
  )
}

function CitationList({ citations }) {
  if (!citations.length) return null

  return (
    <details className="citations">
      <summary className="citations__summary">
        <span>Sources ({citations.length})</span>
        <Icon className="citations__chevron" name="chevron" />
      </summary>
      <ul className="citations__list">
        {citations.map((citation, index) => {
          const href = sourceLink(citation.source_url)
          const title = citation.source_title || 'Documentation Orange Money'
          const similarity =
            typeof citation.similarity === 'number'
              ? `${Math.round(citation.similarity * 100)} %`
              : null
          const metadata = [
            citation.doc_type,
            citation.doc_version,
            citation.captured_at,
            similarity,
          ].filter(Boolean)

          return (
            <li className="citation-row" key={citation.chunk_id || `${title}-${index}`}>
              <div className="citation-row__top">
                {href ? (
                  <a
                    className="citation-row__title"
                    href={href}
                    rel="noreferrer"
                    target="_blank"
                  >
                    {title}
                  </a>
                ) : (
                  <span className="citation-row__title citation-row__title--static">{title}</span>
                )}
                {href && <Icon className="size-3.5 shrink-0 text-ink-subtle" name="external" />}
              </div>
              {citation.heading && (
                <p className="citation-row__heading" dir="auto">
                  {citation.heading}
                </p>
              )}
              {metadata.length > 0 && (
                <p className="citation-row__meta">{metadata.join(' · ')}</p>
              )}
            </li>
          )
        })}
      </ul>
    </details>
  )
}

function AssistantMessage({ result, isLatest }) {
  const abstained = Boolean(result.abstained)

  return (
    <article className="msg-assistant">
      <div className="msg-assistant__header">
        <div className="msg-assistant__title">
          <span className="msg-assistant__avatar">
            <EyeTracker
              size={28}
              shape="Ball"
              eyeScale={1.35}
              idle={!isLatest}
              within=".workspace"
            />
          </span>
          <span>SupportIQ</span>
          {result.model_used && <span className="msg-assistant__model">{result.model_used}</span>}
        </div>
        <span
          className={`status-text ${
            abstained ? 'status-text--abstained' : 'status-text--grounded'
          }`}
        >
          {abstained ? 'Hors documentation' : 'Sourcé'}
        </span>
      </div>
      <AnswerText text={result.answer} />
      {!abstained && <CitationList citations={result.citations} />}
    </article>
  )
}

function App() {
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const textareaRef = useRef(null)
  const messageId = useRef(0)

  function nextId() {
    messageId.current += 1
    return messageId.current
  }

  async function sendQuestion(text, addUserMessage = true) {
    const trimmedQuestion = text.trim()
    if (!trimmedQuestion || loading) return

    setError(null)
    if (addUserMessage) {
      setMessages((current) => [...current, { id: nextId(), role: 'user', text: trimmedQuestion }])
    }

    setLoading(true)
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 30_000)

    try {
      const response = await fetch(`${apiBase}/api/v1/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: trimmedQuestion, top_k: 3 }),
        signal: controller.signal,
      })

      if (!response.ok) {
        throw new Error(
          response.status === 503
            ? 'Backend inaccessible sur le port 8000. Démarrez FastAPI puis réessayez.'
            : `La requête a échoué (HTTP ${response.status}).`,
        )
      }

      const result = await response.json()
      if (typeof result.answer !== 'string' || !Array.isArray(result.citations)) {
        throw new Error('Réponse serveur inattendue.')
      }

      setMessages((current) => [...current, { id: nextId(), role: 'assistant', result }])
    } catch (requestError) {
      setError({
        question: trimmedQuestion,
        message:
          requestError.name === 'AbortError'
            ? 'Délai dépassé. Vérifiez la connexion ou réessayez.'
            : requestError.message || 'Une erreur est survenue.',
      })
    } finally {
      clearTimeout(timeout)
      setLoading(false)
    }
  }

  function submitQuestion(event) {
    event.preventDefault()
    const trimmedQuestion = question.trim()
    if (!trimmedQuestion || loading) return

    setQuestion('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
    void sendQuestion(trimmedQuestion)
  }

  function handleQuestionChange(event) {
    setQuestion(event.target.value)
    event.target.style.height = 'auto'
    event.target.style.height = `${Math.min(event.target.scrollHeight, 160)}px`
  }

  function startNewChat() {
    if (loading) return
    setMessages([])
    setQuestion('')
    setError(null)
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
  }

  const canSend = Boolean(question.trim()) && !loading

  return (
    <>
      <GreetingPreloader greetings={supportGreetings} intervalMs={460} />
      <div className="app-shell">
        <header className="topbar" id="navbar">
          <div className="topbar__inner">
            <div className="brand">
              <div className="min-w-0">
                <p className="brand__title">SupportIQ</p>
                <p className="brand__sub">Orange Money Maroc</p>
              </div>
            </div>

            <div className="topbar__right">
              <span className="lang-pill">FR · العربية · Arabizi</span>
              {messages.length > 0 && (
                <button
                  className="reset-btn"
                  disabled={loading}
                  onClick={startNewChat}
                  type="button"
                >
                  <Icon className="size-3.5" name="plus" />
                  <span>Nouvelle discussion</span>
                </button>
              )}
            </div>
          </div>
        </header>

        <main className="workspace" id="main-content">
          {messages.length === 0 ? (
            <section className="intro">
              <div className="intro__head">
                <div className="intro__tracker">
                  <EyeTracker size={56} shape="Ball" eyeScale={1.2} within=".workspace" />
                </div>
                <div className="min-w-0">
                  <h1 className="intro__title">Assistance Orange Money</h1>
                  <p className="intro__lead">
                    Posez votre question en français, darija ou arabizi. Réponses ancrées dans les documents officiels.
                  </p>
                </div>
              </div>
            </section>
          ) : (
            <section aria-busy={loading} aria-label="Échanges" className="thread">
              {messages.map((message, index) =>
                message.role === 'user' ? (
                  <div className="msg-user" key={message.id}>
                    <div className="msg-user__bubble" dir="auto">
                      {message.text}
                    </div>
                  </div>
                ) : (
                  <AssistantMessage
                    key={message.id}
                    result={message.result}
                    isLatest={index === messages.length - 1 && !loading}
                  />
                ),
              )}

              {loading && (
                <div aria-live="polite" className="loading-inline" role="status">
                  <span className="msg-assistant__avatar">
                    <EyeTracker size={28} shape="Ball" eyeScale={1.35} within=".workspace" />
                  </span>
                  <ShiningText text="Recherche dans les sources…" />
                </div>
              )}

              {error && !loading && (
                <div className="error-inline" role="alert">
                  <span>{error.message}</span>
                  <button
                    className="error-inline__retry"
                    onClick={() => void sendQuestion(error.question, false)}
                    type="button"
                  >
                    <Icon className="size-3.5" name="rotate" />
                    Réessayer
                  </button>
                </div>
              )}
            </section>
          )}
        </main>

        <footer className="composer-bar">
          <div className="composer-bar__inner">
            <form className="composer-box" onSubmit={submitQuestion}>
              <label className="sr-only" htmlFor="question">
                Votre question sur Orange Money
              </label>
              <textarea
                dir="auto"
                id="question"
                maxLength={maxQuestionLength}
                onChange={handleQuestionChange}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    event.currentTarget.form?.requestSubmit()
                  }
                }}
                placeholder="Posez votre question en français, darija ou arabizi…"
                ref={textareaRef}
                rows={1}
                value={question}
              />
              <div className="composer-box__footer">
                <p className="composer-box__hint">
                  Entrée pour envoyer · Maj + Entrée pour une nouvelle ligne
                </p>
                <div className="composer-box__actions">
                  <span className="composer-box__counter">
                    {question.length}/{maxQuestionLength}
                  </span>
                  <button className="send-btn" disabled={!canSend} type="submit">
                    <span>Envoyer</span>
                    <Icon className="size-3.5" name="send" />
                  </button>
                </div>
              </div>
            </form>
          </div>
        </footer>
      </div>
    </>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
