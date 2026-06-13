import { useState } from 'react'
import { motion } from 'framer-motion'
import { Sparkles, ArrowRight } from 'lucide-react'
import StarField from '../components/StarField'
import EchoMascot from '../components/EchoMascot'
import { createSession } from '../api/client'
import { useSession } from '../stores/session'

interface Props { onStart: (sessionId: string, childId: string, mode?: 'path' | 'forest' | 'learn') => void }

export default function StartScreen({ onStart }: Props) {
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const setSession = useSession((s) => s.setSession)

  const handleStart = async () => {
    if (!name.trim()) return
    setLoading(true)
    setError('')
    try {
      const childId = `child_${name.trim().toLowerCase().replace(/\s+/g, '_')}`
      const { session_id } = await createSession(childId)
      setSession(session_id, childId, name.trim())
      onStart(session_id, childId, 'path')
    } catch {
      setError('Could not connect to EchoMind. Is the server running?')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100vh', display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      background: 'radial-gradient(ellipse at 50% 40%, #1A2050 0%, #0E1027 70%)',
      position: 'relative', padding: 24,
    }}>
      <StarField />

      <div style={{ position: 'relative', zIndex: 1, textAlign: 'center', maxWidth: 480, width: '100%' }}>
        {/* Logo */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          style={{
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            gap: 10, marginBottom: 40,
          }}
        >
          <Sparkles size={22} color="var(--teal)" />
          <span style={{
            fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 15,
            letterSpacing: '0.2em', color: 'var(--teal)', textTransform: 'uppercase',
          }}>
            EchoMind
          </span>
          <Sparkles size={22} color="var(--teal)" />
        </motion.div>

        {/* Mascot */}
        <motion.div
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.7, delay: 0.15, type: 'spring', stiffness: 200 }}
          style={{ marginBottom: 32 }}
        >
          <EchoMascot mood="idle" size={160} />
        </motion.div>

        {/* Headline */}
        <motion.h1
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.3 }}
          style={{
            fontFamily: 'var(--font-display)', fontWeight: 700,
            fontSize: 'clamp(28px, 5vw, 42px)', color: 'var(--cream)',
            lineHeight: 1.2, marginBottom: 8,
          }}
        >
          Ready to learn today?
        </motion.h1>
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.45 }}
          style={{ color: 'var(--muted)', fontFamily: 'var(--font-body)', fontSize: 16, marginBottom: 40 }}
        >
          Echo will guide you through letters, sounds, and more.
        </motion.p>

        {/* Input */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
          style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
        >
          <input
            type="text"
            placeholder="What's your name?"
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleStart()}
            maxLength={40}
            style={{
              background: 'rgba(78,205,196,0.07)',
              border: '1.5px solid var(--border)',
              borderRadius: 9999,
              padding: '18px 28px',
              fontSize: 18,
              fontFamily: 'var(--font-display)',
              fontWeight: 600,
              color: 'var(--cream)',
              outline: 'none',
              textAlign: 'center',
              transition: 'border-color 0.2s, box-shadow 0.2s',
            }}
            onFocus={(e) => {
              e.target.style.borderColor = 'var(--teal)'
              e.target.style.boxShadow = '0 0 0 4px var(--teal-glow)'
            }}
            onBlur={(e) => {
              e.target.style.borderColor = 'var(--border)'
              e.target.style.boxShadow = 'none'
            }}
          />

          <motion.button
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.96 }}
            transition={{ type: 'spring', stiffness: 400, damping: 20 }}
            onClick={handleStart}
            disabled={loading || !name.trim()}
            style={{
              background: name.trim()
                ? 'linear-gradient(135deg, var(--teal) 0%, var(--sage) 100%)'
                : 'rgba(78,205,196,0.2)',
              borderRadius: 9999,
              padding: '18px 32px',
              fontSize: 18,
              fontFamily: 'var(--font-display)',
              fontWeight: 700,
              color: name.trim() ? '#0E2218' : 'var(--muted)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 10,
              boxShadow: name.trim() ? '0 8px 32px var(--teal-glow)' : 'none',
              transition: 'background 0.3s, box-shadow 0.3s, color 0.3s',
              cursor: name.trim() ? 'pointer' : 'default',
              border: 'none',
            }}
          >
            {loading ? 'Starting...' : 'Start Learning'}
            {!loading && <ArrowRight size={20} />}
          </motion.button>

          {error && (
            <p style={{ color: 'var(--rose)', fontFamily: 'var(--font-label)', fontSize: 14, textAlign: 'center' }}>
              {error}
            </p>
          )}
          <motion.button
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.96 }}
            onClick={() => {
              if (!name.trim()) return
              setLoading(true)
              setError('')
              const childId = `child_${name.trim().toLowerCase().replace(/\s+/g, '_')}`
              createSession(childId).then(({ session_id }) => {
                setSession(session_id, childId, name.trim())
                onStart(session_id, childId, 'learn')
              }).catch(() => setError('Could not connect to EchoMind. Is the server running?')).finally(() => setLoading(false))
            }}
            disabled={loading || !name.trim()}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--teal)',
              fontFamily: 'var(--font-label)',
              fontSize: 13,
              cursor: name.trim() ? 'pointer' : 'default',
              textDecoration: 'underline',
              textDecorationColor: 'var(--teal)',
              textUnderlineOffset: 4,
              marginTop: 8,
            }}
          >
            Classic Mode
          </motion.button>
        </motion.div>
      </div>
    </div>
  )
}
