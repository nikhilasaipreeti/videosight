/**
 * Identity Tracker logo — fingerprint inside a human head silhouette.
 * Matches the uploaded brand image (purple → pink gradient).
 */
export default function Logo({ size = 40, textVisible = true }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg width={size} height={size} viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="lg1" x1="0" y1="0" x2="80" y2="80" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#ec4899"/>
            <stop offset="100%" stopColor="#7c3aed"/>
          </linearGradient>
        </defs>
        {/* Head silhouette */}
        <path d="M52 14C52 14 58 20 58 30C58 38 54 44 54 44L56 54H28L30 44C30 44 22 38 22 30C22 20 28 14 40 14C46 14 52 14 52 14Z"
          stroke="url(#lg1)" strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
        {/* Neck */}
        <path d="M34 54L32 64H48L46 54" stroke="url(#lg1)" strokeWidth="2.5" fill="none"/>
        {/* Fingerprint rings */}
        <circle cx="40" cy="29" r="4"  stroke="url(#lg1)" strokeWidth="2" fill="none"/>
        <circle cx="40" cy="29" r="8"  stroke="url(#lg1)" strokeWidth="2" fill="none" strokeDasharray="4 2"/>
        <circle cx="40" cy="29" r="12" stroke="url(#lg1)" strokeWidth="2" fill="none" strokeDasharray="5 3"/>
        <circle cx="40" cy="29" r="16" stroke="url(#lg1)" strokeWidth="1.5" fill="none" strokeDasharray="4 4"/>
        {/* Drip lines */}
        <line x1="40" y1="45" x2="40" y2="52" stroke="url(#lg1)" strokeWidth="2" strokeLinecap="round"/>
        <line x1="36" y1="47" x2="36" y2="51" stroke="url(#lg1)" strokeWidth="1.5" strokeLinecap="round"/>
        <line x1="44" y1="47" x2="44" y2="51" stroke="url(#lg1)" strokeWidth="1.5" strokeLinecap="round"/>
      </svg>
      {textVisible && (
        <div className="leading-none">
          <div className="text-sm font-extrabold tracking-widest text-purple-800 uppercase">Identity</div>
          <div className="text-xs font-semibold tracking-[0.25em] text-purple-500 uppercase">Tracker</div>
        </div>
      )}
    </div>
  )
}
