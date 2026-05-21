import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import ChatPanel from '@/components/ChatPanel'

const mockMessages = [
  {
    id: '1',
    role: 'user' as const,
    content: 'Analiza factura de 350 kWh',
    timestamp: '2026-05-19T10:00:00',
  },
  {
    id: '2',
    role: 'agent' as const,
    content: 'He analizado tu factura. Ahorro posible: 24€/mes',
    agent: 'energia',
    tools: ['calcular_ahorro_energetico'],
    timestamp: '2026-05-19T10:00:05',
  },
]

describe('ChatPanel', () => {
  const defaultProps = {
    messages: [],
    onSendMessage: vi.fn(),
    isProcessing: false,
    activeAgent: null,
  }

  it('renders empty state with welcome message', () => {
    render(<ChatPanel {...defaultProps} />)
    expect(screen.getByText(/Soy tu Copiloto DisaAgent/)).toBeInTheDocument()
  })

  it('renders suggestion buttons in empty state', () => {
    render(<ChatPanel {...defaultProps} />)
    expect(screen.getByText(/Analiza factura de 350 kWh/)).toBeInTheDocument()
    expect(screen.getByText(/Llegó Amazon con 5 paquetes/)).toBeInTheDocument()
  })

  it('renders user messages', () => {
    render(<ChatPanel {...defaultProps} messages={mockMessages} />)
    expect(screen.getByText('Analiza factura de 350 kWh')).toBeInTheDocument()
  })

  it('renders agent messages with agent badge', () => {
    render(<ChatPanel {...defaultProps} messages={mockMessages} />)
    expect(screen.getByText(/Energía/)).toBeInTheDocument()
    expect(screen.getByText(/He analizado tu factura/)).toBeInTheDocument()
  })

  it('shows tools used in agent messages', () => {
    render(<ChatPanel {...defaultProps} messages={mockMessages} />)
    expect(screen.getByText(/calcular_ahorro/)).toBeInTheDocument()
  })

  it('shows processing indicator when isProcessing', () => {
    render(<ChatPanel {...defaultProps} isProcessing={true} />)
    expect(screen.getByText('Procesando...')).toBeInTheDocument()
  })

  it('has input field for typing messages', () => {
    render(<ChatPanel {...defaultProps} />)
    const input = screen.getByPlaceholderText('Escribe tu mensaje...')
    expect(input).toBeInTheDocument()
  })

  it('calls onSendMessage when form is submitted', () => {
    const onSend = vi.fn()
    render(<ChatPanel {...defaultProps} onSendMessage={onSend} />)

    const input = screen.getByPlaceholderText('Escribe tu mensaje...')
    fireEvent.change(input, { target: { value: 'Test message' } })
    fireEvent.submit(input.closest('form')!)

    expect(onSend).toHaveBeenCalledWith('Test message')
  })

  it('disables input when processing', () => {
    render(<ChatPanel {...defaultProps} isProcessing={true} />)
    const input = screen.getByPlaceholderText('Escribe tu mensaje...')
    expect(input).toBeDisabled()
  })

  it('shows active agent badge in header', () => {
    render(<ChatPanel {...defaultProps} activeAgent="logistica" />)
    expect(screen.getByText(/Logística/)).toBeInTheDocument()
  })
})
