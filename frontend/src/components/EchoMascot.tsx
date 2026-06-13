import { motion } from 'framer-motion'

type Mood = 'idle' | 'happy' | 'thinking' | 'celebrate'

const GLOW: Record<Mood, string> = {
  idle:      'rgba(78,205,196,0.2)',
  happy:     'rgba(126,200,164,0.35)',
  thinking:  'rgba(244,200,66,0.25)',
  celebrate: 'rgba(255,176,133,0.4)',
}

// SVG owl mascot — no emoji
function OwlSVG({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 120 120" fill="none" xmlns="http://www.w3.org/2000/svg">
      {/* Body */}
      <ellipse cx="60" cy="72" rx="34" ry="38" fill="#2A3060"/>
      <ellipse cx="60" cy="72" rx="28" ry="32" fill="#323870"/>
      {/* Wings */}
      <ellipse cx="22" cy="80" rx="18" ry="10" fill="#1E2450" transform="rotate(-20 22 80)"/>
      <ellipse cx="98" cy="80" rx="18" ry="10" fill="#1E2450" transform="rotate(20 98 80)"/>
      {/* Head */}
      <ellipse cx="60" cy="46" rx="28" ry="26" fill="#2A3060"/>
      {/* Ear tufts */}
      <polygon points="40,24 34,10 46,20" fill="#1E2450"/>
      <polygon points="80,24 86,10 74,20" fill="#1E2450"/>
      {/* Eyes bg */}
      <circle cx="47" cy="46" r="12" fill="#F5F0E8"/>
      <circle cx="73" cy="46" r="12" fill="#F5F0E8"/>
      {/* Eyes glow ring */}
      <circle cx="47" cy="46" r="9" fill="#4ECDC4" opacity="0.3"/>
      <circle cx="73" cy="46" r="9" fill="#4ECDC4" opacity="0.3"/>
      {/* Pupils */}
      <circle cx="47" cy="46" r="7" fill="#0E1027"/>
      <circle cx="73" cy="46" r="7" fill="#0E1027"/>
      {/* Eye shine */}
      <circle cx="50" cy="43" r="2.5" fill="#F5F0E8"/>
      <circle cx="76" cy="43" r="2.5" fill="#F5F0E8"/>
      {/* Beak */}
      <polygon points="60,54 54,62 66,62" fill="#F4C842"/>
      {/* Chest pattern */}
      <ellipse cx="60" cy="82" rx="16" ry="18" fill="#3D4480" opacity="0.6"/>
      {/* Feet */}
      <ellipse cx="50" cy="108" rx="8" ry="4" fill="#F4C842"/>
      <ellipse cx="70" cy="108" rx="8" ry="4" fill="#F4C842"/>
    </svg>
  )
}

export default function EchoMascot({ mood = 'idle', size = 120 }: { mood?: Mood; size?: number }) {
  return (
    <motion.div
      animate={mood === 'celebrate'
        ? { scale: [1, 1.18, 0.95, 1.12, 1], rotate: [0, -8, 8, -4, 0] }
        : { y: [0, -10, 0] }
      }
      transition={mood === 'celebrate'
        ? { duration: 0.6, ease: 'easeInOut' }
        : { duration: 3, repeat: Infinity, ease: 'easeInOut' }
      }
      style={{
        display: 'inline-block',
        filter: `drop-shadow(0 0 28px ${GLOW[mood]})`,
        userSelect: 'none',
      }}
    >
      <OwlSVG size={size} />
    </motion.div>
  )
}
