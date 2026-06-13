import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'

export interface GeneratedQuestion {
  type: 'multiple_choice' | 'fill_blank' | 'true_false' | 'order_sequence'
  prompt: string
  options: string[]
  correct_index: number | null
  correct_order: number[] | null
  explanation: string
}

interface Props {
  question: GeneratedQuestion
  onAnswer: (correct: boolean) => void
}

const optionBase = {
  background: 'rgba(78,205,196,0.08)',
  border: '1.5px solid var(--border)',
  color: 'var(--cream)',
}

const optionCorrect = {
  background: 'rgba(74,222,128,0.22)',
  border: '2px solid var(--correct-flash)',
  color: '#dfffe8',
}

const optionIncorrect = {
  background: 'rgba(248,113,113,0.22)',
  border: '2px solid var(--incorrect-flash)',
  color: '#ffe0e0',
}

type Feedback = 'correct' | 'incorrect'

function sameSequence(a: number[], b: number[]) {
  return a.length === b.length && a.every((v, i) => v === b[i])
}

export default function QuestionCard({ question, onAnswer }: Props) {
  const [selected, setSelected] = useState<number | null>(null)
  const [sequence, setSequence] = useState<number[]>([])
  const [feedback, setFeedback] = useState<Feedback | null>(null)

  const correctIndex = question.correct_index ?? 0
  const correctOrder = question.correct_order ?? []
  const complete = question.type === 'order_sequence' ? sequence.length === correctOrder.length : selected !== null

  const submitChoice = (idx: number) => {
    if (complete || selected !== null) return
    const correct = idx === correctIndex
    setSelected(idx)
    setFeedback(correct ? 'correct' : 'incorrect')
    onAnswer(correct)
  }

  const submitSequenceChoice = (idx: number) => {
    if (complete || !question.correct_order) return
    const next = [...sequence, idx]
    setSequence(next)

    if (next.length === question.correct_order.length) {
      const correct = sameSequence(next, question.correct_order)
      setFeedback(correct ? 'correct' : 'incorrect')
      onAnswer(correct)
    }
  }

  const optionStyle = (idx: number) => {
    const base = optionBase

    if (question.type === 'order_sequence' && complete) {
      const pos = sequence.indexOf(idx)
      if (pos >= 0) {
        return correctOrder[pos] === idx ? optionCorrect : optionIncorrect
      }
    }

    if (selected !== null) {
      if (idx === correctIndex) return optionCorrect
      if (idx === selected && idx !== correctIndex) return optionIncorrect
    }

    return base
  }

  const promptStyle = {
    fontFamily: 'var(--font-display)',
    fontWeight: 700,
    fontSize: 'clamp(20px, 4vw, 30px)',
    color: 'var(--cream)',
    textAlign: 'center' as const,
    lineHeight: 1.35,
    margin: 0,
  }

  const chipStyle = (idx: number) => ({
    background: optionStyle(idx).background,
    border: optionStyle(idx).border,
    color: optionStyle(idx).color,
    borderRadius: 18,
    padding: question.type === 'true_false' ? '22px 18px' : '16px 14px',
    fontFamily: 'var(--font-display)',
    fontWeight: 700,
    fontSize: question.type === 'true_false' ? 22 : 16,
    cursor: complete ? 'default' : 'pointer',
    transition: 'background 0.25s, border-color 0.25s, color 0.25s, transform 0.15s',
    minHeight: question.type === 'true_false' ? 76 : 64,
  })

  const renderOptions = () => {
    const options = question.type === 'true_false' ? ['True', 'False'] : question.options

    return (
      <div style={{
        display: question.type === 'true_false' ? 'grid' : 'grid',
        gridTemplateColumns: question.type === 'true_false' ? '1fr 1fr' : '1fr 1fr',
        gap: 12,
      }}>
        {options.map((option, idx) => (
          <motion.button
            key={`${question.type}-${idx}`}
            whileHover={!complete ? { scale: 1.03, y: -3 } : {}}
            whileTap={!complete ? { scale: 0.96 } : {}}
            onClick={() => question.type === 'order_sequence' ? submitSequenceChoice(idx) : submitChoice(idx)}
            disabled={complete}
            style={chipStyle(idx)}
            aria-pressed={selected === idx || sequence.includes(idx)}
          >
            {option}
          </motion.button>
        ))}
      </div>
    )
  }

  return (
    <div style={{ position: 'relative' }}>
      <AnimatePresence>
        {feedback && (
          <motion.div
            key={feedback}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.35 }}
            style={{
              position: 'absolute',
              inset: 0,
              borderRadius: 24,
              background: feedback === 'correct' ? 'var(--correct-flash)' : 'var(--incorrect-flash)',
              pointerEvents: 'none',
              zIndex: 3,
            }}
          />
        )}
      </AnimatePresence>

      <div style={{
        position: 'relative',
        zIndex: 1,
        display: 'flex',
        flexDirection: 'column',
        gap: 18,
      }}>
        <h2 style={promptStyle}>{question.prompt}</h2>

        {question.type === 'fill_blank' && (
          <div style={{
            fontFamily: 'var(--font-label)',
            color: 'var(--muted)',
            textAlign: 'center',
            fontSize: 14,
          }}>
            Tap the word that completes the sentence
          </div>
        )}

        {question.type === 'order_sequence' && (
          <div style={{
            fontFamily: 'var(--font-label)',
            color: 'var(--muted)',
            textAlign: 'center',
            fontSize: 14,
          }}>
            Tap the cards in the right order
          </div>
        )}

        {renderOptions()}

        <AnimatePresence>
          {feedback === 'incorrect' && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.25 }}
              aria-live="polite"
              style={{
                background: 'rgba(248,113,113,0.12)',
                border: '1px solid rgba(248,113,113,0.28)',
                borderRadius: 16,
                padding: '14px 16px',
                fontFamily: 'var(--font-label)',
                color: '#ffe0e0',
                lineHeight: 1.45,
              }}
            >
              {question.explanation}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
