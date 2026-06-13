import { useCallback, useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { ChevronLeft, Crown, Flame, Lock, Sparkles, Zap } from 'lucide-react'
import StarField from '../components/StarField'
import { getChildMastery, getChildStats } from '../api/client'

type Domain = 'math' | 'language' | 'approaches'
type NodeStatus = 'locked' | 'available' | 'in_progress' | 'mastered'

interface ConceptDef {
  id: string
  label: string
  prereqs: string[]
}

interface DomainDef {
  id: Domain
  title: string
  emoji: string
  color: string
  glow: string
  concepts: ConceptDef[]
}

interface Props {
  domain: Domain
  childId: string
  mastery: Record<string, string>
  onSelectConcept: (conceptId: string) => void
  onBack: () => void
}

const MATH: ConceptDef[] = [
  { id: 'counting_1_5', label: 'Counting 1–5', prereqs: [] },
  { id: 'counting_6_10', label: 'Counting 6–10', prereqs: ['counting_1_5'] },
  { id: 'shape_recognition', label: 'Shape Recognition', prereqs: [] },
  { id: 'size_comparison', label: 'Size Comparison', prereqs: [] },
  { id: 'pattern_recognition_ab', label: 'Patterns — AB', prereqs: ['shape_recognition'] },
  { id: 'pattern_recognition_abc', label: 'Patterns — ABC', prereqs: ['pattern_recognition_ab'] },
]

const LANG: ConceptDef[] = [
  { id: 'phoneme_awareness_initial_sounds', label: 'Initial Sounds', prereqs: [] },
  { id: 'rhyme_recognition', label: 'Rhyme Recognition', prereqs: ['phoneme_awareness_initial_sounds'] },
  { id: 'vocabulary_animal_names', label: 'Animal Names', prereqs: [] },
  { id: 'vocabulary_color_names', label: 'Color Names', prereqs: [] },
  { id: 'vocabulary_action_words', label: 'Action Words', prereqs: ['vocabulary_animal_names'] },
  { id: 'letter_recognition_abcde', label: 'Letters A–E', prereqs: [] },
]

const APPROACHES: ConceptDef[] = [
  { id: 'cause_effect_physical', label: 'Cause & Effect: Physical', prereqs: [] },
  { id: 'cause_effect_social', label: 'Cause & Effect: Social', prereqs: ['cause_effect_physical'] },
  { id: 'persistence_try_again', label: 'Persistence', prereqs: [] },
  { id: 'curiosity_following', label: 'Curiosity & Exploration', prereqs: [] },
  { id: 'turn_taking_awareness', label: 'Turn-Taking', prereqs: [] },
  { id: 'sequence_understanding_first_then_last', label: 'Sequences', prereqs: ['cause_effect_physical'] },
]

const DOMAIN_CONFIG: Record<Domain, DomainDef> = {
  math: {
    id: 'math',
    title: 'Mathematics',
    emoji: '🧮',
    color: 'var(--teal)',
    glow: 'var(--teal-glow)',
    concepts: MATH,
  },
  language: {
    id: 'language',
    title: 'Language & Literacy',
    emoji: '📚',
    color: 'var(--peach)',
    glow: 'var(--peach-glow)',
    concepts: LANG,
  },
  approaches: {
    id: 'approaches',
    title: 'Approaches to Learning',
    emoji: '🌱',
    color: 'var(--sage)',
    glow: 'var(--sage-glow)',
    concepts: APPROACHES,
  },
}

const STATUS_COPY: Record<NodeStatus, { label: string; color: string }> = {
  locked: { label: 'Locked', color: 'var(--muted)' },
  available: { label: 'Start', color: 'var(--teal)' },
  in_progress: { label: 'In progress', color: 'var(--peach)' },
  mastered: { label: 'Mastered', color: 'var(--sage)' },
}

function getMasteryValue(id: string, mastery: Record<string, string>) {
  return mastery[id] ?? 'not_started'
}

function isPrereqsMet(concept: ConceptDef, mastery: Record<string, string>) {
  return concept.prereqs.every((prereq) => getMasteryValue(prereq, mastery) === 'mastered')
}

function getNodeStatus(concept: ConceptDef, mastery: Record<string, string>): NodeStatus {
  const current = getMasteryValue(concept.id, mastery)
  if (current === 'mastered') return 'mastered'
  if (!isPrereqsMet(concept, mastery)) return 'locked'
  if (current === 'learning' || current === 'review') return 'in_progress'
  return 'available'
}

export default function SnakePath({ domain, childId, mastery, onSelectConcept, onBack }: Props) {
  const config = DOMAIN_CONFIG[domain]
  const [localMastery, setLocalMastery] = useState<Record<string, string>>(mastery)
  const [streakDays, setStreakDays] = useState(0)
  const [totalXp, setTotalXp] = useState(0)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    if (!childId) return
    const [m, s] = await Promise.all([getChildMastery(childId), getChildStats(childId)])
    setLocalMastery(m.mastery)
    setStreakDays(s.streak_days)
    setTotalXp(s.total_xp)
    setLoading(false)
  }, [childId])

  useEffect(() => {
    setLocalMastery(mastery)
  }, [mastery])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const masteredCount = useMemo(
    () => config.concepts.filter((concept) => getMasteryValue(concept.id, localMastery) === 'mastered').length,
    [config.concepts, localMastery]
  )

  const handleNodePress = (concept: ConceptDef, status: NodeStatus) => {
    if (status === 'locked') {
      alert('Complete the earlier concept first.')
      return
    }
    onSelectConcept(concept.id)
  }

  return (
    <div style={{
      minHeight: '100svh',
      background: 'radial-gradient(circle at 18% 0%, rgba(78,205,196,0.16), transparent 28%), radial-gradient(circle at 82% 14%, rgba(255,176,133,0.14), transparent 30%), radial-gradient(ellipse at 50% 100%, #1A2050 0%, #0E1027 72%)',
      position: 'relative',
      overflow: 'hidden',
    }}>
      <StarField />

      <header style={{
        position: 'sticky',
        top: 0,
        zIndex: 12,
        background: 'rgba(14,16,39,0.88)',
        backdropFilter: 'blur(16px)',
        borderBottom: '1px solid var(--border)',
      }}>
        <div style={{ maxWidth: 680, margin: '0 auto', padding: '16px 20px 12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
            <button
              onClick={onBack}
              aria-label="Back to domain hub"
              style={{
                background: 'rgba(255,255,255,0.06)',
                border: '1px solid var(--border)',
                borderRadius: 9999,
                padding: '10px 14px',
                color: 'var(--cream)',
                fontFamily: 'var(--font-label)',
                fontWeight: 800,
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <ChevronLeft size={18} />
              Back
            </button>
            <div style={{ textAlign: 'center' }}>
              <div style={{
                fontFamily: 'var(--font-display)',
                fontWeight: 800,
                color: 'var(--cream)',
                fontSize: 18,
              }}>
                {config.emoji} {config.title}
              </div>
              <div style={{
                fontFamily: 'var(--font-label)',
                color: 'var(--muted)',
                fontSize: 11,
                fontWeight: 800,
                letterSpacing: '0.12em',
                textTransform: 'uppercase',
              }}>
                {masteredCount} / {config.concepts.length} mastered
              </div>
            </div>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              fontFamily: 'var(--font-label)',
              fontWeight: 800,
              color: 'var(--amber)',
              fontSize: 14,
            }}>
              <Zap size={16} fill="var(--amber)" />
              {totalXp}
            </div>
          </div>
        </div>
      </header>

      <main style={{
        position: 'relative',
        zIndex: 2,
        minHeight: '100svh',
        overflowY: 'auto',
        paddingBottom: 112,
      }}>
        {loading ? (
          <div style={{
            textAlign: 'center',
            color: 'var(--muted)',
            fontFamily: 'var(--font-label)',
            padding: 56,
          }}>
            Drawing the path...
          </div>
        ) : (
          <div style={{ maxWidth: 680, margin: '0 auto', padding: '18px 18px 32px', position: 'relative' }}>
            <svg
              viewBox="0 0 100 1050"
              preserveAspectRatio="none"
              aria-hidden="true"
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: 1050,
                overflow: 'visible',
                pointerEvents: 'none',
              }}
            >
              <motion.path
                d="M 30 88 C 72 145 72 205 30 262 S 72 382 30 439 S 72 559 30 616 S 72 736 30 793 S 72 913 30 970"
                fill="none"
                pathLength={1}
                initial={{ pathLength: 0, opacity: 0 }}
                animate={{ pathLength: 1, opacity: 1 }}
                transition={{ duration: 0.9, ease: 'easeInOut' }}
                stroke={config.color}
                strokeOpacity={0.28}
                strokeWidth={18}
                strokeLinecap="round"
              />
              <motion.path
                d="M 30 88 C 72 145 72 205 30 262 S 72 382 30 439 S 72 559 30 616 S 72 736 30 793 S 72 913 30 970"
                fill="none"
                pathLength={1}
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 0.9, delay: 0.15, ease: 'easeInOut' }}
                stroke={config.color}
                strokeOpacity={0.9}
                strokeWidth={7}
                strokeLinecap="round"
              />
            </svg>

            {config.concepts.map((concept, index) => {
              const status = getNodeStatus(concept, localMastery)
              const copy = STATUS_COPY[status]
              const x = index % 2 === 0 ? 30 : 70
              const isInteractive = status !== 'locked'
              const labelId = `node-${concept.id}`

              return (
                <div
                  key={concept.id}
                  style={{
                    position: 'relative',
                    minHeight: 147,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: x <= 30 ? 'flex-start' : 'flex-end',
                  }}
                >
                  <div style={{
                    width: '34%',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 14,
                    justifyContent: x <= 30 ? 'flex-start' : 'flex-end',
                  }}>
                    {x <= 30 && (
                      <div style={{ width: '48%', paddingRight: 12 }}>
                        <div style={{
                          fontFamily: 'var(--font-display)',
                          fontWeight: 800,
                          color: status === 'locked' ? 'var(--muted)' : 'var(--cream)',
                          fontSize: 18,
                          lineHeight: 1.15,
                        }}>
                          {concept.label}
                        </div>
                        <div style={{
                          marginTop: 6,
                          fontFamily: 'var(--font-label)',
                          color: copy.color,
                          fontSize: 11,
                          fontWeight: 800,
                          letterSpacing: '0.08em',
                          textTransform: 'uppercase',
                        }}>
                          {copy.label}
                        </div>
                      </div>
                    )}

                    <button
                      id={labelId}
                      type="button"
                      aria-labelledby={labelId}
                      aria-disabled={!isInteractive}
                      onClick={() => handleNodePress(concept, status)}
                      style={{
                        width: 82,
                        height: 82,
                        borderRadius: 9999,
                        border: `2px solid ${status === 'locked' ? 'rgba(168,164,192,0.28)' : config.color}`,
                        background: status === 'locked'
                          ? 'rgba(168,164,192,0.12)'
                          : status === 'mastered'
                            ? 'linear-gradient(135deg, #FFE08A, #F4C842)'
                            : status === 'in_progress'
                              ? `linear-gradient(90deg, ${config.color} 0 54%, rgba(255,255,255,0.08) 54% 100%)`
                              : 'rgba(255,255,255,0.08)',
                        color: status === 'locked' ? 'var(--muted)' : '#0E2218',
                        cursor: isInteractive ? 'pointer' : 'default',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        boxShadow: status === 'available'
                          ? `0 0 0 8px ${config.glow}, 0 0 34px ${config.glow}`
                          : status === 'mastered'
                            ? '0 0 0 8px rgba(244,200,66,0.18), 0 0 34px rgba(244,200,66,0.35)'
                            : status === 'in_progress'
                              ? `0 0 22px ${config.glow}`
                              : 'none',
                        position: 'relative',
                        overflow: 'hidden',
                      }}
                    >
                      {status === 'available' && (
                        <motion.div
                          aria-hidden="true"
                          animate={{ scale: [1, 1.22, 1], opacity: [0.78, 0.12, 0.78] }}
                          transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
                          style={{
                            position: 'absolute',
                            inset: -12,
                            borderRadius: 9999,
                            border: `3px solid ${config.color}`,
                          }}
                        />
                      )}

                      {status === 'mastered' && (
                        <motion.div
                          aria-hidden="true"
                          animate={{ x: ['-120%', '120%'] }}
                          transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
                          style={{
                            position: 'absolute',
                            top: 0,
                            bottom: 0,
                            width: '42%',
                            background: 'linear-gradient(90deg, transparent, rgba(255,255,255,0.72), transparent)',
                            transform: 'skewX(-12deg)',
                          }}
                        />
                      )}

                      {status === 'locked' && <Lock size={28} color="var(--muted)" />}
                      {status === 'available' && <Sparkles size={28} color={config.color} />}
                      {status === 'in_progress' && (
                        <div style={{ position: 'relative', display: 'inline-flex' }}>
                          <Crown size={30} color={config.color} fill={config.color} />
                          <div style={{
                            position: 'absolute',
                            inset: 0,
                            background: 'linear-gradient(90deg, rgba(14,16,39,0.9) 55%, transparent 55%)',
                          }} />
                        </div>
                      )}
                      {status === 'mastered' && <Crown size={30} color="#0E2218" fill="#0E2218" />}
                    </button>

                    {x > 30 && (
                      <div style={{ width: '48%', paddingLeft: 12 }}>
                        <div style={{
                          fontFamily: 'var(--font-display)',
                          fontWeight: 800,
                          color: status === 'locked' ? 'var(--muted)' : 'var(--cream)',
                          fontSize: 18,
                          lineHeight: 1.15,
                        }}>
                          {concept.label}
                        </div>
                        <div style={{
                          marginTop: 6,
                          fontFamily: 'var(--font-label)',
                          color: copy.color,
                          fontSize: 11,
                          fontWeight: 800,
                          letterSpacing: '0.08em',
                          textTransform: 'uppercase',
                        }}>
                          {copy.label}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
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
          maxWidth: 680,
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
            fontSize: 16,
          }}>
            <Flame size={18} fill="var(--peach)" />
            {streakDays}
          </div>
          <div style={{
            fontFamily: 'var(--font-label)',
            color: 'var(--muted)',
            fontSize: 12,
            fontWeight: 800,
          }}>
            Tap a glowing or crowned node
          </div>
          <div style={{
            fontFamily: 'var(--font-label)',
            color: 'var(--amber)',
            fontSize: 12,
            fontWeight: 800,
          }}>
            {masteredCount}/6
          </div>
        </div>
      </footer>
    </div>
  )
}
