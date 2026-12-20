'use strict';
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rupees=p=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:p%100?2:0,minimumFractionDigits:p%100?2:0}).format(p/100);
const stageNames=['Confirmed','Packed','Shipped','Delivered'];
const art={
 bag:'<ellipse cx="120" cy="142" rx="76" ry="9" fill="#102f29" opacity=".22"/><path d="M88 42V34c0-17 64-17 64 0v8" fill="none" stroke="#8e623a" stroke-width="9"/><path d="M77 48q0-12 15-12h57q15 0 17 15l17 73q2 16-14 16H74q-16 0-14-16z" fill="#bd8760" stroke="#704f39" stroke-width="4"/><path d="M87 87h66q12 0 13 13l4 23q1 7-8 7H78q-8 0-6-7l5-23q2-13 10-13z" fill="#d6a47b" stroke="#704f39" stroke-width="3"/><path d="M90 57h65M87 101h67" stroke="#704f39" stroke-width="3" stroke-linecap="round"/><circle cx="145" cy="57" r="3" fill="#f4d4a0"/>',
 tote:'<ellipse cx="120" cy="145" rx="66" ry="7" fill="#102f29" opacity=".17"/><path d="M90 63V42q0-17 15-17h30q15 0 15 17v21" fill="none" stroke="#8e5e55" stroke-width="9"/><path d="M68 63h104l-8 70q-1 8-10 8H86q-9 0-10-8z" fill="#ca9680" stroke="#77534a" stroke-width="3"/><path d="M91 70v65m58-65v65" stroke="#eed0a6" stroke-width="6"/><path d="M109 94h22v15h-22z" fill="#77534a"/>',
 buds:'<ellipse cx="120" cy="143" rx="64" ry="9" fill="#123035" opacity=".18"/><path d="M71 79q0-30 29-30h41q28 0 28 30v31q0 25-25 25H97q-26 0-26-25z" fill="#e9efeb" stroke="#6d8386" stroke-width="4"/><path d="M74 86h91" stroke="#6d8386" stroke-width="3"/><circle cx="121" cy="111" r="4" fill="#82a87c"/><path d="M95 59V37q0-14 16-14h3q15 0 15 13v2q0 9-12 9h-6v14m23-1V41q0-13 16-13 14 0 14 12 0 10-15 10v10" fill="#e9efeb" stroke="#6d8386" stroke-width="3"/>',
 headphones:'<ellipse cx="120" cy="143" rx="69" ry="8" fill="#102f29" opacity=".16"/><path d="M66 102V76a54 54 0 0 1 108 0v26" stroke="#263b42" stroke-width="12" fill="none"/><rect x="57" y="82" width="31" height="49" rx="12" fill="#536f72" stroke="#263b42" stroke-width="4"/><rect x="152" y="82" width="31" height="49" rx="12" fill="#536f72" stroke="#263b42" stroke-width="4"/><path d="M61 108h18m77 0h18" stroke="#a5bab5" stroke-width="4"/>',
 lamp:'<ellipse cx="125" cy="143" rx="68" ry="8" fill="#755741" opacity=".20"/><path d="M137 133V53l-26-17" stroke="#5a5246" stroke-width="8" fill="none" stroke-linecap="round"/><path d="M85 38q3-16 18-16h11q17 0 19 15l7 24H59z" fill="#cd985e" stroke="#5a5246" stroke-width="3"/><path d="M70 62h60l20 40H53z" fill="#ecc778" opacity=".43"/><rect x="103" y="130" width="68" height="11" rx="5" fill="#5a5246"/>',
 stand:'<ellipse cx="121" cy="138" rx="77" ry="9" fill="#755741" opacity=".15"/><path d="M67 120l45-60 66 56M73 120h105" stroke="#687577" stroke-width="7" stroke-linecap="round" fill="none"/><path d="M56 92q0-8 6-10l115-45q8-3 10 5l8 18q2 6-4 8L73 113q-7 2-10-4z" fill="#b9c4ba" stroke="#687577" stroke-width="4"/><path d="M75 101l110-42" stroke="#edf0e7" stroke-width="3"/>',
 notebook:'<ellipse cx="122" cy="141" rx="75" ry="8" fill="#755741" opacity=".17"/><path d="M79 34l95 18-13 80-93-17z" fill="#be7d62" stroke="#825847" stroke-width="3"/><path d="M63 49h89v82H63z" fill="#ead2a0" stroke="#825847" stroke-width="3"/><path d="M75 49v82M91 78h43m-43 10h32m-32 10h36" stroke="#825847" stroke-width="3" stroke-linecap="round"/>',
 bottle:'<ellipse cx="122" cy="142" rx="68" ry="8" fill="#755741" opacity=".18"/><rect x="95" y="23" width="51" height="28" rx="8" fill="#536459" stroke="#35463f" stroke-width="3"/><path d="M94 44h53l12 24v55q0 17-16 17h-45q-16 0-16-17V69z" fill="#8a9b7f" stroke="#35463f" stroke-width="4"/><path d="M87 79h67m-67 31h67" stroke="#e7d8b6" stroke-width="4"/>'
};
function svg(name){return '<svg viewBox="0 0 240 160" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">'+(art[name]||art.bag)+'</svg>'}
const state={products:[],policies:[],cart:{items:[],subtotal:0,shipping:0,total:0},user:null,csrf:'',view:'shop',category:'All',checkoutKey:null,signMode:'login'};
let toastTimer;
async function api(path,data){
 const post=data!==undefined;
 const r=await fetch(path,{...(post?{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':state.csrf},body:JSON.stringify(data)}:{})});
 const j=await r.json();if(!r.ok){throw new Error(j.error||'The request did not complete.');}return j;
}
function say(message){$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,3500);}
function empty(t){return '<p class="empty">'+esc(t)+'</p>'}
function renderFilters(){
 const cats=['All',...new Set(state.products.map(p=>p.category))];
 $('filters').innerHTML=cats.map(c=>'<button class="filter" data-category="'+esc(c)+'" aria-pressed="'+(c===state.category)+'">'+esc(c)+'</button>').join('');
}
function renderProducts(){
 const s=$('search').value.trim().toLowerCase(), bits=s.split(/\s+/).filter(Boolean);
 const list=state.products.filter(p=>(state.category==='All'||state.category===p.category)&&bits.every(t=>(p.name+' '+p.category+' '+p.description).toLowerCase().includes(t)));
 $('product-count').textContent=list.length+' '+(list.length===1?'product':'products');
 $('products').innerHTML=list.length?list.map(p=>'<article class="product" id="product-'+esc(p.id)+'"><div class="art" data-art="'+esc(p.art)+'">'+svg(p.art)+'</div><div class="product-body"><div class="stock">'+esc(p.category)+' · '+(p.stock?'In stock':'Out of stock')+'</div><h3>'+esc(p.name)+'</h3><p class="desc">'+esc(p.description)+'</p><div class="row"><strong>'+rupees(p.price)+'</strong><button class="primary" data-add="'+esc(p.id)+'"'+(p.stock?'':' disabled')+'>Add to bag</button></div></div></article>').join(''):empty('No products match. Try a different search.');
}
function renderPolicies(){
 $('policies').innerHTML=state.policies.map(p=>'<article id="policy-'+esc(p.id)+'"><h3>'+esc(p.name)+'</h3><p>'+esc(p.text)+'</p></article>').join('');
}
function acceptSession(j){
 state.user=j.user;state.csrf=j.csrf;state.cart=j.cart;state.checkoutKey=null;
 $('account-button').textContent=state.user?'Account':'Sign in';$('staff-tab').hidden=state.user?.role!=='admin';refreshCount();
}
function refreshCount(){
 $('basket-count').textContent=state.cart.items.reduce((x,i)=>x+i.qty,0);
 if(state.view==='basket')renderBasket();
}
function renderBasket(){
 const c=state.cart;
 $('basket').innerHTML=!c.items.length?empty('Your bag is empty. Add something from the shop.'):'<div class="cart-grid"><div class="card">'+c.items.map(p=>'<div class="basket-item"><div><h3>'+esc(p.name)+'</h3><div class="muted">'+rupees(p.price)+' each</div></div><div class="controls"><button class="step" data-set="'+esc(p.id)+'" data-qty="'+(p.qty-1)+'" aria-label="Decrease '+esc(p.name)+' quantity">−</button><strong>'+esc(p.qty)+'</strong><button class="step" data-set="'+esc(p.id)+'" data-qty="'+(p.qty+1)+'" aria-label="Increase '+esc(p.name)+' quantity" '+(p.qty>=p.stock||p.qty>=10?'disabled':'')+'>+</button><button class="ghost" data-set="'+esc(p.id)+'" data-qty="0">Remove</button></div></div>').join('')+'</div><aside class="summary"><h2>Order summary</h2><div class="money-line"><span>Subtotal</span><span>'+rupees(c.subtotal)+'</span></div><div class="money-line"><span>Demo delivery</span><span>'+rupees(c.shipping)+'</span></div><div class="money-line total"><span>Total</span><span>'+rupees(c.total)+'</span></div><p class="muted small">Test checkout. No card or address needed.</p><button class="primary" id="checkout" type="button">'+(state.user?'Place test order':'Sign in to order')+'</button></aside></div>';
}
function date(d){try{return new Date(d).toLocaleString();}catch{return ''}}
function orderCard(o,staff=false){
 const list=o.items.map(i=>'<li>'+esc(i.name)+' × '+esc(i.qty)+'</li>').join('');
 const timeline=stageNames.map((s,i)=>{const done=o.history.find(x=>x.status===s);return '<li class="'+(done?'done':'')+'">'+esc(s)+(done?'<br><span class="muted">'+esc(date(done.at))+'</span>':'')+'</li>'}).join('');
 return '<article class="card"><div class="order-header"><div><h3>Order #'+esc(o.id)+'</h3><p class="muted order-date">'+esc(date(o.created))+(staff?' · '+esc(o.email||''):'')+'</p></div><span class="pill">'+esc(o.status)+'</span></div><ul class="order-lines">'+list+'</ul><p><strong>'+rupees(o.total)+'</strong> · Test order, no payment collected</p><ol class="timeline" aria-label="Order status history">'+timeline+'</ol>'+(staff&&o.stage<3?'<button class="outline" data-advance="'+esc(o.id)+'" data-stage="'+esc(o.stage)+'">Mark '+esc(stageNames[o.stage+1])+'</button>':'')+'</article>';
}
async function renderOrders(){
 if(!state.user){$('orders').innerHTML=empty('Sign in to view your orders.')+'<button class="primary" data-sign>Sign in</button>';return}
 $('orders').innerHTML=empty('Loading orders…');
 const j=await api('/api/orders');
 $('orders').innerHTML=j.orders.length?'<div class="orders-grid">'+j.orders.map(x=>orderCard(x)).join('')+'</div>':empty('No orders yet. Your test orders will appear here.');
}
async function renderStaff(){
 if(state.user?.role!=='admin'){state.view='shop';return;}
 $('staff').innerHTML=empty('Loading store data…');
 const j=await api('/api/admin');
 $('staff').innerHTML='<div class="orders-grid"><section class="card"><h3>Inventory</h3><ul class="inventory">'+j.inventory.map(i=>'<li>'+esc(i.name)+': '+esc(i.stock)+'</li>').join('')+'</ul></section>'+j.orders.map(o=>orderCard(o,true)).join('')+(j.orders.length?'':empty('No orders yet.'))+'</div>';
}
async function view(which,scroll=true){
 if(which==='staff'&&state.user?.role!=='admin')return;
 state.view=which;
 for(const v of ['shop','orders','staff','basket'])$('view-'+v).hidden=v!==which;
 document.querySelectorAll('nav [data-view]').forEach(b=>{if(b.dataset.view===which)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
 if(scroll)window.scrollTo({top:0,behavior:'instant'});
 if(which==='basket')renderBasket();
 if(which==='orders')await renderOrders();
 if(which==='staff')await renderStaff();
}
function account(){
 const member=!!state.user;
 $('auth-form').hidden=member;$('account-state').hidden=!member;
 if(member){$('account-title').textContent='Your account';$('account-email').textContent=state.user.email;}
 else{setMode('login');}
 if(!$('account-dialog').open)$('account-dialog').showModal();
}
function setMode(mode){
 state.signMode=mode;const sign=mode==='login';
 $('account-title').textContent=sign?'Sign in':'Create an account';
 $('auth-submit').textContent=sign?'Sign in':'Create account';
 $('auth-switch').textContent=sign?'Create an account':'Back to sign in';
 $('password').autocomplete=sign?'current-password':'new-password';
 $('account-error').hidden=true;
}
$('auth-form').addEventListener('submit',async e=>{
 e.preventDefault();const b=$('auth-submit');b.disabled=true;
 try{acceptSession(await api('/api/'+state.signMode,{email:$('email').value,password:$('password').value}));$('account-dialog').close();$('auth-form').reset();say('Signed in.');await view(state.view,false);}
 catch(err){$('account-error').textContent=err.message;$('account-error').hidden=false;}
 finally{b.disabled=false;}
});
$('account-button').addEventListener('click',account);
$('account-close').addEventListener('click',()=>$('account-dialog').close());
$('auth-switch').addEventListener('click',()=>setMode(state.signMode==='login'?'signup':'login'));
$('signout').addEventListener('click',async()=>{try{acceptSession(await api('/api/logout',{}));$('account-dialog').close();say('Signed out.');await view(state.view==='staff'?'shop':state.view,false);}catch(e){say(e.message)}});
$('search').addEventListener('input',renderProducts);
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');
 if(!b)return;
 try{
  if(b.dataset.view){await view(b.dataset.view);return;}
  if(b.dataset.category){state.category=b.dataset.category;renderFilters();renderProducts();return;}
  if(b.hasAttribute('data-sign')){account();return;}
  if(b.dataset.add||b.dataset.set){
   b.disabled=true;
   try{const add=b.dataset.add;const j=await api('/api/cart',add?{product:add,delta:1}:{product:b.dataset.set,qty:Number(b.dataset.qty)});
    state.cart=j.cart;state.checkoutKey=null;refreshCount();if(add)say('Added to your bag.');
   }finally{b.disabled=false;}return;
  }
  if(b.id==='checkout'){
   if(!state.user){account();return;}
   b.disabled=true;
   try{
    state.checkoutKey=state.checkoutKey||(globalThis.crypto?.randomUUID?.()??('order-'+Date.now()+'-'+Math.random().toString(36).slice(2)));
    const j=await api('/api/checkout',{key:state.checkoutKey});
    state.cart=j.cart;state.checkoutKey=null;refreshCount();
    state.products=(await api('/api/catalogue')).products;
    renderProducts();await view('orders');say('Test order #'+j.order.id+' confirmed.');
   }finally{b.disabled=false;}return;
  }
  if(b.dataset.advance){b.disabled=true;try{await api('/api/admin/advance',{id:Number(b.dataset.advance),stage:Number(b.dataset.stage)});await renderStaff();say('Order updated.');}finally{b.disabled=false;}}
 }catch(err){say(err.message);}
});
function appendChat(cls,content){
 const p=document.createElement('div');p.className=cls;p.textContent=content;$('chat-log').append(p);$('chat-log').scrollTop=$('chat-log').scrollHeight;return p;
}
let asking=false;
async function ask(q){
 q=q.trim();if(q.length<2||asking)return;asking=true;
 appendChat('question-msg',q);const out=appendChat('assistant-msg','Looking in the catalogue…');$('question').value='';
 try{const a=await api('/api/chat',{question:q});out.textContent=a.answer;
  if(a.sources.length){const row=document.createElement('div');row.className='source-links';
   for(const s of a.sources){const link=document.createElement('a');link.href=s.href;link.textContent='['+s.id+'] '+s.title;link.title=s.excerpt;link.addEventListener('click',e=>{
    e.preventDefault();$('chat-dialog').close();state.category='All';$('search').value='';renderFilters();renderProducts();view('shop',false);
    document.getElementById(s.href.slice(1))?.scrollIntoView({block:'start'});history.replaceState(null,'',s.href);
   });row.append(link);}out.appendChild(row);
  }
 }catch(err){out.textContent=err.message;}
 finally{asking=false;$('chat-log').scrollTop=$('chat-log').scrollHeight;}
}
$('chat-open').addEventListener('click',()=>$('chat-dialog').showModal());
$('chat-close').addEventListener('click',()=>$('chat-dialog').close());
$('chat-form').addEventListener('submit',e=>{e.preventDefault();ask($('question').value);});
$('chat-chips').addEventListener('click',e=>{if(e.target.tagName==='BUTTON')ask(e.target.textContent);});
document.querySelector('.hero-art').innerHTML=svg('bag');
(async()=>{
 try{
  const [session,shop]=await Promise.all([api('/api/session'),api('/api/catalogue')]);
  state.products=shop.products;state.policies=shop.policies;acceptSession(session);renderFilters();renderProducts();renderPolicies();
  const anchor=location.hash.slice(1);if(anchor)document.getElementById(anchor)?.scrollIntoView({block:'start'});
 }catch(err){$('products').innerHTML=empty('Could not connect to the store. Open the localhost URL printed by the server.');say(err.message);}
})();
