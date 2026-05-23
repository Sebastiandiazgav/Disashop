'use client'

import { useState, useCallback } from 'react'
import SmartPOSLayout from '@/components/SmartPOSLayout'
import ChatPanel from '@/components/ChatPanel'
import WorkflowPanel from '@/components/WorkflowPanel'
import ServiceCards from '@/components/ServiceCards'
import TransactionLog from '@/components/TransactionLog'
import { streamChat, SSEEvent } from '@/lib/sse-client'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export interface WorkflowEvent {
  type: string
  data: Record<string, any>
}

export interface ChatMessage {
  id: string
  role: 'user' | 'agent'
  content: string
  agent?: string
  tools?: string[]
  timestamp: string
}

export interface Transaction {
  id: string
  type: string
  description: string
  amount: string
  time: string
  icon: string
}

export default function Home() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [workflowEvents, setWorkflowEvents] = useState<WorkflowEvent[]>([])
  const [isProcessing, setIsProcessing] = useState(false)
  const [activeAgent, setActiveAgent] = useState<string | null>(null)
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [totalCommission, setTotalCommission] = useState(0)
  const [transactionCount, setTransactionCount] = useState(0)
  const lastToolRef = new Set<string>() // Deduplication tracker

  const handleSendMessage = useCallback(async (message: string) => {
    // Add user message
    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: message,
      timestamp: new Date().toISOString(),
    }
    setMessages(prev => [...prev, userMsg])
    setIsProcessing(true)
    setWorkflowEvents([])
    setActiveAgent(null)

    // SSE Streaming — single channel, no fallback
    await streamChat({
      message,
      sessionId: 'demo-session',
      onEvent: (event: SSEEvent) => {
        // Add each event to workflow panel in real-time
        setWorkflowEvents(prev => [...prev, event])

        // Update active agent when routing happens
        if (event.type === 'routing') {
          setActiveAgent(event.data.agent_selected)
        }

        // Track tool results for transaction log
        if (event.type === 'tool_result') {
          console.log('[TRANSACTION] tool_result received:', event.data.tool, typeof event.data.result, event.data.result?.estado)
          handleToolResult(event.data)
        }
      },
      onComplete: (data) => {
        // Add agent response to chat
        const agentMsg: ChatMessage = {
          id: (Date.now() + 1).toString(),
          role: 'agent',
          content: data.message || '',
          agent: data.agent_used,
          tools: data.tools_called,
          timestamp: new Date().toISOString(),
        }
        setMessages(prev => [...prev, agentMsg])
        setIsProcessing(false)

        // Fetch latest transactions from backend DB (source of truth)
        fetchTransactionsFromDB()
      },
      onError: (error) => {
        // Show error as agent message — explicit, no hidden fallback
        const errorMsg: ChatMessage = {
          id: (Date.now() + 1).toString(),
          role: 'agent',
          content: `⚠️ ${error}`,
          timestamp: new Date().toISOString(),
        }
        setMessages(prev => [...prev, errorMsg])
        setIsProcessing(false)
      },
    })
  }, [])

  // Update transaction log when tools execute (with deduplication)
  const handleToolResult = useCallback((data: Record<string, any>) => {
    const tool = data.tool || ''
    const result = data.result || {}

    // Deduplication: create a key from tool + key result data
    const dedupeKey = `${tool}-${result.estado || ''}-${JSON.stringify(result.detalles || result.contrato || '').slice(0, 50)}`
    if (lastToolRef.has(dedupeKey)) return // Skip duplicate
    lastToolRef.add(dedupeKey)
    // Clear old keys after 30s
    setTimeout(() => lastToolRef.delete(dedupeKey), 30000)

    let newTransaction: Transaction | null = null

    if (tool === 'procesar_recarga' && result.estado === 'recarga_exitosa') {
      const comision = parseFloat(result.comision_generada?.replace('€', '') || '0')
      newTransaction = {
        id: `txn-${Date.now()}`,
        type: 'recarga',
        description: `Recarga ${result.detalles?.pais || ''}`,
        amount: `+${comision}€`,
        time: new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: '📱',
      }
      setTotalCommission(prev => prev + comision)
    } else if (tool === 'registrar_paquetes' && result.estado === 'registrados') {
      // Registration only - commission is earned on DELIVERY, not reception
      newTransaction = {
        id: `txn-${Date.now()}`,
        type: 'paqueteria',
        description: `📥 ${result.transportista || 'Paquetes'} × ${result.paquetes_registrados || '?'} recibidos`,
        amount: `pendiente`,
        time: new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: '📦',
      }
      // No commission added here - it's added when delivered
    } else if (tool === 'activar_pin_digital' && result.estado === 'pin_activado') {
      const comision = parseFloat(result.comision_generada?.replace('€', '') || '0')
      newTransaction = {
        id: `txn-${Date.now()}`,
        type: 'pin',
        description: `${result.plataforma} ${result.producto || ''}`,
        amount: `+${comision}€`,
        time: new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: '🎮',
      }
      setTotalCommission(prev => prev + comision)
    } else if (tool === 'preparar_contrato_energia' && result.estado === 'borrador_preparado') {
      const comision = result.contrato?.comision_punto_venta || 25
      newTransaction = {
        id: `txn-${Date.now()}`,
        type: 'energia',
        description: `Contrato ${result.contrato?.tarifa_destino || 'energía'}`,
        amount: `+${comision}€`,
        time: new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: '⚡',
      }
      setTotalCommission(prev => prev + comision)
    } else if (tool === 'calcular_ahorro_energetico') {
      const ahorro = result.ahorro_mensual || 0
      newTransaction = {
        id: `txn-${Date.now()}`,
        type: 'energia',
        description: `Análisis: ahorro ${ahorro}€/mes posible`,
        amount: `📊`,
        time: new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: '⚡',
      }
    } else if (tool === 'confirmar_entrega_paquete' && result.estado === 'entregado') {
      const comision = parseFloat(result.comision_generada?.replace('€', '') || '0.30')
      newTransaction = {
        id: `txn-${Date.now()}`,
        type: 'paqueteria',
        description: `Entrega paquete ${result.codigo_tracking || ''}`,
        amount: `+${comision}€`,
        time: new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: '✅',
      }
      setTotalCommission(prev => prev + comision)
    }

    if (newTransaction) {
      setTransactions(prev => [newTransaction!, ...prev].slice(0, 10))
      setTransactionCount(prev => prev + 1)
    }
  }, [])

  // Fetch transactions from backend DB (source of truth for commissions)
  const fetchTransactionsFromDB = useCallback(async () => {
    try {
      const r = await fetch(`${API_URL}/api/analytics/transactions?limit=10&days=1`)
      const json = await r.json()
      const dbTransactions = (json.transactions || []).map((tx: any) => ({
        id: `db-${tx.id}`,
        type: tx.type,
        description: tx.description || tx.tool_name,
        amount: tx.commission > 0 ? `+${tx.commission}€` : '📊',
        time: new Date(tx.created_at).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }),
        icon: tx.type.includes('recarga') ? '📱' : tx.type.includes('paqueteria') ? '📦' : tx.type.includes('pin') ? '🎮' : tx.type.includes('energia') ? '⚡' : '✅',
      }))
      setTransactions(dbTransactions)

      // Calculate total commission from DB
      const totalComm = (json.transactions || []).reduce((sum: number, tx: any) => sum + (tx.commission || 0), 0)
      setTotalCommission(totalComm)
      setTransactionCount(json.transactions?.length || 0)
    } catch (e) {
      // Keep frontend state if DB fetch fails
    }
  }, [])

  const handleClearChat = useCallback(async () => {
    setMessages([])
    setWorkflowEvents([])
    setActiveAgent(null)
    // Clear session in backend (memory + agent tracking)
    try {
      await fetch(`${API_URL}/api/sessions/demo-session`, { method: 'DELETE' })
    } catch {}
  }, [])

  return (
    <SmartPOSLayout>
      <div className="flex h-full gap-4 p-4">
        {/* Left Panel - Services & Transactions */}
        <div className="w-80 flex flex-col gap-4 shrink-0">
          <ServiceCards
            onQuickAction={handleSendMessage}
            totalCommission={totalCommission}
            transactionCount={transactionCount}
          />
          <TransactionLog transactions={transactions} totalCommission={totalCommission} />
        </div>

        {/* Center - Chat */}
        <div className="flex-1 flex flex-col min-w-0">
          <ChatPanel
            messages={messages}
            onSendMessage={handleSendMessage}
            onClearChat={handleClearChat}
            isProcessing={isProcessing}
            activeAgent={activeAgent}
          />
        </div>

        {/* Right Panel - Workflow Visualization */}
        <div className="w-80 shrink-0">
          <WorkflowPanel
            events={workflowEvents}
            isProcessing={isProcessing}
            activeAgent={activeAgent}
          />
        </div>
      </div>
    </SmartPOSLayout>
  )
}
