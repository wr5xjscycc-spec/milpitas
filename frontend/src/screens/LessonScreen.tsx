import { useEffect, useState, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, ArrowRight } from 'lucide-react'
import StarField from '../components/StarField'
import EchoMascot from '../components/EchoMascot'
import RewardBurst from '../components/RewardBurst'
import QuestionCard, { type GeneratedQuestion } from '../components/QuestionCard'
import XPFloatUp from '../components/XPFloatUp'
import { submitGrade, fetchQuestions } from '../api/client'
import { useSession, type RewardEvent } from '../stores/session'
import { WS_BASE } from '../api/client'

const TOTAL_QUESTIONS = 5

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

type MasteryLevel = 'not_started' | 'learning' | 'review' | 'mastered'
type Mood = 'idle' | 'happy' | 'thinking' | 'celebrate'

interface Props {
  conceptId: string
  masteryLevel?: MasteryLevel
  onComplete: (conceptId: string, correctCount: number, total: number) => void
  onBack: () => void
}



export default function LessonScreen({ conceptId, masteryLevel = 'not_started', onComplete, onBack }: Props) {
  const { sessionId, addReward, addXP } = useSession()
  const [questions, setQuestions] = useState<GeneratedQuestion[]>([])
  const [qIdx, setQIdx] = useState(0)
  const [correctCount, setCorrectCount] = useState(0)
  const [mood, setMood] = useState<Mood>('idle')
  const [latestReward, setLatestReward] = useState<RewardEvent | null>(null)
  const [loading, setLoading] = useState(true)
  const [fetchError, setFetchError] = useState<string | null>(null)
  const [showContinue, setShowContinue] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [xpFloatVisible, setXpFloatVisible] = useState(false)
  const [xpFloatKey, setXpFloatKey] = useState(0)
  const rewardWs = useRef<WebSocket | null>(null)
  const normalizedMasteryLevel = masteryLevel ?? 'not_started'
  const current = questions[qIdx]
  const isLast = qIdx >= TOTAL_QUESTIONS - 1

  useEffect(() => {
    let active = true

    const load = async () => {
      if (!sessionId) {
        setLoading(false)
        return
      }

      setLoading(true)
      setFetchError(null)

      try {
        const batch = await fetchQuestions(sessionId, conceptId, normalizedMasteryLevel, [])
        if (active) {
          setQuestions(batch.questions)
          setLoading(false)
        }
      } catch (_) {
        if (active) {
          setQuestions([])
          setFetchError('Could not load questions. Please try again.')
          setLoading(false)
        }
      }
    }

    void load()

    return () => {
      active = false
    }
  }, [sessionId, conceptId, normalizedMasteryLevel])

  useEffect(() => {
    if (!sessionId) return
    rewardWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/game/rewards`)
    rewardWs.current.onmessage = (e) => {
      try {
        const r: RewardEvent = JSON.parse(e.data)
        r.id = `${Date.now()}`
        addReward(r)
        setLatestReward({ ...r })
      } catch (_) { void 0 }
    }
    return () => rewardWs.current?.close()
  }, [sessionId, addReward])

  const triggerXPFloat = () => {
    setXpFloatKey((key) => key + 1)
    setXpFloatVisible(false)
    window.requestAnimationFrame(() => setXpFloatVisible(true))
    window.setTimeout(() => setXpFloatVisible(false), 1100)
  }

  const submitAnswer = async (correct: boolean) => {
    if (isSubmitting || !sessionId || !current) return

    setIsSubmitting(true)

    if (correct) {
      addXP(10)
      setCorrectCount((count) => count + 1)
      setMood('celebrate')
      triggerXPFloat()
    } else {
      addXP(5)
      setMood('thinking')
    }

    await submitGrade(sessionId, {
      session_id: sessionId,
      item_id: `gen_${conceptId}_q${qIdx}`,
      concept_id: conceptId,
      outcome: correct ? 'correct' : 'incorrect',
      t: new Date().toISOString(),
    }).catch(() => {})

    window.setTimeout(() => setShowContinue(true), 600)
    setIsSubmitting(false)
  }

  const handleAnswer = (correct: boolean) => {
    void submitAnswer(correct)
  }

  const handleContinue = () => {
    if (isLast) {
      onComplete(conceptId, correctCount, TOTAL_QUESTIONS)
      return
    }

    setShowContinue(false)
    setMood('idle')
    setQIdx((idx) => idx + 1)
  }

  if (loading) {
    return (
      <div style={{
        minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: '#0E1027',
      }}>
        <span style={{ color: 'var(--muted)', fontFamily: 'var(--font-label)' }}>Loading questions...</span>
      </div>
    )
  }

  if (fetchError) {
    return (
      <div style={{
        minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: '#0E1027', padding: 24,
      }}>
        <div style={{
          maxWidth: 420, textAlign: 'center',
          background: 'rgba(248,113,113,0.12)', border: '1px solid rgba(248,113,113,0.28)',
          borderRadius: 20, padding: 24,
        }}>
          <p style={{ fontFamily: 'var(--font-label)', color: '#ffe0e0', marginBottom: 18 }}>{fetchError}</p>
          <button
            onClick={onBack}
            style={{
              background: 'linear-gradient(135deg, var(--teal), var(--sage))',
              border: 'none', borderRadius: 9999, padding: '13px 22px',
              fontFamily: 'var(--font-display)', fontWeight: 800, color: '#0E2218',
              cursor: 'pointer',
            }}
          >
            Back to Path
          </button>
        </div>
      </div>
    )
  }

  const progressPct = Math.min(100, Math.round((qIdx / TOTAL_QUESTIONS) * 100))
  const conceptLabel = CONCEPT_LABELS[conceptId] ?? conceptId

  return (
    <div style={{
      minHeight: '100vh', display: 'flex', flexDirection: 'column',
      background: 'radial-gradient(ellipse at 50% 30%, #1A2050 0%, #0E1027 65%)',
      position: 'relative',
    }}>
      <StarField />
      <RewardBurst reward={latestReward} />

      <div style={{
        position: 'relative', zIndex: 2,
        padding: '14px 20px 10px',
        background: 'rgba(14,16,39,0.8)', backdropFilter: 'blur(12px)',
        borderBottom: '1px solid var(--border)',
      }}>
        <div style={{ maxWidth: 560, margin: '0 auto' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
            <button
              onClick={onBack}
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', display: 'flex', alignItems: 'center', gap: 4 }}
              aria-label="Back to path"
            >
              <X size={16} />
            </button>

            <span style={{ fontFamily: 'var(--font-label)', fontWeight: 700, fontSize: 11, color: 'var(--teal)', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
              {conceptLabel}
            </span>

            <span style={{ fontFamily: 'var(--font-label)', fontWeight: 700, fontSize: 11, color: 'var(--amber)' }}>
              {qIdx + 1} / {TOTAL_QUESTIONS}
            </span>
          </div>

          <div style={{ height: 7, background: 'rgba(255,255,255,0.08)', borderRadius: 9999, overflow: 'hidden' }}>
            <motion.div
              animate={{ width: `${progressPct}%` }}
              transition={{ duration: 0.4 }}
              style={{ height: '100%', background: 'linear-gradient(90deg, var(--teal), var(--sage))', borderRadius: 9999 }}
            />
          </div>
        </div>
      </div>

      <div style={{
        flex: 1, display: 'flex', flexDirection: 'column',
        alignItems: 'center', justifyContent: 'center',
        padding: '24px 20px 100px', gap: 28,
        position: 'relative', zIndex: 1,
      }}>
        <EchoMascot mood={mood} size={120} />

        {current ? (
          <AnimatePresence mode="wait">
            <motion.div
              key={qIdx}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14 }}
              transition={{ duration: 0.3 }}
              style={{ width: '100%', maxWidth: 540, display: 'flex', flexDirection: 'column', gap: 18, position: 'relative' }}
            >
              <QuestionCard question={current} onAnswer={handleAnswer} />
              <XPFloatUp key={xpFloatKey} xp={10} visible={xpFloatVisible} />
            </motion.div>
          </AnimatePresence>
        ) : (
          <div style={{ textAlign: 'center', color: 'var(--muted)', fontFamily: 'var(--font-label)' }}>
            No questions available for this lesson.
          </div>
        )}
      </div>

      <AnimatePresence>
        {showContinue && (
          <motion.div
            initial={{ y: 80, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 80, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 280, damping: 26 }}
            style={{
              position: 'fixed', bottom: 0, left: 0, right: 0, zIndex: 20,
              padding: '16px 20px 24px',
              background: 'rgba(14,16,39,0.96)', backdropFilter: 'blur(16px)',
              borderTop: '1px solid var(--border)',
            }}
          >
            <button
              onClick={handleContinue}
              disabled={isSubmitting}
              style={{
                width: '100%', maxWidth: 540, margin: '0 auto',
                background: 'linear-gradient(135deg, var(--teal) 0%, var(--sage) 100%)',
                border: 'none', borderRadius: 9999,
                padding: '16px 24px',
                fontFamily: 'var(--font-display)', fontWeight: 700,
                fontSize: 17, color: '#0E2218',
                cursor: isSubmitting ? 'default' : 'pointer',
                display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
                boxShadow: '0 6px 24px var(--teal-glow)',
                opacity: isSubmitting ? 0.65 : 1,
              }}
            >
              {isLast ? 'Finish' : 'Continue'}
              <ArrowRight size={18} />
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
