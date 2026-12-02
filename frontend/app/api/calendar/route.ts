import {NextResponse} from 'next/server';
import {getAPI,type Appointment,type Task,type Workflow,type Lead,type Property,type MarketingDraft} from '@/lib/api';
import type {CalendarEntry} from '@/lib/calendar';
export const dynamic='force-dynamic';
const zone='America/Chicago';
function chicagoDay(iso:string){
 const date=new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(iso)?iso:iso+'Z');
 if(Number.isNaN(date.getTime()))return null;
 const parts=new Intl.DateTimeFormat('en-US',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(date);
 const get=(type:string)=>parts.find(p=>p.type===type)?.value||'';
 return `${get('year')}-${get('month')}-${get('day')}`;
}
export async function GET(){
 try{
 const [appointments,tasks,workflows,leads,properties,drafts]=await Promise.all([
  getAPI<Appointment[]>('/api/v1/appointments'),getAPI<Task[]>('/api/v1/tasks?limit=200'),getAPI<Workflow[]>('/api/v1/workflows?limit=200'),
  getAPI<Lead[]>('/api/v1/leads?limit=200'),getAPI<Property[]>('/api/v1/listings?limit=200'),getAPI<MarketingDraft[]>('/api/v1/marketing')
 ]);
 const wf=new Map(workflows.map(x=>[x.id,x])); const clients=new Map(leads.map(x=>[x.id,x])); const houses=new Map(properties.map(x=>[x.id,x]));
 const events:CalendarEntry[]=[];
 for(const a of appointments){if(a.status!=='confirmed')continue;const day=chicagoDay(a.start_at);if(!day)continue;
  const lead=clients.get(wf.get(a.workflow_id)?.lead_id||'');const listing=houses.get(a.property_listing_id);
  events.push({id:a.id,day,title:'Property viewing',subtitle:[listing?.street_address,lead?.full_name].filter(Boolean).join(' · ')||'Confirmed booking',time:new Intl.DateTimeFormat('en-US',{timeZone:zone,hour:'numeric',minute:'2-digit'}).format(new Date(a.start_at)),kind:'appointment',href:`/appointments?day=${day}`});
 }
 for(const t of tasks){if(t.status!=='pending'||!t.due_at)continue;const day=chicagoDay(t.due_at);if(!day)continue;
  events.push({id:t.id,day,title:t.title,subtitle:clients.get(t.lead_id)?.full_name||'Broker follow-up',time:'Follow-up',kind:'task',href:`/tasks?day=${day}`});
 }
 const pendingApprovals=workflows.filter(x=>x.status==='awaiting_approval').length+drafts.filter(x=>x.status==='pending_approval').length;
 return NextResponse.json({events,pendingApprovals},{headers:{'Cache-Control':'no-store'}});
 }catch{return NextResponse.json({error:'Calendar data unavailable. Check the FastAPI backend.'},{status:503});}
}
