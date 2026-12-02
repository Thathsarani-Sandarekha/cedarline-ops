'use client';
import {FormEvent,useState} from 'react';
import {useRouter} from 'next/navigation';
import Link from 'next/link';
import {Bell,Search,ChevronDown} from 'lucide-react';
export function Topbar({pending=0}:{pending?:number}){
 const [query,setQuery]=useState('');const router=useRouter();
 function submit(e:FormEvent){e.preventDefault();if(query.trim())router.push(`/search?q=${encodeURIComponent(query.trim())}`);}
 return <header className="topbar"><form className="global-search" onSubmit={submit} role="search"><Search size={19} aria-hidden="true"/><input aria-label="Search leads and properties" placeholder="Search leads, properties, appointments..." value={query} onChange={e=>setQuery(e.target.value)}/><kbd>Enter</kbd></form>
 <div className="topbar-actions"><Link className="icon-action" href="/approvals" aria-label={`${pending} pending approvals`} title="Review approvals"><Bell size={20}/>{pending>0&&<span className="notification-dot"/>}</Link><span className="topbar-divider"/>
 <Link className="profile" href="/settings"><span className="profile-avatar" role="img" aria-label="Illustrated demo broker portrait">AB</span><span className="profile-label"><strong>Ava Brooks</strong><small>BROKER · DEMO</small></span><ChevronDown size={15}/></Link></div></header>;
}
