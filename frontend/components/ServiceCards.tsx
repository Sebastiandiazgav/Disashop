'use client'

import { Zap, Package, Phone, ShoppingBag, TrendingUp } from 'lucide-react'

interface ServiceCardsProps {
  onQuickAction: (message: string) => void
  totalCommission?: number
  transactionCount?: number
}

export default function ServiceCards({
  onQuickAction,
  totalCommission = 0,
  transactionCount = 0,
}: ServiceCardsProps) {
  const services = [
    {
      icon: <Zap size={20} />,
      label: 'Energía',
      color: 'text-yellow-400',
      bgColor: 'bg-yellow-500/10',
      borderColor: 'border-yellow-500/20',
      action: '¿Qué tarifas de energía hay disponibles?',
    },
    {
      icon: <Package size={20} />,
      label: 'Paquetería',
      color: 'text-blue-400',
      bgColor: 'bg-blue-500/10',
      borderColor: 'border-blue-500/20',
      action: '¿Cuántos paquetes tengo pendientes?',
    },
    {
      icon: <Phone size={20} />,
      label: 'Recargas',
      color: 'text-green-400',
      bgColor: 'bg-green-500/10',
      borderColor: 'border-green-500/20',
      action: '¿Qué recargas internacionales puedo hacer?',
    },
    {
      icon: <ShoppingBag size={20} />,
      label: 'Catálogo',
      color: 'text-purple-400',
      bgColor: 'bg-purple-500/10',
      borderColor: 'border-purple-500/20',
      action: '¿Qué productos de gaming tenéis?',
    },
  ]

  return (
    <div className="bg-slate-900/50 rounded-xl border border-slate-700 p-3">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-white">Servicios</h3>
        <TrendingUp size={14} className="text-disa-accent" />
      </div>

      <div className="grid grid-cols-2 gap-2">
        {services.map((service) => (
          <button
            key={service.label}
            onClick={() => onQuickAction(service.action)}
            className={`service-card flex flex-col items-center gap-2 ${service.borderColor}`}
          >
            <div className={`p-2 rounded-lg ${service.bgColor}`}>
              <span className={service.color}>{service.icon}</span>
            </div>
            <span className="text-xs text-slate-300">{service.label}</span>
          </button>
        ))}
      </div>

      {/* Dynamic Stats */}
      <div className="mt-3 pt-3 border-t border-slate-700/50 grid grid-cols-2 gap-2">
        <div className="text-center">
          <p className="text-lg font-semibold text-white">
            €{totalCommission.toFixed(2)}
          </p>
          <p className="text-[10px] text-slate-500">Comisiones hoy</p>
        </div>
        <div className="text-center">
          <p className="text-lg font-semibold text-white">{transactionCount}</p>
          <p className="text-[10px] text-slate-500">Transacciones</p>
        </div>
      </div>
    </div>
  )
}
