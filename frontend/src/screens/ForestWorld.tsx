import { useCallback, useEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import type { ReactNode } from 'react'
import { Droplets, Leaf, Star, Wind } from 'lucide-react'
import AnswerBubble from '../components/AnswerBubble'
import EchoMascot from '../components/EchoMascot'
import RewardBurst from '../components/RewardBurst'
import StarField from '../components/StarField'
import { WS_BASE, getGameState, getLevel, submitGrade } from '../api/client'
import { useSession, type RewardEvent } from '../stores/session'

type ZoneKey = 'tree' | 'pond' | 'cloud'
type Mood = 'idle' | 'happy' | 'thinking' | 'celebrate'
type Feedback = 'correct' | 'incorrect' | null
type Overlay = 'warm' | 'quiet' | null

interface AnswerOption {
  label: string
  correct: boolean
  icon?: ReactNode
  ariaLabel?: string
}

interface ForestProblem {
  question: string
  concept: string
  visual?: ReactNode
  answers: AnswerOption[]
}

interface Props {
  onEnd: () => void
}

const ZONES: ZoneKey[] = ['tree', 'pond', 'cloud']

const COUNTING_PROBLEMS: ForestProblem[] = [
  {
    question: 'How many apples?',
    concept: 'counting_apples',
    visual: <DotCluster count={3} color="#FF7A7A" />,
    answers: [
      { label: '2', correct: false },
      { label: '3', correct: true },
      { label: '4', correct: false },
      { label: '5', correct: false },
    ],
  },
  {
    question: 'How many?',
    concept: 'counting_apples',
    visual: <DotCluster count={5} color="#FF7A7A" />,
    answers: [
      { label: '3', correct: false },
      { label: '4', correct: false },
      { label: '5', correct: true },
      { label: '6', correct: false },
    ],
  },
  {
    question: 'Count them!',
    concept: 'counting_apples',
    visual: <DotCluster count={2} color="#FF7A7A" />,
    answers: [
      { label: '1', correct: false },
      { label: '2', correct: true },
      { label: '3', correct: false },
      { label: '4', correct: false },
    ],
  },
]

const SHAPES_PROBLEMS: ForestProblem[] = [
  {
    question: 'Find the circle',
    concept: 'shapes_circle',
    visual: <ShapeIcon shape="circle" size={86} color="#4ECDC4" />,
    answers: [
      { label: '', icon: <ShapeIcon shape="circle" size={34} color="#0E2218" />, correct: true, ariaLabel: 'circle' },
      { label: '', icon: <ShapeIcon shape="square" size={34} color="#0E2218" />, correct: false, ariaLabel: 'square' },
      { label: '', icon: <ShapeIcon shape="triangle" size={34} color="#0E2218" />, correct: false, ariaLabel: 'triangle' },
      { label: '', icon: <ShapeIcon shape="diamond" size={34} color="#0E2218" />, correct: false, ariaLabel: 'diamond' },
    ],
  },
  {
    question: 'How many sides does a square have?',
    concept: 'shapes_square',
    visual: <ShapeIcon shape="square" size={86} color="#F4C842" />,
    answers: [
      { label: '3', correct: false },
      { label: '4', correct: true },
      { label: '5', correct: false },
      { label: '6', correct: false },
    ],
  },
  {
    question: 'Which is a triangle?',
    concept: 'shapes_triangle',
    visual: <ShapeIcon shape="triangle" size={86} color="#FFB085" />,
    answers: [
      { label: '', icon: <ShapeIcon shape="triangle" size={34} color="#0E2218" />, correct: true, ariaLabel: 'triangle' },
      { label: '', icon: <ShapeIcon shape="circle" size={34} color="#0E2218" />, correct: false, ariaLabel: 'circle' },
      { label: '', icon: <ShapeIcon shape="square" size={34} color="#0E2218" />, correct: false, ariaLabel: 'square' },
      { label: '', icon: <ShapeIcon shape="hexagon" size={34} color="#0E2218" />, correct: false, ariaLabel: 'hexagon' },
    ],
  },
]

const SIZE_PROBLEMS: ForestProblem[] = [
  {
    question: 'Which is bigger?',
    concept: 'size_compare',
    visual: <SizeCompare kind="bigger" />,
    answers: [
      { label: '', icon: <SizeDotIcon size="small" dots={1} />, correct: false, ariaLabel: 'small circle' },
      { label: '', icon: <SizeDotIcon size="big" dots={1} />, correct: true, ariaLabel: 'big circle' },
      { label: '', icon: <SizeDotIcon size="small" dots={2} />, correct: false, ariaLabel: 'two small dots' },
      { label: '', icon: <SizeDotIcon size="medium" dots={1} />, correct: false, ariaLabel: 'medium circle' },
    ],
  },
  {
    question: 'Which has more?',
    concept: 'size_more',
    visual: <SizeCompare kind="more" />,
    answers: [
      { label: '', icon: <SizeDotIcon size="medium" dots={2} />, correct: false, ariaLabel: 'two dots' },
      { label: '', icon: <SizeDotIcon size="medium" dots={5} />, correct: true, ariaLabel: 'five dots' },
      { label: '', icon: <SizeDotIcon size="small" dots={3} />, correct: false, ariaLabel: 'three dots' },
      { label: '', icon: <SizeDotIcon size="medium" dots={1} />, correct: false, ariaLabel: 'one dot' },
    ],
  },
  {
    question: 'Pick the small one',
    concept: 'size_small',
    visual: <SizeCompare kind="small" />,
    answers: [
      { label: '', icon: <SizeDotIcon size="big" dots={1} />, correct: false, ariaLabel: 'big circle' },
      { label: '', icon: <SizeDotIcon size="small" dots={1} />, correct: true, ariaLabel: 'small circle' },
      { label: '', icon: <SizeDotIcon size="medium" dots={1} />, correct: false, ariaLabel: 'medium circle' },
      { label: '', icon: <SizeDotIcon size="small" dots={2} />, correct: false, ariaLabel: 'two small dots' },
    ],
  },
]

function DotCluster({ count, color }: { count: number; color: string }) {
  const positions = [
    [32, 42], [68, 42], [50, 58], [28, 76], [72, 76],
  ].slice(0, count)
  return (
    <svg viewBox="0 0 100 100" width={120} height={88} aria-hidden="true">
      {positions.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r={10} fill={color} stroke="rgba(245,240,232,0.85)" strokeWidth={3} />
      ))}
    </svg>
  )
}

