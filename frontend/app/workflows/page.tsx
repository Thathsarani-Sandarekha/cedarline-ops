import Link from 'next/link';
import {PageHeading} from '@/components/page-heading';
import {getAPI,Workflow,Lead} from '@/lib/api';
import {Status} from '@/components/status';
import {ArrowRight} from 'lucide-react';
export const dynamic='force-dynamic';
export default async function Enquiries(){let records:Workflow[]=[];let leads:Lead[]=[];let error='';try{[records,leads]=await Promise.all([getAPI<Workflow[]>('/api/v1/workflows'),getAPI<Lead[]>('/api/v1/leads')])}catch{error='Enquiries are temporarily unavailable.'}
 const lm=new Map(leads.map(l=>[l.id,l]));return <><PageHeading eyebrow="ENQUIRY HISTORY" title="Client Enquiries" description="Track buyer enquiries, property recommendations, and viewing requests."/>{error?<p className="notice error">{error}</p>:<section className="card"><div className="table-overflow"><table className="client-table"><thead><tr><th>CONTACT</th><th>RECEIVED</th><th>PROGRESS</th><th>NEXT STEP</th></tr></thead><tbody>{records.map(w=><tr key={w.id}><td><strong>{lm.get(w.lead_id)?.full_name||'Buyer enquiry'}</strong><small className="sub-text">{lm.get(w.lead_id)?.email}</small></td><td>{new Intl.DateTimeFormat('en-US',{dateStyle:'medium'}).format(new Date(w.created_at))}</td><td><Status value={w.status}/></td><td><Link className="panel-link" href={`/workflows/${w.id}`}>Open details <ArrowRight size={15}/></Link></td></tr>)}</tbody></table>{!records.length&&<p className="empty-text">No enquiries yet. Capture a lead to begin.</p>}</div></section>}</>;
}
