import { Star } from 'lucide-react'
import { useSession } from '../../stores/session'
import { Logo } from './Logo'

interface Props {
  /** Optional breadcrumb shown next to the logo, e.g. "Mathematics". */
  crumb?: string
  /** Click handler for the brand — returns to the home/hub screen. */
  onHome?: () => void
}

/** Persistent top bar: brand + optional crumb on the left, streak / XP / user on the right. */
export default function TopBar({ crumb, onHome }: Props) {
  const { childName, xp, streak } = useSession()
  const name = childName || 'Mateo'
  const initial = name.charAt(0).toUpperCase()

  return (
    <header className="topbar">
      <div className="topbar__left">
        <button type="button" className="brand" onClick={onHome} aria-label="EchoMind home">
          <Logo />
          <span className="brand__name">EchoMind</span>
        </button>
        {crumb && (
          <span className="topbar__crumb">
            / <b>{crumb}</b>
          </span>
        )}
      </div>

      <div className="topbar__right">
        <span className="stat">
          <span className="stat__dot" aria-hidden="true" />
          <span><b>{streak}</b>-day streak</span>
        </span>
        <span className="stat stat--xp">
          <Star size={16} fill="currentColor" aria-hidden="true" />
          <b>{xp}</b> XP
        </span>
        <div className="user">
          <span className="avatar" aria-hidden="true">{initial}</span>
          <span className="user__name">{name}</span>
        </div>
      </div>
    </header>
  )
}
