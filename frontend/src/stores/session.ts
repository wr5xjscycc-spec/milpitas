import { create } from 'zustand'

export interface RewardEvent {
  id: string
  reward_type: string
  stars: number
  message: string
  multiplier: number
  ts: string
}

interface SessionState {
  sessionId: string | null
  childId: string | null
  childName: string
  totalStars: number
  sessionStars: number
  level: string
  multiplier: number
  engagementScore: number
  engagementHistory: { t: number; score: number }[]
  rewardFeed: RewardEvent[]
  zoneAccuracy: number
  missRate: number
  cursorEntropy: number
  concept: string
  question: string

  setSession: (sessionId: string, childId: string, childName: string) => void
  addEngagement: (score: number) => void
  addReward: (r: RewardEvent) => void
  setGameState: (stars: number, level: string, multiplier: number) => void
  setScreenSample: (accuracy: number, miss: number, entropy: number) => void
  setQuestion: (concept: string, question: string) => void
  reset: () => void
}

export const useSession = create<SessionState>((set) => ({
  sessionId: null,
  childId: null,
  childName: '',
  totalStars: 0,
  sessionStars: 0,
  level: 'Seedling',
  multiplier: 1,
  engagementScore: 0.5,
  engagementHistory: [],
  rewardFeed: [],
  zoneAccuracy: 0,
  missRate: 0,
  cursorEntropy: 0,
  concept: 'letters',
  question: 'What sound does the letter A make?',

  setSession: (sessionId, childId, childName) =>
    set({ sessionId, childId, childName }),

  addEngagement: (score) =>
    set((s) => ({
      engagementScore: score,
      engagementHistory: [
        ...s.engagementHistory.slice(-59),
        { t: Date.now(), score },
      ],
    })),

  addReward: (r) =>
    set((s) => ({
      rewardFeed: [r, ...s.rewardFeed.slice(0, 19)],
      sessionStars: s.sessionStars + r.stars,
    })),

  setGameState: (stars, level, multiplier) =>
    set({ totalStars: stars, level, multiplier }),

  setScreenSample: (accuracy, miss, entropy) =>
    set({ zoneAccuracy: accuracy, missRate: miss, cursorEntropy: entropy }),

  setQuestion: (concept, question) => set({ concept, question }),

  reset: () =>
    set({
      sessionId: null, childId: null, childName: '',
      totalStars: 0, sessionStars: 0, level: 'Seedling', multiplier: 1,
      engagementScore: 0.5, engagementHistory: [], rewardFeed: [],
      zoneAccuracy: 0, missRate: 0, cursorEntropy: 0,
    }),
}))
