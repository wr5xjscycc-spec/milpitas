import { motion, AnimatePresence } from 'framer-motion'
import { Star } from 'lucide-react'
import type { RewardEvent } from '../stores/session'

export default function RewardBurst({ reward }: { reward: RewardEvent | null }) {
  return (
    <AnimatePresence>
      {reward && (
        <motion.div
          key={reward.id}
          initial={{ opacity: 0, scale: 0.6, y: 40 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.8, y: -30 }}
          transition={{ type: 'spring', stiffness: 380, damping: 22 }}
          style={{
            position: 'fixed',
            bottom: 120,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 100,
            background: 'rgba(14,16,39,0.92)',
            border: '1.5px solid var(--amber)',
            borderRadius: 9999,
            padding: '14px 32px',
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            backdropFilter: 'blur(12px)',
            boxShadow: '0 8px 40px rgba(244,200,66,0.25)',
          }}
        >
          <Star size={26} color="var(--amber)" fill="var(--amber)" />
          <div>
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 700, color: 'var(--amber)', fontSize: 18 }}>
              {reward.message}
            </div>
            <div style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 13 }}>
              +{reward.stars} stars · {reward.multiplier}× multiplier
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
