import { AnimatePresence, motion } from 'framer-motion'

interface Props {
  xp: number
  visible: boolean
}

export default function XPFloatUp({ xp, visible }: Props) {
  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          key={xp}
          initial={{ opacity: 0, y: 0, scale: 0.8 }}
          animate={{ opacity: 1, y: -72, scale: 1.15 }}
          exit={{ opacity: 0, y: -84, scale: 1.05 }}
          transition={{ duration: 1, ease: 'easeOut' }}
          style={{
            position: 'absolute',
            top: 0,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 40,
            pointerEvents: 'none',
            fontFamily: 'var(--font-display)',
            fontWeight: 800,
            fontSize: 28,
            color: 'var(--amber)',
            textShadow: '0 0 18px rgba(244,200,66,0.65)',
          }}
        >
          +{xp} XP
        </motion.div>
      )}
    </AnimatePresence>
  )
}
