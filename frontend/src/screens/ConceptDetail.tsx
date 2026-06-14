import type { CSSProperties } from 'react'
import { Check, Play } from 'lucide-react'
import { CONCEPT_BY_ID, DOMAIN_BY_CONCEPT } from '../data/curriculum'

export default function ConceptDetail({
  conceptId,
  onStartLesson,
}: {
  conceptId: string
  mastery: Record<string, string>
  onStartLesson: () => void
}) {
  const concept = CONCEPT_BY_ID[conceptId] ?? {
    id: conceptId,
    label: conceptId,
    standard: '',
    description: '',
    prereqs: [],
    domain: 'math' as const,
  }
  const domain = DOMAIN_BY_CONCEPT[conceptId]
  const domainName = domain?.shortName ?? domain?.title ?? ''

  const skills: { label: string; done: boolean; resume?: boolean }[] = [
    { label: 'What is this concept? — introduction', done: true },
    { label: 'Identify the key parts', done: true },
    { label: `Match ${concept.label} to visual models`, done: false },
    { label: `${concept.label} practice (5 questions)`, done: false, resume: true },
    { label: `${concept.label} mastery check`, done: false },
  ]

  return (
    <>
      <h1 className="page-title">{concept.label}</h1>
      <p className="page-meta mt-8">
        {domainName} · {concept.standard}
      </p>

      {/* About this concept */}
      <div className="card" style={{ padding: 26, marginTop: 28 }}>
        <h2 style={{ fontSize: 21, fontWeight: 800, color: 'var(--ink)' }}>
          About this concept
        </h2>
        <p
          className="mt-12"
          style={{ color: 'var(--body)', lineHeight: 1.6, maxWidth: '70ch' }}
        >
          {concept.description}
        </p>
      </div>

      {/* Practice */}
      <div className="card" style={{ padding: 26, marginTop: 24 }}>
        <h2 style={{ fontSize: 22, fontWeight: 800, color: 'var(--ink)' }}>Practice</h2>
        <div className="eyebrow mt-16">Learn</div>

        {skills.map((skill, i) => {
          const isLast = i === skills.length - 1
          const rowStyle: CSSProperties = {
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            padding: '14px 0',
            borderBottom: isLast ? 'none' : '1px solid var(--border)',
          }

          if (skill.done) {
            return (
              <div key={i} style={rowStyle}>
                <span
                  style={{
                    width: 28,
                    height: 28,
                    borderRadius: 'var(--r-sm)',
                    background: 'var(--green-tint)',
                    border: '1.5px solid var(--green)',
                    display: 'grid',
                    placeItems: 'center',
                    flexShrink: 0,
                  }}
                >
                  <Check size={16} color="var(--green-dark)" />
                </span>
                <span style={{ color: 'var(--body)' }}>{skill.label}</span>
              </div>
            )
          }

          const square = (
            <span
              style={{
                width: 28,
                height: 28,
                borderRadius: 'var(--r-sm)',
                background: 'var(--surface)',
                border: '1.5px solid var(--border)',
                display: 'grid',
                placeItems: 'center',
                flexShrink: 0,
              }}
            >
              <Play size={14} color="var(--muted)" />
            </span>
          )

          const labelButton = (
            <button
              onClick={onStartLesson}
              style={{
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                font: 'inherit',
                fontWeight: 700,
                color: 'var(--green-dark)',
                textAlign: 'left',
              }}
            >
              {skill.label}
            </button>
          )

          if (skill.resume) {
            return (
              <div key={i} style={rowStyle}>
                <div className="spread" style={{ flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                    {square}
                    {labelButton}
                  </div>
                  <button className="btn btn--primary btn--sm" onClick={onStartLesson}>
                    Resume
                  </button>
                </div>
              </div>
            )
          }

          return (
            <div key={i} style={rowStyle}>
              {square}
              {labelButton}
            </div>
          )
        })}
      </div>
    </>
  )
}
