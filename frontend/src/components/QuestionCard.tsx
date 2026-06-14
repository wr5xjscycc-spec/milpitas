import { useState } from 'react'
import { Check, X, GripVertical } from 'lucide-react'

export interface QuestionData {
  id: string
  question_type: 'multiple_choice' | 'fill_in_blank' | 'true_false' | 'sequence'
  question_text: string
  choices: string[]
  correct_answer: string
  explanation?: string
  hint?: string
}

interface Props {
  question: QuestionData
  questionNumber: number
  totalQuestions: number
  conceptLabel: string
  domainLabel: string
  onAnswer: (isCorrect: boolean) => void
}

const ORDINALS = ['1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th']

// NOTE: questionNumber / totalQuestions / conceptLabel / domainLabel remain in the
// prop signature but are intentionally not rendered here — LessonScreen owns the
// breadcrumb and "Question N of N" progress. They are not destructured to satisfy
// noUnusedLocals.
export default function QuestionCard({ question, onAnswer }: Props) {
  const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null)
  const [sequenceOrder, setSequenceOrder] = useState<string[]>([])
  const [checked, setChecked] = useState(false)
  const [isCorrect, setIsCorrect] = useState(false)

  const { question_type, question_text, choices, correct_answer, explanation, hint } = question

  const norm = (s: string) => s.toLowerCase().trim()

  // ── sequence helpers ───────────────────────────────────────────────────────
  const isSequenceComplete = question_type === 'sequence' && sequenceOrder.length === choices.length

  const handleSequenceTap = (choice: string) => {
    if (checked) return
    if (sequenceOrder.includes(choice)) {
      setSequenceOrder(sequenceOrder.filter((c) => c !== choice))
    } else {
      setSequenceOrder([...sequenceOrder, choice])
    }
  }

  // ── check answer ───────────────────────────────────────────────────────────
  const handleCheck = () => {
    if (checked) {
      // "Continue" pressed
      onAnswer(isCorrect)
      return
    }

    let correct = false
    if (question_type === 'sequence') {
      correct = norm(sequenceOrder.join(',')) === norm(correct_answer)
    } else {
      correct = norm(selectedAnswer ?? '') === norm(correct_answer)
    }
    setIsCorrect(correct)
    setChecked(true)
  }

  const handleSkip = () => {
    onAnswer(false)
  }

  // ── can submit? ────────────────────────────────────────────────────────────
  const canSubmit =
    checked ||
    (question_type === 'sequence' ? isSequenceComplete : selectedAnswer !== null)

  // ── option className builder (checked-state wins over selected) ─────────────
  const optionClass = (choice: string): string => {
    const cls = ['option']
    if (checked) {
      if (norm(choice) === norm(correct_answer)) {
        cls.push('option--correct')
      } else if (selectedAnswer === choice) {
        cls.push('option--wrong')
      }
    } else if (selectedAnswer === choice) {
      cls.push('option--selected')
    }
    return cls.join(' ')
  }

  // letter circle content: Check on correct (after check), X on the wrong pick, else the letter/label
  const letterContent = (choice: string, fallback: string) => {
    if (checked) {
      if (norm(choice) === norm(correct_answer)) return <Check size={15} />
      if (selectedAnswer === choice) return <X size={15} />
    }
    return fallback
  }

  // ── render options ─────────────────────────────────────────────────────────
  const renderOptions = () => {
    if (question_type === 'true_false') {
      return (
        <div className="stack gap-12" style={{ marginTop: 16 }}>
          {(['True', 'False'] as const).map((value) => (
            <button
              key={value}
              type="button"
              disabled={checked}
              onClick={() => !checked && setSelectedAnswer(value)}
              className={optionClass(value)}
            >
              <span className="option__letter">{letterContent(value, value.charAt(0))}</span>
              <span>{value}</span>
            </button>
          ))}
        </div>
      )
    }

    if (question_type === 'sequence') {
      return (
        <div className="stack gap-12" style={{ marginTop: 16 }}>
          {choices.map((choice) => {
            const seqIdx = sequenceOrder.indexOf(choice)
            const isOrdered = seqIdx >= 0
            // After checking, an ordered item sitting in the wrong slot gets a red tint.
            const wrongSlot =
              checked && isOrdered && norm(correct_answer.split(',')[seqIdx] ?? '') !== norm(choice)
            return (
              <button
                key={choice}
                type="button"
                disabled={checked}
                onClick={() => handleSequenceTap(choice)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 14,
                  width: '100%',
                  textAlign: 'left',
                  padding: '14px 16px',
                  borderRadius: 'var(--r-lg)',
                  border: `1.5px solid ${isOrdered ? 'var(--green)' : 'var(--border)'}`,
                  background: wrongSlot
                    ? 'var(--red-tint)'
                    : isOrdered
                      ? 'var(--green-tint)'
                      : 'var(--surface)',
                  color: 'var(--body)',
                  cursor: checked ? 'default' : 'pointer',
                  fontSize: 17,
                  transition: 'border-color var(--t-fast) var(--ease), background var(--t-fast) var(--ease)',
                }}
              >
                {isOrdered && (
                  <span
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      width: 26,
                      height: 26,
                      flexShrink: 0,
                      borderRadius: '50%',
                      background: 'var(--surface-2)',
                      border: '1.5px solid var(--border-strong)',
                      color: 'var(--green-dark)',
                      fontSize: 12,
                      fontWeight: 700,
                    }}
                  >
                    {ORDINALS[seqIdx] ?? `${seqIdx + 1}`}
                  </span>
                )}
                <span style={{ flex: 1 }}>{choice}</span>
                <GripVertical size={18} style={{ color: 'var(--muted)', flexShrink: 0 }} />
              </button>
            )
          })}
        </div>
      )
    }

    // multiple_choice and fill_in_blank — vertical list with letter circles
    return (
      <div className="stack gap-12" style={{ marginTop: 16 }}>
        {choices.map((choice, index) => {
          const letter = String.fromCharCode(65 + index)
          return (
            <button
              key={choice}
              type="button"
              disabled={checked}
              onClick={() => !checked && setSelectedAnswer(choice)}
              className={optionClass(choice)}
            >
              <span className="option__letter">{letterContent(choice, letter)}</span>
              <span>{choice}</span>
            </button>
          )
        })}
      </div>
    )
  }

  // ── feedback after check ─────────────────────────────────────────────────────
  const renderFeedback = () => {
    if (!checked) return null

    if (isCorrect) {
      return (
        <div
          aria-live="polite"
          style={{
            marginTop: 16,
            display: 'flex',
            gap: 10,
            alignItems: 'flex-start',
            color: 'var(--green-deep)',
            fontSize: 15,
            lineHeight: 1.5,
          }}
        >
          <Check size={18} style={{ color: 'var(--green)', flexShrink: 0, marginTop: 2 }} />
          <span>
            <b style={{ color: 'var(--green-dark)' }}>Correct!</b>
            {explanation && <span style={{ color: 'var(--body)' }}> {explanation}</span>}
          </span>
        </div>
      )
    }

    return (
      <div
        aria-live="polite"
        style={{
          marginTop: 16,
          display: 'flex',
          gap: 10,
          alignItems: 'flex-start',
          color: 'var(--red)',
          fontSize: 15,
          lineHeight: 1.5,
        }}
      >
        <X size={18} style={{ color: 'var(--red)', flexShrink: 0, marginTop: 2 }} />
        <span>
          <b>Correct answer: {correct_answer}</b>
          {explanation && <span style={{ color: 'var(--body)' }}> {explanation}</span>}
        </span>
      </div>
    )
  }

  // ── main render ────────────────────────────────────────────────────────────
  return (
    <div style={{ maxWidth: 720 }}>
      <div className="card" style={{ padding: 28 }}>
        <div style={{ fontSize: 26, fontWeight: 800, color: 'var(--ink)', lineHeight: 1.3 }}>
          {question_text}
        </div>

        {renderOptions()}

        {renderFeedback()}

        {/* Actions */}
        <div className="row gap-12" style={{ marginTop: 20 }}>
          <button
            type="button"
            className="btn btn--primary btn--lg"
            disabled={!canSubmit}
            onClick={handleCheck}
          >
            {checked ? 'Continue' : 'Check Answer'}
          </button>
          <button type="button" className="btn btn--ghost btn--lg" onClick={handleSkip}>
            Skip
          </button>
        </div>

        {/* Echo hint */}
        {hint && (
          <div className="echo" style={{ marginTop: 20 }}>
            <b>Echo:</b> {hint}
          </div>
        )}
      </div>
    </div>
  )
}
