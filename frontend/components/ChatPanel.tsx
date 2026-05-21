'use client'

import { useState, useRef, useEffect } from 'react'
import { Send, Mic, MicOff, Bot, User, Loader2, Trash2 } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import type { ChatMessage } from '@/app/page'

interface ChatPanelProps {
  messages: ChatMessage[]
  onSendMessage: (message: string) => void
  onClearChat?: () => void
  isProcessing: boolean
  activeAgent: string | null
}

export default function ChatPanel({
  messages,
  onSendMessage,
  onClearChat,
  isProcessing,
  activeAgent,
}: ChatPanelProps) {
  const [input, setInput] = useState('')
  const [isListening, setIsListening] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || isProcessing) return
    onSendMessage(input.trim())
    setInput('')
  }

  const toggleVoice = () => {
    const SpeechRecognitionAPI = (window as any).webkitSpeechRecognition || (window as any).SpeechRecognition

    if (!SpeechRecognitionAPI) {
      alert('Tu navegador no soporta reconocimiento de voz. Usa Chrome o Edge.')
      return
    }

    if (isListening) {
      setIsListening(false)
      return
    }

    try {
      const recognition = new SpeechRecognitionAPI()
      recognition.lang = 'es-ES'
      recognition.continuous = false
      recognition.interimResults = true
      recognition.maxAlternatives = 1

      recognition.onstart = () => {
        setIsListening(true)
      }

      recognition.onresult = (event: any) => {
        const last = event.results.length - 1
        const transcript = event.results[last][0].transcript
        setInput(transcript)

        // If final result, auto-send
        if (event.results[last].isFinal) {
          setIsListening(false)
          if (transcript.trim()) {
            onSendMessage(transcript.trim())
            setInput('')
          }
        }
      }

      recognition.onerror = (event: any) => {
        console.warn('Speech recognition error:', event.error)
        setIsListening(false)
        if (event.error === 'not-allowed') {
          alert('Permiso de micrófono denegado. Habilítalo en la configuración del navegador.')
        }
      }

      recognition.onend = () => {
        setIsListening(false)
      }

      recognition.start()
    } catch (error) {
      console.error('Speech recognition failed:', error)
      setIsListening(false)
      alert('Error al iniciar reconocimiento de voz. Verifica permisos del micrófono.')
    }
  }

  const getAgentColor = (agent?: string) => {
    switch (agent) {
      case 'energia': return 'text-yellow-400'
      case 'logistica': return 'text-blue-400'
      case 'soporte': return 'text-green-400'
      default: return 'text-slate-400'
    }
  }

  const getAgentLabel = (agent?: string) => {
    switch (agent) {
      case 'energia': return '⚡ Agente Energía'
      case 'logistica': return '📦 Agente Logística'
      case 'soporte': return '💬 Agente Soporte'
      default: return '🤖 DisaAgent'
    }
  }

  return (
    <div className="flex flex-col h-full bg-slate-900/50 rounded-xl border border-slate-700 overflow-hidden">
      {/* Chat Header */}
      <div className="px-4 py-3 border-b border-slate-700 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bot size={20} className="text-disa-secondary" />
          <span className="font-medium text-white">Copiloto DisaAgent</span>
          {activeAgent && (
            <span className={`text-xs px-2 py-0.5 rounded-full bg-slate-800 ${getAgentColor(activeAgent)}`}>
              {getAgentLabel(activeAgent)}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Multi-Agent • LangGraph • MCP</span>
          {messages.length > 0 && onClearChat && (
            <button
              onClick={onClearChat}
              className="p-1.5 rounded-lg text-slate-500 hover:text-white hover:bg-slate-700 transition-colors"
              title="Nueva conversación"
            >
              <Trash2 size={14} />
            </button>
          )}
        </div>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <div className="w-16 h-16 bg-disa-primary/20 rounded-full flex items-center justify-center mb-4">
              <Bot size={32} className="text-disa-secondary" />
            </div>
            <h3 className="text-white font-medium text-lg mb-2">
              ¡Hola! Soy tu Copiloto DisaAgent
            </h3>
            <p className="text-slate-400 text-sm max-w-md">
              Puedo ayudarte con energía, paquetería, recargas y más.
              Escribe o usa el micrófono para empezar.
            </p>
            <div className="mt-4 flex flex-wrap gap-2 justify-center">
              {[
                'Analiza factura de 350 kWh en tarifa plana',
                'Llegó Amazon con 5 paquetes',
                'Recarga 15€ a Ecuador',
                '¿Qué tarifas de luz hay?',
              ].map((suggestion) => (
                <button
                  key={suggestion}
                  onClick={() => onSendMessage(suggestion)}
                  className="text-xs px-3 py-1.5 rounded-full bg-slate-800 border border-slate-600 
                           text-slate-300 hover:border-disa-secondary hover:text-white transition-colors"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} animate-slide-up`}
          >
            <div className={msg.role === 'user' ? 'chat-bubble-user' : 'chat-bubble-agent'}>
              {/* Agent badge */}
              {msg.role === 'agent' && msg.agent && (
                <div className={`text-xs font-medium mb-1 ${getAgentColor(msg.agent)}`}>
                  {getAgentLabel(msg.agent)}
                </div>
              )}

              {/* Message content */}
              <div className="text-sm text-slate-200 prose prose-invert prose-sm max-w-none
                            prose-p:my-1 prose-ul:my-1 prose-ol:my-1 prose-li:my-0.5
                            prose-headings:text-slate-100 prose-headings:text-sm prose-headings:font-semibold prose-headings:mt-2 prose-headings:mb-1
                            prose-strong:text-white prose-a:text-disa-secondary">
                <ReactMarkdown>{msg.content}</ReactMarkdown>
              </div>

              {/* Tools used */}
              {msg.tools && msg.tools.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {msg.tools.map((tool) => (
                    <span
                      key={tool}
                      className="text-[10px] px-1.5 py-0.5 rounded bg-slate-700 text-slate-400"
                    >
                      🔧 {tool}
                    </span>
                  ))}
                </div>
              )}

              {/* Timestamp */}
              <span className="text-[10px] text-slate-500 mt-1 block">
                {new Date(msg.timestamp).toLocaleTimeString('es-ES', {
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </span>
            </div>
          </div>
        ))}

        {/* Processing indicator */}
        {isProcessing && (
          <div className="flex justify-start animate-fade-in">
            <div className="chat-bubble-agent flex items-center gap-2">
              <Loader2 size={14} className="animate-spin text-disa-secondary" />
              <span className="text-sm text-slate-400">Procesando...</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <form onSubmit={handleSubmit} className="px-4 py-3 border-t border-slate-700">
        <div className="flex items-center gap-2">
          {/* Voice button */}
          <button
            type="button"
            onClick={toggleVoice}
            className={`p-2.5 rounded-lg transition-colors ${
              isListening
                ? 'bg-red-500/20 text-red-400 border border-red-500/50'
                : 'bg-slate-800 text-slate-400 hover:text-white border border-slate-700'
            }`}
            title={isListening ? 'Detener' : 'Hablar'}
          >
            {isListening ? <MicOff size={18} /> : <Mic size={18} />}
          </button>

          {/* Text input */}
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={isListening ? '🎤 Escuchando...' : 'Escribe tu mensaje...'}
            disabled={isProcessing}
            className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-4 py-2.5 text-sm
                     text-white placeholder-slate-500 focus:outline-none focus:border-disa-secondary
                     disabled:opacity-50 transition-colors"
          />

          {/* Send button */}
          <button
            type="submit"
            disabled={!input.trim() || isProcessing}
            className="p-2.5 bg-disa-primary rounded-lg text-white hover:bg-disa-secondary
                     disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            <Send size={18} />
          </button>
        </div>
      </form>
    </div>
  )
}
