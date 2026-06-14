import type { ReactNode } from 'react'
import TopBar from './TopBar'

interface Props {
  /** Optional left sidebar (global nav or concept list). Omit for full-width screens. */
  sidebar?: ReactNode
  /** Breadcrumb shown in the top bar next to the brand. */
  crumb?: string
  /** Constrain main content to the narrow column (centered single-column screens). */
  narrow?: boolean
  /** Brand click handler — returns to the home/hub screen. */
  onHome?: () => void
  children: ReactNode
}

/** Page chrome: sticky top bar + optional sidebar + scrollable main content. */
export default function AppShell({ sidebar, crumb, narrow, onHome, children }: Props) {
  return (
    <div className="app">
      <TopBar crumb={crumb} onHome={onHome} />
      <div className="shell">
        {sidebar}
        <main className="main">
          <div className={`main__inner${narrow ? ' main__inner--narrow' : ''}`}>{children}</div>
        </main>
      </div>
    </div>
  )
}
