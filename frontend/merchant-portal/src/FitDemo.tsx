import React from 'react';

/* Simplified example of size matching, using the demo Oxford shirt's chest measurements. */
const chart=[{size:'S',chest:96},{size:'M',chest:104},{size:'L',chest:112},{size:'XL',chest:120}];
const room={Slim:8,Regular:14,Relaxed:20};
type Fit=keyof typeof room;
const MIN=80,MAX=110;

export default function FitDemo(){
  const [body,setBody]=React.useState(90);
  const [fit,setFit]=React.useState<Fit>('Regular');
  const target=body+room[fit];
  const match=chart.reduce((best,row)=>Math.abs(row.chest-target)<Math.abs(best.chest-target)?row:best);
  const gap=match.chest-target;
  const spare=match.chest-body;
  const note=gap<-4?`The closest size, but tighter than a ${fit.toLowerCase()} fit should be.`
    :gap>4?`The closest size, but looser than a ${fit.toLowerCase()} fit should be.`
    :`${spare} cm of room at the chest. Right for a ${fit.toLowerCase()} fit.`;
  const half=match.chest/104*80;
  const bodyHalf=body/104*80;
  return <div className="fit-demo">
    <svg viewBox="0 0 420 262" fill="none" aria-hidden="true">
      <g className="demo-garment" style={{transform:`scaleX(${half/80})`}}>
        <path d="M176 12 C188 34 232 34 244 12 L298 30 L344 96 L306 122 L290 100 V234 H130 V100 L114 122 L76 96 L122 30Z" vectorEffect="non-scaling-stroke"/>
        <path className="demo-seam" d="M168 15 C184 46 236 46 252 15 M122 30 C132 54 132 76 130 100 M298 30 C288 54 288 76 290 100 M130 224 H290" vectorEffect="non-scaling-stroke"/>
      </g>
      <rect className="demo-body" x={210-bodyHalf} y="104" width={bodyHalf*2} height="112" rx="10"/>
      <path className="demo-chest" d={`M${210-half} 134 H${210+half}`}/>
      <circle cx={210-half} cy="134" r="4.5"/><circle cx={210+half} cy="134" r="4.5"/>
      <text x="210" y="160" textAnchor="middle">Shirt {match.chest} cm</text>
      <text className="demo-body-label" x="210" y="180" textAnchor="middle">Body {body} cm</text>
    </svg>
    <div className="demo-controls">
      <label className="demo-tape"><span>Your chest <output>{body} cm</output></span>
        <input type="range" min={MIN} max={MAX} value={body} onChange={e=>setBody(+e.target.value)} aria-valuetext={`${body} centimetres`}/>
      </label>
      <fieldset className="demo-fit"><legend>How you like it</legend>
        {(Object.keys(room) as Fit[]).map(name=><label key={name}><input type="radio" name="demo-fit" checked={fit===name} onChange={()=>setFit(name)}/><span>{name}</span></label>)}
      </fieldset>
      <div className="demo-result" aria-live="polite"><strong>{match.size}</strong><p><b>Your best match</b>{note}</p></div>
    </div>
  </div>;
}
