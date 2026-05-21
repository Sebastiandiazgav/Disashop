import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import TransactionLog from '@/components/TransactionLog'

describe('TransactionLog', () => {
  it('renders transaction list header', () => {
    render(<TransactionLog />)
    expect(screen.getByText('Últimas Transacciones')).toBeInTheDocument()
  })

  it('renders transaction items', () => {
    render(<TransactionLog />)
    expect(screen.getByText('Recarga +593 Ecuador')).toBeInTheDocument()
    expect(screen.getByText('Amazon Hub #7821')).toBeInTheDocument()
    expect(screen.getByText('Netflix Premium')).toBeInTheDocument()
  })

  it('shows commission amounts', () => {
    render(<TransactionLog />)
    expect(screen.getByText('+1.20€')).toBeInTheDocument()
    expect(screen.getByText('+0.30€')).toBeInTheDocument()
    expect(screen.getByText('+2.00€')).toBeInTheDocument()
  })

  it('shows accumulated benefit', () => {
    render(<TransactionLog />)
    expect(screen.getByText('Beneficio acumulado')).toBeInTheDocument()
    expect(screen.getByText('+€28.50')).toBeInTheDocument()
  })
})
