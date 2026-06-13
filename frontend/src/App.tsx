import { useState } from 'react'
import StartScreen from './screens/StartScreen'
import LearningView from './screens/LearningView'
import Dashboard from './screens/Dashboard'
import { endSession } from './api/client'
import { useSession } from './stores/session'

type View = 'start' | 'learn' | 'dashboard'

export default function App() {
  const [view, setView] = useState<View>('start')
  const { sessionId, reset } = useSession()

  const handleStart = (_sid: string, _cid: string) => setView('learn')

  const handleEnd = async () => {
    if (sessionId) await endSession(sessionId).catch(() => {})
    reset()
    setView('start')
  }

  return (
    <>
      {view === 'start' && <StartScreen onStart={handleStart} />}
      {view === 'learn' && <LearningView onEnd={handleEnd} />}
      {view === 'dashboard' && <Dashboard />}

      {(view === 'learn' || view === 'dashboard') && (
        <button
          onClick={() => setView(view === 'learn' ? 'dashboard' : 'learn')}
          style={{
            position: 'fixed', top: 14, right: 80, zIndex: 200,
            background: 'rgba(78,205,196,0.12)',
            border: '1px solid var(--border)',
            borderRadius: 9999, padding: '7px 16px',
            fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--teal)',
            cursor: 'pointer',
          }}
        >
          {view === 'learn' ? 'Monitor' : 'Back to Learning'}
        </button>
      )}
    </>
  )
}

