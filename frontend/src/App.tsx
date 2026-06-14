import { useCallback, useEffect, useState } from 'react'
import AppShell from './components/layout/AppShell'
import NavSidebar from './components/layout/NavSidebar'
import ConceptSidebar from './components/layout/ConceptSidebar'
import DomainHub from './screens/DomainHub'
import ConceptDetail from './screens/ConceptDetail'
import LessonScreen from './screens/LessonScreen'
import LessonComplete from './screens/LessonComplete'
import { createSession, getChildMastery, getChildStats } from './api/client'
import { useSession } from './stores/session'
import {
  DOMAINS,
  DOMAIN_BY_CONCEPT,
  conceptStatus,
  type Domain,
} from './data/curriculum'

const CHILD_ID = 'child_mateo'
const CHILD_NAME = 'Mateo'

type LearnView = 'hub' | 'concept' | 'lesson' | 'complete'

export default function App() {
  const { setSession, setStats } = useSession()
  const [learnView, setLearnView] = useState<LearnView>('hub')
  const [activeConcept, setActiveConcept] = useState<string | null>(null)
  const [mastery, setMastery] = useState<Record<string, string>>({})
  const [lessonResult, setLessonResult] = useState<
    { conceptId: string; correct: number; total: number } | null
  >(null)

  // ── Bootstrap session + load Mateo's progress (replaces the old StartScreen) ──
  const refreshData = useCallback(async () => {
    const [m, s] = await Promise.all([getChildMastery(CHILD_ID), getChildStats(CHILD_ID)])
    setMastery(m.mastery ?? {})
    setStats(s.total_xp ?? 0, s.streak_days ?? 0)
  }, [setStats])

  useEffect(() => {
    let active = true
    // Load progress immediately so the hub shows data even if session creation is slow.
    void refreshData()
    ;(async () => {
      try {
        const { session_id } = await createSession(CHILD_ID)
        if (active) setSession(session_id, CHILD_ID, CHILD_NAME)
      } catch {
        // Offline / server down: still render the shell with whatever loaded.
        if (active) setSession('', CHILD_ID, CHILD_NAME)
      }
    })()
    return () => { active = false }
  }, [setSession, refreshData])

  const domainOf = (conceptId: string): Domain =>
    (DOMAIN_BY_CONCEPT[conceptId]?.id ?? 'math')

  // ── Navigation handlers ──
  const goConcept = (conceptId: string) => {
    setActiveConcept(conceptId)
    setLearnView('concept')
  }

  const startLesson = () => setLearnView('lesson')

  const handleLessonComplete = (conceptId: string, correct: number, total: number) => {
    setLessonResult({ conceptId, correct, total })
    setLearnView('complete')
    void refreshData()
  }

  const nextAvailableConcept = (fromConceptId: string): string | null => {
    const dom = DOMAINS.find((d) => d.id === domainOf(fromConceptId))
    if (!dom) return null
    const idx = dom.concepts.findIndex((c) => c.id === fromConceptId)
    for (let i = idx + 1; i < dom.concepts.length; i++) {
      if (conceptStatus(dom.concepts[i], mastery) !== 'locked') return dom.concepts[i].id
    }
    return null
  }

  const handleKeepGoing = () => {
    const next = lessonResult ? nextAvailableConcept(lessonResult.conceptId) : null
    setLessonResult(null)
    if (next) {
      setActiveConcept(next)
      setLearnView('concept')
    } else {
      setActiveConcept(null)
      setLearnView('hub')
    }
  }

  const backToDomains = () => {
    setLessonResult(null)
    setActiveConcept(null)
    setLearnView('hub')
  }

  const goHome = () => {
    setActiveConcept(null)
    setLearnView('hub')
  }

  // ── Lesson complete ──
  if (learnView === 'complete' && lessonResult) {
    const dom = DOMAINS.find((d) => d.id === domainOf(lessonResult.conceptId))
    return (
      <AppShell crumb={dom?.shortName} narrow onHome={goHome}>
        <LessonComplete
          conceptId={lessonResult.conceptId}
          correctCount={lessonResult.correct}
          total={lessonResult.total}
          onKeepGoing={handleKeepGoing}
          onBackToDomains={backToDomains}
        />
      </AppShell>
    )
  }

  // ── Lesson ──
  if (learnView === 'lesson' && activeConcept) {
    const dom = domainOf(activeConcept)
    return (
      <AppShell
        crumb={DOMAINS.find((d) => d.id === dom)?.shortName}
        onHome={goHome}
        sidebar={
          <ConceptSidebar
            domainId={dom}
            activeConceptId={activeConcept}
            mastery={mastery}
            skillsLabel="5 skills"
            onSelect={goConcept}
          />
        }
      >
        <LessonScreen
          conceptId={activeConcept}
          onComplete={handleLessonComplete}
          onBack={() => setLearnView('concept')}
        />
      </AppShell>
    )
  }

  // ── Concept detail ──
  if (learnView === 'concept' && activeConcept) {
    const dom = domainOf(activeConcept)
    return (
      <AppShell
        crumb={DOMAINS.find((d) => d.id === dom)?.shortName}
        onHome={goHome}
        sidebar={
          <ConceptSidebar
            domainId={dom}
            activeConceptId={activeConcept}
            mastery={mastery}
            onSelect={goConcept}
          />
        }
      >
        <ConceptDetail conceptId={activeConcept} mastery={mastery} onStartLesson={startLesson} />
      </AppShell>
    )
  }

  // ── Domain hub (default) ──
  return (
    <AppShell onHome={goHome} sidebar={<NavSidebar active="learn" onNavigate={goHome} />}>
      <DomainHub mastery={mastery} onSelectConcept={goConcept} />
    </AppShell>
  )
}
