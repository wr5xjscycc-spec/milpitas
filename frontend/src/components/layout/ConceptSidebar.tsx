import { Star, Lock, Circle } from 'lucide-react'
import { DOMAINS, conceptStatus, type Domain } from '../../data/curriculum'

interface Props {
  domainId: Domain
  activeConceptId: string
  mastery: Record<string, string>
  /** Optional skills count for the sub-header, e.g. "5 skills". */
  skillsLabel?: string
  onSelect: (conceptId: string) => void
}

/** Contextual sidebar listing the concepts of one domain with status + active highlight. */
export default function ConceptSidebar({
  domainId,
  activeConceptId,
  mastery,
  skillsLabel,
  onSelect,
}: Props) {
  const domain = DOMAINS.find((d) => d.id === domainId) ?? DOMAINS[0]
  const badgeMod =
    domain.id === 'math' ? 'badge--math' : domain.id === 'language' ? 'badge--ela' : 'badge--sci'

  return (
    <nav className="sidebar" aria-label={`${domain.title} concepts`}>
      <div className="csidebar__head">
        <div className="csidebar__title">
          <span className={`badge badge--sm ${badgeMod}`} aria-hidden="true">{domain.badge}</span>
          <div>
            <div style={{ fontWeight: 700, color: 'var(--ink)', fontSize: 15 }}>{domain.title}</div>
            <div className="csidebar__sub" style={{ padding: 0 }}>
              {domain.concepts.length} concepts{skillsLabel ? ` · ${skillsLabel}` : ''}
            </div>
          </div>
        </div>
      </div>

      <div className="clist">
        {domain.concepts.map((c, i) => {
          const status = conceptStatus(c, mastery)
          const active = c.id === activeConceptId
          const locked = status === 'locked'
          return (
            <button
              key={c.id}
              className={`clist__item${active ? ' clist__item--active' : ''}${locked ? ' clist__item--locked' : ''}`}
              disabled={locked}
              aria-current={active ? 'page' : undefined}
              onClick={() => !locked && onSelect(c.id)}
            >
              <div className="clist__kicker">Concept {i + 1}</div>
              <div className="clist__label">
                {status === 'mastered' ? (
                  <Star size={15} fill="var(--gold)" color="var(--gold)" aria-label="Mastered" />
                ) : status === 'available' ? (
                  <Circle size={14} color="var(--green)" strokeWidth={2.5} aria-label="Available" />
                ) : (
                  <Lock size={13} color="var(--faint)" aria-label="Locked" />
                )}
                {c.label}
              </div>
            </button>
          )
        })}
      </div>
    </nav>
  )
}
