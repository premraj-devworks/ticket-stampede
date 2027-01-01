import React, {useState,useEffect,useCallback,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import './styles.css';

const money = n => new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(n/100);
const date = n => new Date(n*1000).toLocaleString('en-IN',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
const glyph = {Music:'♫',Tech:'⌘',Comedy:'✳',Sports:'↗'};
const saved = () => {try{return JSON.parse(sessionStorage.getItem('stampede-session'))}catch{return null}};
async function api(path, {token,method='GET',body,key}={}) {
  const res=await fetch('/api'+path,{method,headers:{
    ...(body?{'Content-Type':'application/json'}:{}),
    ...(token?{Authorization:'Bearer '+token}:{}),
    ...(key?{'Idempotency-Key':key}:{}),
  },...(body?{body:JSON.stringify(body)}:{})});
  const data=await res.json().catch(()=>({detail:'Unexpected server response'}));
  if(!res.ok){const err=new Error(typeof data.detail==='string'?data.detail:data.detail?.map?.(d=>d.msg).join('; ')||'Request failed');err.status=res.status;throw err}
  return data;
}
function App(){
  const [session,setSession]=useState(saved),[events,setEvents]=useState([]),[bookings,setBookings]=useState([]);
  const [tab,setTab]=useState('events'),[category,setCategory]=useState('All'),[query,setQuery]=useState('');
  const [auth,setAuth]=useState(null),[selected,setSelected]=useState(null),[quantity,setQuantity]=useState(1);
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[now,setNow]=useState(Date.now()),[loading,setLoading]=useState(true);
  const pendingKey=useRef(null);
  const token=session?.token;
  const refresh=useCallback(async()=>{
    try{
      const list=await api('/events');setEvents(list);
      if(token)setBookings(await api('/bookings',{token}));else setBookings([]);
    }catch(e){if(e.status===401){sessionStorage.removeItem('stampede-session');setSession(null);setTab('events');setError('Your session expired. Sign in again.')}else setError(e.message)}
    finally{setLoading(false)}
  },[token]);
  useEffect(()=>{refresh();const timer=setInterval(refresh,10000);return()=>clearInterval(timer)},[refresh]);
  useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer)},[]);
  const sessionUpdate=s=>{setSession(s);sessionStorage.setItem('stampede-session',JSON.stringify(s));setAuth(null);setNotice('You are signed in.');setError('')};
  function logout(){sessionStorage.removeItem('stampede-session');setSession(null);setBookings([]);setSelected(null);setTab('events');setNotice('Signed out.')}
  async function act(fn){setBusy(true);setError('');setNotice('');try{await fn()}catch(e){setError(e.message)}finally{setBusy(false)}}
  function choose(event){if(!session){setAuth('login');setNotice('Sign in to reserve tickets.');return}pendingKey.current=null;setQuantity(1);setSelected(event)}
  async function reserve(){await act(async()=>{
    if(!pendingKey.current)pendingKey.current=crypto.randomUUID();
    try{await api('/bookings',{token,method:'POST',key:pendingKey.current,body:{event_id:selected.id,quantity}})}
    catch(e){if(e.status>=400&&e.status<500)pendingKey.current=null;throw e}
    setSelected(null);pendingKey.current=null;setTab('bookings');setNotice('Tickets held! Complete demo checkout before your reservation expires.');await refresh();
  })}
  async function updateBooking(id,action){await act(async()=>{await api('/bookings/'+id+'/'+action,{method:'POST',token});setNotice(action==='confirm'?'Booking confirmed. No real payment was collected.':'Booking cancelled. Tickets have been released.');await refresh()})}
  async function createEvent(form){await act(async()=>{await api('/events',{token,method:'POST',body:form});setNotice('Event published.');setTab('events');await refresh()})}
  const options=['All',...new Set(events.map(e=>e.category))],visible=events.filter(e=>(category==='All'||e.category===category)&&[e.title,e.venue].join(' ').toLowerCase().includes(query.toLowerCase()));
  const reservations=bookings.filter(b=>b.status==='reserved');
  const selectedFresh=selected&&events.find(e=>e.id===selected.id)||selected;
  return <div className="app">
    <header><div className="brand" onClick={()=>setTab('events')}><span className="mark">TS</span><div>ticket<span>stampede</span><small>EVENTS / TICKETS</small></div></div>
      <nav><button className={tab==='events'?'nav-active':''} onClick={()=>setTab('events')}>Discover</button>
      <button className={tab==='bookings'?'nav-active':''} onClick={()=>session?setTab('bookings'):setAuth('login')}>My tickets {reservations.length>0&&<b>{reservations.length}</b>}</button>
      {session?.user.role==='admin'&&<button className={tab==='admin'?'nav-active':''} onClick={()=>setTab('admin')}>Admin</button>}</nav>
      <div className="account">{session?<><span className="username">{session.user.name}</span><button className="outline" onClick={logout}>Sign out</button></>:<button className="primary" onClick={()=>setAuth('login')}>Sign in</button>}</div>
    </header>
    <main>
      {error&&<div role="alert" className="message error"><span>{error}</span><button onClick={()=>setError('')}>×</button></div>}
      {notice&&<div role="status" className="message"><span>{notice}</span><button onClick={()=>setNotice('')}>×</button></div>}
      {tab==='events'&&<>
        <section className="hero"><div><div className="eyebrow"><span className="live-dot"/> TICKETS ARE LIVE</div><h1>Make it<br/> <em>an occasion.</em></h1><p>Find your next experience. Reserve your place and book with confidence.</p><a href="#events" className="primary">Explore events <span>↗</span></a></div><div className="hero-ticket" aria-hidden="true"><div className="ticket-top"><span>ADMIT ONE</span><span>↗</span></div><div className="ticket-main">THE<br/> GOOD<br/> TIMES<span>.</span></div><div className="ticket-footer"><div className="barcode"/><b>TS / 001</b></div></div></section>
        <section className="section" id="events"><div className="section-heading"><div><p className="eyebrow">FIND YOUR NEXT EVENT</p><h2>What's on</h2></div><input className="search" aria-label="Search events" placeholder="Search events or venues" value={query} onChange={e=>setQuery(e.target.value)}/></div>
        <div className="filters">{options.map(c=><button key={c} className={category===c?'filter active':'filter'} onClick={()=>setCategory(c)}>{c}</button>)}</div>
        {loading?<div className="empty">Loading events…</div>:visible.length===0?<div className="empty">No matching events.</div>:<div className="event-grid">{visible.map((event,i)=>{
          const ended=event.starts_at*1000<=now,used=event.capacity-event.available;return <article className="event" key={event.id}><div className={'art art-'+(i%4)}><span className="art-icon">{glyph[event.category]||'✦'}</span><span className="category">{event.category}</span><span className="art-date">{new Date(event.starts_at*1000).toLocaleDateString('en-IN',{day:'numeric',month:'short'})}</span></div><div className="event-body"><p className="meta">{date(event.starts_at)}</p><h3>{event.title}</h3><p className="venue">⌖ {event.venue}</p><div className="availability"><div><span>{ended?'Event started':event.available===0?'Sold out':event.available+' available'}</span><span>{event.capacity} total</span></div><div className="meter"><i style={{width:(used/event.capacity*100)+'%'}}/></div></div><div className="event-footer"><div><span>FROM</span><strong>{money(event.price_cents)}</strong></div><button className="primary" disabled={ended||event.available===0} onClick={()=>choose(event)}>Reserve ↗</button></div></div></article>
        })}</div>}
        </section></>}
      {tab==='bookings'&&<section className="section page"><p className="eyebrow">YOUR RESERVATIONS</p><h1>My tickets</h1><p className="muted">Manage your bookings and complete simulated checkout.</p>
        {bookings.length===0?<div className="empty">No tickets yet. <button className="primary" onClick={()=>setTab('events')}>Find an event</button></div>:<div className="booking-list">{bookings.map(b=>{const remaining=Math.max(0,Math.ceil((b.expires_at*1000-now)/1000));return <article className="booking" key={b.id}><div><span className={'status '+b.status}>{b.status}</span><h3>{b.title}</h3><p className="muted">{date(b.starts_at)} · {b.quantity} ticket{b.quantity===1?'':'s'}</p><small>Ref: {b.id.slice(0,8).toUpperCase()}</small></div><div className="booking-actions"><strong>{money(b.total_cents)}</strong>{b.status==='reserved'&&<span className="countdown">Hold: {Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')}</span>}{b.status==='reserved'&&<button className="primary" disabled={busy||!remaining} onClick={()=>updateBooking(b.id,'confirm')}>Confirm demo payment</button>}{['reserved','confirmed'].includes(b.status)&&<button className="outline" disabled={busy||b.starts_at*1000<=now} onClick={()=>updateBooking(b.id,'cancel')}>Cancel booking</button>}</div></article>})}</div>}
      </section>}
      {tab==='admin'&&session?.user.role==='admin'&&<section className="section page"><p className="eyebrow">ADMINISTRATION</p><h1>Event control</h1><div className="stats"><div><small>EVENTS</small><strong>{events.length}</strong></div><div><small>TOTAL INVENTORY</small><strong>{events.reduce((n,e)=>n+e.capacity,0)}</strong></div><div><small>AVAILABLE</small><strong>{events.reduce((n,e)=>n+e.available,0)}</strong></div></div><EventForm create={createEvent} busy={busy}/></section>}
    </main>
    <footer><span>Ticket Stampede</span><span>Demo bookings only · No real payments</span></footer>
    {auth&&<div className="overlay" onClick={()=>!busy&&setAuth(null)}><div className="dialog" role="dialog" aria-modal="true" aria-label="Account" onClick={e=>e.stopPropagation()}><button className="close" aria-label="Close" disabled={busy} onClick={()=>setAuth(null)}>×</button><AuthForm mode={auth} change={setAuth} submit={form=>act(async()=>sessionUpdate(await api('/auth/'+(auth==='register'?'register':'login'),{method:'POST',body:form})))} busy={busy} error={error}/></div></div>}
    {selected&&<div className="overlay" onClick={()=>!busy&&setSelected(null)}><div className="dialog" role="dialog" aria-modal="true" aria-label="Reserve tickets" onClick={e=>e.stopPropagation()}><button className="close" aria-label="Close" disabled={busy} onClick={()=>setSelected(null)}>×</button><p className="eyebrow">RESERVE TICKETS</p><h2>{selected.title}</h2><p className="muted">{date(selected.starts_at)} · {selected.venue}</p><label>Quantity<select disabled={busy||!!pendingKey.current} value={quantity} onChange={e=>{setQuantity(+e.target.value);pendingKey.current=null}}>{Array.from({length:Math.min(10,Math.max(quantity,selectedFresh.available))},(_,i)=><option key={i+1}>{i+1}</option>)}</select></label><div className="total"><span>Reservation total</span><strong>{money(selected.price_cents*quantity)}</strong></div><p className="muted">Your tickets will be held temporarily. No payment is required at this step.</p>{error&&<p className="inline-error">{error}</p>}<button className="primary full" disabled={busy||(!pendingKey.current&&selectedFresh.available<quantity)} onClick={reserve}>{busy?'Reserving…':'Reserve tickets'}</button></div></div>}
  </div>
}
function AuthForm({mode,change,submit,busy,error}){
  return <form onSubmit={e=>{e.preventDefault();submit(Object.fromEntries(new FormData(e.currentTarget)))}}><p className="eyebrow">YOUR ACCOUNT</p><h2>{mode==='register'?'Create an account':'Welcome back'}</h2>{mode==='register'&&<label>Name<input name="name" required maxLength={100} autoComplete="name"/></label>}<label>Email<input name="email" type="email" required autoComplete="email"/></label><label>Password<input name="password" type="password" required minLength={mode==='register'?8:1} maxLength={128} autoComplete={mode==='register'?'new-password':'current-password'}/></label>{error&&<p className="inline-error">{error}</p>}<button className="primary full" disabled={busy}>{busy?'Please wait…':mode==='register'?'Create account':'Sign in'}</button><p className="muted">{mode==='register'?'Already registered?':'New here?'} <button className="link" type="button" onClick={()=>change(mode==='register'?'login':'register')}>{mode==='register'?'Sign in':'Create account'}</button></p></form>
}
function EventForm({create,busy}){return <form className="admin-form" onSubmit={e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget));create({...data,starts_at:new Date(data.starts_at).toISOString(),capacity:Number(data.capacity),price_cents:Math.round(Number(data.price_cents)*100)})}}><h2>Publish a new event</h2><div className="form-grid"><label>Title<input name="title" required maxLength={120}/></label><label>Category<input name="category" required maxLength={40}/></label><label>Venue<input name="venue" required maxLength={120}/></label><label>Start time<input type="datetime-local" name="starts_at" required/></label><label>Price (₹)<input type="number" name="price_cents" min="0" max="1000000" step=".01" required/></label><label>Capacity<input type="number" name="capacity" min="1" max="1000000" required/></label></div><button className="primary" disabled={busy}>Publish event</button></form>}
createRoot(document.getElementById('root')).render(<App/>);
