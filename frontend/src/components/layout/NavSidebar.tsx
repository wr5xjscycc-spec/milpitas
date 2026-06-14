export type NavKey = 'learn'

interface Props {
  active: NavKey
  onNavigate: () => void
}

/** Global navigation sidebar. */
export default function NavSidebar({ active, onNavigate }: Props) {
  return (
    <nav className="sidebar" aria-label="Primary">
      <div className="nav">
        <button
          className={`nav__item${active === 'learn' ? ' nav__item--active' : ''}`}
          aria-current={active === 'learn' ? 'page' : undefined}
          onClick={onNavigate}
        >
          Learn
        </button>
      </div>
    </nav>
  )
}
