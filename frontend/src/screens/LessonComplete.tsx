import { Check, Star } from 'lucide-react'
import { CONCEPT_BY_ID, DOMAIN_BY_CONCEPT } from '../data/curriculum'
import { useSession } from '../stores/session'

export default function LessonComplete({
  conceptId,
  correctCount,
  total,
  onKeepGoing,
  onBackToDomains,
}: {
  conceptId: string
  correctCount: number
  total: number
  onKeepGoing: () => void
  onBackToDomains: () => void
}) {
  const concept = CONCEPT_BY_ID[conceptId]
  const domain = DOMAIN_BY_CONCEPT[conceptId]
  const streak = useSession((s) => s.streak)

  const pct = total > 0 ? correctCount / total : 0
  const earned = pct >= 0.9 ? 3 : pct >= 0.6 ? 2 : 1

  const totalXP = correctCount * 10 + 65

  return (
    <div>
      {/* Success circle */}
      <div
        style={{
          width: 76,
          height: 76,
          borderRadius: '50%',
          background: 'var(--green)',
          display: 'grid',
          placeItems: 'center',
          margin: '8px auto 0',
        }}
      >
        <Check size={38} color="#fff" strokeWidth={3} />
      </div>

      <h1 className="page-title" style={{ textAlign: 'center', marginTop: 20 }}>
        Lesson Complete
      </h1>
      <p className="page-meta" style={{ textAlign: 'center', marginTop: 6 }}>
        {concept?.label} · {domain?.shortName}
      </p>

      {/* Star rating */}
      <div
        className="row gap-12"
        style={{ justifyContent: 'center', margin: '20px auto' }}
      >
        {[0, 1, 2].map((i) =>
          i < earned ? (
            <div
              key={i}
              style={{
                width: 48,
                height: 48,
                borderRadius: '50%',
                background: 'var(--gold)',
                display: 'grid',
                placeItems: 'center',
              }}
            >
              <Star size={22} fill="#fff" color="#fff" />
            </div>
          ) : (
            <div
              key={i}
              style={{
                width: 48,
                height: 48,
                borderRadius: '50%',
                background: 'var(--surface-2)',
                border: '1px solid var(--border)',
                display: 'grid',
                placeItems: 'center',
              }}
            >
              <Star size={22} color="var(--faint)" />
            </div>
          )
        )}
      </div>

      {/* XP breakdown card */}
      <div className="card" style={{ padding: 26, marginTop: 28, textAlign: 'left' }}>
        <div className="eyebrow">XP Earned This Lesson</div>

        <div className="spread" style={{ padding: '13px 0', borderBottom: '1px solid var(--border)' }}>
          <span style={{ color: 'var(--body)' }}>{correctCount} correct answers</span>
          <span style={{ color: 'var(--green-dark)', fontWeight: 700 }}>+{correctCount * 10} XP</span>
        </div>
        <div className="spread" style={{ padding: '13px 0', borderBottom: '1px solid var(--border)' }}>
          <span style={{ color: 'var(--body)' }}>Concept mastered</span>
          <span style={{ color: 'var(--green-dark)', fontWeight: 700 }}>+50 XP</span>
        </div>
        <div className="spread" style={{ padding: '13px 0', borderBottom: '1px solid var(--border)' }}>
          <span style={{ color: 'var(--body)' }}>Speed bonus</span>
          <span style={{ color: 'var(--green-dark)', fontWeight: 700 }}>+15 XP</span>
        </div>

        <div
          className="spread"
          style={{ borderTop: '2px solid var(--ink)', marginTop: 4, paddingTop: 14 }}
        >
          <span style={{ fontWeight: 800, fontSize: 18, color: 'var(--ink)' }}>Total</span>
          <span style={{ fontWeight: 800, fontSize: 20, color: 'var(--gold-dark)' }}>+{totalXP} XP</span>
        </div>
      </div>

      {/* Streak banner */}
      <div
        style={{
          marginTop: 20,
          background: 'var(--gold-tint)',
          border: '1px solid var(--gold)',
          borderRadius: 'var(--r-md)',
          padding: '14px 16px',
        }}
      >
        <div className="row gap-12">
          <span className="stat__dot" />
          <span style={{ fontWeight: 700, color: 'var(--ink)' }}>
            {(streak || 5) + 1}-day streak — keep it up!
          </span>
        </div>
      </div>

      {/* Buttons */}
      <div className="row gap-12" style={{ marginTop: 24 }}>
        <button className="btn btn--primary btn--lg" style={{ flex: 2 }} onClick={onKeepGoing}>
          Keep Going
        </button>
        <button className="btn btn--ghost btn--lg" style={{ flex: 1 }} onClick={onBackToDomains}>
          Back to Domains
        </button>
      </div>
    </div>
  )
}
