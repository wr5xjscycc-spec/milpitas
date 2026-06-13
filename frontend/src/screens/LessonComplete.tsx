import { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Star, Zap, ArrowRight, BarChart2, Flame } from 'lucide-react'
import StarField from '../components/StarField'
import EchoMascot from '../components/EchoMascot'
import { getChildStats } from '../api/client'

const CONCEPT_LABELS: Record<string, string> = {
  counting_1_5: 'Counting 1–5',
  counting_6_10: 'Counting 6–10',
  shape_recognition: 'Shape Recognition',
  size_comparison: 'Size Comparison',
  pattern_recognition_ab: 'Patterns — AB',
  pattern_recognition_abc: 'Patterns — ABC',
  phoneme_awareness_initial_sounds: 'Initial Sounds',
  rhyme_recognition: 'Rhyme Recognition',
  vocabulary_animal_names: 'Animal Names',
  vocabulary_color_names: 'Color Names',
  vocabulary_action_words: 'Action Words',
  letter_recognition_abcde: 'Letters A–E',
  cause_effect_physical: 'Cause & Effect: Physical',
  cause_effect_social: 'Cause & Effect: Social',
  persistence_try_again: 'Persistence',
  curiosity_following: 'Curiosity & Exploration',
  turn_taking_awareness: 'Turn-Taking',
  sequence_understanding_first_then_last: 'Sequences',
}

interface Props {
  childId: string
  conceptId: string
  correctCount: number
  total: number
  xpEarned: number
  onKeepGoing: () => void
  onViewResults: () => void
}

