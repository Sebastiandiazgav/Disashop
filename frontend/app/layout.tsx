import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'DisaAgent - Copiloto Smart POS',
  description: 'Sistema multi-agéntico para terminales Smart POS de Disashop',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  )
}
