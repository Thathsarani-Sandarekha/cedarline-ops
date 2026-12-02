'use client';
import Link from 'next/link';
import {usePathname} from 'next/navigation';
import {useState} from 'react';
import {Building2, LayoutDashboard, UsersRound, House, CalendarDays, ChartNoAxesCombined, Megaphone, ListChecks, Sparkles, Settings, Menu, X, ChevronRight} from 'lucide-react';

const navigation = [
  {href:'/', label:'Overview', icon:LayoutDashboard},
  {href:'/leads', label:'Leads', icon:UsersRound},
  {href:'/listings', label:'Properties', icon:House},
  {href:'/appointments', label:'Appointments', icon:CalendarDays},
  {href:'/research', label:'Reports', icon:ChartNoAxesCombined},
  {href:'/marketing', label:'Marketing', icon:Megaphone},
  {href:'/tasks', label:'Follow-ups', icon:ListChecks},
  {href:'/assistant', label:'AI Assistant', icon:Sparkles},
  {href:'/settings', label:'Settings', icon:Settings},
];
export function Sidebar(){
  const pathname = usePathname();
  const [open,setOpen] = useState(false);
  return <>
    <button className="mobile-menu" onClick={()=>setOpen(!open)} aria-label={open?'Close navigation':'Open navigation'} aria-expanded={open}>
      {open?<X size={22}/>:<Menu size={22}/>}<span>Cedarline</span>
    </button>
    {open&&<button className="mobile-scrim" onClick={()=>setOpen(false)} aria-label="Close navigation"/>}
    <aside className={`sidebar ${open?'is-open':''}`}>
      <Link href="/" onClick={()=>setOpen(false)} className="brand" aria-label="Cedarline home">
        <span className="brand-glyph"><Building2 size={32} strokeWidth={1.35}/></span>
        <span className="brand-name">Cedarline<span className="brand-dot">.</span></span>
        <span className="brand-descriptor">REAL ESTATE OPERATIONS</span>
      </Link>
      <div className="nav-section-label">YOUR WORKSPACE</div>
      <nav className="sidebar-links" aria-label="Main navigation">
        {navigation.map(({href,label,icon:Icon})=>{
          const active=href==='/'?pathname==='/':pathname===href||pathname.startsWith(href+'/')||(href==='/research'&&pathname==='/reports');
          return <Link key={href} href={href} onClick={()=>setOpen(false)} className={`nav-link ${active?'active':''}`} aria-current={active?'page':undefined}>
            <Icon size={19} strokeWidth={1.75}/><span>{label}</span>{active&&<ChevronRight size={15} className="nav-caret"/>}
          </Link>;
        })}
      </nav>
      <div className="sidebar-art" aria-hidden="true"/>
      <div className="sidebar-bottom"><span className="sidebar-bottom-dot"/> Brokerage workspace</div>
    </aside>
  </>;
}
