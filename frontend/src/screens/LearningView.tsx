import { useEffect, useRef, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Star, Zap, Shield, Activity } from 'lucide-react'
import StarField from '../components/StarField'
import EchoMascot from '../components/EchoMascot'
import AnswerBubble from '../components/AnswerBubble'
import RewardBurst from '../components/RewardBurst'
import { useSession, type RewardEvent } from '../stores/session'
import { WS_BASE, submitGrade, getGameState, getLevel } from '../api/client'

const QUESTIONS = [
  // Grade 1 — Reading & Math
  { concept: 'reading', question: 'Which word means the opposite of "hot"?',
    answers: [{ label: 'Warm', correct: false }, { label: 'Cold', correct: true }, { label: 'Bright', correct: false }, { label: 'Soft', correct: false }] },
  { concept: 'math', question: 'What is 8 + 7?',
    answers: [{ label: '13', correct: false }, { label: '16', correct: false }, { label: '15', correct: true }, { label: '14', correct: false }] },

  // Grade 2 — Grammar & Multiplication intro
  { concept: 'grammar', question: 'Which sentence uses a noun correctly?',
    answers: [{ label: 'She runs fast', correct: false }, { label: 'The dog barked', correct: true }, { label: 'He jumped high', correct: false }, { label: 'They played well', correct: false }] },
  { concept: 'math', question: 'What is 6 × 3?',
    answers: [{ label: '15', correct: false }, { label: '21', correct: false }, { label: '18', correct: true }, { label: '24', correct: false }] },

  // Grade 3 — Fractions & Science
  { concept: 'math', question: 'Which fraction is greater than 1/2?',
    answers: [{ label: '1/4', correct: false }, { label: '2/5', correct: false }, { label: '3/4', correct: true }, { label: '1/3', correct: false }] },
  { concept: 'science', question: 'What do plants need to make their own food?',
    answers: [{ label: 'Moonlight', correct: false }, { label: 'Sunlight', correct: true }, { label: 'Wind', correct: false }, { label: 'Snow', correct: false }] },

  // Grade 4 — Division & Geography
  { concept: 'math', question: 'What is 144 ÷ 12?',
    answers: [{ label: '11', correct: false }, { label: '13', correct: false }, { label: '12', correct: true }, { label: '14', correct: false }] },
  { concept: 'geography', question: 'What is the largest ocean on Earth?',
    answers: [{ label: 'Atlantic', correct: false }, { label: 'Indian', correct: false }, { label: 'Pacific', correct: true }, { label: 'Arctic', correct: false }] },

  // Grade 5 — Pre-Algebra & History
  { concept: 'math', question: 'If x + 14 = 31, what is x?',
    answers: [{ label: '15', correct: false }, { label: '17', correct: true }, { label: '19', correct: false }, { label: '16', correct: false }] },
  { concept: 'history', question: 'Which document declared the American colonies independent in 1776?',
    answers: [{ label: 'The Constitution', correct: false }, { label: 'The Bill of Rights', correct: false }, { label: 'Declaration of Independence', correct: true }, { label: 'The Magna Carta', correct: false }] },
  { concept: 'science', question: 'What is the chemical symbol for water?',
    answers: [{ label: 'WO', correct: false }, { label: 'HO', correct: false }, { label: 'H2O', correct: true }, { label: 'H2O2', correct: false }] },
  { concept: 'math', question: 'What is 15% of 200?',
    answers: [{ label: '25', correct: false }, { label: '35', correct: false }, { label: '30', correct: true }, { label: '20', correct: false }] },
]

type Mood = 'idle' | 'happy' | 'thinking' | 'celebrate'

interface Props { onEnd: () => void }

