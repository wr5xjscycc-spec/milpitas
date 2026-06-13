import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { motion } from 'framer-motion'
import { Calculator, BookOpen, Brain, ChevronLeft, Flame, Zap } from 'lucide-react'
import StarField from '../components/StarField'
import EchoMascot from '../components/EchoMascot'
import { getChildMastery, getChildStats } from '../api/client'

type Domain = 'math' | 'language' | 'approaches'
export type { Domain }

interface ConceptDef {
  id: string
  label: string
  prereqs: string[]
}

interface DomainDef {
  id: Domain
  title: string
  subtitle: string
  icon: 'math' | 'language' | 'approaches'
  color: string
  glow: string
  concepts: ConceptDef[]
}

interface Props {
  childId: string
  onSelectDomain: (d: Domain) => void
  onBack: () => void
}

const DOMAINS: DomainDef[] = [
  {
    id: 'math',
    title: 'Mathematics',
    subtitle: 'Numbers, shapes, sizes, and patterns',
    icon: 'math',
    color: 'var(--teal)',
    glow: 'var(--teal-glow)',
    concepts: [
      { id: 'counting_1_5', label: 'Counting 1–5', prereqs: [] },
      { id: 'counting_6_10', label: 'Counting 6–10', prereqs: ['counting_1_5'] },
      { id: 'shape_recognition', label: 'Shape Recognition', prereqs: [] },
      { id: 'size_comparison', label: 'Size Comparison', prereqs: [] },
      { id: 'pattern_recognition_ab', label: 'Patterns — AB', prereqs: ['shape_recognition'] },
      { id: 'pattern_recognition_abc', label: 'Patterns — ABC', prereqs: ['pattern_recognition_ab'] },
    ],
  },
  {
    id: 'language',
    title: 'Language & Literacy',
    subtitle: 'Sounds, words, letters, and stories',
    icon: 'language',
    color: 'var(--peach)',
    glow: 'var(--peach-glow)',
    concepts: [
      { id: 'phoneme_awareness_initial_sounds', label: 'Initial Sounds', prereqs: [] },
      { id: 'rhyme_recognition', label: 'Rhyme Recognition', prereqs: ['phoneme_awareness_initial_sounds'] },
      { id: 'vocabulary_animal_names', label: 'Animal Names', prereqs: [] },
      { id: 'vocabulary_color_names', label: 'Color Names', prereqs: [] },
      { id: 'vocabulary_action_words', label: 'Action Words', prereqs: ['vocabulary_animal_names'] },
      { id: 'letter_recognition_abcde', label: 'Letters A–E', prereqs: [] },
    ],
  },
  {
    id: 'approaches',
    title: 'Approaches to Learning',
    subtitle: 'Curiosity, persistence, and thinking habits',
    icon: 'approaches',
    color: 'var(--sage)',
    glow: 'var(--sage-glow)',
    concepts: [
      { id: 'cause_effect_physical', label: 'Cause & Effect: Physical', prereqs: [] },
      { id: 'cause_effect_social', label: 'Cause & Effect: Social', prereqs: ['cause_effect_physical'] },
      { id: 'persistence_try_again', label: 'Persistence', prereqs: [] },
      { id: 'curiosity_following', label: 'Curiosity & Exploration', prereqs: [] },
      { id: 'turn_taking_awareness', label: 'Turn-Taking', prereqs: [] },
      { id: 'sequence_understanding_first_then_last', label: 'Sequences', prereqs: ['cause_effect_physical'] },
    ],
  },
]

const ICONS: Record<DomainDef['icon'], ReactNode> = {
  math: <Calculator size={34} />,
  language: <BookOpen size={34} />,
  approaches: <Brain size={34} />,
}

