import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, ArrowUpRight, Check, ChevronDown, Heart, Minus, Plus, ShoppingBag } from 'lucide-react';

const photo = (id, w=900) => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=85`;

export default function ProductPage({ product, products, onNavigate, onAdd, onToggleWishlist, isWishlisted, onSizeGuide, onReturn, money, renderProduct }) {
  const [size, setSize] = useState('');
  const [quantity, setQuantity] = useState(1);
  const [activeImage, setActiveImage] = useState(0);
  const returnlessRef = useRef(null);
  useEffect(() => {
    if (customElements.get('returnless-fit') || document.querySelector('[data-returnless-widget]')) return;
    const script = document.createElement('script');
    script.src = '/assets/returnless-widget.js?v=11.0.0';
    script.async = true;
    script.dataset.returnlessWidget = 'true';
    document.body.appendChild(script);
  }, []);
  useEffect(() => {
    const widget = returnlessRef.current;
    if (!widget) return;
    const chooseRecommendedSize = event => {
      const recommendation = String(event.detail?.recommended_size || '').trim().toUpperCase();
      const match = product.sizes.find(available => available.toUpperCase() === recommendation);
      if (match) setSize(match);
    };
    widget.addEventListener('returnless:recommend', chooseRecommendedSize);
    return () => widget.removeEventListener('returnless:recommend', chooseRecommendedSize);
  }, [product]);
  if (!product) return <main className="container empty-state"><h2>Piece not found</h2><button className="btn btn-dark" onClick={() => onNavigate('shop')}>Back to shop</button></main>;

  const gallery = [product.image, ...products.filter(item => item.id !== product.id).map(item => item.image)].slice(0, 3);
  return <main className="container detail-page">
    <div className="breadcrumbs"><button onClick={() => onNavigate('home')}>Home</button><span>/</span><button onClick={() => onNavigate('shop')}>Shop</button><span>/</span><span>{product.name}</span></div>
    <div className="detail-layout">
      <div className="detail-gallery"><div className="detail-main-image"><img src={gallery[activeImage]} alt={product.name}/>{product.badge&&<span className="product-badge">{product.badge}</span>}</div>
        <div className="detail-thumbs">{gallery.map((src,i)=><button className={activeImage===i?'selected':''} onClick={()=>setActiveImage(i)} key={src}><img src={src.replace('w=1100','w=500')} alt={`${product.name}, view ${i+1}`}/></button>)}</div>
      </div>
      <div className="detail-info"><span className="eyebrow">{product.category.toUpperCase()}</span><h1>{product.name}</h1>
        <div className="detail-rating"><span className="stars">★★★★★</span> {product.rating} <button onClick={()=>document.getElementById('reviews')?.scrollIntoView({behavior:'smooth'})}>({product.reviews} reviews)</button></div>
        <div className="detail-price">{money(product.price)} <span>Complimentary delivery over Rs 15,000</span></div>
        <p className="detail-description">{product.description}</p>
        <div className="detail-choice"><div className="choice-heading"><b>Color</b><span>{product.color}</span></div><div className="color-choice"><button className="color-dot selected" style={{background:product.color.toLowerCase()}} aria-label={product.color}/></div></div>
        <div className="detail-choice"><div className="choice-heading"><b>Choose a size</b><button onClick={onSizeGuide}>Size guide <ArrowUpRight size={13}/></button></div><div className="detail-sizes">{['XS','S','M','L','XL','XXL'].map(s=><button disabled={!product.sizes.includes(s)} className={size===s?'selected':''} onClick={()=>setSize(s)} key={s}>{s}</button>)}</div>{!size&&<small className="size-hint">Please select a size</small>}</div>
        <div className="returnless-widget-slot">
          <returnless-fit
            ref={returnlessRef}
            store-key="rl_pwKzQ6i0x6xfCac-iyM"
            product-sku={product.returnlessSku || product.sku || 'OXF-001'}
            api-url={import.meta.env.VITE_RETURNLESS_API_URL || '/api/v1'}>
          </returnless-fit>
        </div>
        <div className="detail-actions"><div className="qty-control"><button onClick={()=>setQuantity(Math.max(1,quantity-1))} aria-label="Decrease quantity"><Minus size={14}/></button><span>{quantity}</span><button onClick={()=>setQuantity(quantity+1)} aria-label="Increase quantity"><Plus size={14}/></button></div><button className="btn btn-dark add-to-bag" onClick={()=>{if(!size)return;for(let i=0;i<quantity;i++)onAdd(product,size)}}>Add to bag <ShoppingBag size={16}/></button><button className={`wishlist-large ${isWishlisted?'active':''}`} onClick={()=>onToggleWishlist(product.id)} aria-label="Toggle wishlist"><Heart size={19} fill={isWishlisted?'currentColor':'none'}/></button></div>
        <div className="detail-perks"><p><Check size={15}/> Complimentary delivery on orders over Rs 15,000</p><p><Check size={15}/> Easy 30-day returns</p><p><Check size={15}/> Thoughtfully packaged, always</p></div>
        <button className="returnless" onClick={onReturn}><span className="returnless-icon">↺</span><span><b>Easy returns with <em>ReturnLess</em></b><small>Start a return or exchange in a few clicks.</small></span><ArrowRight size={15}/></button>
        <details className="accordion"><summary>Details & care <ChevronDown size={15}/></summary><p>Thoughtfully crafted with care. Dry clean or follow the care label. Designed to be worn, loved, and lived in.</p></details>
        <details className="accordion"><summary>Shipping & returns <ChevronDown size={15}/></summary><p>Complimentary delivery on orders over Rs 15,000. Returns accepted within 30 days via our ReturnLess service.</p></details>
      </div>
    </div>
    <section className="section related"><div className="section-title"><span className="eyebrow">MORE TO LOVE</span><h2>You might also like.</h2></div><div className="product-grid">{products.filter(p=>p.id!==product.id).slice(0,4).map(renderProduct)}</div></section>
    <section id="reviews" className="reviews-detail"><h2>Customer reviews</h2><span className="stars">★★★★★</span> <b>{product.rating} out of 5</b><p>Based on {product.reviews} reviews</p><div className="review-entry"><b>Beautifully made</b><span>★★★★★</span><p>Lovely quality and the fit is just right. A piece I know I’ll wear for years.</p><small>Verified customer · 2 weeks ago</small></div></section>
  </main>;
}