export default function LearningView({ onEnd }: Props) {
  const { sessionId, childId, sessionStars, level, multiplier, engagementScore,
    addEngagement, addReward, setGameState, setScreenSample } = useSession()

  const [qIdx, setQIdx] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const [mood, setMood] = useState<Mood>('idle')
  const [latestReward, setLatestReward] = useState<RewardEvent | null>(null)
  const [engDots, setEngDots] = useState(3)

  const signalWs = useRef<WebSocket | null>(null)
  const screenWs = useRef<WebSocket | null>(null)
  const rewardWs = useRef<WebSocket | null>(null)

  const q = QUESTIONS[qIdx % QUESTIONS.length]

  // Connect WebSockets
  useEffect(() => {
    if (!sessionId) return

    signalWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/signals`)
    signalWs.current.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data.score !== undefined) {
          addEngagement(data.score)
          setEngDots(Math.round(data.score * 5))
        }
      } catch (error) {
        void error
      }
    }

    screenWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/screen`)
    screenWs.current.onmessage = (e) => {
      try {
        const d = JSON.parse(e.data)
        setScreenSample(d.zone_accuracy ?? 0, d.miss_rate ?? 0, d.cursor_entropy ?? 0)
      } catch (error) {
        void error
      }
    }

    rewardWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/game/rewards`)
    rewardWs.current.onmessage = (e) => {
      try {
        const r: RewardEvent = JSON.parse(e.data)
        r.id = `${Date.now()}`
        addReward(r)
        setLatestReward({ ...r })
        setMood('celebrate')
        setTimeout(() => setMood('idle'), 1200)
      } catch (error) {
        void error
      }
    }

    // Poll game state every 5s
    const poll = setInterval(async () => {
      if (!childId) return
      const [gs, lv] = await Promise.all([getGameState(childId), getLevel(childId)])
      if (gs && lv) setGameState(gs.total_stars, lv.level_name, multiplier)
    }, 5000)

    return () => {
      signalWs.current?.close()
      screenWs.current?.close()
      rewardWs.current?.close()
      clearInterval(poll)
    }
  }, [sessionId, childId, multiplier, addEngagement, addReward, setGameState, setScreenSample, setLatestReward, setMood, setEngDots])

  // Send screen frame on click
  const sendScreenFrame = useCallback((zoneIdx: number, isCorrect: boolean) => {
    if (!screenWs.current || screenWs.current.readyState !== WebSocket.OPEN) return
    const ZONES = ['answer_zone', 'distractor', 'distractor', 'distractor']
    screenWs.current.send(JSON.stringify({
      session_id: sessionId,
      t: new Date().toISOString(),
      zone: ZONES[zoneIdx],
      event_type: 'click',
      x_pct: 0.25 + (zoneIdx % 2) * 0.5,
      y_pct: zoneIdx < 2 ? 0.4 : 0.7,
      dwell_ms: 0,
      is_correct_zone: isCorrect,
    }))
  }, [sessionId])

  const handleAnswer = async (answerIdx: number) => {
    if (selected !== null || !sessionId) return
    setSelected(answerIdx)
    const isCorrect = q.answers[answerIdx].correct
    sendScreenFrame(answerIdx, isCorrect)

    if (isCorrect) {
      setMood('celebrate')
      await submitGrade(sessionId, {
        session_id: sessionId,
        item_id: `item_${qIdx}`,
        concept_id: q.concept,
        outcome: 'correct',
        t: new Date().toISOString(),
      })
    } else {
      setMood('thinking')
      await submitGrade(sessionId, {
        session_id: sessionId,
        item_id: `item_${qIdx}`,
        concept_id: q.concept,
        outcome: 'incorrect',
        t: new Date().toISOString(),
      })
    }

    setTimeout(() => {
      setSelected(null)
      setMood('idle')
      setQIdx((i) => i + 1)
    }, 1400)
  }

  return (
    <div style={{
      minHeight: '100vh', display: 'flex', flexDirection: 'column',
      background: 'radial-gradient(ellipse at 50% 30%, #1A2050 0%, #0E1027 65%)',
      position: 'relative',
    }}>
      <StarField />
      <RewardBurst reward={latestReward} />

      {/* Top HUD */}
      <div style={{
        position: 'relative', zIndex: 2,
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '16px 24px',
        background: 'rgba(14,16,39,0.7)', backdropFilter: 'blur(12px)',
        borderBottom: '1px solid var(--border)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Star size={16} color="var(--amber)" fill="var(--amber)" />
          <span style={{ fontFamily: 'var(--font-label)', fontWeight: 600, color: 'var(--amber)', fontSize: 16 }}>
            {sessionStars}
          </span>
        </div>

        <div style={{
          fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: 13,
          color: 'var(--teal)', letterSpacing: '0.12em', textTransform: 'uppercase',
        }}>
          {level}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Zap size={14} color="var(--peach)" />
          <span style={{ fontFamily: 'var(--font-label)', color: 'var(--peach)', fontSize: 14, fontWeight: 600 }}>
            {multiplier}×
          </span>
          {/* Engagement dots */}
          <div style={{ display: 'flex', gap: 4, marginLeft: 12 }}>
            {Array.from({ length: 5 }, (_, i) => (
              <div key={i} style={{
                width: 8, height: 8, borderRadius: '50%',
                background: i < engDots ? 'var(--teal)' : 'rgba(78,205,196,0.15)',
                transition: 'background 0.4s',
                boxShadow: i < engDots ? '0 0 6px var(--teal-glow)' : 'none',
              }} />
            ))}
          </div>
        </div>
      </div>

      {/* Main content */}
      <div style={{
        flex: 1, position: 'relative', zIndex: 1,
        display: 'flex', flexDirection: 'column',
        alignItems: 'center', justifyContent: 'center',
        padding: '24px 24px 100px',
        gap: 32,
      }}>
        {/* Mascot */}
        <EchoMascot mood={mood} size={140} />

        {/* Question */}
        <AnimatePresence mode="wait">
          <motion.h2
            key={qIdx}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
            style={{
              fontFamily: 'var(--font-display)', fontWeight: 700,
              fontSize: 'clamp(22px, 4vw, 34px)',
              color: 'var(--cream)', textAlign: 'center',
              maxWidth: 560, lineHeight: 1.3,
            }}
          >
            {q.question}
          </motion.h2>
        </AnimatePresence>

        {/* Answer grid */}
        <AnimatePresence mode="wait">
          <motion.div
            key={qIdx}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.35, delay: 0.05 }}
            style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: 14, width: '100%', maxWidth: 520,
            }}
          >
            {q.answers.map((a, i) => (
              <AnswerBubble
                key={i}
                label={a.label}
                index={i}
                onClick={() => handleAnswer(i)}
                disabled={selected !== null}
                correct={selected === i ? a.correct : null}
              />
            ))}
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Bottom bar */}
      <div style={{
        position: 'fixed', bottom: 0, left: 0, right: 0, zIndex: 10,
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '14px 24px',
        background: 'rgba(14,16,39,0.88)', backdropFilter: 'blur(16px)',
        borderTop: '1px solid var(--border)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Activity size={14} color="var(--muted)" />
          <span style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 13 }}>
            {Math.round(engagementScore * 100)}% focus
          </span>
        </div>
        <button
          onClick={onEnd}
          style={{
            fontFamily: 'var(--font-label)', fontSize: 13, color: 'var(--muted)',
            background: 'none', border: 'none', cursor: 'pointer',
            display: 'flex', alignItems: 'center', gap: 6,
          }}
        >
          <Shield size={14} />
          End Session
        </button>
      </div>
    </div>
  )
}
