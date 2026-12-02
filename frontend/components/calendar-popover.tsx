'use client';
import {useState,useEffect} from 'react';
import Link from 'next/link';
import {CalendarDays,ChevronLeft,ChevronRight,ChevronDown,Clock3,CheckCircle2,ListChecks,X,ExternalLink} from 'lucide-react';
import type {CalendarEntry} from '@/lib/calendar';
const tz='America/Chicago';
const ymd=(year:number,month:number,day:number)=>`${year}-${String(month+1).padStart(2,'0')}-${String(day).padStart(2,'0')}`;
function todayChicago(){const p=new Intl.DateTimeFormat('en-US',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());const part=(t:string)=>p.find(x=>x.type===t)?.value||'';return `${part('year')}-${part('month')}-${part('day')}`;}
const pretty=(day:string)=>new Intl.DateTimeFormat('en-US',{timeZone:'UTC',weekday:'short',month:'short',day:'numeric',year:'numeric'}).format(new Date(`${day}T12:00:00Z`));
export function CalendarPopover({initialLabel}:{initialLabel?:string}){
 const [open,setOpen]=useState(false),[selected,setSelected]=useState(todayChicago),[month,setMonth]=useState(()=>{const d=todayChicago();return {year:Number(d.slice(0,4)),month:Number(d.slice(5,7))-1};});
 const [events,setEvents]=useState<CalendarEntry[]>([]),[pending,setPending]=useState(0),[loading,setLoading]=useState(false),[error,setError]=useState('');
 useEffect(()=>{if(!open)return;const control=new AbortController();setLoading(true);setError('');
  fetch('/api/calendar',{signal:control.signal,cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('Unable to load the calendar');return r.json();}).then(data=>{setEvents(data.events||[]);setPending(data.pendingApprovals||0);}).catch(e=>{if(e.name!=='AbortError')setError('Could not load events. Check the FastAPI backend.');}).finally(()=>setLoading(false));
  return()=>control.abort();
 },[open]);
 useEffect(()=>{if(!open)return;const onKey=(e:KeyboardEvent)=>{if(e.key==='Escape')setOpen(false);};window.addEventListener('keydown',onKey);return()=>window.removeEventListener('keydown',onKey);},[open]);
 const changeMonth=(offset:number)=>{const d=new Date(month.year,month.month+offset,1);setMonth({year:d.getFullYear(),month:d.getMonth()});};
 const first=new Date(month.year,month.month,1).getDay(),days=new Date(month.year,month.month+1,0).getDate();
 const selectedItems=events.filter(e=>e.day===selected).sort((a,b)=>a.time.localeCompare(b.time));
 const count=new Map<string,number>();for(const e of events)count.set(e.day,(count.get(e.day)||0)+1);
 return <div className="calendar-widget">
 <button className="reference-date reference-date-button" aria-expanded={open} aria-controls="cedarline-date-picker" type="button" onClick={()=>setOpen(!open)}><CalendarDays size={17}/>{initialLabel||pretty(selected)}<ChevronDown size={14}/></button>
 {open&&<div id="cedarline-date-picker" className="calendar-popover" role="dialog" aria-label="Schedule calendar">
  <div className="calendar-popover-head"><div><strong>Schedule calendar</strong><span>View your day in Central Time</span></div><button className="calendar-icon-btn" onClick={()=>setOpen(false)} aria-label="Close calendar"><X size={18}/></button></div>
  <div className="calendar-month-nav"><button className="calendar-icon-btn" onClick={()=>changeMonth(-1)} aria-label="Previous month"><ChevronLeft size={19}/></button><strong>{new Intl.DateTimeFormat('en-US',{month:'long',year:'numeric'}).format(new Date(month.year,month.month,1))}</strong><button className="calendar-icon-btn" onClick={()=>changeMonth(1)} aria-label="Next month"><ChevronRight size={19}/></button></div>
  <div className="calendar-weekdays">{'SMTWTFS'.split('').map((d,i)=><span key={i}>{d}</span>)}</div>
  <div className="calendar-days">{Array.from({length:first},(_,i)=><span key={`blank-${i}`}/>)}{Array.from({length:days},(_,i)=>{
   const date=ymd(month.year,month.month,i+1),n=count.get(date)||0;return <button type="button" aria-pressed={selected===date} key={date} onClick={()=>setSelected(date)} className={`calendar-day ${selected===date?'selected':''} ${date===todayChicago()?'today':''}`} aria-label={`${pretty(date)}${n?`, ${n} events`:''}`}><span>{i+1}</span>{n>0&&<span className="calendar-day-dot"/>}</button>;
  })}</div>
  <div className="calendar-day-summary"><div className="calendar-day-header"><strong>{pretty(selected)}</strong><span>{selectedItems.length} scheduled</span></div>
  {loading?<p className="calendar-empty">Loading calendar…</p>:error?<p className="calendar-empty calendar-error" role="alert">{error}</p>:selectedItems.length?<div className="calendar-event-list">{selectedItems.map(e=><Link onClick={()=>setOpen(false)} href={e.href} className="calendar-event" key={`${e.kind}-${e.id}`}><span className="calendar-event-icon">{e.kind==='appointment'?<Clock3 size={15}/>:<ListChecks size={15}/>}</span><span><strong>{e.title}</strong><small>{e.time} · {e.subtitle}</small></span><ChevronRight size={16}/></Link>)}</div>:<p className="calendar-empty">No appointments or follow-ups for this day.</p>}
  {pending>0&&<Link onClick={()=>setOpen(false)} className="calendar-approval-link" href="/approvals"><CheckCircle2 size={16}/>{pending} approvals awaiting review <ExternalLink size={14}/></Link>}
  <div className="calendar-popover-footer"><button onClick={()=>{const d=todayChicago();setSelected(d);setMonth({year:Number(d.slice(0,4)),month:Number(d.slice(5,7))-1});}}>Today</button><Link onClick={()=>setOpen(false)} href={`/appointments?day=${selected}`}>View selected day <ChevronRight size={15}/></Link></div>
  </div>
 </div>}
 </div>;
}
