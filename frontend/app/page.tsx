import Link from 'next/link';
import {ArrowRight,ArrowUpRight,CalendarDays,ClipboardCheck,House,UsersRound,Clock3,ChartNoAxesCombined,Layers3,ChevronRight} from 'lucide-react';
import {PageHeading} from '@/components/page-heading';
import {Status} from '@/components/status';
import {DesignKpi,ReferenceDate,MarketLine,Photo,ctDate,TrendChange} from '@/components/reference-ui';
import {priorityForTask,prioritySort,dueLabel,type PriorityOverrides} from '@/lib/priorities';
import {getAPI,Summary,Lead,Task,Appointment,Workflow,MarketReportRecord,MarketingDraft,Briefing,money} from '@/lib/api';
export const dynamic='force-dynamic';
export default async function Overview(){
 let summary:Summary|null=null;let leads:Lead[]=[];let tasks:Task[]=[];let appointments:Appointment[]=[];let workflows:Workflow[]=[];let reports:MarketReportRecord[]=[];let marketing:MarketingDraft[]=[];let briefing:Briefing|null=null;let overrides:PriorityOverrides={};
 try{[summary,leads,tasks,appointments,workflows,reports,marketing]=await Promise.all([getAPI<Summary>('/api/v1/dashboard'),getAPI<Lead[]>('/api/v1/leads?limit=100'),getAPI<Task[]>('/api/v1/tasks'),getAPI<Appointment[]>('/api/v1/appointments'),getAPI<Workflow[]>('/api/v1/workflows'),getAPI<MarketReportRecord[]>('/api/v1/research/reports'),getAPI<MarketingDraft[]>('/api/v1/marketing')]);}catch{}
 try{[briefing,overrides]=await Promise.all([getAPI<Briefing>('/api/v1/assistant/briefing').catch(()=>null),getAPI<PriorityOverrides>('/api/v1/task-priorities').catch(()=>({}))]);}catch{}
 if(!summary)return <><PageHeading eyebrow="TODAY AT CEDARLINE" title="Operations Overview" description="Your brokerage operations at a glance."/><section className="card empty-state"><h2>Couldn't load the workspace</h2><p>Start the FastAPI backend and refresh this page.</p></section></>;
 const pending=workflows.filter(w=>w.status==='awaiting_approval').length+marketing.filter(x=>x.status==='pending_approval').length;
 const leadMap=new Map(leads.map(l=>[l.id,l]));
 const priorityOf=(t:Task)=>priorityForTask(t,overrides,briefing,leadMap.get(t.lead_id));
 const followups=tasks.filter(t=>t.status==='pending').sort((a,b)=>prioritySort(priorityOf(a),priorityOf(b))||(a.due_at||'9999').localeCompare(b.due_at||'9999')).slice(0,4);
 const upcoming=appointments.filter(a=>a.status==='confirmed'&&new Date(a.start_at).getTime()>=Date.now()-86400000).sort((a,b)=>a.start_at.localeCompare(b.start_at)).slice(0,3);
 const latest=reports[0]?.report; const series=latest?.synthetic_monthly_market_series||[];
 const marketChange=latest?.synthetic_series_change_pct;
 const now=Date.now(),week=7*86400000;
 const recentLeads=leads.filter(l=>{const t=new Date(l.created_at).getTime();return t>=now-week&&t<=now;}).length;
 const previousLeads=leads.filter(l=>{const t=new Date(l.created_at).getTime();return t>=now-2*week&&t<now-week;}).length;
 const leadGrowth=previousLeads?100*(recentLeads-previousLeads)/previousLeads:null;
 const comingWeek=appointments.filter(a=>a.status==='confirmed'&&new Date(a.start_at).getTime()>=now&&new Date(a.start_at).getTime()<now+week).length;
 const pastWeek=appointments.filter(a=>a.status==='confirmed'&&new Date(a.start_at).getTime()>=now-week&&new Date(a.start_at).getTime()<now).length;
 const viewingGrowth=pastWeek?100*(comingWeek-pastWeek)/pastWeek:null;
 return <div className="reference-overview">
 <PageHeading eyebrow="TODAY AT CEDARLINE" title="Operations Overview" description="Your brokerage operations at a glance — leads, approvals, viewings, and new listings." action={<ReferenceDate/>}/>
 <section className="design-kpi-grid" aria-label="Brokerage overview statistics">
  <DesignKpi label="Active leads" value={leads.filter(l=>!['closed','lost','archived'].includes(l.stage.toLowerCase())).length} icon={<UsersRound size={22}/>} trend={{value:leadGrowth,label:"new leads vs prior 7d",fallback:`${recentLeads} new leads in 7d`}} background/>
  <DesignKpi label="Pending approvals" value={pending} icon={<ClipboardCheck size={22}/>} detail="Waiting for broker review"/>
  <DesignKpi label="Confirmed viewings" value={appointments.filter(a=>a.status==='confirmed').length} icon={<CalendarDays size={22}/>} trend={{value:viewingGrowth,label:"next 7d vs previous 7d",fallback:`${comingWeek} upcoming this week`}}/>
  <DesignKpi label="Available listings" value={summary.available_listings} icon={<House size={22}/>} detail="Homes in your catalog"/>
 </section>
 <div className="reference-overview-mid">
  <section className="reference-dark-schedule"><div className="reference-section-head"><div><h2><Clock3 size={23}/> Urgent follow-ups</h2><p>Time-sensitive actions to keep deals moving.</p></div><Link href="/tasks">View all <ArrowRight size={16}/></Link></div>
   <div className="reference-dark-rows">{followups.length?followups.map((t,i)=><Link href={`/leads/${t.lead_id}`} className="reference-dark-follow" title="Open client details" key={t.id}><Photo index={i}/><span className="reference-dark-follow-text"><strong>{leadMap.get(t.lead_id)?.full_name||'Broker follow-up'}</strong><small>{t.title}</small></span><span className={`reference-priority ${priorityOf(t)}`}>{priorityOf(t)}</span><span className="reference-dark-due">{dueLabel(t)}</span></Link>):<p className="reference-no-records">No outstanding follow-ups.</p>}</div>
  </section>
  <section className="reference-card"><div className="reference-section-head"><div><h2><CalendarDays size={24}/> Upcoming appointments</h2><p>Scheduled property viewings and client meetings.</p></div><Link href="/appointments">View calendar <ArrowRight size={16}/></Link></div>
   <div className="reference-appointment-rows">{upcoming.length?upcoming.map((a,i)=><Link href="/appointments" className="reference-appointment-row" key={a.id}><strong className="reference-time">{ctDate(a.start_at,'time')}</strong><span className="reference-gold-stroke"/><div><strong>Property viewing</strong><small>{ctDate(a.start_at,'long')} · Confirmed</small></div><Photo index={i}/></Link>):<p className="empty-text">No upcoming appointments.</p>}</div>
  </section>
 </div>
 <div className="reference-overview-lower">
  <section className="reference-card"><div className="reference-section-head"><div><h2><ChartNoAxesCombined size={24}/> Market snapshot</h2><p>Local residential research — latest report.</p></div><Link href="/research">Reports <ArrowRight size={16}/></Link></div>
   {latest?<><div className="reference-market-stats"><div><span>Median comparable price</span><strong>{latest.comparable_median_asking_usd!==null?money(latest.comparable_median_asking_usd):'—'}</strong></div><div><span>Comparable listings</span><strong>{latest.comparable_count}</strong></div><div><span>Six-month trend</span><TrendChange value={marketChange} label="six-month trend"/></div></div><MarketLine series={series}/><p className="reference-footnote">Synthetic market series · For demonstration only</p></>:<div className="reference-empty-chart"><Layers3 size={30}/><p>Generate a market report to view comparable properties and pricing trends.</p><Link href="/research" className="panel-link">Open reports <ArrowRight size={15}/></Link></div>}
  </section>
  <section className="reference-card"><div className="reference-section-head"><div><h2><Layers3 size={24}/> Priority pipeline</h2><p>Your client enquiries and their current stages.</p></div><Link href="/leads">View all leads <ArrowRight size={16}/></Link></div>
  <div className="table-overflow"><table className="reference-table"><thead><tr><th>LEAD</th><th>INTEREST</th><th>STAGE</th><th>NEXT ACTION</th><th/></tr></thead><tbody>{leads.slice(0,5).map(l=><tr key={l.id}><td><div className="reference-lead-cell"><span className="reference-initials">{l.full_name.split(/\s+/).map(x=>x.slice(0,1)).slice(0,2).join('').toUpperCase()}</span><strong>{l.full_name}</strong></div></td><td>{l.source.replaceAll('_',' ')}</td><td><Status value={l.stage}/></td><td><Link href={`/leads/${l.id}`}>Open buyer</Link></td><td><Link href={`/leads/${l.id}`} aria-label={`Open ${l.full_name}`}><ChevronRight size={17}/></Link></td></tr>)}</tbody></table>{!leads.length&&<p className="empty-text">New leads will appear here.</p>}</div>
  </section>
 </div>
 </div>;
}
