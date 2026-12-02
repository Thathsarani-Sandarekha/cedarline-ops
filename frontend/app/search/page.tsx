import Link from 'next/link';
import {PageHeading} from '@/components/page-heading';
import {getAPI,Lead,Property,Workflow,Appointment,money} from '@/lib/api';
import {Status} from '@/components/status';
import {ArrowRight,Search,CalendarDays} from 'lucide-react';
export const dynamic='force-dynamic';
export default async function SearchPage({searchParams}:{searchParams:Promise<{q?:string}>}){
 const {q=''}=await searchParams;let leads:Lead[]=[];let properties:Property[]=[];let workflows:Workflow[]=[];let appointments:Appointment[]=[];
 try{[leads,properties,workflows,appointments]=await Promise.all([getAPI<Lead[]>('/api/v1/leads'),getAPI<Property[]>('/api/v1/listings'),getAPI<Workflow[]>('/api/v1/workflows'),getAPI<Appointment[]>('/api/v1/appointments')]);}catch{}
 const phrase=q.trim().toLowerCase();const match=(value:string)=>value.toLowerCase().includes(phrase);
 const foundLeads=phrase?leads.filter(x=>match(`${x.full_name} ${x.email}`)):[];
 const foundProperties=phrase?properties.filter(x=>match(`${x.street_address} ${x.city} ${x.listing_ref}`)):[];
 const wm=new Map(workflows.map(w=>[w.id,w]));const lm=new Map(leads.map(l=>[l.id,l]));const pm=new Map(properties.map(p=>[p.id,p]));
 const foundAppointments=phrase?appointments.filter(a=>{const lead=lm.get(wm.get(a.workflow_id)?.lead_id||'');const property=pm.get(a.property_listing_id);return match(`${lead?.full_name||''} ${lead?.email||''} ${property?.street_address||''} ${property?.city||''}`)}):[];
 return <><PageHeading eyebrow="SEARCH RESULTS" title={q?`Results for “${q}”`:'Search your workspace'} description="Find client contacts, properties, and scheduled appointments."/>
 <section className="card"><div className="section-header"><div><h2><Search size={20}/> Contacts</h2><p>{foundLeads.length} results</p></div></div>{foundLeads.map(l=><div className="review-item" key={l.id}><span className="initials">{l.full_name[0]}</span><span><strong>{l.full_name}</strong><small>{l.email}</small></span><Status value={l.stage}/>{workflows.find(w=>w.lead_id===l.id)&&<Link className="panel-link" href={`/workflows/${workflows.find(w=>w.lead_id===l.id)?.id}`}>Open <ArrowRight size={15}/></Link>}</div>)}{!foundLeads.length&&<p className="empty-text">No matching contacts.</p>}</section>
 <section className="card space-top"><div className="section-header"><div><h2>Properties</h2><p>{foundProperties.length} results</p></div></div>{foundProperties.map(p=><div className="review-item" key={p.id}><span><strong>{p.street_address}</strong><small>{p.city} · {p.bedrooms} beds</small></span><strong>{money(p.price_usd)}</strong></div>)}{!foundProperties.length&&<p className="empty-text">No matching properties.</p>}</section>
 <section className="card space-top"><div className="section-header"><div><h2><CalendarDays size={20}/> Appointments</h2><p>{foundAppointments.length} results</p></div></div>{foundAppointments.map(a=><Link href="/appointments" className="review-item" key={a.id}><span className="review-icon"><CalendarDays size={19}/></span><span><strong>{pm.get(a.property_listing_id)?.street_address||'Property viewing'}</strong><small>{lm.get(wm.get(a.workflow_id)?.lead_id||'')?.full_name||'Client'} · {new Intl.DateTimeFormat('en-US',{timeZone:'America/Chicago',dateStyle:'medium',timeStyle:'short'}).format(new Date(a.start_at))} CT</small></span><Status value={a.status}/></Link>)}{!foundAppointments.length&&<p className="empty-text">No matching appointments.</p>}</section>
 </>;
}
