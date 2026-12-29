const sizes=['S','M','L','XL'];

/* Decorative example: measurements match size M of the demo Oxford shirt. */
export default function AuthAside(){
  return <aside className="auth-aside">
    <div className="fit-visual" role="img" aria-label="Example: a shirt measured at the shoulder, chest and length, matched to size M">
      <svg viewBox="0 0 440 290" fill="none" aria-hidden="true">
        <path className="garment" d="M176 48 C188 70 232 70 244 48 L298 66 L344 132 L306 158 L290 136 V270 H130 V136 L114 158 L76 132 L122 66Z"/>
        <path className="seam" d="M168 51 C184 82 236 82 252 51 M122 66 C132 90 132 112 130 136 M298 66 C288 90 288 112 290 136 M130 260 H290 M83 122 L121 147 M337 122 L299 147"/>
        <path className="measure" d="M122 28 H298 M122 22 V34 M298 22 V34 M376 48 V270 M370 48 H382 M370 270 H382"/>
        <path className="measure chest" pathLength={1} d="M130 172 H290"/>
        <circle className="chest-end" cx="130" cy="172" r="4.5"/><circle className="chest-end" cx="290" cy="172" r="4.5"/>
        <text x="210" y="17" textAnchor="middle">Shoulder 45 cm</text>
        <text className="chest-label" x="210" y="198" textAnchor="middle">Chest 104 cm</text>
        <text transform="translate(400 159) rotate(-90)" textAnchor="middle">Length 72 cm</text>
      </svg>
      <div className="fit-match" aria-hidden="true">
        <span>Best match</span>
        <div>{sizes.map(size=><b key={size} className={size==='M'?'match':''}>{size}</b>)}</div>
      </div>
    </div>
    <div className="auth-aside-copy">
      <h2>Fit clarity is the beginning of a better customer relationship.</h2>
      <p>Built for fashion stores that care about every purchase arriving just right.</p>
    </div>
  </aside>;
}
