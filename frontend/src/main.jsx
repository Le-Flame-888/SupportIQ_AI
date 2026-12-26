import { StrictMode, Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { useReducedMotion } from 'framer-motion'
import './index.css'
import { useVoice } from './useVoice'
import { EyeTracker } from './components/EyeTracker'
import CursorRingField from './components/ui/cursor-ring-field'
import GreetingPreloader from './components/ui/components-preloaders-greetings'
import { ShiningText } from './components/ui/shining-text'

const ReactMarkdown = lazy(() => import('react-markdown'))
const apiBase = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const maxQuestionLength = 1000
const supportGreetings = [
  { text: 'Bonjour', language: 'French' },
  { text: 'مرحبا', language: 'Darija / Arabic' },
  { text: 'Salam', language: 'Arabizi' },
  { text: 'Azul', language: 'Amazigh' },
  { text: 'Hello', language: 'English' },
]
const starterQuestions = {
  fr: [
    'Comment envoyer de l’argent au Maroc avec Orange Money ?',
    'Comment payer mon forfait Flexi avec Inwi Money ?',
    'Quels sont les frais de transfert entre Inwi Money et MT Cash ?',
  ],
  ar: [
    'كيفاش نصيفط الفلوس فالمغرب مع أورنج موني؟',
    'كيفاش نخلص فورفي فليكسي مع إنوي موني؟',
    'شحال مصاريف التحويل بين إنوي موني و إم تي كاش؟',
  ],
  arabizi: [
    'Kifach nsift flous f lmaghrib b Orange Money?',
    'Kifach nkhlles forfait Flexi b Inwi Money?',
    'Ch7al frais dyal transfert bin Inwi Money w MT Cash?',
  ],
}
const welcomeCopy = {
  fr: {
    title: 'Assistance Orange Money',
    description:
      'Posez votre question en français, darija ou arabizi. Joignez un document pour le comparer aux sources officielles.',
    starters: 'Questions fréquentes',
  },
  ar: {
    title: 'مساعدة Orange Money',
    description:
      'سول على خدمات Orange Money بالدارجة أو العربية، والجواب غادي يعتمد على المعلومات المتوفرة.',
    starters: 'أسئلة شائعة',
  },
  arabizi: {
    title: 'Msa3da Orange Money',
    description:
      'Sowel b français, darija wla arabizi. L-ajwiba mabniya 3la l-ma3loumat l-motawifra.',
    starters: 'As2ila kayt3awdou',
  },
}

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
        <path d="M12 19V5" />
        <path d="m5 12 7-7 7 7" />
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

function AnswerText({ text, language, isStreaming = false }) {
  const isArabic = language === 'ar'
  return (
    <div
      aria-busy={isStreaming}
      className={`answer-body${isArabic ? ' answer-body--arabic' : ''}`}
      dir={isArabic ? 'rtl' : 'auto'}
      lang={isArabic ? 'ar' : undefined}
    >
      <Suspense fallback={<p aria-hidden="true" className="answer-body__loading" />}>
        <ReactMarkdown
          disallowedElements={['img']}
          components={{
            p: ({ node: _node, ...props }) => <p dir="auto" {...props} />,
            li: ({ node: _node, ...props }) => <li dir="auto" {...props} />,
            h1: ({ node: _node, ...props }) => <h1 dir="auto" {...props} />,
            h2: ({ node: _node, ...props }) => <h2 dir="auto" {...props} />,
            h3: ({ node: _node, ...props }) => <h3 dir="auto" {...props} />,
          }}
        >
          {text}
        </ReactMarkdown>
      </Suspense>
      {isStreaming && <span aria-hidden="true" className="streaming-cursor" />}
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
          const title = citation.source_title || 'Documentation'
          const metadata = [
            citation.source_scope === 'session' ? 'Source utilisateur — session' : 'Source officielle',
            citation.doc_type,
            citation.doc_version,
            citation.captured_at,
          ].filter(Boolean)

          return (
            <li className="citation-row" key={citation.chunk_id || `${title}-${index}`}>
              {citation.operator && <strong className="citation-operator">{operators[citation.operator]}</strong>}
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

function InspectionDetails({ result }) {
  const hasScores = result.citations.some((citation) => typeof citation.similarity === 'number')
  if (!result.model_used && !hasScores) return null

  return (
    <details className="inspection">
      <summary className="inspection__summary">Détails techniques</summary>
      <dl className="inspection__list">
        {result.model_used && (
          <div className="inspection__row">
            <dt>Modèle</dt>
            <dd>{result.model_used}</dd>
          </div>
        )}
        {hasScores && (
          <div className="inspection__row">
            <dt>Scores de retrieval</dt>
            <dd>
              {result.citations
                .filter((citation) => typeof citation.similarity === 'number')
                .map((citation) => `${citation.chunk_id}: ${Math.round(citation.similarity * 100)} %`)
                .join(' · ')}
            </dd>
          </div>
        )}
      </dl>
    </details>
  )
}

function AssistantMessage({ result, isLatest, isStreaming, language, onStreamComplete, voice, id }) {
  const playback = voice.state.id === id ? voice.state : {}
  const abstained = Boolean(result.abstained)
  const [streamedAnswer, setStreamedAnswer] = useState('')

  useEffect(() => {
    if (!isStreaming) return

    const characters = Array.from(result.answer)
    const chunkSize = Math.max(1, Math.ceil(characters.length / 160))
    let visibleLength = 0

    const intervalId = window.setInterval(() => {
      visibleLength = Math.min(visibleLength + chunkSize, characters.length)
      setStreamedAnswer(characters.slice(0, visibleLength).join(''))

      if (visibleLength >= characters.length) {
        window.clearInterval(intervalId)
        onStreamComplete()
      }
    }, 24)

    return () => window.clearInterval(intervalId)
  }, [isStreaming, onStreamComplete, result.answer])

  return (
    <article className="msg-assistant">
      <div className="msg-assistant__header">
        <div className="msg-assistant__title">
          <span className="msg-assistant__avatar">
            <EyeTracker
              size={28}
              shape="Hexagon"
              eyeScale={1.35}
              idle={!isLatest}
              within=".workspace"
            />
          </span>
          <span>SupportIQ</span>
        </div>
        {result.detected_operators?.length > 0 && (
          <span className="detected">Détecté : {result.detected_operators.map(id => operators[id]).join(' · ')}</span>
        )}
        <span
          className={`status-text ${
            abstained ? 'status-text--abstained' : 'status-text--grounded'
          }`}
        >
          {abstained ? 'Hors documentation' : 'Sourcé'}
        </span>
      </div>
      <AnswerText
        isStreaming={isStreaming}
        language={language}
        text={isStreaming ? streamedAnswer : result.answer}
      />
      {!abstained && <CitationList citations={result.citations} />}
      {!isStreaming && (
        <div className="listen-tools">
          <button type="button" className="voice-btn" disabled={voice.micActive}
            aria-pressed={Boolean(playback.phase)}
            onClick={() => voice.listen(id, result.answer, language)}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              {playback.phase ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
                : <path d="M3 9h4l5-4v14l-5-4H3z M16 8q4 4 0 8 M19 5q7 7 0 14" />}
            </svg>
            {playback.phase === 'loading' ? 'Préparation… Annuler' : playback.phase ? 'Arrêter' : 'Écouter'}
          </button>
          {playback.error && <span className="upload-error" role="alert">{playback.error}</span>}
        </div>
      )}
      <InspectionDetails result={result} />
    </article>
  )
}

const operators = { auto: 'Auto (Tous)', orange: 'Orange Money', inwi: 'Inwi Money', iam: 'MT Cash' }

function App() {
  const [operator, setOperator] = useState('auto')
  const [session, setSession] = useState(null)
  const [uploadError, setUploadError] = useState('')
  const [fileBusy, setBusy] = useState(false)
  const picker = useRef(null)
  const wallet = operator === 'auto' ? 'Mobile Money' : operators[operator]
  useEffect(() => {
    if (!session) return
    const timer = setTimeout(() => {
      setSession(null)
      setUploadError('Session expirée. Ajoutez à nouveau vos documents.')
    }, session.expires_in * 1000)
    return () => clearTimeout(timer)
  }, [session])

  async function updateFiles(file) {
    setBusy(true)
    setUploadError('')
    try {
      const body = new FormData()
      if (file) body.append('file', file)
      if (session) body.append('session_id', session.session_id)
      const response = await fetch(`${apiBase}/api/v1/uploads`, file
        ? { method: 'POST', body }
        : { method: 'DELETE', headers: { 'X-Session-Id': session.session_id } })
      if (response.status === 404) setSession(null)
      if (!response.ok) {
        const data = await response.json().catch(() => ({}))
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Opération impossible.')
      }
      setSession(file ? await response.json() : null)
      return true
    } catch (err) {
      setUploadError(err.message)
      return false
    } finally {
      setBusy(false)
    }
  }
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [language, setLanguage] = useState('fr')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [streamingMessageId, setStreamingMessageId] = useState(null)
  const textareaRef = useRef(null)
  const voice = useVoice(apiBase, text => {
    const draft = [question.trim(), text].filter(Boolean).join(' ')
    if (draft.length > maxQuestionLength) throw new Error('Question trop longue. Raccourcissez votre dictée.')
    setQuestion(draft)
    requestAnimationFrame(() => {
      const input = textareaRef.current
      if (!input) return
      input.focus()
      input.style.height = 'auto'
      input.style.height = `${Math.min(input.scrollHeight, 160)}px`
    })
  })
  const busy = fileBusy || voice.micActive
  const mic = voice.state.id === 'mic' ? voice.state : {}
  const threadRef = useRef(null)
  const followOutputRef = useRef(true)
  const messageId = useRef(0)
  const prefersReducedMotion = useReducedMotion()
  const handleStreamComplete = useCallback(() => setStreamingMessageId(null), [])

  useEffect(() => {
    let previousScrollY = window.scrollY

    function handleScroll() {
      const currentScrollY = window.scrollY
      const distanceFromBottom =
        document.documentElement.scrollHeight -
        currentScrollY -
        document.documentElement.clientHeight

      if (distanceFromBottom <= 120) {
        followOutputRef.current = true
      } else if (currentScrollY < previousScrollY) {
        followOutputRef.current = false
      }

      previousScrollY = currentScrollY
    }

    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  useEffect(() => {
    const thread = threadRef.current
    if (!thread) return

    function scrollToLatest() {
      if (!followOutputRef.current) return
      window.scrollTo({
        top: document.documentElement.scrollHeight,
        behavior: 'auto',
      })
    }

    const observer = new ResizeObserver(scrollToLatest)
    observer.observe(thread)
    window.requestAnimationFrame(() => {
      if (followOutputRef.current) {
        window.scrollTo({
          top: document.documentElement.scrollHeight,
          behavior: 'smooth',
        })
      }
    })

    return () => observer.disconnect()
  }, [loading, messages.length, streamingMessageId])

  function nextId() {
    messageId.current += 1
    return messageId.current
  }

  async function sendQuestion(text, addUserMessage = true) {
    const trimmedQuestion = text.trim()
    if (!trimmedQuestion || loading || busy) return

    voice.stop()
    setError(null)
    followOutputRef.current = true
    setStreamingMessageId(null)
    if (addUserMessage) {
      setMessages((current) => [...current, { id: nextId(), role: 'user', text: trimmedQuestion }])
    }

    setLoading(true)
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 60_000)

    try {
      const response = await fetch(`${apiBase}/api/v1/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: trimmedQuestion,
          language,
          top_k: 3,
          operator,
          session_id: session?.session_id,
        }),
        signal: controller.signal,
      })

      if (!response.ok) {
        if (response.status === 404 && session) {
          setSession(null)
          throw new Error('Session expirée. Ajoutez à nouveau vos documents.')
        }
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

      const assistantId = nextId()
      setMessages((current) => [
        ...current,
        { id: assistantId, role: 'assistant', result, language },
      ])
      setStreamingMessageId(assistantId)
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
    if (!trimmedQuestion || loading || busy) return

    setQuestion('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
    void sendQuestion(trimmedQuestion)
  }

  function handleQuestionChange(event) {
    setQuestion(event.target.value)
    event.target.style.height = 'auto'
    event.target.style.height = `${Math.min(event.target.scrollHeight, 160)}px`
  }

  async function startNewChat() {
    if (loading || busy) return
    voice.stop()
    if (session && !(await updateFiles(null))) return
    setUploadError('')
    setMessages([])
    setQuestion('')
    setError(null)
    followOutputRef.current = true
    setStreamingMessageId(null)
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
  }

  const canSend = Boolean(question.trim()) && !loading && !busy
  const suggestions = starterQuestions[language].filter((_, i) =>
    operator === 'auto' || operator === ['orange', 'inwi'][i])

  const intro = welcomeCopy[language]
  const placeholder =
    language === 'ar'
      ? 'اكتب سؤالك هنا…'
      : language === 'arabizi'
        ? 'kteb sou2alek hna…'
        : 'Posez votre question ici…'

  return (
    <>
      <GreetingPreloader greetings={supportGreetings} intervalMs={460} />
      <div className="app-shell" data-language={language}>
        <div aria-hidden="true" className="app-background">
          <CursorRingField
            background="transparent"
            density={220}
            dotSize={400}
            interactive={!prefersReducedMotion}
            speed={prefersReducedMotion ? 12 : 26}
            style={{ minWidth: 0, minHeight: 0, opacity: 0.48, pointerEvents: 'none' }}
            key={prefersReducedMotion ? 'reduced-motion' : 'interactive'}
          />
        </div>
        <header className="topbar" id="navbar">
          <div className="topbar__inner">
            <div className="brand">
              <div className="min-w-0">
                <p className="brand__title">SupportIQ</p>
                <p className="brand__sub">{wallet}</p>
              </div>
            </div>
            <div className="topbar__right">
              <div aria-label="Choisir la langue" className="lang-selector" role="group">
                {[
                  { id: 'fr', label: 'FR' },
                  { id: 'ar', label: 'العربية' },
                  { id: 'arabizi', label: 'Arabizi' },
                ].map((option) => (
                  <button
                    aria-pressed={language === option.id}
                    disabled={voice.micActive}
                    className={`lang-selector__option${language === option.id ? ' is-active' : ''}`}
                    dir={option.id === 'ar' ? 'rtl' : 'ltr'}
                    lang={option.id === 'ar' ? 'ar' : undefined}
                    key={option.id}
                    onClick={() => setLanguage(option.id)}
                    type="button"
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              {messages.length > 0 && (
                <button
                  className="reset-btn"
                  disabled={loading || busy}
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
            <section
              className="intro"
              dir={language === 'ar' ? 'rtl' : 'ltr'}
              lang={language === 'ar' ? 'ar' : language === 'arabizi' ? 'ary' : 'fr'}
            >
              <div className="intro__head">
                <div className="intro__tracker">
                  <EyeTracker size={56} shape="Hexagon" eyeScale={1.2} within=".workspace" />
                </div>
                <div className="min-w-0">
                  <h1 className="intro__title">{intro.title.replace('Orange Money', wallet)}</h1>
                  <p className="intro__lead">{intro.description.replace('Orange Money', wallet)}</p>
                </div>
              </div>
              {suggestions.length > 0 && <div className="starter-prompts">
                <p className="starter-prompts__label">{intro.starters}</p>
                <div className="starter-prompts__list">
                  {suggestions.map((starter) => (
                    <button
                      className="starter-chip"
                      dir={language === 'ar' ? 'rtl' : 'auto'}
                      disabled={loading || busy}
                      key={starter}
                      onClick={() => void sendQuestion(starter)}
                      type="button"
                    >
                      {starter}
                    </button>
                  ))}
                </div>
              </div>}
            </section>
          ) : (
            <section
              aria-busy={loading}
              aria-label="Échanges"
              className="thread"
              ref={threadRef}
            >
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
                    id={message.id}
                    voice={voice}
                    result={message.result}
                    language={message.language}
                    isLatest={index === messages.length - 1 && !loading}
                    isStreaming={message.id === streamingMessageId && index === messages.length - 1}
                    onStreamComplete={handleStreamComplete}
                  />
                ),
              )}

              {loading && (
                <div aria-live="polite" className="loading-inline" role="status">
                  <span className="msg-assistant__avatar">
                    <EyeTracker size={28} shape="Hexagon" eyeScale={1.35} within=".workspace" />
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
            <div className="source-tools">
              <div className="operator-pills" role="group" aria-label="Opérateur">
                {Object.entries(operators).map(([id, label]) => (
                  <button key={id} type="button" aria-pressed={operator === id}
                    disabled={loading || busy} onClick={() => setOperator(id)}>
                    {label}
                  </button>
                ))}
              </div>
              <input hidden ref={picker} type="file" accept=".pdf,.png,.jpg,.jpeg,.webp"
                onChange={event => {
                  const file = event.target.files[0]
                  event.target.value = ''
                  if (file) void updateFiles(file)
                }} />
              <button type="button" disabled={loading || busy || session?.files.length >= 5}
                onClick={() => picker.current.click()}>
                {fileBusy ? 'Traitement…' : '+ Joindre'}
              </button>
              <small>PDF ou image · 5 Mo · 30 min · Lecture par Gemini</small>
            </div>
            {session && (
              <div className="source-tools" role="status">
                <strong>Source utilisateur — session</strong>
                <span>{session.files.join(' · ')}</span>
                <button type="button" disabled={loading || busy} onClick={() => updateFiles(null)}>Tout retirer</button>
              </div>
            )}
            {uploadError && <p className="upload-error" role="alert">{uploadError}</p>}
            {mic.error && <p className="upload-error" role="alert">{mic.error}</p>}
            {voice.micActive && (
              <div className="voice-status" role="status">
                {mic.phase === 'recording' ? 'Enregistrement · 60 s max. Arrêtez pour relire avant envoi.'
                  : mic.phase === 'permission' ? 'Autorisez le microphone…' : 'Transcription en cours…'}
                <button type="button" onClick={voice.stop}>Annuler</button>
              </div>
            )}
            <form className="composer-box" onSubmit={submitQuestion}>
              <label className="sr-only" htmlFor="question">
                Votre question sur {wallet}
              </label>
              <textarea
                dir={language === 'ar' ? 'rtl' : 'auto'}
                id="question"
                readOnly={voice.micActive}
                lang={language === 'ar' ? 'ar' : language === 'arabizi' ? 'ary' : 'fr'}
                maxLength={maxQuestionLength}
                onChange={handleQuestionChange}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    event.currentTarget.form?.requestSubmit()
                  }
                }}
                placeholder={placeholder}
                ref={textareaRef}
                rows={1}
                value={question}
              />
              <div className="composer-box__footer">
                <div className="composer-box__actions">
                  <span className="composer-box__counter">
                    {question.length}/{maxQuestionLength}
                  </span>
                  <button type="button" className="voice-btn mic-btn"
                    aria-label={mic.phase === 'recording' ? 'Arrêter la dictée' : 'Dicter une question'}
                    aria-pressed={mic.phase === 'recording'}
                    title="Dicter avec Gemini · 60 secondes maximum"
                    disabled={loading || fileBusy || (voice.micActive && mic.phase !== 'recording')}
                    onClick={() => voice.dictate(language)}>
                    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                      strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
                      {mic.phase === 'recording'
                        ? <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
                        : <><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v4M9 22h6" /></>}
                    </svg>
                  </button>
                  <button
                    aria-label="Envoyer la question"
                    className="send-btn"
                    disabled={!canSend}
                    type="submit"
                  >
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
