import Link from 'next/link';
import {PageHeading} from '@/components/page-heading';
import {getAPI,Appointment,SandboxMessage,Workflow,Lead,Property,MarketingDraft} from '@/lib/api';
import {Status} from '@/components/status';
import {DesignKpi,ReferenceDate,Photo,ctDate} from '@/components/reference-ui';
import {CalendarDays,ClipboardCheck,Mail,ArrowRight,Clock3,Send,CheckCircle2,ChevronRight} from 'lucide-react';
export const dynamic='force-dynamic';
export default async function Appointments({searchParams}:{searchParams:Promise<{day?:string}>}){
 const {day=''}=await searchParams; const selectedDay=/^\d{4}-\d{2}-\d{2}$/.test(day)?day:null;
 let appts:Appointment[]=[];let messages:SandboxMessage[]=[];let workflows:Workflow[]=[];let leads:Lead[]=[];let listings:Property[]=[];let drafts:MarketingDraft[]=[];let error='';
 try{[appts,messages,workflows,leads,listings,drafts]=await Promise.all([getAPI<Appointment[]>('/api/v1/appointments'),getAPI<SandboxMessage[]>('/api/v1/outbox'),getAPI<Workflow[]>('/api/v1/workflows'),getAPI<Lead[]>('/api/v1/leads'),getAPI<Property[]>('/api/v1/listings'),getAPI<MarketingDraft[]>('/api/v1/marketing')]);}catch{error='Unable to load appointments and approvals.'}
 const wm=new Map(workflows.map(w=>[w.id,w])); const lm=new Map(leads.map(l=>[l.id,l]));const pm=new Map(listings.map(l=>[l.id,l]));
 const pending=workflows.filter(w=>w.status==='awaiting_approval');const pendingMarketing=drafts.filter(d=>d.status==='pending_approval');
 const confirmed=appts.filter(a=>a.status==='confirmed').sort((a,b)=>a.start_at.localeCompare(b.start_at));
 const dateKey=(iso:string)=>{const part=new Intl.DateTimeFormat('en-US',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date(iso));const val=(t:string)=>part.find(x=>x.type===t)?.value||'';return `${val('year')}-${val('month')}-${val('day')}`;};
 const displayed=selectedDay?confirmed.filter(a=>dateKey(a.start_at)===selectedDay):confirmed;
 const upcoming=(selectedDay?displayed:confirmed.filter(a=>new Date(a.start_at).getTime()>=Date.now()-86400000)).slice(0,4);
 const dayFmt=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'});
 const today=dayFmt.format(new Date());const todayCount=confirmed.filter(a=>dayFmt.format(new Date(a.start_at))===today).length;
 return <div className="reference-appointments">
 <PageHeading eyebrow="YOUR SCHEDULE" title="Appointments & Approvals" description="Manage property viewings, client confirmations, and outgoing communications in one place." action={<ReferenceDate/>}/>
 {error?<p className="notice error">{error}</p>:<>
 {selectedDay&&<div className="selected-day-banner"><CalendarDays size={18}/> Showing viewings for {new Intl.DateTimeFormat('en-US',{dateStyle:'full',timeZone:'UTC'}).format(new Date(`${selectedDay}T12:00:00Z`))}<Link href="/appointments">Show all appointments <ArrowRight size={15}/></Link></div>}
 <section className="design-kpi-grid" aria-label="Appointment statistics">
  <DesignKpi label="Today's viewings" value={todayCount} icon={<CalendarDays size={22}/>} detail="Scheduled for today"/>
  <DesignKpi label="Pending approvals" value={pending.length+pendingMarketing.length} icon={<ClipboardCheck size={22}/>} detail="Waiting for review"/>
  <DesignKpi label="Confirmed appointments" value={selectedDay?displayed.length:confirmed.length} icon={<CheckCircle2 size={22}/>} detail="Saved in the calendar"/>
  <DesignKpi label="Drafts in outbox" value={messages.length} icon={<Send size={22}/>} detail="Saved communication drafts"/>
 </section>
 <div className="reference-appointments-mid">
  <section className="reference-dark-schedule"><div className="reference-section-head"><div><h2><CalendarDays size={24}/> Upcoming Viewings</h2><p>Your next confirmed viewing appointments.</p></div><Link href="#confirmed-appointments">View calendar <ArrowRight size={16}/></Link></div><div className="reference-dark-rows">
  {upcoming.length?upcoming.map((a,i)=><Link href="#confirmed-appointments" className="reference-dark-appointment" key={a.id}><div className="reference-dark-slot"><strong>{ctDate(a.start_at,'time')}</strong><span>{ctDate(a.start_at)}</span></div><span className="reference-gold-stroke"/><div className="reference-dark-booking"><strong>Property Viewing</strong><small>{pm.get(a.property_listing_id)?.street_address||'Property viewing'} · {lm.get(wm.get(a.workflow_id)?.lead_id||'')?.full_name||'Client'}</small></div><Photo index={i}/></Link>):<p className="reference-no-records">Your calendar has no upcoming confirmed viewings.</p>}
  </div></section>
  <section className="reference-card"><div className="reference-section-head"><div><h2><ClipboardCheck size={24}/> Pending Approvals</h2><p>Review important actions before they are finalized.</p></div><Link href="/approvals">View all <ArrowRight size={16}/></Link></div>
  <div className="reference-approval-rows">{pending.slice(0,3).map(w=><div className="reference-approval-row" key={w.id}><span className="design-kpi-icon"><CalendarDays size={20}/></span><div className="reference-approval-copy"><strong>Viewing confirmation</strong><small>{lm.get(w.lead_id)?.full_name||'Client'} · Review proposed time</small></div><Link className="reference-approve-btn" href={`/workflows/${w.id}`}>Review</Link><Link className="reference-decline-btn" href={`/workflows/${w.id}`}>Details</Link></div>)}{pendingMarketing.slice(0,3).map(d=><div className="reference-approval-row" key={d.id}><span className="design-kpi-icon"><Mail size={20}/></span><div className="reference-approval-copy"><strong>{d.headline}</strong><small>{d.listing_ref} · Marketing approval</small></div><Link className="reference-approve-btn" href="/marketing">Review</Link></div>)}{!pending.length&&!pendingMarketing.length&&<p className="empty-text">No approvals are waiting.</p>}</div>
  </section>
 </div>
 <div className="reference-appointments-lower">
  <section className="reference-card" id="confirmed-appointments"><div className="reference-section-head"><div><h2><CalendarDays size={23}/> Confirmed Appointments</h2><p>Upcoming and recently confirmed property viewings.</p></div><Link href="/appointments" className="reference-soft-link">All appointments</Link></div><div className="table-overflow"><table className="reference-table reference-booking-table"><thead><tr><th>DATE & TIME</th><th>PROPERTY</th><th>CLIENT</th><th>STATUS</th></tr></thead><tbody>{displayed.slice(0,6).map((a,i)=><tr key={a.id}><td>{ctDate(a.start_at,'long')}<br/><span className="reference-muted">{ctDate(a.start_at,'time')}</span></td><td><span className="reference-property-label"><Photo index={i}/><strong>{pm.get(a.property_listing_id)?.street_address||'Property viewing'}</strong></span></td><td>{lm.get(wm.get(a.workflow_id)?.lead_id||'')?.full_name||'Client'}</td><td><Status value={a.status}/></td></tr>)}</tbody></table>{!displayed.length&&<p className="empty-text">No confirmed appointments for this day.</p>}</div></section>
  <section className="reference-card"><div className="reference-section-head"><div><h2><Send size={23}/> Client Outbox</h2><p>Communication drafts saved for review and records.</p></div><Link href="/approvals">Review all <ArrowRight size={16}/></Link></div><div className="reference-outbox-list">{messages.slice(0,4).map(m=><article className="reference-outbox-item" key={m.id}><span className="design-kpi-icon"><Mail size={19}/></span><div><strong>Approved communication draft</strong><p>{m.body}</p><small>{m.recipient} · Saved, not delivered</small></div><span className="reference-status-small">Saved</span></article>)}{!messages.length&&<p className="empty-text">Approved communication drafts will appear here.</p>}</div></section>
 </div>
 </>}
 </div>;
}