export default function DomainHub({ childId, onSelectDomain, onBack }: Props) {
  const [mastery, setMastery] = useState<Record<string, string>>({})
  const [streakDays, setStreakDays] = useState(0)
  const [totalXp, setTotalXp] = useState(0)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    if (!childId) return
    const [m, s] = await Promise.all([getChildMastery(childId), getChildStats(childId)])
    setMastery(m.mastery)
    setStreakDays(s.streak_days)
    setTotalXp(s.total_xp)
    setLoading(false)
  }, [childId])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const masteredFor = (domain: DomainDef) =>
    domain.concepts.filter((concept) => mastery[concept.id] === 'mastered').length

  return (
    <div style={{
      minHeight: '100svh',
      background: 'radial-gradient(circle at 20% 8%, rgba(78,205,196,0.18), transparent 34%), radial-gradient(circle at 78% 18%, rgba(255,176,133,0.16), transparent 30%), radial-gradient(ellipse at 50% 80%, #1A2050 0%, #0E1027 72%)',
      position: 'relative',
      overflow: 'hidden',
    }}>
      <StarField />

      <header style={{
        position: 'relative', zIndex: 2, padding: '18px 20px 6px',
      }}>
        <div style={{ maxWidth: 760, margin: '0 auto' }}>
          <button
            onClick={onBack}
            aria-label="Back to learning path"
            style={{
              background: 'rgba(255,255,255,0.06)',
              border: '1px solid var(--border)',
              borderRadius: 9999,
              padding: '10px 14px',
              color: 'var(--cream)',
              fontFamily: 'var(--font-label)',
              fontWeight: 700,
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: 8,
            }}
          >
            <ChevronLeft size={18} />
            Back
          </button>

          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            style={{ textAlign: 'center', marginTop: 24 }}
          >
            <EchoMascot mood="idle" size={86} />
            <h1 style={{
              fontFamily: 'var(--font-display)',
              fontWeight: 800,
              color: 'var(--cream)',
              fontSize: 'clamp(30px, 6vw, 46px)',
              lineHeight: 1.05,
              margin: '12px 0 8px',
            }}>
              Choose your learning world
            </h1>
            <p style={{
              fontFamily: 'var(--font-label)',
              color: 'var(--muted)',
              fontSize: 15,
              margin: '0 auto',
              maxWidth: 520,
            }}>
              Pick a path and follow the glowing trail.
            </p>
          </motion.div>
        </div>
      </header>

      <main style={{
        position: 'relative', zIndex: 2,
        maxWidth: 920,
        margin: '0 auto',
        padding: '28px 20px 104px',
      }}>
        {loading ? (
          <div style={{
            color: 'var(--muted)',
            fontFamily: 'var(--font-label)',
            textAlign: 'center',
            padding: 40,
          }}>
            Warming up your path...
          </div>
        ) : (
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
            gap: 18,
          }}>
            {DOMAINS.map((domain, index) => {
              const mastered = masteredFor(domain)
              const Icon = ICONS[domain.icon]
              const isPressed = false

              return (
                <motion.button
                  key={domain.id}
                  type="button"
                  onClick={() => onSelectDomain(domain.id)}
                  whileHover={{ y: -8, scale: 1.02 }}
                  whileTap={{ scale: isPressed ? 0.98 : 1 }}
                  initial={{ opacity: 0, y: 20, rotate: index % 2 === 0 ? -1 : 1 }}
                  animate={{ opacity: 1, y: 0, rotate: 0 }}
                  transition={{ delay: 0.12 * index, type: 'spring', stiffness: 220, damping: 18 }}
                  aria-label={`Open ${domain.title} path, ${mastered} of ${domain.concepts.length} concepts mastered`}
                  style={{
                    minHeight: 260,
                    borderRadius: 30,
                    padding: 24,
                    border: `1px solid ${domain.glow.replace('0.25', '0.35')}`,
                    background: `linear-gradient(160deg, rgba(255,255,255,0.09), rgba(255,255,255,0.035)), radial-gradient(circle at 50% 0%, ${domain.glow.replace('0.25', '0.14')}, transparent 58%)`,
                    boxShadow: `0 18px 60px rgba(0,0,0,0.24), inset 0 1px 0 rgba(255,255,255,0.08)`,
                    color: 'var(--cream)',
                    cursor: 'pointer',
                    textAlign: 'left',
                    position: 'relative',
                    overflow: 'hidden',
                  }}
                >
                  <div style={{
                    position: 'absolute',
                    inset: 14,
                    borderRadius: 24,
                    border: `1px solid ${domain.glow}`,
                    pointerEvents: 'none',
                  }} />
                  <div style={{
                    width: 64,
                    height: 64,
                    borderRadius: 22,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: `linear-gradient(135deg, ${domain.color}, rgba(255,255,255,0.12))`,
                    color: '#0E2218',
                    boxShadow: `0 10px 30px ${domain.glow}`,
                    marginBottom: 24,
                  }}>
                    {Icon}
                  </div>

                  <h2 style={{
                    fontFamily: 'var(--font-display)',
                    fontWeight: 800,
                    fontSize: 25,
                    lineHeight: 1.1,
                    marginBottom: 8,
                  }}>
                    {domain.title}
                  </h2>
                  <p style={{
                    fontFamily: 'var(--font-label)',
                    color: 'var(--muted)',
                    fontSize: 14,
                    minHeight: 40,
                  }}>
                    {domain.subtitle}
                  </p>

                  <div style={{
                    marginTop: 28,
                    padding: 14,
                    borderRadius: 18,
                    background: 'rgba(0,0,0,0.18)',
                    border: `1px solid ${domain.glow}`,
                  }}>
                    <div style={{
                      fontFamily: 'var(--font-display)',
                      fontWeight: 800,
                      color: domain.color,
                      fontSize: 30,
                    }}>
                      {mastered} / {domain.concepts.length}
                    </div>
                    <div style={{
                      fontFamily: 'var(--font-label)',
                      color: 'var(--muted)',
                      fontSize: 11,
                      fontWeight: 800,
                      letterSpacing: '0.12em',
                      textTransform: 'uppercase',
                    }}>
                      concepts mastered
                    </div>
                  </div>
                </motion.button>
              )
            })}
          </div>
        )}
      </main>

      <footer style={{
        position: 'fixed',
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: 10,
        padding: '12px 20px calc(12px + env(safe-area-inset-bottom))',
        background: 'rgba(14,16,39,0.92)',
        backdropFilter: 'blur(16px)',
        borderTop: '1px solid var(--border)',
      }}>
        <div style={{
          maxWidth: 760,
          margin: '0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
        }}>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            fontFamily: 'var(--font-label)',
            fontWeight: 800,
            color: 'var(--peach)',
            fontSize: 17,
          }}>
            <Flame size={20} fill="var(--peach)" />
            <span>{streakDays}</span>
            <span style={{ color: 'var(--muted)', fontWeight: 700, fontSize: 12 }}>day streak</span>
          </div>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            fontFamily: 'var(--font-label)',
            fontWeight: 800,
            color: 'var(--amber)',
            fontSize: 17,
          }}>
            <Zap size={18} fill="var(--amber)" />
            <span>{totalXp}</span>
            <span style={{ color: 'var(--muted)', fontWeight: 700, fontSize: 12 }}>XP total</span>
          </div>
        </div>
      </footer>
    </div>
  )
}
