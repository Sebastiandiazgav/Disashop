'use client'

import { Brain, Route, Wrench, CheckCircle2, Loader2, AlertCircle, Zap, Package, MessageSquare } from 'lucide-react'
import type { WorkflowEvent } from '@/app/page'

interface WorkflowPanelProps {
  events: WorkflowEvent[]
  isProcessing: boolean
  activeAgent: string | null
}

export default function WorkflowPanel({ events, isProcessing, activeAgent }: WorkflowPanelProps) {
  const getEventIcon = (type: string) => {
    switch (type) {
      case 'thinking': return <Brain size={14} className="text-purple-400" />
      case 'routing': return <Route size={14} className="text-blue-400" />
      case 'agent_selected': return <Zap size={14} className="text-yellow-400" />
      case 'tool_call': return <Wrench size={14} className="text-orange-400" />
      case 'tool_result': return <CheckCircle2 size={14} className="text-green-400" />
      case 'response': return <MessageSquare size={14} className="text-disa-accent" />
      case 'error': return <AlertCircle size={14} className="text-red-400" />
      default: return <Brain size={14} className="text-slate-400" />
    }
  }

  const getEventLabel = (event: WorkflowEvent) => {
    switch (event.type) {
      case 'thinking':
        return event.data.message || 'Analizando...'
      case 'routing':
        return `Router → ${event.data.agent_selected} (${Math.round((event.data.confidence || 0) * 100)}%)`
      case 'agent_selected':
        return `Agente ${event.data.agent} activado`
      case 'tool_call':
        return `Ejecutando: ${event.data.tool}()`
      case 'tool_result':
        return `✓ ${event.data.tool} completado`
      case 'response':
        return `Respuesta generada por ${event.data.agent || 'agente'}`
      case 'error':
        return `Error: ${event.data.error || 'desconocido'}`
      default:
        return event.type
    }
  }

  const getEventBgColor = (type: string) => {
    switch (type) {
      case 'routing': return 'bg-blue-500/5 border-blue-500/20'
      case 'agent_selected': return 'bg-yellow-500/5 border-yellow-500/20'
      case 'tool_call': return 'bg-orange-500/5 border-orange-500/20'
      case 'tool_result': return 'bg-green-500/5 border-green-500/20'
      case 'response': return 'bg-emerald-500/5 border-emerald-500/20'
      case 'error': return 'bg-red-500/5 border-red-500/20'
      default: return 'bg-slate-800/50 border-slate-700'
    }
  }

  return (
    <div className="h-full flex flex-col bg-slate-900/50 rounded-xl border border-slate-700 overflow-hidden">
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-700 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Brain size={16} className="text-purple-400" />
          <span className="font-medium text-white text-sm">Workflow</span>
        </div>
        {isProcessing && (
          <div className="flex items-center gap-1.5">
            <Loader2 size={12} className="animate-spin text-disa-secondary" />
            <span className="text-xs text-disa-secondary">Ejecutando</span>
          </div>
        )}
      </div>

      {/* Workflow Steps */}
      <div className="flex-1 overflow-y-auto px-3 py-3 space-y-2">
        {events.length === 0 && !isProcessing && (
          <div className="flex flex-col items-center justify-center h-full text-center px-4">
            <Route size={24} className="text-slate-600 mb-2" />
            <p className="text-slate-500 text-xs">
              Aquí verás el flujo de ejecución del sistema multi-agéntico en tiempo real.
            </p>
            <div className="mt-4 text-left w-full space-y-1.5">
              <p className="text-[10px] text-slate-600 uppercase font-medium">Arquitectura:</p>
              <div className="text-[11px] text-slate-500 space-y-1">
                <p>🧠 Supervisor (Router)</p>
                <p className="pl-4">↳ ⚡ Agente Energía</p>
                <p className="pl-4">↳ 📦 Agente Logística</p>
                <p className="pl-4">↳ 💬 Agente Soporte</p>
              </div>
              <div className="mt-3 text-[10px] text-slate-600 space-y-0.5">
                <p>• Orquestación: LangGraph</p>
                <p>• Protocolo: MCP</p>
                <p>• LLM: AWS Bedrock (Qwen)</p>
                <p>• Vectores: Pinecone</p>
                <p>• Guardrails: Activos</p>
              </div>
            </div>
          </div>
        )}

        {/* Processing indicator */}
        {isProcessing && events.length === 0 && (
          <div className="workflow-step bg-purple-500/5 border border-purple-500/20">
            <Loader2 size={14} className="animate-spin text-purple-400" />
            <span className="text-slate-300">Analizando mensaje...</span>
          </div>
        )}

        {/* Event list */}
        {events.map((event, index) => (
          <div
            key={index}
            className={`workflow-step border ${getEventBgColor(event.type)}`}
          >
            {getEventIcon(event.type)}
            <div className="flex-1 min-w-0">
              <span className="text-slate-300 text-xs block truncate">
                {getEventLabel(event)}
              </span>
              {/* Show tool args for tool_call events */}
              {event.type === 'tool_call' && event.data.args && (
                <span className="text-[10px] text-slate-500 block truncate mt-0.5">
                  Args: {JSON.stringify(event.data.args).slice(0, 60)}...
                </span>
              )}
            </div>
            <span className="text-[10px] text-slate-600 shrink-0">
              {index + 1}/{events.length}
            </span>
          </div>
        ))}
      </div>

      {/* Footer - Agent info */}
      {activeAgent && (
        <div className="px-3 py-2 border-t border-slate-700 bg-slate-800/30">
          <div className="flex items-center justify-between">
            <span className="text-[10px] text-slate-500">Último agente:</span>
            <span className={`text-[10px] font-medium ${
              activeAgent === 'energia' ? 'text-yellow-400' :
              activeAgent === 'logistica' ? 'text-blue-400' : 'text-green-400'
            }`}>
              {activeAgent.charAt(0).toUpperCase() + activeAgent.slice(1)}
            </span>
          </div>
        </div>
      )}
    </div>
  )
}
