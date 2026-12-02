import {PageHeading} from '@/components/page-heading';
import {getAPI,KnowledgeEntry} from '@/lib/api';
import {KnowledgeEditor} from '@/components/knowledge-editor';
export const dynamic='force-dynamic';
export default async function Settings(){let knowledge:KnowledgeEntry[]=[];let error='';try{knowledge=await getAPI<KnowledgeEntry[]>('/api/v1/knowledge')}catch{error='Could not load your brand guidelines.'}
 return <><PageHeading eyebrow="WORKSPACE PREFERENCES" title="Brand & Business Guidelines" description="Keep the tone, listing language, and standards used in your marketing consistent."/>{error?<p className="notice error">{error}</p>:<section className="card"><div className="section-header"><div><h2>Guidelines and policies</h2><p>Your assistant uses these notes when preparing marketing content.</p></div></div><KnowledgeEditor items={knowledge}/></section>}</>;
}
