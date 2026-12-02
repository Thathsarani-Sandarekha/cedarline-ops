import {PageHeading} from '@/components/page-heading';
import {PropertyCatalog} from '@/components/property-catalog';
import {getAPI,Property} from '@/lib/api';
export const dynamic='force-dynamic';
export default async function Properties(){let listings:Property[]=[];let error='';try{listings=await getAPI<Property[]>('/api/v1/listings')}catch{error='Property listings are temporarily unavailable.'}
 return <><PageHeading eyebrow="YOUR PROPERTY PORTFOLIO" title="Properties" description="Explore available homes, compare details, and find the right fit for your buyers."/>{error?<p className="notice error">{error}</p>:<PropertyCatalog properties={listings}/>}</>;
}
