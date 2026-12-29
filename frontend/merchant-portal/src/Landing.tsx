import React from 'react';
import { ArrowRight, Check, Menu, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import FitDemo from './FitDemo';
import './landing.css';

const links=[['Features','#features'],['How it works','#how'],['About','#about']];
const returns=[['S',8],['M',11],['L',14],['XL',27]] as const;
const capabilities=[
  ['Product and size charts','Keep garment measurements, cut and stretch together. Add products one by one or import a CSV or JSON file.'],
  ['Orders and returns import','Upload past orders with return reasons. Valid rows are saved even when others need fixing.'],
  ['Verified brand charts','Shoppers can start from a size they already wear, matched against source-checked brand measurements.'],
  ['Fit feedback you can trust','Review what shoppers say about their size. Only verified outcomes are used to improve recommendations.'],
];
const steps=[
  ['Shoppers share their fit','Height, preferred fit, and either a brand size they trust or their own measurements.'],
  ['ReturnLess finds the size','Garment measurements, cut, stretch and preference are compared, and the reason is shown.'],
  ['You see what worked','Fit feedback and returns come back to your portal, so size charts can be corrected.'],
];
export default function Landing({logo,footerLogo}:{logo:React.ReactNode;footerLogo:React.ReactNode}){
  const [menu,setMenu]=React.useState(false);
  const [scrolled,setScrolled]=React.useState(()=>window.scrollY>12);
  React.useEffect(()=>{
    const update=()=>setScrolled(window.scrollY>12);
    update();
    window.addEventListener('scroll',update,{passive:true});
    return ()=>window.removeEventListener('scroll',update);
  },[]);
  return <div className="lp">
    <header className={`lp-header${scrolled?' is-scrolled':''}`}>
      <div className="lp-header-main">{logo}
        <nav id="lp-menu" className={menu?'open':''} aria-label="Main navigation">
          {links.map(([label,href])=><a key={href} href={href} onClick={()=>setMenu(false)}>{label}</a>)}
          <Link to="/login" className="lp-menu-login">Log in</Link>
        </nav>
      </div>
      <div className="lp-header-actions">
        <Link to="/login" className="lp-login">Log in</Link>
        <Link to="/signup" className="button primary">Get started</Link>
        <button className="lp-menu-button" aria-label={menu?'Close navigation':'Open navigation'} aria-expanded={menu} aria-controls="lp-menu" onClick={()=>setMenu(!menu)}>{menu?<X size={22}/>:<Menu size={22}/>}</button>
      </div>
    </header>
    <main>
      <section className="lp-hero">
        <div className="lp-hero-copy">
          <div className="lp-kicker"><span aria-hidden="true"/>Size guidance for apparel stores</div>
          <h1>Better fit. <em>Fewer returns.</em></h1>
          <p>ReturnLess tells shoppers which size to buy on your product page, and shows you which products keep coming back.</p>
          <div className="lp-actions"><Link to="/signup" className="button primary">Create your store <ArrowRight size={17}/></Link><a href="#how" className="button outline">See how it works</a></div>
        </div>
        <div className="lp-hero-demo"><div className="lp-demo-heading"><span>Fit preview</span><span>Oxford shirt</span></div><FitDemo/><small>Simplified example using our demo Oxford shirt.</small></div>
      </section>

      <div id="features" className="lp-wrap">
        <section className="lp-row">
          <div className="lp-row-copy"><h2>A clear answer, right where shoppers hesitate.</h2><p>A few quick questions lead to one recommended size, how confident we are, and the reason behind it. No account needed.</p>
            <ul><li><Check size={18}/>Compares real garment measurements</li><li><Check size={18}/>Only recommends sizes in that product’s chart</li><li><Check size={18}/>Asks how it fitted afterwards</li></ul></div>
          <div className="lp-stage lp-stage-soft">
            <div className="lp-widget" role="img" aria-label="Example widget result: size M, with fit feedback options">
              <b>Your recommended size</b><strong>M</strong><p>Matches your regular fit, with comfortable room at the chest and waist.</p>
              <span className="lp-widget-button">Use this size</span>
              <div><i>Too small</i><i className="on">Perfect</i><i>Too large</i></div>
            </div>
          </div>
        </section>

        <section className="lp-row lp-row-flip">
          <div className="lp-row-copy"><h2>See which sizes cause returns.</h2><p>Import your orders and ReturnLess breaks returns down by size, category and product. Anything at 25% or above is flagged for review.</p><Link to="/signup" className="text-link">Start with your own orders <ArrowRight size={15}/></Link></div>
          <div className="lp-stage lp-stage-dark">
            <div className="lp-chart" role="img" aria-label="Example data: return rate is 8% for S, 11% for M, 14% for L and 27% for XL, which is flagged">
              <header><b>Return rate by size</b><span>Example data</span></header>
              {returns.map(([size,rate])=><div key={size} className={rate>=25?'flag':''}><b>{size}</b><span><i style={{width:`${rate/30*100}%`}}/></span><em>{rate}%</em></div>)}
              <p>XL is above 25%. Check its chest and length measurements.</p>
            </div>
          </div>
        </section>

        <section className="lp-more"><h2>Everything behind the recommendation.</h2><dl>{capabilities.map(([title,text])=><div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}</dl></section>
      </div>

      <section id="how" className="lp-how"><div className="lp-wrap"><h2>From question to better size chart.</h2><ol>{steps.map(([title,text])=><li key={title}><h3>{title}</h3><p>{text}</p></li>)}</ol></div></section>

      <section id="about" className="lp-wrap lp-about"><p>ReturnLess is an academic project developed at</p><div><img src="/University-Logo.jpeg" alt="Punjab Tianjin University of Technology"/><img src="/ASTC-Logo.jpeg" alt="ASTC"/></div></section>

      <section className="lp-cta"><div className="lp-wrap"><h2>Less returning. More certainty.</h2><div><p>Your store opens with a demo product, so you can try a recommendation straight away.</p><Link to="/signup" className="button">Create your store <ArrowRight size={17}/></Link></div></div></section>
    </main>
    <footer className="lp-footer"><div className="lp-wrap">{footerLogo}<nav aria-label="Footer navigation">{links.map(([label,href])=><a key={href} href={href}>{label}</a>)}<Link to="/login">Log in</Link></nav><span>© 2026 ReturnLess</span></div></footer>
  </div>;
}
