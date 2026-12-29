type Config={primary_color:string;background_color:string;font:string;radius:number;language:string;units:string;confidence_threshold:number;enabled:boolean;categories:string;ab_enabled:boolean;traffic_percentage:number};
type Result={event_id:number;recommended_size:string;confidence:number;alternative_size?:string;explanation:string};
const style=`
:host{display:block}*{box-sizing:border-box}[hidden]{display:none!important}
.rl{--muted:color-mix(in srgb,var(--ink) 78%,var(--surface));--soft:color-mix(in srgb,var(--ink) 8%,var(--surface));--line:color-mix(in srgb,var(--ink) 22%,var(--surface));--corner:min(var(--radius),12px);max-width:390px;border:1px solid var(--line);border-radius:var(--radius);background:var(--surface);color:var(--ink);padding:20px;font-family:Inter,Arial,sans-serif}
button,input,select{font:inherit}button{cursor:pointer}button:disabled{opacity:.55;cursor:default}
input:focus-visible,select:focus-visible,button:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.head{display:flex;align-items:center;gap:12px;margin-bottom:16px}.mark{display:grid;place-items:center;flex-shrink:0;width:34px;height:34px;border-radius:min(var(--radius),9px);background:var(--ink);color:var(--surface);font-size:17px;font-weight:700}
.title b{display:block;font-size:16px;letter-spacing:-.02em}.title span,.privacy{color:var(--muted);font-size:11px}
.start,.flow,.result{display:none}.start.show,.flow.show,.result.show{display:block}
.open,button.primary{width:100%;border:0;border-radius:var(--corner);padding:12px;background:var(--brand);color:var(--on-brand);font-size:13px;font-weight:700}.open:hover,button.primary:hover{filter:brightness(.94)}
.progress{display:flex;gap:6px;margin:7px 0 16px}.progress i{flex:1;height:3px;border-radius:4px;background:var(--line)}.progress i.on{background:var(--ink)}
label,.question{display:grid;gap:6px;margin:10px 0;font-size:12px;font-weight:700}
input,select{width:100%;min-width:0;border:1px solid var(--line);border-radius:var(--corner);padding:10px;background:#fff;color:#14453d;font-size:13px;font-weight:500}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:0 8px}
.choices{display:flex;gap:6px}.choices button{flex:1;border:1px solid var(--line);border-radius:var(--corner);padding:10px 4px;background:var(--soft);color:var(--ink);font-size:12px;font-weight:700}.choices button.sel{border-color:var(--ink);background:var(--ink);color:var(--surface)}
.actions{display:flex;gap:8px;margin-top:17px}.actions button{flex:1}.back{border:0;border-radius:var(--corner);padding:12px;background:var(--soft);color:var(--ink);font-size:13px;font-weight:700}
.privacy{text-align:center;margin:12px 0 0}.error{margin-top:10px;padding:9px;border-radius:var(--corner);background:#ffe3d8;color:#a32d12;font-size:12px}
.result-card{padding:17px;border-radius:var(--corner);background:var(--soft);text-align:center}.result-card span{color:var(--muted);font-size:12px}.size{margin:8px;font-size:42px;font-weight:800;line-height:1;letter-spacing:-.05em}
.confidence,.note,.alt{color:var(--muted);font-size:12px}.note{line-height:1.55;margin:14px 0}.alt{margin-bottom:12px;padding:8px;border-radius:var(--corner);background:var(--surface)}.caution{margin:12px 0;font-size:12px;font-weight:700;line-height:1.5}
.clear{border:0;background:none;color:var(--muted);font-size:12px;text-decoration:underline;margin-top:10px;padding:4px 0}#feedback-status{font-size:12px;margin-top:8px}
.loading{opacity:.65;pointer-events:none}
`;
const DEFAULTS={primary:'#FF5A36',background:'#FFF6EC'};
const hex=(value:string|undefined,fallback:string)=>/^#[0-9a-f]{6}$/i.test(value||'')?value!:fallback;
const luminance=(color:string)=>{const [r,g,b]=[1,3,5].map(i=>{const v=parseInt(color.slice(i,i+2),16)/255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b};
const contrast=(a:string,b:string)=>{const [x,y]=[luminance(a),luminance(b)].sort((m,n)=>n-m);return (x+.05)/(y+.05)};
/* Text colour that stays readable on whatever colour the merchant picked. */
const readable=(background:string,dark:string,light:string)=>contrast(background,dark)>=contrast(background,light)?dark:light;
export class ReturnLessFit extends HTMLElement{
  shadow=this.attachShadow({mode:'open'}); config:Config|null=null; step=0; fit='Regular'; result:Result|null=null; context:any=null; brands:any[]=[]; manual=false; selectedBrand='';
  get storeKey(){return this.getAttribute('store-key')||''} get sku(){return this.getAttribute('product-sku')||''} get api(){return (this.getAttribute('api-url')||'http://localhost:8000/api/v1').replace(/\/$/,'')}
  connectedCallback(){this.loadConfig()}
  async loadConfig(){try{const [cr,pr]=await Promise.all([fetch(`${this.api}/public/widget-config/${encodeURIComponent(this.storeKey)}`),fetch(`${this.api}/public/product-context/${encodeURIComponent(this.storeKey)}/${encodeURIComponent(this.sku)}`)]);if(!cr.ok)throw new Error('Store configuration could not be loaded.');if(!pr.ok)throw new Error('This product is not linked to a merchant size chart.');this.config=await cr.json();this.context=await pr.json();this.style.display=this.available()?'':'none';if(this.style.display)return;await this.loadBrands();this.render()}catch(error){this.renderUnavailable(error instanceof TypeError?'Cannot reach ReturnLess. Check that the API is running.':(error as Error).message)}}
  available(){
    const c=this.config!;
    if(!c.enabled)return false;
    const categories=(c.categories||'').split(',').map(x=>x.trim()).filter(Boolean);
    if(categories.length&&!categories.includes(this.context?.category))return false;
    if(!c.ab_enabled)return true;
    const shown=this.bucket()<c.traffic_percentage;
    this.dispatchEvent(new CustomEvent('returnless:experiment',{detail:{variant:shown?'widget':'control'},bubbles:true,composed:true}));
    return shown;
  }
  /* 0-99, kept per shopper so they always see the same variant. */
  bucket(){try{const key=`returnless-bucket-${this.storeKey}`;let value=localStorage.getItem(key);if(value===null){value=String(Math.floor(Math.random()*100));localStorage.setItem(key,value)}return Number(value)}catch{return Math.floor(Math.random()*100)}}
  get imperial(){return this.config?.units==='ft'}
  applyTheme(){
    const root=this.shadow.querySelector('.rl') as HTMLElement,c=this.config;
    const brand=hex(c?.primary_color,DEFAULTS.primary),surface=hex(c?.background_color,DEFAULTS.background);
    const set=(name:string,value:string)=>root.style.setProperty(name,value);
    set('--brand',brand);set('--on-brand',readable(brand,'#08211c','#ffffff'));
    set('--surface',surface);set('--ink',readable(surface,'#14453d','#FFF6EC'));
    set('--radius',`${c?.radius??14}px`);
    if(c?.font)set('font-family',`${c.font}, Arial, sans-serif`);
  }
  async loadBrands(){try{const r=await fetch(`${this.api}/public/brand-options/${encodeURIComponent(this.storeKey)}/${encodeURIComponent(this.sku)}`);const x=await r.json();this.brands=x.brands||[]}catch{this.brands=[]}}
  renderUnavailable(message:string){this.shadow.innerHTML=`<style>${style}</style><div class="rl"><div class="head"><div class="mark">R</div><div class="title"><b>Size help unavailable</b><span></span></div></div><button class="clear" id="retry">Try again</button></div>`;this.applyTheme();this.shadow.querySelector(".title span")!.textContent=message;this.shadow.getElementById("retry")?.addEventListener("click",()=>this.loadConfig())}
  saved(){try{return JSON.parse(localStorage.getItem('returnless-fit')||'{}')}catch{return {}}}
  render(){const saved=this.saved();this.shadow.innerHTML=`<style>${style}</style><div class="rl"><div class="head"><div class="mark">R</div><div class="title"><b>Find your best fit</b><span>Powered by ReturnLess</span></div></div><div class="start ${this.step===0?'show':''}"><button class="open" id="open">Find my size →</button></div><div class="flow ${this.step>0&&!this.result?'show':''}"><div class="progress"><i class="${this.step>=1?'on':''}"></i><i class="${this.step>=2?'on':''}"></i><i class="${this.step>=3?'on':''}"></i></div><div id="form"></div><div class="error" id="error" hidden></div><div class="privacy">Your details stay in this browser and help find a fit.</div></div><div class="result ${this.result?'show':''}" id="result"></div></div>`;this.applyTheme();this.shadow.getElementById('open')?.addEventListener('click',()=>{this.step=1;this.render()});if(this.result)this.renderResult();else if(this.step)this.renderStep(saved)}
  heightFields(saved:any){
    if(!this.imperial)return `<label>How tall are you? <input id="height" type="number" min="120" max="230" placeholder="Height in cm" value="${saved.height_cm?Math.round(saved.height_cm):''}"></label>`;
    const total=saved.height_cm?Math.round(saved.height_cm/2.54):0;
    return `<div class="question">How tall are you?</div><div class="pair"><label>Feet <input id="height-ft" type="number" min="3" max="7" value="${total?Math.floor(total/12):''}"></label><label>Inches <input id="height-in" type="number" min="0" max="11" value="${total?total%12:''}"></label></div>`;
  }
  readHeight(){
    const value=(id:string)=>(this.shadow.getElementById(id) as HTMLInputElement|null)?.value||'';
    if(!this.imperial)return Number(value('height'));
    return value('height-ft')?Math.round((Number(value('height-ft'))*12+Number(value('height-in')))*25.4)/10:0;
  }
  renderStep(saved:any){
    const root=this.shadow.getElementById('form')!;
    if(this.step===1)root.innerHTML=`${this.heightFields(saved)}<div class="actions"><button class="primary" id="next">Continue</button></div>`;
    if(this.step===2)root.innerHTML=`<div class="question">How do you like your clothes to fit?</div><div class="choices">${['Slim','Regular','Relaxed'].map(x=>`<button data-fit="${x}" class="${this.fit===x?'sel':''}">${x}</button>`).join('')}</div><div class="actions"><button class="back" id="back">Back</button><button class="primary" id="next">Continue</button></div>`;
    if(this.step===3){
      const fields=this.context?.category?.toLowerCase().includes('dress')?'bust,waist':/jean|trouser|pant/i.test(this.context?.category||'')?'waist':'chest,waist';
      const manualFields=fields.split(',').map((field:string)=>`<label>${field[0].toUpperCase()+field.slice(1)} (${this.imperial?'in':'cm'}) <input type="number" min="1" step="0.1" id="body-${field}" placeholder="Measurement"></label>`).join('');
      root.innerHTML=`${this.brands.length?`<label>Favourite brand <select id="brand"><option value="">Choose a brand</option>${this.brands.map((item:any)=>`<option ${this.selectedBrand===item.brand?'selected':''}>${item.brand}</option>`).join('')}</select></label><label>Usual size <select id="size"><option value="">Choose your size</option>${(this.brands.find((item:any)=>item.brand===this.selectedBrand)?.sizes||[]).map((size:string)=>`<option ${saved.reference_size===size?'selected':''}>${size}</option>`).join('')}</select></label><button class="clear" id="manual">Use body measurements instead</button>`:`<p class="note">No verified brand chart is available for this product. Enter your measurements in ${this.imperial?'inches':'centimetres'}.</p>`}${this.manual||!this.brands.length?`<div class="pair">${manualFields}</div>`:''}<div class="actions"><button class="back" id="back">Back</button><button class="primary" id="recommend">Recommend my size</button></div>`;
      root.querySelector('#brand')?.addEventListener('change',(event:any)=>{this.selectedBrand=event.target.value;this.render()});
      root.querySelector('#manual')?.addEventListener('click',()=>{this.manual=true;this.render()});
    }
    root.querySelectorAll('[data-fit]').forEach((button:any)=>button.addEventListener('click',()=>{this.fit=button.dataset.fit;this.render()}));
    root.querySelector('#back')?.addEventListener('click',()=>{this.step--;this.render()});
    root.querySelector('#next')?.addEventListener('click',()=>{if(this.step===1){const height=this.readHeight();if(!(height>=120&&height<=230))return this.error(this.imperial?'Enter a height from 4 ft to 7 ft 6 in.':'Enter a height from 120 to 230 cm.');localStorage.setItem('returnless-fit',JSON.stringify({...saved,height_cm:height}))}this.step++;this.render()});
    root.querySelector('#recommend')?.addEventListener('click',()=>this.recommend());
  }
  error(text:string){const e=this.shadow.getElementById('error')!;e.textContent=text;e.hidden=false}
  async recommend(){const saved=this.saved(),brand=(this.shadow.getElementById('brand')as HTMLSelectElement)?.value||'',size=(this.shadow.getElementById('size')as HTMLSelectElement)?.value||'',body_measurements:any={};for(const key of ['chest','bust','waist']){const input=this.shadow.getElementById(`body-${key}`) as HTMLInputElement|null;if(input?.value)body_measurements[key]=this.imperial?Math.round(Number(input.value)*25.4)/10:Number(input.value)}if(!this.manual&&this.brands.length&&(!brand||!size))return this.error('Choose your usual size and brand, or use body measurements.');if((this.manual||!this.brands.length)&&!Object.keys(body_measurements).length)return this.error('Enter at least one body measurement.');const payload={store_key:this.storeKey,product_sku:this.sku,height_cm:saved.height_cm,fit_preference:this.fit,reference_brand:this.manual?'':brand,reference_size:this.manual?'':size,body_measurements,body_measurement_unit:'cm',session_id:this.session()};const form=this.shadow.querySelector('.flow')!;form.classList.add('loading');try{const r=await fetch(`${this.api}/recommendations`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const out=await r.json();if(!r.ok)throw new Error(out.detail||'Size help is unavailable.');localStorage.setItem('returnless-fit',JSON.stringify({...payload}));this.result=out;this.render();this.dispatchEvent(new CustomEvent('returnless:recommend',{detail:out,bubbles:true,composed:true}));(this as any).onRecommend?.(out)}catch(e:any){form.classList.remove('loading');this.error(e.message)} }
  renderResult(){const r=this.result!,root=this.shadow.getElementById('result')!,unsure=r.confidence<(this.config?.confidence_threshold??0);root.innerHTML=`<div class="result-card"><span>${unsure?'Closest size':'Your recommended size'}</span><div class="size">${r.recommended_size}</div><b class="confidence">${Math.round(r.confidence)}% confidence</b>${unsure?'<p class="caution">We are not certain about this one. Check the size guide before you order.</p>':''}<p class="note">${r.explanation}</p>${r.alternative_size?`<div class="alt">Also consider <b>${r.alternative_size}</b> for a different fit.</div>`:''}<button class="primary" id="accept">Use this size</button></div><p class="note">How did the recommendation fit?</p><div class="choices"><button data-feedback="too_small">Too small</button><button data-feedback="perfect">Perfect</button><button data-feedback="too_large">Too large</button></div><div id="feedback-status"></div><button class="clear" id="clear">Clear saved fit details</button>`;root.querySelector('#accept')?.addEventListener('click',async()=>{await fetch(`${this.api}/recommendations/${r.event_id}/accept?store_key=${encodeURIComponent(this.storeKey)}`,{method:'POST'}).catch(()=>{});this.dispatchEvent(new CustomEvent('returnless:recommend',{detail:{...r,accepted:true},bubbles:true,composed:true}))});root.querySelectorAll('[data-feedback]').forEach((button:any)=>button.addEventListener('click',async()=>{const status=root.querySelector('#feedback-status')!;try{const response=await fetch(`${this.api}/recommendations/${r.event_id}/feedback?store_key=${encodeURIComponent(this.storeKey)}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({result:button.dataset.feedback})});const out=await response.json();if(!response.ok)throw new Error(out.detail||'Could not save feedback');status.textContent='Thank you. Your feedback helps improve future fit recommendations.';root.querySelectorAll('[data-feedback]').forEach((b:any)=>b.disabled=true)}catch(e:any){status.textContent=e.message}}));root.querySelector('#clear')?.addEventListener('click',()=>{localStorage.removeItem('returnless-fit');this.result=null;this.step=0;this.render()})}
  session(){let s=sessionStorage.getItem('returnless-session');if(!s){s=crypto.randomUUID();sessionStorage.setItem('returnless-session',s)}return s}
}
if(!customElements.get('returnless-fit'))customElements.define('returnless-fit',ReturnLessFit);