function ShapeIcon({ shape, size, color }: { shape: string; size: number; color: string }) {
  const common = { fill: 'none', stroke: color, strokeWidth: 7, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  if (shape === 'circle') {
    return <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="22" {...common} /></svg>
  }
  if (shape === 'square') {
    return <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true"><rect x="16" y="16" width="32" height="32" rx="6" {...common} /></svg>
  }
  if (shape === 'triangle') {
    return <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true"><path d="M32 12 54 50H10Z" {...common} /></svg>
  }
  if (shape === 'diamond') {
    return <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true"><path d="M32 10 54 32 32 54 10 32Z" {...common} /></svg>
  }
  return <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true"><path d="M20 18h24l10 14-10 14H20L10 32Z" {...common} /></svg>
}

function SizeDotIcon({ size, dots }: { size: 'small' | 'medium' | 'big'; dots: number }) {
  const radius = size === 'big' ? 18 : size === 'medium' ? 13 : 9
  const gap = size === 'big' ? 18 : 14
  const start = 32 - ((dots - 1) * gap) / 2
  return (
    <svg width={72} height={48} viewBox="0 0 72 48" aria-hidden="true">
      {Array.from({ length: dots }, (_, i) => (
        <circle key={i} cx={start + i * gap} cy={24} r={radius} fill="#4ECDC4" stroke="#F5F0E8" strokeWidth={3} />
      ))}
    </svg>
  )
}

function SizeCompare({ kind }: { kind: 'bigger' | 'more' | 'small' }) {
  if (kind === 'more') {
    return (
      <svg viewBox="0 0 160 90" width={150} height={86} aria-hidden="true">
        <g fill="#FFB085" stroke="#F5F0E8" strokeWidth={3}>
          {[34, 54, 74, 94, 114].map((x, i) => <circle key={i} cx={x} cy={30} r={8} />)}
        </g>
        <g fill="#7EC8A4" stroke="#F5F0E8" strokeWidth={3}>
          {[58, 92].map((x, i) => <circle key={i} cx={x} cy={64} r={10} />)}
        </g>
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 160 90" width={150} height={86} aria-hidden="true">
      <circle cx="54" cy={kind === 'small' ? 62 : 45} r={kind === 'small' ? 13 : 28} fill="#4ECDC4" stroke="#F5F0E8" strokeWidth={4} />
      <circle cx="112" cy={kind === 'small' ? 35 : 45} r={kind === 'small' ? 28 : 13} fill="#F4C842" stroke="#F5F0E8" strokeWidth={4} />
    </svg>
  )
}

function TreeSVG() {
  return (
    <svg viewBox="0 0 260 320" width="100%" height="100%" aria-hidden="true">
      <defs>
        <linearGradient id="trunk" x1="0" x2="1">
          <stop offset="0%" stopColor="#8B5A2B" />
          <stop offset="100%" stopColor="#C9823A" />
        </linearGradient>
      </defs>
      <path d="M118 270 C116 210 126 164 132 112 C138 166 154 212 150 270 Z" fill="url(#trunk)" />
      <path d="M126 170 C96 154 78 122 94 94 C108 68 144 74 154 104 C186 96 214 116 212 146 C210 178 174 190 150 178 C142 204 112 206 102 184 Z" fill="#2F6B3F" />
      <circle cx="92" cy="118" r="26" fill="#3F7E4A" />
      <circle cx="142" cy="92" r="34" fill="#3D8A50" />
      <circle cx="184" cy="130" r="29" fill="#2F6B3F" />
      {[76, 132, 166, 194, 112].map((x, i) => (
        <circle key={i} cx={x} cy={[124, 92, 112, 150, 146][i]} r={7} fill="#FF7A7A" stroke="#F5F0E8" strokeWidth={2} />
      ))}
    </svg>
  )
}

function PondSVG() {
  return (
    <svg viewBox="0 0 300 150" width="100%" height="100%" aria-hidden="true">
      <defs>
        <linearGradient id="pond" x1="0" x2="1" y1="0" y2="1">
          <stop offset="0%" stopColor="#4ECDC4" stopOpacity="0.9" />
          <stop offset="100%" stopColor="#225C8C" stopOpacity="0.95" />
        </linearGradient>
      </defs>
      <ellipse cx="150" cy="76" rx="132" ry="54" fill="url(#pond)" stroke="#7EC8A4" strokeWidth={6} />
      <ellipse cx="92" cy="70" rx="34" ry="12" fill="#7EC8A4" opacity={0.9} />
      <ellipse cx="190" cy="88" rx="30" ry="10" fill="#7EC8A4" opacity={0.85} />
      <path d="M62 48 C96 34 128 36 158 46" stroke="#F5F0E8" strokeOpacity={0.35} strokeWidth={4} fill="none" />
      <path d="M176 104 C204 112 232 108 250 96" stroke="#F5F0E8" strokeOpacity={0.3} strokeWidth={4} fill="none" />
    </svg>
  )
}

function CloudSVG() {
  return (
    <svg viewBox="0 0 220 130" width="100%" height="100%" aria-hidden="true">
      <path
        d="M62 92h96c24 0 42-17 42-38 0-20-16-36-36-36-8-22-28-34-52-28-18 4-32 18-38 36C48 30 30 48 30 70c0 12 10 22 22 22h10Z"
        fill="#DCE8FF"
        opacity={0.94}
      />
      <path d="M70 82h80" stroke="#4ECDC4" strokeWidth={7} strokeLinecap="round" opacity={0.55} />
    </svg>
  )
}

export default function ForestWorld({ onEnd }: Props) {
  const { sessionId, childId, sessionStars, level, multiplier, engagementScore,
    addEngagement, addReward, setGameState } = useSession()

  const [activeZone, setActiveZone] = useState<ZoneKey | null>(null)
  const [zoneProgress, setZoneProgress] = useState<Record<ZoneKey, number>>({ tree: 0, pond: 0, cloud: 0 })
  const [questionIdx, setQuestionIdx] = useState<Record<ZoneKey, number>>({ tree: 0, pond: 0, cloud: 0 })
  const [complete, setComplete] = useState(false)
  const [selected, setSelected] = useState<number | null>(null)
  const [feedback, setFeedback] = useState<Feedback>(null)
  const [mood, setMood] = useState<Mood>('idle')
  const [latestReward, setLatestReward] = useState<RewardEvent | null>(null)
  const [overlay, setOverlay] = useState<Overlay>(null)
  const [pulsePaused, setPulsePaused] = useState(false)
  const [mascotCentered, setMascotCentered] = useState(false)
  const [rhythmPulse, setRhythmPulse] = useState(false)
  const [engDots, setEngDots] = useState(3)

  const signalWs = useRef<WebSocket | null>(null)
  const rewardWs = useRef<WebSocket | null>(null)
  const modalityWs = useRef<WebSocket | null>(null)
  const timers = useRef<ReturnType<typeof setTimeout>[]>([])

  const schedule = useCallback((fn: () => void, delay: number) => {
    const id = setTimeout(() => {
      fn()
      timers.current = timers.current.filter((timer) => timer !== id)
    }, delay)
    timers.current.push(id)
  }, [])

  const setTransient = useCallback((setter: (value: boolean) => void, duration: number) => {
    setter(true)
    schedule(() => setter(false), duration)
  }, [schedule])

  useEffect(() => {
    return () => timers.current.forEach(clearTimeout)
  }, [])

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

    rewardWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/game/rewards`)
    rewardWs.current.onmessage = (e) => {
      try {
        const r: RewardEvent = JSON.parse(e.data)
        const reward = {
          ...r,
          id: r.id || `${Date.now()}`,
          stars: r.stars ?? 1,
          message: r.message || 'Nice work!',
          multiplier: r.multiplier ?? 1,
          ts: r.ts || new Date().toISOString(),
        }
        addReward(reward)
        setLatestReward(reward)
        setMood('celebrate')
        schedule(() => setMood('idle'), 1200)
      } catch (error) {
        void error
      }
    }

    modalityWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/modality`)
    modalityWs.current.onmessage = (e) => {
      try {
        const d = JSON.parse(e.data)
        if (d.channel === 'color_flood') {
          setOverlay('warm')
          schedule(() => setOverlay(null), 3000)
        }
        if (d.channel === 'quiet_reset') {
          setOverlay('quiet')
          setPulsePaused(true)
          schedule(() => {
            setOverlay(null)
            setPulsePaused(false)
          }, 4000)
        }
        if (d.channel === 'character_led') {
          setTransient(setMascotCentered, 5000)
        }
        if (d.channel === 'rhythm_led') {
          setTransient(setRhythmPulse, 8000)
        }
      } catch (error) {
        void error
      }
    }

    const poll = setInterval(async () => {
      if (!childId) return
      const [gs, lv] = await Promise.all([getGameState(childId), getLevel(childId)])
      if (gs && lv) setGameState(gs.total_stars, lv.level_name, multiplier)
    }, 5000)

    return () => {
      signalWs.current?.close()
      rewardWs.current?.close()
      modalityWs.current?.close()
      clearInterval(poll)
    }
  }, [sessionId, childId, multiplier, addEngagement, addReward, setGameState, schedule, setTransient])

  const openZone = useCallback((zone: ZoneKey) => {
    if (zoneProgress[zone] >= 3) return
    setActiveZone(zone)
    setSelected(null)
    setFeedback(null)
  }, [zoneProgress])

  const currentProblem = activeZone ? getProblem(activeZone, questionIdx[activeZone]) : null

  const handleAnswer = async (answerIdx: number) => {
    if (!activeZone || selected !== null || !sessionId || !currentProblem) return
    const answer = currentProblem.answers[answerIdx]
    setSelected(answerIdx)
    setFeedback(answer.correct ? 'correct' : 'incorrect')
    setMood(answer.correct ? 'celebrate' : 'thinking')

    try {
      await submitGrade(sessionId, {
        session_id: sessionId,
        item_id: `${activeZone}_${questionIdx[activeZone]}_${answerIdx}`,
        concept_id: currentProblem.concept,
        outcome: answer.correct ? 'correct' : 'incorrect',
        t: new Date().toISOString(),
      })
    } catch (error) {
      void error
    }

    if (answer.correct) {
      let nextProgress = 0
      setZoneProgress((prev) => {
        nextProgress = prev[activeZone] + 1
        return { ...prev, [activeZone]: nextProgress }
      })
      setQuestionIdx((prev) => ({
        ...prev,
        [activeZone]: (prev[activeZone] + 1) % getProblems(activeZone).length,
      }))
      schedule(() => {
        setSelected(null)
        setFeedback(null)
        setMood('idle')
        setActiveZone(null)
        if (nextProgress >= 3 && ZONES.every((z) => z === activeZone || zoneProgress[z] >= 3)) {
          setComplete(true)
          return
        }
        if (nextProgress >= 3) openNextZone(activeZone)
      }, 850)
      return
    }

    schedule(() => {
      setSelected(null)
      setFeedback(null)
      setMood('idle')
    }, 900)
  }

  const openNextZone = (zone: ZoneKey) => {
    const idx = ZONES.indexOf(zone)
    const next = ZONES[idx + 1]
    if (next) schedule(() => openZone(next), 450)
  }

  return (
    <div style={{
      minHeight: '100svh', position: 'relative', overflow: 'hidden',
      background: 'radial-gradient(ellipse at 50% 80%, #0D2B1A 0%, #0E1027 70%)',
      color: 'var(--cream)',
    }}>
      <StarField />
      <RewardBurst reward={latestReward} />

      <AnimatePresence>
        {rhythmPulse && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              position: 'fixed', inset: 12, zIndex: 35, pointerEvents: 'none',
              borderRadius: 34, border: '4px solid var(--teal)',
              boxShadow: '0 0 0 8px var(--teal-glow), 0 0 42px var(--teal-glow)',
            }}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {overlay && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              position: 'fixed', inset: 0, zIndex: 34, pointerEvents: 'none',
              background: overlay === 'warm' ? 'rgba(244,200,66,0.22)' : 'rgba(10,20,54,0.72)',
              backdropFilter: overlay === 'quiet' ? 'blur(2px)' : 'none',
            }}
          />
        )}
      </AnimatePresence>

      <motion.div
        animate={mascotCentered ? { left: '50%', top: '50%', scale: 1.5 } : { left: '12%', top: 96, scale: 1 }}
        transition={{ type: 'spring', stiffness: 260, damping: 24 }}
        style={{
          position: 'fixed', zIndex: 8, transform: 'translate(-50%, -50%)',
          pointerEvents: 'none', filter: 'drop-shadow(0 0 28px rgba(78,205,196,0.35))',
        }}
      >
        <EchoMascot mood={mood} size={118} />
      </motion.div>

      <div style={{
        position: 'relative', zIndex: 2, minHeight: '100svh',
        display: 'flex', flexDirection: 'column', justifyContent: 'space-between',
        padding: '22px 28px 34px',
      }}>
        <header style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          gap: 12, padding: '12px 16px', borderRadius: 9999,
          background: 'rgba(14,16,39,0.62)', border: '1px solid var(--border)',
          backdropFilter: 'blur(16px)', maxWidth: 620,
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Star size={18} color="var(--amber)" fill="var(--amber)" />
            <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 18, color: 'var(--amber)' }}>{sessionStars}</span>
            <span style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 13 }}>{level}</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            {Array.from({ length: 5 }, (_, i) => (
              <span key={i} style={{
                width: 8, height: 8, borderRadius: 9999,
                background: i < engDots ? 'var(--teal)' : 'rgba(78,205,196,0.16)',
                boxShadow: i < engDots ? '0 0 8px var(--teal-glow)' : 'none',
              }} />
            ))}
            <span style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 12 }}>{Math.round(engagementScore * 100)}%</span>
            <span style={{ fontFamily: 'var(--font-label)', color: 'var(--peach)', fontSize: 12 }}>{multiplier}×</span>
          </div>
        </header>

        <main style={{ position: 'relative', flex: 1, minHeight: 560 }}>
          <ZoneButton
            label="Apple Tree"
            icon={<Leaf size={24} color="#0E2218" />}
            progress={zoneProgress.tree}
            complete={zoneProgress.tree >= 3}
            paused={pulsePaused}
            onClick={() => openZone('tree')}
            position={{ left: '13%', top: '36%' }}
            size={{ width: 286, height: 330 }}
          >
            <TreeSVG />
          </ZoneButton>

          <ZoneButton
            label="Pond"
            icon={<Droplets size={24} color="#0E2218" />}
            progress={zoneProgress.pond}
            complete={zoneProgress.pond >= 3}
            paused={pulsePaused}
            onClick={() => openZone('pond')}
            position={{ left: '50%', top: '68%' }}
            size={{ width: 310, height: 170 }}
          >
            <PondSVG />
          </ZoneButton>

          <ZoneButton
            label="Cloud"
            icon={<Wind size={24} color="#0E2218" />}
            progress={zoneProgress.cloud}
            complete={zoneProgress.cloud >= 3}
            paused={pulsePaused}
            onClick={() => openZone('cloud')}
            position={{ left: '82%', top: '22%' }}
            size={{ width: 230, height: 150 }}
          >
            <CloudSVG />
          </ZoneButton>
        </main>

        <footer style={{
          display: 'flex', justifyContent: 'center', gap: 10, paddingBottom: 8,
        }}>
          {ZONES.map((zone) => (
            <button
              key={zone}
              onClick={() => openZone(zone)}
              disabled={zoneProgress[zone] >= 3}
              style={{
                background: 'rgba(14,16,39,0.7)', border: '1px solid var(--border)',
                borderRadius: 9999, padding: '8px 14px', color: zoneProgress[zone] >= 3 ? 'var(--amber)' : 'var(--muted)',
                fontFamily: 'var(--font-label)', fontSize: 12, cursor: zoneProgress[zone] >= 3 ? 'default' : 'pointer',
              }}
            >
              {zone}
            </button>
          ))}
        </footer>
      </div>

      <AnimatePresence>
        {activeZone && currentProblem && (
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Forest exercise"
            initial={{ y: '100%' }}
            animate={{ y: 0 }}
            exit={{ y: '100%' }}
            transition={{ type: 'spring', stiffness: 360, damping: 30 }}
            style={{
              position: 'fixed', left: 0, right: 0, bottom: 0, zIndex: 80,
              background: 'var(--bg-raised)', borderTopLeftRadius: 34, borderTopRightRadius: 34,
              border: feedback === 'correct' ? '3px solid var(--sage)' : feedback === 'incorrect' ? '3px solid var(--rose)' : '1px solid var(--border)',
              boxShadow: feedback === 'correct' ? '0 0 38px rgba(126,200,164,0.35)' : feedback === 'incorrect' ? '0 0 38px rgba(232,160,191,0.35)' : '0 -18px 60px rgba(0,0,0,0.38)',
              padding: '22px 22px max(22px, env(safe-area-inset-bottom))',
            }}
          >
            <motion.div
              animate={feedback === 'incorrect' ? { x: [-8, 8, -6, 6, 0] } : {}}
              transition={{ duration: 0.32 }}
            >
              {currentProblem.visual && (
                <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 10 }}>
                  {currentProblem.visual}
                </div>
              )}
              <h2 style={{
                fontFamily: 'var(--font-display)', fontWeight: 700,
                fontSize: 'clamp(20px, 4vw, 32px)', color: 'var(--cream)',
                lineHeight: 1.2, textAlign: 'center', margin: '0 0 18px',
              }}>
                {currentProblem.question}
              </h2>
              <div style={{
                display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14,
                maxWidth: 520, margin: '0 auto',
              }}>
                {currentProblem.answers.map((answer, idx) => (
                  <AnswerBubble
                    key={idx}
                    label={answer.label}
                    ariaLabel={answer.ariaLabel}
                    icon={answer.icon}
                    index={idx}
                    onClick={() => handleAnswer(idx)}
                    disabled={selected !== null}
                    correct={selected === idx ? answer.correct : null}
                  />
                ))}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {complete && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              position: 'fixed', inset: 0, zIndex: 120,
              display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
              background: 'radial-gradient(ellipse at 50% 45%, rgba(244,200,66,0.24), rgba(14,16,39,0.96) 62%)',
              padding: 28, textAlign: 'center',
            }}
          >
            {Array.from({ length: 18 }, (_, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, scale: 0.2, x: 0, y: 0 }}
                animate={{
                  opacity: [0, 1, 0],
                  scale: [0.2, 1.25, 0.8],
                  x: Math.cos(i * 0.9) * 190,
                  y: Math.sin(i * 0.9) * 150,
                }}
                transition={{ duration: 1.4, delay: i * 0.035, ease: 'easeOut' }}
                style={{ position: 'absolute' }}
              >
                <Star size={28} color="var(--amber)" fill="var(--amber)" />
              </motion.div>
            ))}
            <motion.div
              initial={{ opacity: 0, y: 24, scale: 0.88 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ type: 'spring', stiffness: 260, damping: 24 }}
              style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 18 }}
            >
              <EchoMascot mood="celebrate" size={170} />
              <h1 style={{
                fontFamily: 'var(--font-display)', fontWeight: 800,
                fontSize: 'clamp(34px, 7vw, 72px)', color: 'var(--amber)',
                margin: 0, textShadow: '0 0 30px var(--amber-glow)',
              }}>
                Amazing!
              </h1>
              <button
                onClick={onEnd}
                style={{
                  background: 'linear-gradient(135deg, var(--teal), var(--sage))',
                  border: 'none', borderRadius: 9999, padding: '16px 30px',
                  fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: 18,
                  color: '#0E2218', cursor: 'pointer', boxShadow: '0 10px 34px var(--teal-glow)',
                }}
              >
                See how you did
              </button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function ZoneButton({
  children, label, icon, progress, complete, paused, onClick, position, size,
}: {
  children: ReactNode
  label: string
  icon: ReactNode
  progress: number
  complete: boolean
  paused: boolean
  onClick: () => void
  position: { left: string; top: string }
  size: { width: number; height: number }
}) {
  return (
    <motion.button
      aria-label={label}
      animate={paused ? { scale: 1 } : { scale: complete ? [1, 1.025, 1] : [1, 1.05, 1] }}
      transition={paused ? { duration: 0.2 } : { duration: complete ? 2.4 : 1.8, repeat: Infinity, ease: 'easeInOut' }}
      whileHover={{ y: -6 }}
      whileTap={{ scale: 0.96 }}
      onClick={onClick}
      style={{
        position: 'absolute', left: position.left, top: position.top,
        width: size.width, height: size.height, transform: 'translate(-50%, -50%)',
        background: complete ? 'rgba(244,200,66,0.16)' : 'rgba(14,16,39,0.28)',
        border: complete ? '3px solid var(--amber)' : '2px solid rgba(245,240,232,0.16)',
        borderRadius: 34, cursor: complete ? 'default' : 'pointer',
        boxShadow: complete ? '0 0 36px var(--amber-glow), inset 0 0 28px rgba(244,200,66,0.12)' : '0 18px 50px rgba(0,0,0,0.22)',
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
        gap: 8, color: 'var(--cream)', overflow: 'visible',
      }}
    >
      <span style={{
        position: 'absolute', top: -34, width: 54, height: 54, borderRadius: 9999,
        background: complete ? 'var(--amber)' : 'rgba(245,240,232,0.92)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        boxShadow: complete ? '0 0 24px var(--amber-glow)' : '0 8px 24px rgba(0,0,0,0.24)',
      }}>
        {icon}
      </span>
      <div style={{ position: 'relative', width: '88%', height: '84%' }}>{children}</div>
      <div style={{ display: 'flex', gap: 6 }}>
        {Array.from({ length: 3 }, (_, i) => (
          <Star key={i} size={16} color={i < progress ? 'var(--amber)' : 'rgba(245,240,232,0.22)'} fill={i < progress ? 'var(--amber)' : 'transparent'} />
        ))}
      </div>
    </motion.button>
  )
}

function getProblems(zone: ZoneKey) {
  if (zone === 'tree') return COUNTING_PROBLEMS
  if (zone === 'pond') return SHAPES_PROBLEMS
  return SIZE_PROBLEMS
}

function getProblem(zone: ZoneKey, idx: number) {
  const problems = getProblems(zone)
  return problems[idx % problems.length]
}
