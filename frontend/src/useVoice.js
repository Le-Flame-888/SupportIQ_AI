import { useEffect, useRef, useState } from 'react'

const formats = [
  ['audio/webm;codecs=opus', 'webm'],
  ['audio/ogg;codecs=opus', 'ogg'],
  ['audio/mp4', 'm4a'],
  ['audio/webm', 'webm'],
  ['audio/wav', 'wav'],
  ['audio/mpeg', 'mp3'],
]

function release(job) {
  if (!job) return
  clearTimeout(job.timer)
  job.controller.abort()
  if (job.recorder) {
    job.recorder.onstop = null
    if (job.recorder.state !== 'inactive') job.recorder.stop()
  }
  job.stream?.getTracks().forEach(track => track.stop())
  job.audio?.pause()
  if (job.url) URL.revokeObjectURL(job.url)
}

export function useVoice(apiBase, onText) {
  const active = useRef(null)
  const [state, setState] = useState({})
  useEffect(() => () => {
    release(active.current)
    active.current = null
  }, [])

  function stop() {
    release(active.current)
    active.current = null
    setState({})
  }

  function start(id, phase) {
    stop()
    const job = { id, controller: new AbortController() }
    active.current = job
    setState({ id, phase })
    return job
  }

  function fail(job, error) {
    if (job !== active.current) return
    stop()
    const message = error.name === 'AbortError' ? 'Délai dépassé. Réessayez.'
      : error.name === 'NotAllowedError' ? 'Autorisation refusée. Vérifiez les réglages du navigateur.'
      : error.message || 'Service vocal indisponible.'
    setState({ id: job.id, error: message })
  }

  async function request(job, endpoint, options) {
    job.timer = setTimeout(() => job.controller.abort(), 60_000)
    try {
      const response = await fetch(`${apiBase}/api/v1/voice/${endpoint}`, {
        method: 'POST', signal: job.controller.signal, ...options,
      })
      if (!response.ok) {
        const data = await response.json().catch(() => ({}))
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Demande vocale invalide.')
      }
      return await (endpoint === 'stt' ? response.json() : response.blob())
    } finally {
      clearTimeout(job.timer)
    }
  }

  async function listen(id, text, language) {
    if (active.current?.id === id) return stop()
    const job = start(id, 'loading')
    try {
      const blob = await request(job, 'tts', {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, language }),
      })
      if (active.current !== job) return
      job.url = URL.createObjectURL(blob)
      job.audio = new Audio(job.url)
      job.audio.onended = () => { if (active.current === job) stop() }
      job.audio.onerror = () => fail(job, new Error('Lecture audio impossible.'))
      await job.audio.play()
      if (active.current === job) setState({ id, phase: 'playing' })
    } catch (error) {
      fail(job, error)
    }
  }

  async function dictate(language) {
    if (active.current?.id === 'mic') {
      const recorder = active.current.recorder
      if (recorder?.state === 'recording') recorder.stop()
      else stop()
      return
    }
    const job = start('mic', 'permission')
    try {
      const format = window.MediaRecorder && formats.find(([mime]) => MediaRecorder.isTypeSupported(mime))
      if (!format || !navigator.mediaDevices?.getUserMedia) {
        throw new Error('Micro indisponible. Utilisez HTTPS ou localhost et un navigateur compatible.')
      }
      const [mimeType, extension] = format
      job.stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (active.current !== job) return release(job)
      const recorder = new MediaRecorder(job.stream, { mimeType })
      job.recorder = recorder
      const parts = []
      recorder.ondataavailable = event => { if (event.data.size) parts.push(event.data) }
      recorder.onerror = () => fail(job, new Error('Enregistrement interrompu.'))
      recorder.onstop = async () => {
        clearTimeout(job.timer)
        job.stream.getTracks().forEach(track => track.stop())
        if (active.current !== job) return
        setState({ id: 'mic', phase: 'transcribing' })
        try {
          const body = new FormData()
          body.append('file', new Blob(parts, { type: mimeType }), 'question.' + extension)
          body.append('language', language)
          const { text } = await request(job, 'stt', { body })
          if (active.current !== job) return
          onText(text)
          stop()
        } catch (error) {
          fail(job, error)
        }
      }
      recorder.start()
      job.timer = setTimeout(() => {
        if (recorder.state === 'recording') recorder.stop()
      }, 60_000)
      setState({ id: 'mic', phase: 'recording' })
    } catch (error) {
      fail(job, error)
    }
  }

  return { state, stop, listen, dictate, micActive: state.id === 'mic' && Boolean(state.phase) }
}