export default function LessonComplete({ childId, conceptId, correctCount, total, xpEarned, onKeepGoing, onViewResults }: Props) {
  const [currentStreak, setCurrentStreak] = useState(0)
  const pct = total > 0 ? correctCount / total : 0
  const label = CONCEPT_LABELS[conceptId] ?? conceptId
  const isMilestone = currentStreak === 3 || currentStreak === 7 || currentStreak === 14

  const refreshStats = useCallback(async () => {
    if (!childId) return
    const stats = await getChildStats(childId)
    setCurrentStreak(stats.streak_days)
  }, [childId])

  useEffect(() => {
    void refreshStats()
  }, [refreshStats])

  const stars = pct >= 0.8 ? 3 : pct >= 0.5 ? 2 : 1

  return (
    <div style={{
      minHeight: '100vh', display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      background: 'radial-gradient(ellipse at 50% 30%, #1A2050 0%, #0E1027 70%)',
      position: 'relative', padding: '24px 20px',
    }}>
      <StarField />

      {isMilestone && (
        <motion.div
          role="status"
          aria-live="polite"
          initial={{ opacity: 0, scale: 0.88 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.88 }}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 50,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 24,
            background: 'rgba(14,16,39,0.72)',
            backdropFilter: 'blur(10px)',
          }}
        >
          <motion.div
            animate={{ y: [0, -10, 0], rotate: [0, -2, 2, 0] }}
            transition={{ duration: 1.2, repeat: Infinity, ease: 'easeInOut' }}
            style={{
              maxWidth: 360,
              borderRadius: 30,
              padding: 28,
              textAlign: 'center',
              background: 'linear-gradient(160deg, rgba(255,176,133,0.22), rgba(78,205,196,0.12))',
              border: '1px solid rgba(255,176,133,0.42)',
              boxShadow: '0 24px 80px rgba(0,0,0,0.36), 0 0 48px var(--peach-glow)',
            }}
          >
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, color: 'var(--peach)', fontSize: 20, marginBottom: 8 }}>
              Streak milestone!
            </div>
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, color: 'var(--cream)', fontSize: 56, lineHeight: 1 }}>
              {currentStreak}
            </div>
            <div style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', marginTop: 10 }}>
              {currentStreak} day streak — keep going!
            </div>
          </motion.div>
        </motion.div>
      )}

      <div style={{ position: 'relative', zIndex: 1, textAlign: 'center', maxWidth: 440, width: '100%' }}>
        {/* Star burst */}
        <div style={{ position: 'relative', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', marginBottom: 24 }}>
          {[-1, 0, 1].map((offset, i) => (
            <motion.div
              key={i}
              initial={{ scale: 0, rotate: offset * 20 }}
              animate={{ scale: 1, rotate: offset * 14 }}
              transition={{ delay: 0.1 + i * 0.1, type: 'spring', stiffness: 300, damping: 18 }}
              style={{
                position: i === 1 ? 'relative' : 'absolute',
                left: i === 0 ? -44 : i === 2 ? 44 : undefined,
                top: i !== 1 ? 12 : undefined,
                zIndex: i === 1 ? 1 : 0,
              }}
            >
              <Star
                size={i === 1 ? 72 : 52}
                color="var(--amber)"
                fill={i < stars ? 'var(--amber)' : 'none'}
              />
            </motion.div>
          ))}
        </div>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
        >
          <EchoMascot mood="celebrate" size={100} />
        </motion.div>

        <motion.h1
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
          style={{
            fontFamily: 'var(--font-display)', fontWeight: 700,
            fontSize: 'clamp(28px, 5vw, 38px)', color: 'var(--cream)',
            margin: '20px 0 6px',
          }}
        >
          Lesson Complete!
        </motion.h1>

        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.6 }}
          style={{ fontFamily: 'var(--font-label)', color: 'var(--teal)', fontSize: 14, marginBottom: 28 }}
        >
          {label}
        </motion.p>

        {/* Stats row */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.65 }}
          style={{
            display: 'flex',
            alignItems: 'stretch',
            flexWrap: 'wrap',
            gap: 12,
            marginBottom: 32,
          }}
        >
          <div style={{
            flex: 1, background: 'rgba(78,205,196,0.08)', border: '1px solid rgba(78,205,196,0.18)',
            borderRadius: 12, padding: '14px 8px', textAlign: 'center',
          }}>
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 26, color: 'var(--cream)' }}>
              {correctCount}/{total}
            </div>
            <div style={{ fontFamily: 'var(--font-label)', fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>
              correct
            </div>
          </div>

          <div style={{
            flex: 1, background: 'rgba(244,200,66,0.08)', border: '1px solid rgba(244,200,66,0.18)',
            borderRadius: 12, padding: '14px 8px', textAlign: 'center',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <Zap size={18} color="var(--amber)" />
              <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 26, color: 'var(--amber)' }}>
                +{xpEarned}
              </span>
            </div>
            <div style={{ fontFamily: 'var(--font-label)', fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>
              XP earned
            </div>
          </div>

          <div style={{
            flex: 1, background: 'rgba(126,200,164,0.08)', border: '1px solid rgba(126,200,164,0.18)',
            borderRadius: 12, padding: '14px 8px', textAlign: 'center',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <Flame size={18} color="var(--peach)" fill="var(--peach)" />
              <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 26, color: 'var(--peach)' }}>
                {currentStreak}
              </span>
            </div>
            <div style={{ fontFamily: 'var(--font-label)', fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>
              current streak
            </div>
          </div>

          <div style={{
            flex: 1, background: 'rgba(126,200,164,0.08)', border: '1px solid rgba(126,200,164,0.18)',
            borderRadius: 12, padding: '14px 8px', textAlign: 'center',
          }}>
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 18, color: 'var(--sage)' }}>
              {pct >= 0.8 ? 'Mastered' : pct >= 0.5 ? 'Learning' : 'Try Again'}
            </div>
            <div style={{ fontFamily: 'var(--font-label)', fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>
              status
            </div>
          </div>
        </motion.div>

        {/* Buttons */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.75 }}
          style={{ display: 'flex', flexDirection: 'column', gap: 12 }}
        >
          <motion.button
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.96 }}
            onClick={onKeepGoing}
            style={{
              background: 'linear-gradient(135deg, var(--teal) 0%, var(--sage) 100%)',
              border: 'none', borderRadius: 9999,
              padding: '17px 28px',
              fontFamily: 'var(--font-display)', fontWeight: 700,
              fontSize: 17, color: '#0E2218',
              cursor: 'pointer',
              display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
              boxShadow: '0 6px 24px var(--teal-glow)',
            }}
          >
            Keep Going
            <ArrowRight size={18} />
          </motion.button>

          <button
            onClick={onViewResults}
            style={{
              background: 'none', border: 'none', cursor: 'pointer',
              fontFamily: 'var(--font-label)', fontSize: 13, color: 'var(--muted)',
              display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
              textDecoration: 'underline', textDecorationColor: 'rgba(255,255,255,0.2)',
              textUnderlineOffset: 4,
            }}
          >
            <BarChart2 size={14} />
            View Results
          </button>
        </motion.div>
      </div>
    </div>
  )
}
