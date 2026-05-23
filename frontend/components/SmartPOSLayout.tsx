'use client'

import { useEffect, useState } from 'react'
import { Zap, Package, Phone, Shield, Wifi, Battery, BarChart3 } from 'lucide-react'

interface SmartPOSLayoutProps {
  children: React.ReactNode
}

export default function SmartPOSLayout({ children }: SmartPOSLayoutProps) {
  const [currentTime, setCurrentTime] = useState('--:--')

  useEffect(() => {
    const updateTime = () => {
      setCurrentTime(
        new Date().toLocaleTimeString('es-ES', {
          hour: '2-digit',
          minute: '2-digit',
        })
      )
    }

    updateTime()
    const timer = setInterval(updateTime, 30000)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className="h-screen flex flex-col bg-disa-dark overflow-hidden">
      {/* Top Bar - Simulates Smart POS header */}
      <header className="bg-slate-900 border-b border-slate-700 px-6 py-3 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-4">
          {/* Disashop Logo */}
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-disa-primary rounded-lg flex items-center justify-center">
              <span className="text-white font-bold text-sm">D</span>
            </div>
            <div>
              <h1 className="text-white font-semibold text-lg leading-tight">DisaAgent</h1>
              <p className="text-slate-400 text-xs">Copiloto Smart POS v1.0</p>
            </div>
          </div>

          {/* Separator */}
          <div className="w-px h-8 bg-slate-700" />

          {/* Agent Status Indicators */}
          <div className="flex items-center gap-3">
            <StatusBadge icon={<Zap size={12} />} label="Energía" color="yellow" />
            <StatusBadge icon={<Package size={12} />} label="Logística" color="blue" />
            <StatusBadge icon={<Phone size={12} />} label="Soporte" color="green" />
          </div>
        </div>

        {/* Right side - System info */}
        <div className="flex items-center gap-4 text-slate-400 text-sm">
          <a href="/analytics" className="flex items-center gap-1 hover:text-disa-secondary transition-colors">
            <BarChart3 size={14} />
            <span className="text-xs">Analytics</span>
          </a>
          <div className="flex items-center gap-1">
            <Shield size={14} className="text-disa-accent" />
            <span className="text-xs">Guardrails ON</span>
          </div>
          <div className="flex items-center gap-1">
            <Wifi size={14} className="text-disa-accent" />
            <span className="text-xs">Conectado</span>
          </div>
          <div className="flex items-center gap-1">
            <Battery size={14} className="text-disa-accent" />
            <span className="text-xs">100%</span>
          </div>
          <span className="text-white font-mono" suppressHydrationWarning>{currentTime}</span>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 overflow-hidden">
        {children}
      </main>

      {/* Bottom Bar - POS Info */}
      <footer className="bg-slate-900 border-t border-slate-700 px-6 py-2 flex items-center justify-between text-xs text-slate-500 shrink-0">
        <span>Terminal: SMART-POS-001 | Punto de Venta: Tienda Demo Oleiros</span>
        <span>Red: 32,000+ establecimientos | Disashop AI Lab © 2026</span>
      </footer>
    </div>
  )
}

function StatusBadge({
  icon,
  label,
  color,
}: {
  icon: React.ReactNode
  label: string
  color: 'yellow' | 'blue' | 'green'
}) {
  const colorClasses = {
    yellow: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30',
    blue: 'bg-blue-500/10 text-blue-400 border-blue-500/30',
    green: 'bg-green-500/10 text-green-400 border-green-500/30',
  }

  return (
    <div className={`flex items-center gap-1.5 px-2 py-1 rounded-full border ${colorClasses[color]}`}>
      {icon}
      <span className="text-xs font-medium">{label}</span>
      <div className={`w-1.5 h-1.5 rounded-full ${
        color === 'yellow' ? 'bg-yellow-400' :
        color === 'blue' ? 'bg-blue-400' : 'bg-green-400'
      } animate-pulse`} />
    </div>
  )
}
