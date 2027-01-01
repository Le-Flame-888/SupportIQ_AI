import { StrictMode, cloneElement, isValidElement, memo, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import * as Tooltip from '@radix-ui/react-tooltip'
import ReactMarkdown from 'react-markdown'
import { Check, Copy, Loader2, Square, Volume2 } from 'lucide-react'
import './index.css'
import { useVoice } from './useVoice'
import { EyeTracker } from './components/EyeTracker'
import { TextEffect } from '@/components/motion-primitives/text-effect'
import GreetingPreloader from './components/ui/components-preloaders-greetings'
import { ShiningText } from './components/ui/shining-text'
import { PromptInputBox } from './components/ai-prompt-box'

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
    'Comment payer une facture avec Orange Money ou inwi money ?',
  ],
  ar: [
    'كيفاش نصيفط الفلوس فالمغرب مع أورنج موني؟',
    'كيفاش نخلص فورفي فليكسي مع إنوي موني؟',
    'كيفاش نخلص فاتورة مع أورنج موني ولا إنوي موني؟',
  ],
  arabizi: [
    'Kifach nsift flous f lmaghrib b Orange Money?',
    'Kifach nkhlles forfait Flexi b Inwi Money?',
    'Kifach nkhlles factoura b Orange Money wla inwi money?',
  ],
}
const welcomeCopy = {
  fr: {
    title: 'Assistance mobile money au Maroc',
    description:
      'Posez votre question en français, darija ou arabizi sur Orange Money, inwi money ou MT Cash. Joignez des documents pour obtenir une réponse sourcée.',
    starters: 'Questions fréquentes',
  },
  ar: {
    title: 'مساعدة خدمات الأداء عبر الهاتف',
    description:
      'سول على Orange Money أو inwi money أو MT Cash، والجواب غادي يعتمد على المعلومات المتوفرة.',
    starters: 'أسئلة شائعة',
  },
  arabizi: {
    title: 'Msa3da mobile money f lmaghrib',
    description:
      'Sowel 3la Orange Money, inwi money wla MT Cash. L-ajwiba mabniya 3la l-ma3loumat l-motawifra.',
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

const REVEAL_SPEED = 30
const SEGMENT_SPEED = 20
const SEGMENT_STAGGER_S = 0.03 / REVEAL_SPEED

function countSegments(text) {
  return Array.from(String(text || '')).length
}

function animateInlineChildren(children, cursor) {
  if (Array.isArray(children)) {
    return children.map((child, idx) => (
      <span key={idx} style={{ display: 'contents' }}>
        {animateInlineChildren(child, cursor)}
      </span>
    ))
  }
  if (typeof children === 'string') {
    const segments = countSegments(children)
    if (!children.trim()) return children
    const delay = cursor.count * SEGMENT_STAGGER_S
    cursor.count += segments
    return (
      <TextEffect
        as="span"
        className="inline"
        delay={delay}
        per="char"
        preset="fade"
        speedReveal={REVEAL_SPEED}
        speedSegment={SEGMENT_SPEED}
      >
        {children}
      </TextEffect>
    )
  }
  if (isValidElement(children) && children.props?.children !== undefined) {
    return cloneElement(children, {
      children: animateInlineChildren(children.props.children, cursor),
    })
  }
  return children
}

const AnswerText = memo(function AnswerText({ text, language, isStreaming = false, onStreamComplete }) {
  const isArabic = language === 'ar'
  // Lock reveal animation to true for the lifetime of a newly streamed message so
  // switching isStreaming -> false never unmounts TextEffect mid-fade.
  const [animateReveal] = useState(isStreaming)
  const totalSegments = useMemo(() => countSegments(text), [text])
  const cursor = useRef({ count: 0 })
  cursor.current.count = 0

  useEffect(() => {
    if (!isStreaming) return
    const revealMs = Math.ceil((totalSegments * SEGMENT_STAGGER_S + 0.3 / SEGMENT_SPEED) * 1000)
    const timer = window.setTimeout(() => onStreamComplete?.(), Math.min(revealMs, 4500))
    return () => window.clearTimeout(timer)
  }, [isStreaming, onStreamComplete, totalSegments])

  const components = useMemo(() => {
    const wrapBlock = (Tag, props) => {
      const { node: _node, children, ...rest } = props
      if (!animateReveal) return <Tag dir="auto" {...rest}>{children}</Tag>
      return <Tag dir="auto" {...rest}>{animateInlineChildren(children, cursor.current)}</Tag>
    }

    return {
      p: (props) => wrapBlock('p', props),
      li: (props) => wrapBlock('li', props),
      h1: (props) => wrapBlock('h1', props),
      h2: (props) => wrapBlock('h2', props),
      h3: (props) => wrapBlock('h3', props),
    }
  }, [animateReveal])

  return (
    <div
      aria-busy={isStreaming}
      className={`answer-body${isArabic ? ' answer-body--arabic' : ''}`}
      dir={isArabic ? 'rtl' : 'auto'}
      lang={isArabic ? 'ar' : undefined}
    >
      <ReactMarkdown
        disallowedElements={['img']}
        components={components}
      >
        {text}
      </ReactMarkdown>
    </div>
  )
})

function asArray(value) {
  return Array.isArray(value) ? value : []
}

function normalizeUpload(data) {
  // Older servers return only filenames. Never use a filename as a DELETE id.
  const attachments = asArray(data?.attachments).filter(item =>
    typeof item?.name === 'string' && item.name.trim())
  const files = asArray(data?.files).filter(name => typeof name === 'string' && name.trim())
  const items = attachments.length ? attachments : files.map(name => ({ name }))
  if (!data?.session_id || !items.length) {
    throw new Error('Envoi non confirmé. Vérifiez le fichier puis réessayez.')
  }
  return {
    ...data,
    expires_in: data.expires_in ?? 1800,
    attachments: items,
    files: items.map(item => item.name),
  }
}

function normalizeAnswer(data) {
  if (typeof data?.answer !== 'string') throw new Error('Réponse serveur inattendue.')
  const citations = asArray(data.citations).filter(item => item && typeof item === 'object')
  if (!data.abstained && !citations.length) {
    throw new Error('Réponse sans source vérifiable. Veuillez réessayer.')
  }
  return {
    ...data,
    citations,
    detected_operators: asArray(data.detected_operators).filter(id => typeof id === 'string'),
  }
}

function CitationList({ citations: items }) {
  const citations = asArray(items)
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
  const citations = asArray(result.citations)
  const hasScores = citations.some((citation) => typeof citation.similarity === 'number')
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
              {citations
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
  const [copied, setCopied] = useState(false)
  const copyTimerRef = useRef(0)
  const citedOperators = [...new Set(asArray(result.citations).map((citation) => citation.operator).filter(Boolean))]

  useEffect(() => () => window.clearTimeout(copyTimerRef.current), [])

  async function handleCopy() {
    if (!navigator.clipboard?.writeText || !result.answer) return
    try {
      await navigator.clipboard.writeText(result.answer)
      setCopied(true)
      window.clearTimeout(copyTimerRef.current)
      copyTimerRef.current = window.setTimeout(() => setCopied(false), 1800)
    } catch {
      setCopied(false)
    }
  }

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
        <div className="msg-assistant__meta">
          {result.detected_operators?.length > 0 && (
            <span className="detected">Détecté : {asArray(result.detected_operators).map(op => operators[op] || op).join(' · ')}</span>
          )}
          <span
            className={`status-text ${
              abstained ? 'status-text--abstained' : 'status-text--grounded'
            }`}
          >
            {abstained ? 'Hors documentation' : 'Sourcé'}
          </span>
        </div>
      </div>
      {citedOperators.length > 0 && (
        <div className="operator-badges" aria-label="Opérateurs des sources">
          {citedOperators.map((operator) => (
            <span className="operator-badge" data-operator={operator} key={operator}>
              {operators[operator] || operator}
            </span>
          ))}
        </div>
      )}
      <AnswerText
        isStreaming={isStreaming}
        language={language}
        onStreamComplete={onStreamComplete}
        text={result.answer}
      />
      {!abstained && <CitationList citations={result.citations} />}
      {!isStreaming && (() => {
        const listenLabel =
          playback.phase === 'loading'
            ? 'Annuler la lecture'
            : playback.phase
              ? 'Arrêter la lecture'
              : 'Écouter'
        const copyLabel = copied ? 'Copié !' : 'Copier la réponse'
        return (
          <div className="listen-tools">
            <Tooltip.Provider delayDuration={250}>
              <Tooltip.Root>
                <Tooltip.Trigger asChild>
                  <button
                    type="button"
                    className={`voice-btn${copied ? ' is-copied' : ''}`}
                    aria-label={copyLabel}
                    onClick={() => void handleCopy()}
                  >
                    {copied
                      ? <Check aria-hidden="true" size={15} strokeWidth={2.1} />
                      : <Copy aria-hidden="true" size={15} strokeWidth={1.85} />}
                  </button>
                </Tooltip.Trigger>
                <Tooltip.Portal>
                  <Tooltip.Content className="composer-tooltip" side="bottom" sideOffset={6}>
                    {copyLabel}
                    <Tooltip.Arrow className="composer-tooltip__arrow" />
                  </Tooltip.Content>
                </Tooltip.Portal>
              </Tooltip.Root>
              <Tooltip.Root>
                <Tooltip.Trigger asChild>
                  <button
                    type="button"
                    className="voice-btn"
                    data-phase={playback.phase || 'idle'}
                    disabled={voice.micActive}
                    aria-label={listenLabel}
                    aria-pressed={Boolean(playback.phase)}
                    onClick={() => voice.listen(id, result.answer, language)}
                  >
                    {playback.phase === 'loading' ? (
                      <Loader2 aria-hidden="true" className="voice-btn__spinner" size={16} strokeWidth={1.9} />
                    ) : playback.phase ? (
                      <Square aria-hidden="true" fill="currentColor" size={12} strokeWidth={0} />
                    ) : (
                      <Volume2 aria-hidden="true" size={16} strokeWidth={1.85} />
                    )}
                  </button>
                </Tooltip.Trigger>
                <Tooltip.Portal>
                  <Tooltip.Content className="composer-tooltip" side="bottom" sideOffset={6}>
                    {listenLabel}
                    <Tooltip.Arrow className="composer-tooltip__arrow" />
                  </Tooltip.Content>
                </Tooltip.Portal>
              </Tooltip.Root>
            </Tooltip.Provider>
            {playback.error && <span className="upload-error" role="alert">{playback.error}</span>}
          </div>
        )
      })()}
      <InspectionDetails result={result} />
    </article>
  )
}

const operators = { auto: 'Auto (Tous)', orange: 'Orange Money', inwi: 'Inwi Money', iam: 'MT Cash' }

function detectMessageLanguage(question, preferredLanguage) {
  if (/[\u0621-\u064a]/.test(question)) return 'ar'
  if (/\b(?:wach|kifach|ch[7h]al|bghit|dyal\w*|nsit|n9dr|3lach)\b|[a-z][23789][a-z]/i.test(question)) {
    return 'arabizi'
  }
  return preferredLanguage
}

function App() {
  const [session, setSession] = useState(null)
  const [uploadError, setUploadError] = useState('')
  const [fileBusy, setBusy] = useState(false)
  const picker = useRef(null)
  const folderPicker = useRef(null)
  const attachmentPreviewUrls = useRef(new Set())
  const [dragActive, setDragActive] = useState(false)
  function releaseAttachmentPreviews(attachments) {
    for (const attachment of asArray(attachments)) {
      if (!attachment.previewUrl) continue
      URL.revokeObjectURL(attachment.previewUrl)
      attachmentPreviewUrls.current.delete(attachment.previewUrl)
    }
  }

  useEffect(() => {
    return () => {
      for (const url of attachmentPreviewUrls.current) URL.revokeObjectURL(url)
      attachmentPreviewUrls.current.clear()
    }
  }, [])

  useEffect(() => {
    if (!session) return
    const timer = setTimeout(() => {
      releaseAttachmentPreviews(session.attachments)
      setSession(null)
      setUploadError('Session expirée. Ajoutez à nouveau vos documents.')
    }, session.expires_in * 1000)
    return () => clearTimeout(timer)
  }, [session])

  async function updateFiles(files, removeId = null) {
    const selectedFiles = files ? Array.from(files) : []
    if (selectedFiles.length + asArray(session?.files).length > 5) {
      setUploadError('Maximum 5 fichiers par session.')
      return false
    }
    setBusy(true)
    setUploadError('')
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 120_000)
    try {
      const body = new FormData()
      selectedFiles.forEach(file => body.append('file', file, file.name))
      if (session) body.append('session_id', session.session_id)
      const url = removeId
        ? `${apiBase}/api/v1/uploads?file_id=${encodeURIComponent(removeId)}`
        : `${apiBase}/api/v1/uploads`
      const response = await fetch(url, selectedFiles.length
        ? { method: 'POST', body, signal: controller.signal }
        : { method: 'DELETE', headers: { 'X-Session-Id': session.session_id }, signal: controller.signal })
      if (response.status === 404) {
        releaseAttachmentPreviews(asArray(session?.attachments))
        setSession(null)
      }
      if (!response.ok) {
        const data = await response.json().catch(() => ({}))
        const detail = typeof data?.detail === 'string' && response.status < 500
          ? data.detail : 'Vérifiez le format du fichier et réessayez.'
        throw new Error(selectedFiles.length ? 'Échec du téléversement. ' + detail : detail)
      }
      if (selectedFiles.length) {
        const uploadedSession = normalizeUpload(await response.json().catch(() => null))
        const previous = asArray(session?.attachments)
        let nextFileIndex = 0
        const attachments = uploadedSession.attachments.map((attachment, index) => {
          const existing = attachment.id
            ? previous.find(item => item.id === attachment.id)
            : previous[index]
          if (existing) return existing
          const file = selectedFiles[nextFileIndex++]
          if (!file) return attachment
          const previewUrl = file.type.startsWith('image/')
            ? URL.createObjectURL(file)
            : undefined
          if (previewUrl) attachmentPreviewUrls.current.add(previewUrl)
          return { ...attachment, size: file.size, previewUrl }
        })
        setSession({ ...uploadedSession, attachments })
      } else if (removeId) {
        releaseAttachmentPreviews(
          asArray(session?.attachments).filter(attachment => attachment.id === removeId),
        )
        setSession(current => {
          if (!current) return current
          const attachments = asArray(current.attachments).filter(attachment => attachment.id !== removeId)
          return { ...current, attachments, files: attachments.map(attachment => attachment.name) }
        })
      } else {
        releaseAttachmentPreviews(asArray(session?.attachments))
        setSession(null)
      }
      return true
    } catch (err) {
      setUploadError(err.name === 'AbortError'
        ? 'Délai de téléversement dépassé. Réessayez.'
        : err instanceof TypeError ? 'Envoi impossible. Vérifiez la connexion au serveur.' : err.message)
      return false
    } finally {
      clearTimeout(timeout)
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
    setQuestion('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
    void sendQuestion(draft)
  })
  const busy = fileBusy || voice.micActive
  const mic = voice.state.id === 'mic' ? voice.state : {}
  const threadRef = useRef(null)
  const followOutputRef = useRef(true)
  const messageId = useRef(0)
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
    const responseLanguage = detectMessageLanguage(trimmedQuestion, language)

    const priorMessages = addUserMessage ? messages : messages.slice(0, -1)
    const history = priorMessages
      .map((item) => ({
        role: item.role,
        content: (item.role === 'user' ? item.text : item.result?.answer || '').trim().slice(0, 1500),
      }))
      .filter((item) => item.content.length > 0)
      .slice(-6)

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
          language: responseLanguage,
          history,
          top_k: 3,
          operator: 'auto',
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

      const result = normalizeAnswer(await response.json().catch(() => null))

      const assistantId = nextId()
      setMessages((current) => [
        ...current,
        { id: assistantId, role: 'assistant', result, language: responseLanguage },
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
  const suggestions = asArray(starterQuestions[language])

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
                  <h1 className="intro__title">{intro.title}</h1>
                  <p className="intro__lead">{intro.description}</p>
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
              {asArray(messages).map((message, index) =>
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

        <footer className={`composer-bar${dragActive ? ' composer-bar--dragging' : ''}`}
          onDragEnter={event => {
            if (event.dataTransfer.types.includes('Files')) {
              event.preventDefault()
              setDragActive(true)
            }
          }}
          onDragOver={event => {
            if (event.dataTransfer.types.includes('Files')) event.preventDefault()
          }}
          onDragLeave={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) setDragActive(false)
          }}
          onDrop={event => {
            if (!event.dataTransfer.files.length) return
            event.preventDefault()
            setDragActive(false)
            void updateFiles(event.dataTransfer.files)
          }}>
          <div className="composer-bar__inner">
            <div className="composer-controls">
              <div aria-label="Choisir la langue de l’interface et du microphone" className="lang-selector" role="group">
                {[
                  { id: 'fr', label: 'FR' },
                  { id: 'ar', label: 'Darija' },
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
              <span className="composer-controls__hint">Réponse selon la langue choisie ou détectée</span>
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
            {uploadError && <p className="upload-error" role="alert">{uploadError}</p>}
            {mic.error && <p className="upload-error" role="alert">{mic.error}</p>}
            {voice.micActive && (
              <div className="voice-status" role="status">
                {mic.phase === 'recording' ? 'Enregistrement · 60 s max. Arrêtez pour envoyer.'
                  : mic.phase === 'permission' ? 'Autorisez le microphone…' : 'Transcription en cours…'}
                <button type="button" onClick={voice.stop}>Annuler</button>
              </div>
            )}
            <form onSubmit={submitQuestion}>
              <input hidden ref={picker} type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,.csv,.docx" multiple
                onChange={event => {
                  const files = Array.from(event.target.files ?? [])
                  event.target.value = ''
                  if (files.length) void updateFiles(files)
                }} />
              <input hidden ref={folderPicker} type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,.csv,.docx" multiple webkitdirectory=""
                onChange={event => {
                  const files = Array.from(event.target.files ?? [])
                  event.target.value = ''
                  if (files.length) void updateFiles(files)
                }} />
              <PromptInputBox
                attachments={asArray(session?.attachments)}
                value={question}
                onChange={handleQuestionChange}
                onKeyDown={event => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    event.currentTarget.form?.requestSubmit()
                  }
                }}
                onAttachFiles={() => picker.current?.click()}
                onAttachFolder={() => folderPicker.current?.click()}
                onRemoveAttachment={attachmentId => void updateFiles(null, attachmentId)}
                onRemoveAllAttachments={() => void updateFiles(null)}
                onVoiceToggle={() => voice.dictate(language)}
                textareaRef={textareaRef}
                placeholder={placeholder}
                label="Votre question au SupportIQ"
                language={language === 'ar' ? 'ar' : language === 'arabizi' ? 'ary' : 'fr'}
                direction={language === 'ar' ? 'rtl' : 'auto'}
                maxLength={maxQuestionLength}
                canSend={canSend}
                loading={loading}
                busy={loading || busy || asArray(session?.files).length >= 5}
                uploading={fileBusy}
                voiceActive={voice.micActive}
                recording={mic.phase === 'recording'}
              />
            </form>
            <p className="composer-hint">
              PDF, images, TXT, Markdown, CSV ou DOCX · 5 fichiers · 5 Mo chacun
              {dragActive && <span> · Déposez pour joindre</span>}
            </p>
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
