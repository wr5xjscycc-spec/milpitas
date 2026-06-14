import { Check, Minus } from 'lucide-react'
import { DOMAINS, conceptStatus, type Domain } from '../data/curriculum'
import { useSession } from '../stores/session'

function badgeClass(id: Domain): string {
  return id === 'math' ? 'badge--math' : id === 'language' ? 'badge--ela' : 'badge--sci'
}

export default function DomainHub({ mastery, onSelectConcept }: {
  mastery: Record<string, string>
  onSelectConcept: (conceptId: string) => void
}) {
  const childName = useSession((s) => s.childName)
  const xp = useSession((s) => s.xp)
  const name = childName || 'Mateo'

  return (
    <div>
      <div className="spread" style={{ alignItems: 'baseline', marginBottom: 28 }}>
        <h1 className="page-title">Choose a Domain</h1>
        <span className="page-meta">{name} · Scholar · {xp} XP</span>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: 24,
        }}
      >
        {DOMAINS.map((domain) => {
          const masteredCount = domain.concepts.filter(
            (c) => conceptStatus(c, mastery) === 'mastered'
          ).length

          return (
            <div key={domain.id} className="card" style={{ padding: 26 }}>
              <div className="row" style={{ gap: 14 }}>
                <span className={'badge ' + badgeClass(domain.id)}>{domain.badge}</span>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 19, color: 'var(--ink)' }}>
                    {domain.title}
                  </div>
                  <div className="page-meta" style={{ fontSize: 14, marginTop: 2 }}>
                    {masteredCount} / {domain.concepts.length} mastered
                  </div>
                </div>
              </div>

              <div style={{ height: 1, background: 'var(--border)', margin: '20px 0' }} />

              <div className="path">
                {domain.concepts.map((c) => {
                  const status = conceptStatus(c, mastery)
                  return (
                    <div className="path__row" key={c.id}>
                      <span
                        className={
                          'node' +
                          (status === 'mastered'
                            ? ' node--mastered'
                            : status === 'available'
                            ? ' node--available'
                            : '')
                        }
                      >
                        {status === 'mastered' ? (
                          <Check size={15} />
                        ) : status === 'locked' ? (
                          <Minus size={14} />
                        ) : null}
                      </span>
                      <div className="path__body">
                        <div className="spread">
                          <div>
                            {status === 'locked' ? (
                              <div className="path__name path__name--locked">{c.label}</div>
                            ) : (
                              <button
                                onClick={() => onSelectConcept(c.id)}
                                className={
                                  'path__name' +
                                  (status === 'available' ? ' path__name--available' : '')
                                }
                                style={{
                                  background: 'none',
                                  border: 'none',
                                  cursor: 'pointer',
                                  textAlign: 'left',
                                  fontFamily: 'inherit',
                                  padding: 0,
                                }}
                              >
                                {c.label}
                              </button>
                            )}
                            {status !== 'available' && (
                              <div className="path__state">
                                {status === 'mastered' ? 'Mastered' : 'Locked'}
                              </div>
                            )}
                          </div>
                          {status === 'available' && (
                            <button
                              className="btn btn--primary btn--sm"
                              onClick={() => onSelectConcept(c.id)}
                            >
                              Start
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
