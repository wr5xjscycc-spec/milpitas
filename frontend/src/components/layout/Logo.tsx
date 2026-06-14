// EchoMind brand mark — green rounded square with an audio-bars glyph.
export function Logo() {
  return (
    <div className="brand__mark" aria-hidden="true">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
        <rect x="2"  y="6"  width="2.6" height="6"  rx="1.3" fill="currentColor" />
        <rect x="6"  y="2"  width="2.6" height="14" rx="1.3" fill="currentColor" />
        <rect x="10" y="4"  width="2.6" height="10" rx="1.3" fill="currentColor" />
        <rect x="14" y="7"  width="2.6" height="4"  rx="1.3" fill="currentColor" />
      </svg>
    </div>
  )
}
