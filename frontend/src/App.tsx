import { useState } from 'react'
import StartScreen from './screens/StartScreen'
import PathScreen from './screens/PathScreen'
import LessonScreen from './screens/LessonScreen'
import LessonComplete from './screens/LessonComplete'
import ForestWorld from './screens/ForestWorld'
import LearningView from './screens/LearningView'
import Dashboard from './screens/Dashboard'
import DomainHub, { type Domain } from './screens/DomainHub'
import SnakePath from './screens/SnakePath'
import { endSession, fetchSessionSummary } from './api/client'
import { useSession } from './stores/session'

type View = 'start' | 'path' | 'domain-hub' | 'snake-path' | 'lesson' | 'lesson-complete' | 'forest' | 'learn' | 'dashboard'

export default function App() {
  const [view, setView] = useState<View>('start')
  const [activeDomain, setActiveDomain] = useState<Domain | null>(null)
  const [activeConcept, setActiveConcept] = useState<string | null>(null)
  const [lessonResult, setLessonResult] = useState<{ conceptId: string; correct: number; total: number } | null>(null)
  const { sessionId, childId, reset, setSummary } = useSession()

  const handleStart = (_sid: string, _cid: string, mode: 'path' | 'forest' | 'learn' = 'path') =>
    setView(mode === 'path' ? 'domain-hub' : mode)

  const handleSelectDomain = (domain: Domain) => {
    setActiveDomain(domain)
    setView('snake-path')
  }

  const handleSelectConcept = (conceptId: string) => {
    setActiveConcept(conceptId)
    setView('lesson')
  }

  const handleLessonComplete = (conceptId: string, correct: number, total: number) => {
    setLessonResult({ conceptId, correct, total })
    setView('lesson-complete')
  }

  const handleKeepGoing = () => {
    setLessonResult(null)
    setActiveConcept(null)
    setView(activeDomain ? 'snake-path' : 'path')
  }

  const handleViewDashboard = async () => {
    const sid = sessionId
    if (sid) {
      await endSession(sid).catch(() => {})
      let attempts = 0
      const poll = setInterval(async () => {
        attempts++
        const s = await fetchSessionSummary(sid)
        if (s?.teacher_summary || attempts > 6) {
          clearInterval(poll)
          if (s?.teacher_summary) {
            setSummary(
              s.teacher_summary.text,
              s.parent_update?.text ?? '',
              s.teacher_summary.elof_mappings ?? {}
            )
          }
        }
      }, 2000)
    }
    setView('dashboard')
  }

  const handleEndFromPath = async () => {
    if (sessionId) await endSession(sessionId).catch(() => {})
    reset()
    setView('start')
  }

  const handleEndFromLesson = () => {
    setLessonResult(null)
    setActiveConcept(null)
    setView(activeDomain ? 'snake-path' : 'path')
  }

  return (
    <>
      {view === 'start' && <StartScreen onStart={handleStart} />}

      {view === 'domain-hub' && (
        <DomainHub
          childId={childId ?? ''}
          onSelectDomain={handleSelectDomain}
          onBack={() => setView('path')}
        />
      )}

      {view === 'snake-path' && activeDomain && (
        <SnakePath
          domain={activeDomain}
          childId={childId ?? ''}
          mastery={{}}
          onSelectConcept={handleSelectConcept}
          onBack={() => setView('domain-hub')}
        />
      )}

      {view === 'path' && (
        <PathScreen onSelectConcept={handleSelectConcept} onEnd={handleEndFromPath} />
      )}

      {view === 'lesson' && activeConcept && (
        <LessonScreen
          conceptId={activeConcept}
          onComplete={handleLessonComplete}
          onBack={handleEndFromLesson}
        />
      )}

      {view === 'lesson-complete' && lessonResult && (
        <LessonComplete
          childId={childId ?? ''}
          conceptId={lessonResult.conceptId}
          correctCount={lessonResult.correct}
          total={lessonResult.total}
          xpEarned={lessonResult.correct * 10}
          onKeepGoing={handleKeepGoing}
          onViewResults={() => void handleViewDashboard()}
        />
      )}

      {view === 'forest' && <ForestWorld onEnd={handleEndFromPath} />}
      {view === 'learn' && <LearningView onEnd={handleEndFromPath} />}
      {view === 'dashboard' && <Dashboard />}

      {view === 'dashboard' && (
        <button
          onClick={() => setView('path')}
          style={{
            position: 'fixed', top: 14, right: 80, zIndex: 200,
            background: 'rgba(78,205,196,0.12)',
            border: '1px solid var(--border)',
            borderRadius: 9999, padding: '7px 16px',
            fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--teal)',
            cursor: 'pointer',
          }}
        >
          Back to Learning
        </button>
      )}
    </>
  )
}
