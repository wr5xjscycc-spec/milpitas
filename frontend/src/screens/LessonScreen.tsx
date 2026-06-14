import { useEffect, useState, useRef } from 'react'
import { ChevronRight } from 'lucide-react'
import QuestionCard, { type QuestionData } from '../components/QuestionCard'
import { submitGrade, fetchQuestions, WS_BASE } from '../api/client'
import { useSession, type RewardEvent } from '../stores/session'
import { CONCEPT_BY_ID, DOMAIN_BY_CONCEPT } from '../data/curriculum'

const TOTAL_QUESTIONS = 5

// Map raw API question types to the new QuestionData interface types
type NewQuestionType = 'multiple_choice' | 'fill_in_blank' | 'true_false' | 'sequence'

function mapQuestionType(raw: string): NewQuestionType {
  const map: Record<string, NewQuestionType> = {
    multiple_choice: 'multiple_choice',
    fill_blank: 'fill_in_blank',
    true_false: 'true_false',
    order_sequence: 'sequence',
  }
  return map[raw] ?? 'multiple_choice'
}

// Convert a raw API question to the QuestionData shape
function toQuestionData(raw: any, idx: number, conceptId: string): QuestionData {
  // The API returns: type, prompt, options, correct_index, correct_order, explanation
  const qType = mapQuestionType(raw.type as string)

  const choices: string[] = Array.isArray(raw.options) ? raw.options : []

  // Derive correct_answer string from correct_index or correct_order
  let correctAnswer = ''
  if (qType === 'sequence' && Array.isArray(raw.correct_order)) {
    // Join the correctly ordered choice labels
    correctAnswer = (raw.correct_order as number[]).map((i: number) => choices[i] ?? '').join(',')
  } else if (typeof raw.correct_index === 'number' && choices[raw.correct_index] !== undefined) {
    correctAnswer = choices[raw.correct_index]
  } else if (qType === 'true_false') {
    correctAnswer = typeof raw.correct_index === 'number' ? (raw.correct_index === 0 ? 'True' : 'False') : 'True'
  }

  return {
    id: `${conceptId}_q${idx}`,
    question_type: qType,
    question_text: raw.prompt ?? '',
    choices: qType === 'true_false' ? ['True', 'False'] : choices,
    correct_answer: correctAnswer,
    explanation: raw.explanation ?? undefined,
    hint: raw.hint ?? undefined,
  }
}

type MasteryLevel = 'not_started' | 'learning' | 'review' | 'mastered'

interface Props {
  conceptId: string
  masteryLevel?: MasteryLevel
  onComplete: (conceptId: string, correct: number, total: number) => void
  onBack: () => void
}

export default function LessonScreen({
  conceptId,
  masteryLevel = 'not_started',
  onComplete,
  onBack,
}: Props) {
  const { sessionId, addReward, addXP } = useSession()
  const [questions, setQuestions] = useState<QuestionData[]>([])
  const [qIdx, setQIdx] = useState(0)
  const [correctCount, setCorrectCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [fetchError, setFetchError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const rewardWs = useRef<WebSocket | null>(null)

  const normalizedMasteryLevel = masteryLevel ?? 'not_started'
  const conceptLabel = CONCEPT_BY_ID[conceptId]?.label ?? conceptId
  const domainLabel = DOMAIN_BY_CONCEPT[conceptId]?.shortName ?? 'General'
  const current = questions[qIdx]
  const total = questions.length || TOTAL_QUESTIONS
  const progressPct = questions.length > 0 ? Math.min(100, Math.round((qIdx / questions.length) * 100)) : 0

  // Fetch questions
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
          const mapped = (batch.questions as any[]).map((q, i) => toQuestionData(q, i, conceptId))
          setQuestions(mapped)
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
    return () => { active = false }
  }, [sessionId, conceptId, normalizedMasteryLevel])

  // WebSocket for rewards
  useEffect(() => {
    if (!sessionId) return
    rewardWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/game/rewards`)
    rewardWs.current.onmessage = (e) => {
      try {
        const r: RewardEvent = JSON.parse(e.data)
        r.id = `${Date.now()}`
        addReward(r)
      } catch (_) { void 0 }
    }
    return () => rewardWs.current?.close()
  }, [sessionId, addReward])

  const handleAnswer = (isCorrect: boolean) => {
    if (isSubmitting || !sessionId || !current) return
    setIsSubmitting(true)

    if (isCorrect) {
      addXP(10)
      setCorrectCount((c) => c + 1)
    } else {
      addXP(5)
    }

    void submitGrade(sessionId, {
      session_id: sessionId,
      item_id: current.id,
      concept_id: conceptId,
      outcome: isCorrect ? 'correct' : 'incorrect',
      t: new Date().toISOString(),
    }).catch(() => {})

    // Advance or complete
    const nextIdx = qIdx + 1
    const totalQs = questions.length || TOTAL_QUESTIONS

    if (nextIdx >= totalQs) {
      const finalCorrect = isCorrect ? correctCount + 1 : correctCount
      setIsSubmitting(false)
      onComplete(conceptId, finalCorrect, totalQs)
    } else {
      window.setTimeout(() => {
        setQIdx(nextIdx)
        setIsSubmitting(false)
      }, 300)
    }
  }

  // ── loading state ──────────────────────────────────────────────────────────
  if (loading) {
    return (
      <div className="card" style={{ maxWidth: 720, padding: 28, color: 'var(--muted)', fontSize: 15 }}>
        Loading questions...
      </div>
    )
  }

  // ── error state ────────────────────────────────────────────────────────────
  if (fetchError) {
    return (
      <div className="card" style={{ maxWidth: 720, padding: 28 }}>
        <p style={{ color: 'var(--red)', marginBottom: 18, fontSize: 15 }}>{fetchError}</p>
        <button type="button" className="btn btn--primary" onClick={onBack}>
          Back to Path
        </button>
      </div>
    )
  }

  // ── main content (inner only — AppShell renders topbar + sidebar) ────────────
  return (
    <div style={{ maxWidth: 720 }}>
      {/* Breadcrumb */}
      <div className="row gap-12" style={{ fontSize: 15, color: 'var(--muted)', marginBottom: 14 }}>
        {domainLabel} <ChevronRight size={15} /> <span style={{ color: 'var(--body)' }}>{conceptLabel}</span>
      </div>

      {/* Progress row */}
      <div className="row" style={{ gap: 16, marginBottom: 24 }}>
        <span style={{ color: 'var(--body)', whiteSpace: 'nowrap' }}>
          Question <b style={{ color: 'var(--ink)' }}>{qIdx + 1}</b> of {total}
        </span>
        <div className="progress" style={{ flex: 1 }}>
          <div className="progress__fill" style={{ transform: `scaleX(${progressPct / 100})` }} />
        </div>
      </div>

      {current ? (
        <QuestionCard
          key={current.id}
          question={current}
          questionNumber={qIdx + 1}
          totalQuestions={total}
          conceptLabel={conceptLabel}
          domainLabel={domainLabel}
          onAnswer={handleAnswer}
        />
      ) : (
        <div className="card" style={{ padding: 28, color: 'var(--muted)', fontSize: 15 }}>
          No questions available for this lesson.
        </div>
      )}
    </div>
  )
}
