import type {Metadata} from 'next';
import {Sidebar} from '@/components/sidebar';
import {Topbar} from '@/components/topbar';
import {getAPI,MarketingDraft,Workflow} from '@/lib/api';
import './globals.css';
export const metadata:Metadata={title:{default:'Cedarline | Real Estate Operations',template:'%s | Cedarline'},description:'Cedarline real estate operations workspace for leads, properties, appointments and marketing.'};
export default async function RootLayout({children}:{children:React.ReactNode}){
 let pending=0;
 try{const [workflows,drafts]=await Promise.all([getAPI<Workflow[]>('/api/v1/workflows'),getAPI<MarketingDraft[]>('/api/v1/marketing')]);pending=workflows.filter(w=>w.status==='awaiting_approval').length+drafts.filter(d=>d.status==='pending_approval').length;}catch{}
 return <html lang="en"><body><div className="shell"><Sidebar/><div className="main-content"><Topbar pending={pending}/><main id="main" className="page-content">{children}</main></div></div></body></html>;
}
