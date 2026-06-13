import type { ReactNode } from 'react'
import { motion } from 'framer-motion'

const PALETTE = [
  { bg: '#FFB085', glow: 'rgba(255,176,133,0.4)', text: '#2A1A0E' },
  { bg: '#7EC8A4', glow: 'rgba(126,200,164,0.4)', text: '#0E2218' },
  { bg: '#F4C842', glow: 'rgba(244,200,66,0.4)',  text: '#2A2006' },
  { bg: '#E8A0BF', glow: 'rgba(232,160,191,0.4)', text: '#2A0E1A' },
]

interface Props {
  label: string
  icon?: ReactNode
  ariaLabel?: string
  index: number
  onClick: () => void
  disabled?: boolean
  correct?: boolean | null
}

export default function AnswerBubble({ label, icon, ariaLabel, index, onClick, disabled, correct }: Props) {
  const col = PALETTE[index % 4]
  const bgColor = correct === true ? '#7EC8A4' : correct === false ? '#E8A0BF' : col.bg

  return (
    <motion.button
      aria-label={ariaLabel || label || undefined}
      whileHover={!disabled ? { scale: 1.04, y: -4 } : {}}
      whileTap={!disabled ? { scale: 0.93 } : {}}
      transition={{ type: 'spring', stiffness: 420, damping: 22 }}
      onClick={() => { if (!disabled) onClick() }}
      disabled={disabled}
      style={{
        background: bgColor,
        boxShadow: `0 6px 28px ${col.glow}, 0 2px 8px rgba(0,0,0,0.2)`,
        borderRadius: 9999,
        padding: '20px 28px',
        fontSize: 20,
        fontFamily: 'var(--font-display)',
        fontWeight: 700,
        color: col.text,
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        justifyContent: 'center',
        minHeight: 76,
        width: '100%',
        opacity: disabled && correct === null ? 0.55 : 1,
        transition: 'background 0.3s, box-shadow 0.3s',
        cursor: disabled ? 'default' : 'pointer',
        border: 'none',
      }}
    >
      {icon && <span style={{ display: 'flex', alignItems: 'center' }}>{icon}</span>}
      {label}
    </motion.button>
  )
}
