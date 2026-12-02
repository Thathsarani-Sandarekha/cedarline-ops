import {PageHeading} from '@/components/page-heading';
import {MarketingStudio} from '@/components/marketing-studio';
import {getAPI,MarketingDraft,Property} from '@/lib/api';
export const dynamic='force-dynamic';
export default async function Marketing(){let listings:Property[]=[];let drafts:MarketingDraft[]=[];let error='';try{[listings,drafts]=await Promise.all([getAPI<Property[]>('/api/v1/listings'),getAPI<MarketingDraft[]>('/api/v1/marketing')])}catch{error='Marketing drafts are unavailable right now.'}
 return <><PageHeading eyebrow="YOUR MARKETING STUDIO" title="Campaigns & Content" description="Create polished listing content, review campaigns, and keep your brand consistent."/>{error?<p className="notice error">{error}</p>:<MarketingStudio listings={listings} drafts={drafts}/>}</>;
}
