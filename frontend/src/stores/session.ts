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
  xp: number
  streak: number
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
  teacherSummary: string | null
  parentUpdate: string | null
  elofMappings: Record<string, string>

  setSession: (sessionId: string, childId: string, childName: string) => void
  addEngagement: (score: number) => void
  addReward: (r: RewardEvent) => void
  addXP: (amount: number) => void
  setStreak: (days: number) => void
  setStats: (xp: number, streak: number) => void
  setGameState: (stars: number, level: string, multiplier: number) => void
  setScreenSample: (accuracy: number, miss: number, entropy: number) => void
  setQuestion: (concept: string, question: string) => void
  setSummary: (teacher: string, parent: string, elof: Record<string, string>) => void
  reset: () => void
}

export const useSession = create<SessionState>((set) => ({
  sessionId: null,
  childId: null,
  childName: '',
  totalStars: 0,
  sessionStars: 0,
  xp: 0,
  streak: 0,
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
  teacherSummary: null,
  parentUpdate: null,
  elofMappings: {},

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

  addXP: (amount) =>
    set((s) => ({ xp: s.xp + amount })),

  setStreak: (days) =>
    set({ streak: days }),

  setStats: (xp, streak) =>
    set({ xp, streak }),

  setGameState: (stars, level, multiplier) =>
    set({ totalStars: stars, level, multiplier }),

  setScreenSample: (accuracy, miss, entropy) =>
    set({ zoneAccuracy: accuracy, missRate: miss, cursorEntropy: entropy }),

  setQuestion: (concept, question) => set({ concept, question }),

  setSummary: (teacher, parent, elof) =>
    set({ teacherSummary: teacher, parentUpdate: parent, elofMappings: elof }),

  reset: () =>
    set({
      sessionId: null, childId: null, childName: '',
      totalStars: 0, sessionStars: 0, xp: 0, streak: 0, level: 'Seedling', multiplier: 1,
      engagementScore: 0.5, engagementHistory: [], rewardFeed: [],
      zoneAccuracy: 0, missRate: 0, cursorEntropy: 0,
      teacherSummary: null, parentUpdate: null, elofMappings: {},
    }),
}))
