const BASE = 'http://127.0.0.1:8000'
export const WS_BASE = 'ws://127.0.0.1:8000'
const KEY = 'echomind-dev-key-2026'
const h = { 'X-API-Key': KEY, 'Content-Type': 'application/json' }

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${BASE}${path}`, { headers: h, ...init })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export const createSession = (childId: string) =>
  req<{ session_id: string }>('/sessions', {
    method: 'POST',
    body: JSON.stringify({ child_id: childId }),
  })

export const submitGrade = (
  sid: string,
  payload: { session_id: string; item_id: string; concept_id: string; outcome: 'correct' | 'incorrect'; t: string; latency_ms?: number }
) => req(`/sessions/${sid}/grade`, { method: 'POST', body: JSON.stringify(payload) })

export async function fetchQuestions(
  sessionId: string,
  conceptId: string,
  masteryLevel: string,
  priorWrong: string[] = []
): Promise<{ concept_id: string; questions: any[] }> {
  const r = await fetch(`${BASE}/sessions/${sessionId}/questions`, {
    method: 'POST',
    headers: { ...h },
    body: JSON.stringify({
      concept_id: conceptId,
      mastery_level: masteryLevel,
      prior_wrong_answers: priorWrong,
      child_age: 5,
    }),
  })
  if (!r.ok) throw new Error('fetchQuestions failed')
  return r.json()
}

export const endSession = (sid: string) =>
  req(`/sessions/${sid}/end`, { method: 'POST' })

export const fetchSessionSummary = (sid: string) =>
  req<{
    session_id: string
    teacher_summary: {
      text: string
      elof_mappings: Record<string, string>
      generated_at: string
    } | null
    parent_update: { text: string; generated_at: string } | null
  }>(`/sessions/${sid}/summary`).catch(() => null)

export const getGameState = (childId: string) =>
  req<{ total_stars: number; session_stars: number; active_powerups: string[] }>(
    `/children/${childId}/game-state`
  ).catch(() => null)

export const getLevel = (childId: string) =>
  req<{ level_name: string; stars_in_level: number; stars_to_next: number }>(
    `/children/${childId}/level`
  ).catch(() => null)

export const getSessionRewards = (sid: string) =>
  req<{ rewards: unknown[] }>(`/sessions/${sid}/rewards`).catch(() => ({ rewards: [] }))

export const activatePowerup = (sid: string, type: string) =>
  req(`/sessions/${sid}/powerup/activate`, { method: 'POST', body: JSON.stringify({ powerup_type: type }) })

export interface ConceptItem {
  item_id: string
  concept_id: string
  question: string
  choices: { label: string; correct: boolean }[]
}

export const getConceptItems = (conceptId: string) =>
  req<{ concept_id: string; items: ConceptItem[] }>(`/concepts/${conceptId}/items`)

export const getChildMastery = (childId: string) =>
  req<{ child_id: string; mastery: Record<string, string> }>(
    `/children/${childId}/mastery`
  ).catch(() => ({ child_id: childId, mastery: {} as Record<string, string> }))

export const getChildStats = (childId: string) =>
  req<{ child_id: string; streak_days: number; total_xp: number; level_name: string; xp_to_next: number }>(
    `/children/${childId}/stats`
  ).catch(() => ({ child_id: childId, streak_days: 0, total_xp: 0, level_name: 'Seedling', xp_to_next: 50 }))
