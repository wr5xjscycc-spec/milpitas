import { useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { LineChart, Line, XAxis, YAxis, ResponsiveContainer, Tooltip } from 'recharts'
import { Activity, BookOpen, FileText, Heart, Star, Zap, Target, TrendingUp, Radio } from 'lucide-react'
import { useSession } from '../stores/session'
import { WS_BASE, getGameState, getLevel } from '../api/client'
import StarField from '../components/StarField'

function GlassCard({ children, style }: { children: React.ReactNode; style?: React.CSSProperties }) {
  return (
    <div style={{
      background: 'rgba(78,205,196,0.05)',
      border: '1px solid rgba(78,205,196,0.18)',
      borderRadius: 20,
      backdropFilter: 'blur(16px)',
      padding: 24,
      ...style,
    }}>
      {children}
    </div>
  )
}

function Label({ children }: { children: React.ReactNode }) {
  return (
    <div style={{
      fontFamily: 'var(--font-label)', fontSize: 11, fontWeight: 500,
      color: 'var(--muted)', letterSpacing: '0.12em', textTransform: 'uppercase', marginBottom: 12,
    }}>
      {children}
    </div>
  )
}

export default function Dashboard() {
  const { sessionId, childId, childName, engagementScore, engagementHistory,
    rewardFeed, totalStars, level, multiplier, zoneAccuracy, missRate,
    teacherSummary, parentUpdate, elofMappings,
    addEngagement, addReward, setGameState } = useSession()

  const rewardWs = useRef<WebSocket | null>(null)
  const signalWs = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (!sessionId) return

    signalWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/signals`)
    signalWs.current.onmessage = (e) => {
      try {
        const d = JSON.parse(e.data)
        if (d.score !== undefined) addEngagement(d.score)
      } catch (error) {
        void error
      }
    }

    rewardWs.current = new WebSocket(`${WS_BASE}/sessions/${sessionId}/game/rewards`)
    rewardWs.current.onmessage = (e) => {
      try {
        const r = JSON.parse(e.data)
        addReward({ ...r, id: `${Date.now()}`, ts: new Date().toISOString() })
      } catch (error) {
        void error
      }
    }

    const poll = setInterval(async () => {
      if (!childId) return
      const [gs, lv] = await Promise.all([getGameState(childId), getLevel(childId)])
      if (gs && lv) setGameState(gs.total_stars, lv.level_name, multiplier)
    }, 4000)

    return () => {
      signalWs.current?.close()
      rewardWs.current?.close()
      clearInterval(poll)
    }
  }, [sessionId, childId, multiplier, addEngagement, addReward, setGameState])

  const chartData = engagementHistory.slice(-30).map((p, i) => ({ i, score: Math.round(p.score * 100) }))

  return (
    <div style={{ minHeight: '100vh', background: 'radial-gradient(ellipse at 50% 20%, #161A3A 0%, #0E1027 70%)', position: 'relative' }}>
      <StarField />

      {/* Header */}
      <div style={{
        position: 'relative', zIndex: 2,
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '18px 32px',
        background: 'rgba(14,16,39,0.8)', backdropFilter: 'blur(16px)',
        borderBottom: '1px solid var(--border)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Activity size={18} color="var(--teal)" />
          <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 16, color: 'var(--cream)' }}>
            Session Monitor
          </span>
        </div>
        {sessionId && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <div style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--sage)', boxShadow: '0 0 8px var(--sage-glow)', animation: 'pulse 2s infinite' }} />
            <span style={{ fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--sage)' }}>LIVE</span>
            <span style={{
              fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--muted)',
              background: 'rgba(78,205,196,0.08)', border: '1px solid var(--border)',
              borderRadius: 9999, padding: '3px 10px', marginLeft: 8,
            }}>
              {sessionId.slice(0, 12)}…
            </span>
          </div>
        )}
        {!sessionId && (
          <span style={{ fontFamily: 'var(--font-label)', fontSize: 13, color: 'var(--muted)' }}>
            No active session
          </span>
        )}
      </div>

      {!sessionId && (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '60vh' }}>
          <GlassCard style={{ textAlign: 'center', padding: '48px 32px' }}>
            <Activity size={32} color="var(--muted)" style={{ marginBottom: 16 }} />
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 600, color: 'var(--cream)', fontSize: 18, marginBottom: 8 }}>
              No active session
            </div>
            <div style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 13 }}>
              Start a learning session to see data here
            </div>
          </GlassCard>
        </div>
      )}

      {sessionId && (
        <div style={{
        position: 'relative', zIndex: 1,
        display: 'grid', gridTemplateColumns: '1fr 1.4fr',
        gap: 20, padding: '24px 32px', maxWidth: 1200, margin: '0 auto',
      }}>
        {/* Left column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

          {/* Engagement score */}
          <GlassCard>
            <Label><TrendingUp size={11} style={{ display: 'inline', marginRight: 6 }} />Engagement</Label>
            <div style={{
              fontFamily: 'var(--font-label)', fontSize: 48, fontWeight: 600,
              color: engagementScore > 0.6 ? 'var(--teal)' : engagementScore > 0.35 ? 'var(--amber)' : 'var(--rose)',
              lineHeight: 1, marginBottom: 16,
              transition: 'color 0.4s',
            }}>
              {(engagementScore * 100).toFixed(0)}
              <span style={{ fontSize: 18, color: 'var(--muted)', marginLeft: 4 }}>/ 100</span>
            </div>
            <ResponsiveContainer width="100%" height={80}>
              <LineChart data={chartData}>
                <Line type="monotone" dataKey="score" stroke="var(--teal)" strokeWidth={2} dot={false} />
                <YAxis domain={[0, 100]} hide />
                <XAxis dataKey="i" hide />
                <Tooltip
                  contentStyle={{ background: 'var(--bg-raised)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--cream)', fontSize: 12 }}
                  formatter={(v) => [`${Number(v)}%`, 'Engagement']}
                />
              </LineChart>
            </ResponsiveContainer>
          </GlassCard>

          {/* Screen analysis */}
          <GlassCard>
            <Label><Target size={11} style={{ display: 'inline', marginRight: 6 }} />Screen Analysis</Label>
            {[
              { label: 'Zone Accuracy', value: zoneAccuracy, color: 'var(--sage)' },
              { label: 'Miss Rate', value: missRate, color: 'var(--rose)' },
            ].map(({ label, value, color }) => (
              <div key={label} style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <span style={{ fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--muted)' }}>{label}</span>
                  <span style={{ fontFamily: 'var(--font-label)', fontSize: 12, color }}>{(value * 100).toFixed(0)}%</span>
                </div>
                <div style={{ height: 6, borderRadius: 9999, background: 'rgba(255,255,255,0.06)' }}>
                  <motion.div
                    animate={{ width: `${value * 100}%` }}
                    transition={{ duration: 0.5 }}
                    style={{ height: '100%', borderRadius: 9999, background: color }}
                  />
                </div>
              </div>
            ))}
          </GlassCard>

          <GlassCard>
            <Label><BookOpen size={11} style={{ display: 'inline', marginRight: 6 }} />ELOF Domains</Label>
            {[
              { domain: 'Mathematics', key: 'math', color: 'var(--teal)' },
              { domain: 'Language & Literacy', key: 'reading', color: 'var(--peach)' },
              { domain: 'Approaches to Learning', key: 'approaches', color: 'var(--sage)' },
            ].map(({ domain, key, color }) => {
              const status = elofMappings[domain] || elofMappings[key] || null
              const pct = status === 'progressing' ? 75
                : status === 'mastered' ? 100
                  : status === 'needs revisit' ? 35
                    : 20
              return (
                <div key={domain} style={{ marginBottom: 14 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                    <span style={{ fontFamily: 'var(--font-label)', fontSize: 12, color: 'var(--muted)' }}>{domain}</span>
                    <span style={{ fontFamily: 'var(--font-label)', fontSize: 12, color, textTransform: 'capitalize' }}>
                      {status || 'not started'}
                    </span>
                  </div>
                  <div
                    role="progressbar"
                    aria-valuenow={pct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label={`${domain} progress`}
                    style={{ height: 6, borderRadius: 9999, background: 'rgba(255,255,255,0.06)' }}
                  >
                    <motion.div
                      animate={{ width: `${pct}%` }}
                      transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
                      style={{ height: '100%', borderRadius: 9999, background: color }}
                    />
                  </div>
                </div>
              )
            })}
          </GlassCard>

          {/* Child info */}
          <GlassCard>
            <Label>Active Session</Label>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <div style={{
                width: 44, height: 44, borderRadius: '50%',
                background: 'var(--teal-glow)', border: '2px solid var(--teal)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}>
                <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, color: 'var(--teal)', fontSize: 18 }}>
                  {childName ? childName[0].toUpperCase() : '?'}
                </span>
              </div>
              <div>
                <div style={{ fontFamily: 'var(--font-display)', fontWeight: 700, color: 'var(--cream)', fontSize: 16 }}>
                  {childName || 'No learner'}
                </div>
                <div style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 13 }}>{level}</div>
              </div>
              <div style={{ marginLeft: 'auto', textAlign: 'right' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Star size={14} color="var(--amber)" fill="var(--amber)" />
                  <span style={{ fontFamily: 'var(--font-label)', fontWeight: 600, color: 'var(--amber)', fontSize: 16 }}>{totalStars}</span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 5, marginTop: 4 }}>
                  <Zap size={12} color="var(--peach)" />
                  <span style={{ fontFamily: 'var(--font-label)', color: 'var(--peach)', fontSize: 12 }}>{multiplier}× multiplier</span>
                </div>
              </div>
            </div>
          </GlassCard>
        </div>

        {/* Right column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

          {teacherSummary && (
            <GlassCard>
              <Label><FileText size={11} style={{ display: 'inline', marginRight: 6 }} />Teacher Summary</Label>
              <p style={{
                fontFamily: 'var(--font-body)', fontSize: 14, color: 'var(--cream)',
                lineHeight: 1.6, margin: 0,
              }}>
                {teacherSummary}
              </p>
              {parentUpdate && (
                <>
                  <div style={{ height: 1, background: 'var(--border)', margin: '16px 0' }} />
                  <Label><Heart size={11} style={{ display: 'inline', marginRight: 6 }} />Parent Update</Label>
                  <p style={{ fontFamily: 'var(--font-body)', fontSize: 13, color: 'var(--muted)', lineHeight: 1.6, margin: 0 }}>
                    {parentUpdate}
                  </p>
                </>
              )}
            </GlassCard>
          )}

          {!teacherSummary && sessionId && (
            <GlassCard>
              <Label>Teacher Summary</Label>
              <div style={{ color: 'var(--muted)', fontFamily: 'var(--font-label)', fontSize: 13 }}>
                Generating after session ends...
              </div>
            </GlassCard>
          )}

          {/* Live reward feed */}
          <GlassCard style={{ flex: 1 }}>
            <Label><Radio size={11} style={{ display: 'inline', marginRight: 6 }} />Live Reward Feed</Label>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 280, overflowY: 'auto' }}>
              <AnimatePresence initial={false}>
                {rewardFeed.length === 0 && (
                  <div style={{ color: 'var(--muted)', fontFamily: 'var(--font-label)', fontSize: 13, textAlign: 'center', padding: '24px 0' }}>
                    Rewards will appear here during the session
                  </div>
                )}
                {rewardFeed.map((r) => (
                  <motion.div
                    key={r.id}
                    initial={{ opacity: 0, x: 20 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: 0.3 }}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 12,
                      padding: '10px 14px', borderRadius: 12,
                      background: 'rgba(244,200,66,0.07)',
                      border: '1px solid rgba(244,200,66,0.15)',
                    }}
                  >
                    <Star size={14} color="var(--amber)" fill="var(--amber)" />
                    <div style={{ flex: 1 }}>
                      <div style={{ fontFamily: 'var(--font-label)', fontWeight: 500, color: 'var(--cream)', fontSize: 14 }}>
                        {r.message}
                      </div>
                      <div style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 11 }}>
                        +{r.stars} stars · {r.ts ? new Date(r.ts).toLocaleTimeString() : ''}
                      </div>
                    </div>
                    <span style={{ fontFamily: 'var(--font-label)', color: 'var(--amber)', fontSize: 13, fontWeight: 600 }}>
                      +{r.stars}
                    </span>
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          </GlassCard>

          {/* Level progress */}
          <GlassCard>
            <Label>Level Progress</Label>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginBottom: 12 }}>
              <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, color: 'var(--cream)', fontSize: 22 }}>{level}</span>
              <span style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 13 }}>{totalStars} stars total</span>
            </div>
            <div style={{ height: 8, borderRadius: 9999, background: 'rgba(255,255,255,0.06)' }}>
              <motion.div
                animate={{ width: `${Math.min((totalStars % 100), 100)}%` }}
                transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                style={{
                  height: '100%', borderRadius: 9999,
                  background: 'linear-gradient(90deg, var(--teal), var(--sage))',
                  boxShadow: '0 0 10px var(--teal-glow)',
                }}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 6 }}>
              <span style={{ fontFamily: 'var(--font-label)', color: 'var(--muted)', fontSize: 11 }}>{totalStars % 100} / 100</span>
              <span style={{ fontFamily: 'var(--font-label)', color: 'var(--teal)', fontSize: 11 }}>Next level</span>
            </div>
          </GlassCard>
        </div>
        </div>
      )}

      <style>{`@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }`}</style>
    </div>
  )
}
