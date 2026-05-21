/**
 * DisaAgent SSE Client - Browser-compatible Server-Sent Events parser
 * 
 * Uses fetch + ReadableStream with line-by-line parsing that correctly
 * handles the SSE protocol in browser environments.
 */

export interface SSEEvent {
  type: string
  data: Record<string, any>
}

export interface StreamChatOptions {
  message: string
  sessionId?: string
  onEvent: (event: SSEEvent) => void
  onComplete: (data: Record<string, any>) => void
  onError: (error: string) => void
  timeout?: number
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export async function streamChat({
  message,
  sessionId = 'default',
  onEvent,
  onComplete,
  onError,
  timeout = 45000,
}: StreamChatOptions): Promise<void> {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => {
    controller.abort()
    onError('Timeout: el servidor no respondió en 45 segundos.')
  }, timeout)

  try {
    const response = await fetch(`${API_URL}/api/stream/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, session_id: sessionId }),
      signal: controller.signal,
    })

    if (!response.ok) {
      clearTimeout(timeoutId)
      onError(`Error del servidor: ${response.status}`)
      return
    }

    if (!response.body) {
      clearTimeout(timeoutId)
      onError('El servidor no devolvió datos')
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()

    // SSE state machine
    let buffer = ''
    let currentEvent = ''
    let currentData = ''
    let completed = false

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })

      // Process buffer line by line
      let newlineIndex: number
      while ((newlineIndex = buffer.indexOf('\n')) !== -1) {
        const line = buffer.slice(0, newlineIndex)
        buffer = buffer.slice(newlineIndex + 1)

        if (line === '' || line === '\r') {
          // Empty line = end of event
          if (currentEvent && currentData) {
            const parsed = tryParseEvent(currentEvent, currentData)
            if (parsed) {
              console.log('[SSE]', parsed.type, Object.keys(parsed.data))
              onEvent(parsed)

              if (parsed.type === 'complete') {
                completed = true
                onComplete(parsed.data)
              } else if (parsed.type === 'error') {
                completed = true
                onError(parsed.data.error || 'Error del agente')
              }
            }
          }
          // Reset for next event
          currentEvent = ''
          currentData = ''
        } else if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim()
        } else if (line.startsWith('data:')) {
          // Append data (SSE allows multiple data: lines)
          const chunk = line.slice(5)
          currentData = currentData ? currentData + '\n' + chunk : chunk
        }
        // Ignore lines starting with : (comments) or other fields
      }
    }

    // Process any remaining event in buffer
    if (currentEvent && currentData) {
      const parsed = tryParseEvent(currentEvent, currentData)
      if (parsed) {
        onEvent(parsed)
        if (parsed.type === 'complete' && !completed) {
          completed = true
          onComplete(parsed.data)
        }
      }
    }

    if (!completed) {
      onError('La conexión se cerró sin completar. Intenta de nuevo.')
    }
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') return
    onError(error instanceof Error ? error.message : 'Error de conexión')
  } finally {
    clearTimeout(timeoutId)
  }
}

function tryParseEvent(eventType: string, dataStr: string): SSEEvent | null {
  const trimmed = dataStr.trim()
  if (!trimmed) return null

  try {
    const data = JSON.parse(trimmed)
    return { type: eventType, data }
  } catch {
    return { type: eventType, data: { raw: trimmed } }
  }
}
