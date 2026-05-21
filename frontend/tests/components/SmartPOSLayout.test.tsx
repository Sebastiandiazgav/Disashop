import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import SmartPOSLayout from '@/components/SmartPOSLayout'

describe('SmartPOSLayout', () => {
  it('renders the header with DisaAgent branding', () => {
    render(<SmartPOSLayout><div>content</div></SmartPOSLayout>)
    expect(screen.getByText('DisaAgent')).toBeInTheDocument()
    expect(screen.getByText('Copiloto Smart POS v1.0')).toBeInTheDocument()
  })

  it('renders agent status badges', () => {
    render(<SmartPOSLayout><div>content</div></SmartPOSLayout>)
    expect(screen.getByText('Energía')).toBeInTheDocument()
    expect(screen.getByText('Logística')).toBeInTheDocument()
    expect(screen.getByText('Soporte')).toBeInTheDocument()
  })

  it('shows guardrails status as ON', () => {
    render(<SmartPOSLayout><div>content</div></SmartPOSLayout>)
    expect(screen.getByText('Guardrails ON')).toBeInTheDocument()
  })

  it('shows connection status', () => {
    render(<SmartPOSLayout><div>content</div></SmartPOSLayout>)
    expect(screen.getByText('Conectado')).toBeInTheDocument()
  })

  it('renders footer with terminal info', () => {
    render(<SmartPOSLayout><div>content</div></SmartPOSLayout>)
    expect(screen.getByText(/Terminal: SMART-POS-001/)).toBeInTheDocument()
    expect(screen.getByText(/Disashop AI Lab/)).toBeInTheDocument()
  })

  it('renders children content', () => {
    render(<SmartPOSLayout><div data-testid="child">Hello</div></SmartPOSLayout>)
    expect(screen.getByTestId('child')).toBeInTheDocument()
  })
})
