import { useEffect, useState, useCallback } from 'react'
import { motion } from 'framer-motion'
import { Lock, CheckCircle, ChevronRight, Flame, Zap, BookOpen, Calculator, Brain } from 'lucide-react'
import StarField from '../components/StarField'
import { getChildMastery, getChildStats } from '../api/client'
import { useSession } from '../stores/session'

interface ConceptDef {
  id: string
  label: string
  prereqs: string[]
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

const SECTIONS = [
  { title: 'Mathematics', icon: Calculator, color: 'var(--teal)', concepts: MATH },
  { title: 'Language & Literacy', icon: BookOpen, color: 'var(--peach)', concepts: LANG },
  { title: 'Approaches to Learning', icon: Brain, color: 'var(--sage)', concepts: APPROACHES },
]

type Status = 'locked' | 'start' | 'learning' | 'mastered' | 'review'

function getStatus(id: string, prereqs: string[], mastery: Record<string, string>): Status {
  const current = mastery[id] ?? 'not_started'
  if (current === 'mastered') return 'mastered'
  if (current === 'review') return 'review'
  const locked = prereqs.some((p) => (mastery[p] ?? 'not_started') !== 'mastered')
  if (locked) return 'locked'
  if (current === 'learning') return 'learning'
  return 'start'
}

interface StatusBadgeProps { status: Status }
function StatusBadge({ status }: StatusBadgeProps) {
  const cfg: Record<Status, { label: string; bg: string; color: string }> = {
    locked:   { label: 'Locked',      bg: 'rgba(255,255,255,0.06)', color: 'var(--muted)' },
    start:    { label: 'Start',       bg: 'rgba(78,205,196,0.15)',  color: 'var(--teal)' },
    learning: { label: 'In Progress', bg: 'rgba(255,176,133,0.18)', color: 'var(--peach)' },
    mastered: { label: 'Mastered',    bg: 'rgba(126,200,164,0.18)', color: 'var(--sage)' },
    review:   { label: 'Review',      bg: 'rgba(244,200,66,0.15)',  color: 'var(--amber)' },
  }
  const c = cfg[status]
  return (
    <span style={{
      background: c.bg, color: c.color,
      fontFamily: 'var(--font-label)', fontSize: 11, fontWeight: 700,
      padding: '3px 10px', borderRadius: 9999,
      letterSpacing: '0.06em', textTransform: 'uppercase',
    }}>
      {c.label}
    </span>
  )
}

interface Props { onSelectConcept: (conceptId: string) => void; onEnd: () => void }

export default function PathScreen({ onSelectConcept, onEnd }: Props) {
  const { childId, childName } = useSession()
  const [mastery, setMastery] = useState<Record<string, string>>({})
  const [stats, setStats] = useState({ streak_days: 0, total_xp: 0, level_name: 'Seedling', xp_to_next: 50 })
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    if (!childId) return
    const [m, s] = await Promise.all([getChildMastery(childId), getChildStats(childId)])
    setMastery(m.mastery)
    setStats({ streak_days: s.streak_days, total_xp: s.total_xp, level_name: s.level_name, xp_to_next: s.xp_to_next })
    setLoading(false)
  }, [childId])

  useEffect(() => { void refresh() }, [refresh])

  const masteredCount = Object.values(mastery).filter((v) => v === 'mastered').length
  const xpPct = Math.min(100, Math.round((stats.total_xp / (stats.total_xp + stats.xp_to_next)) * 100))

  return (
    <div style={{
      minHeight: '100vh',
      background: 'radial-gradient(ellipse at 50% 20%, #1A2050 0%, #0E1027 70%)',
      position: 'relative',
    }}>
      <StarField />

      {/* Header */}
      <div style={{
        position: 'sticky', top: 0, zIndex: 10,
        background: 'rgba(14,16,39,0.92)', backdropFilter: 'blur(16px)',
        borderBottom: '1px solid var(--border)',
        padding: '14px 20px',
      }}>
        <div style={{ maxWidth: 600, margin: '0 auto' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
            <div>
              <div style={{ fontFamily: 'var(--font-display)', fontWeight: 700, color: 'var(--cream)', fontSize: 18 }}>
                {childName || 'Learner'}
              </div>
              <div style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 12 }}>
                {stats.level_name} · {masteredCount} / 18 mastered
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
              {stats.streak_days > 0 && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <Flame size={16} color="var(--peach)" fill="var(--peach)" />
                  <span style={{ fontFamily: 'var(--font-label)', fontWeight: 700, color: 'var(--peach)', fontSize: 15 }}>
                    {stats.streak_days}
                  </span>
                </div>
              )}
              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Zap size={15} color="var(--amber)" />
                <span style={{ fontFamily: 'var(--font-label)', fontWeight: 700, color: 'var(--amber)', fontSize: 15 }}>
                  {stats.total_xp} XP
                </span>
              </div>
            </div>
          </div>

          {/* XP bar */}
          <div style={{ height: 6, background: 'rgba(255,255,255,0.08)', borderRadius: 9999, overflow: 'hidden' }}>
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${xpPct}%` }}
              transition={{ duration: 0.8, ease: 'easeOut' }}
              style={{ height: '100%', background: 'linear-gradient(90deg, var(--teal), var(--sage))', borderRadius: 9999 }}
            />
          </div>
          <div style={{
            display: 'flex', justifyContent: 'space-between',
            fontFamily: 'var(--font-label)', fontSize: 10, color: 'var(--muted)', marginTop: 3,
          }}>
            <span>{stats.total_xp} XP</span>
            <span>{stats.xp_to_next} to next level</span>
          </div>
        </div>
      </div>

      {/* Concept sections */}
      <div style={{ maxWidth: 600, margin: '0 auto', padding: '20px 16px 100px' }}>
        {loading ? (
          <div style={{ textAlign: 'center', color: 'var(--muted)', fontFamily: 'var(--font-label)', padding: 40 }}>
            Loading your path...
          </div>
        ) : (
          SECTIONS.map((section, si) => {
            const Icon = section.icon
            return (
              <div key={section.title} style={{ marginBottom: 32 }}>
                <div style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  marginBottom: 12,
                }}>
                  <Icon size={16} color={section.color} />
                  <span style={{
                    fontFamily: 'var(--font-label)', fontWeight: 700, fontSize: 11,
                    color: section.color, letterSpacing: '0.14em', textTransform: 'uppercase',
                  }}>
                    {section.title}
                  </span>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {section.concepts.map((concept, ci) => {
                    const status = getStatus(concept.id, concept.prereqs, mastery)
                    const isLocked = status === 'locked'
                    const isMastered = status === 'mastered'

                    return (
                      <motion.div
                        key={concept.id}
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: si * 0.04 + ci * 0.04 }}
                        onClick={() => !isLocked && onSelectConcept(concept.id)}
                        style={{
                          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                          padding: '14px 16px',
                          background: isMastered
                            ? 'rgba(126,200,164,0.08)'
                            : isLocked
                              ? 'rgba(255,255,255,0.03)'
                              : 'rgba(78,205,196,0.06)',
                          border: `1px solid ${isMastered ? 'rgba(126,200,164,0.2)' : isLocked ? 'var(--border)' : 'rgba(78,205,196,0.18)'}`,
                          borderRadius: 12,
                          cursor: isLocked ? 'default' : 'pointer',
                          opacity: isLocked ? 0.5 : 1,
                          transition: 'background 0.15s, border-color 0.15s',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                          <div style={{
                            width: 36, height: 36, borderRadius: '50%',
                            background: isMastered ? 'rgba(126,200,164,0.15)' : isLocked ? 'rgba(255,255,255,0.05)' : 'rgba(78,205,196,0.12)',
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            flexShrink: 0,
                          }}>
                            {isMastered
                              ? <CheckCircle size={18} color="var(--sage)" />
                              : isLocked
                                ? <Lock size={16} color="var(--muted)" />
                                : <ChevronRight size={18} color="var(--teal)" />
                            }
                          </div>
                          <span style={{
                            fontFamily: 'var(--font-display)', fontWeight: 600,
                            fontSize: 15, color: isLocked ? 'var(--muted)' : 'var(--cream)',
                          }}>
                            {concept.label}
                          </span>
                        </div>
                        <StatusBadge status={status} />
                      </motion.div>
                    )
                  })}
                </div>
              </div>
            )
          })
        )}
      </div>

      {/* Bottom bar */}
      <div style={{
        position: 'fixed', bottom: 0, left: 0, right: 0, zIndex: 10,
        background: 'rgba(14,16,39,0.92)', backdropFilter: 'blur(16px)',
        borderTop: '1px solid var(--border)',
        padding: '12px 20px',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      }}>
        <span style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 12 }}>
          Tap a skill to start a lesson
        </span>
        <button
          onClick={onEnd}
          style={{
            fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--muted)',
            background: 'none', border: 'none', cursor: 'pointer',
          }}
        >
          End Session
        </button>
      </div>
    </div>
  )
}
