import { useEffect } from 'react'
import type { CSSProperties } from 'react'
import { motion } from 'framer-motion'

interface Props {
  days: number
  onDismiss: () => void
}

const CONFETTI = Array.from({ length: 34 }, (_, i) => ({
  id: i,
  left: `${(i * 37) % 100}vw`,
  drift: `${(i % 9 - 4) * 18}px`,
  color: ['#4ECDC4', '#7EC8A4', '#F4C842', '#FF6B9D', '#FBBF24'][i % 5],
  delay: `${(i % 12) * 0.06}s`,
  duration: `${2.2 + (i % 5) * 0.18}s`,
  size: `${8 + (i % 5) * 3}px`,
}))

export default function StreakCelebration({ days, onDismiss }: Props) {
  useEffect(() => {
    const id = window.setTimeout(onDismiss, 3000)
    return () => window.clearTimeout(id)
  }, [onDismiss])

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      onClick={onDismiss}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 300,
        display: 'grid',
        placeItems: 'center',
        background: 'radial-gradient(ellipse at center, rgba(251,191,36,0.28) 0%, rgba(14,16,39,0.96) 68%)',
        cursor: 'pointer',
        overflow: 'hidden',
      }}
    >
      <style>{`
        @keyframes streak-confetti-fall {
          0% { transform: translate3d(0, -20vh, 0) rotate(0deg); opacity: 0; }
          12% { opacity: 1; }
          100% { transform: translate3d(var(--drift), 112vh, 0) rotate(720deg); opacity: 0; }
        }
      `}</style>

      {CONFETTI.map((piece) => (
        <div
          key={piece.id}
          style={{
            '--drift': piece.drift,
            position: 'absolute',
            top: '-12vh',
            left: piece.left,
            width: piece.size,
            height: piece.size,
            borderRadius: piece.id % 3 === 0 ? '999px' : '4px',
            background: piece.color,
            boxShadow: `0 0 16px ${piece.color}`,
            opacity: 0.9,
            animation: `streak-confetti-fall ${piece.duration} linear ${piece.delay} infinite`,
          } as CSSProperties}
        />
      ))}

      <motion.div
        initial={{ scale: 0.7, y: 24 }}
        animate={{ scale: 1, y: 0 }}
        transition={{ type: 'spring', stiffness: 260, damping: 22 }}
        style={{
          position: 'relative',
          zIndex: 1,
          textAlign: 'center',
          padding: '34px 28px',
          borderRadius: 32,
          background: 'rgba(14,16,39,0.72)',
          border: '2px solid rgba(251,191,36,0.55)',
          boxShadow: '0 0 60px rgba(251,191,36,0.22)',
          backdropFilter: 'blur(14px)',
        }}
      >
        <div style={{ fontSize: 'clamp(72px, 18vw, 132px)', lineHeight: 1 }}>🔥</div>
        <h1 style={{
          fontFamily: 'var(--font-display)',
          fontWeight: 800,
          fontSize: 'clamp(30px, 8vw, 58px)',
          color: 'var(--streak-gold)',
          margin: '12px 0 8px',
          textShadow: '0 0 28px rgba(251,191,36,0.45)',
        }}>
          {days} day streak!
        </h1>
        <p style={{ fontFamily: 'var(--font-label)', color: 'var(--cream)', fontSize: 16 }}>
          Tap to keep learning
        </p>
        <button
          onClick={onDismiss}
          style={{
            marginTop: 22,
            background: 'linear-gradient(135deg, var(--streak-gold), var(--amber))',
            border: 'none',
            borderRadius: 9999,
            padding: '13px 24px',
            fontFamily: 'var(--font-display)',
            fontWeight: 800,
            fontSize: 16,
            color: '#2A2006',
            cursor: 'pointer',
            boxShadow: '0 10px 28px rgba(251,191,36,0.3)',
          }}
        >
          Continue
        </button>
      </motion.div>
    </motion.div>
  )
}
