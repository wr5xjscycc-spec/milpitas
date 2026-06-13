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

export const endSession = (sid: string) =>
  req(`/sessions/${sid}/end`, { method: 'POST' })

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
