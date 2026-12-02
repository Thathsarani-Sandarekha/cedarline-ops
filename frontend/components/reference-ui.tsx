import type {ReactNode} from 'react';
import {PropertyVisual} from '@/components/property-visual';
import {CalendarPopover} from '@/components/calendar-popover';
import {ArrowDownRight,ArrowUpRight,Minus} from 'lucide-react';

const chicago = 'America/Chicago';
export const ctDate = (value:string,style:'short'|'long'|'time'='short')=>{
 const parsed = new Date(value);
 if(Number.isNaN(parsed.getTime())) return '—';
 const opts:Intl.DateTimeFormatOptions = style==='time'?{hour:'numeric',minute:'2-digit'}:style==='long'?{weekday:'short',month:'short',day:'numeric',year:'numeric'}:{month:'short',day:'numeric'};
 return new Intl.DateTimeFormat('en-US',{timeZone:chicago,...opts}).format(parsed);
};
export const todayChicago=()=>new Intl.DateTimeFormat('en-US',{timeZone:chicago,weekday:'short',month:'short',day:'numeric',year:'numeric'}).format(new Date());

export function TrendChange({value,label,positiveIsGood=true,fallback}:{value:number|null|undefined;label:string;positiveIsGood?:boolean;fallback?:string}){
 if(value===null||value===undefined||!Number.isFinite(value))return <span className="reference-trend neutral"><Minus size={14}/>{fallback||label}</span>;
 const pos=value>0,neg=value<0; const favorable=positiveIsGood?pos:neg;
 const status=pos||neg?(favorable?'positive':'negative'):'neutral';
 return <span className={`reference-trend ${status}`}><span>{pos?<ArrowUpRight size={15}/>:neg?<ArrowDownRight size={15}/>:<Minus size={14}/>}</span><strong>{value>0?'+':''}{value.toFixed(1)}%</strong><small>{label}</small></span>;
}
export function DesignKpi({label,value,icon,detail,background=false,trend}:{label:string;value:string|number;icon:ReactNode;detail?:string;background?:boolean;trend?:{value:number|null|undefined;label:string;fallback?:string;positiveIsGood?:boolean}}){
 return <article className={`design-kpi ${background?'design-kpi-photo':''}`}>
  {background&&<div className="design-kpi-photo-view design-kpi-reference-photo" aria-hidden="true"/>}
  <span className="design-kpi-icon">{icon}</span><h3>{label}</h3><strong className="design-kpi-number">{value}</strong>
  {trend?<TrendChange {...trend}/>:detail?<p className="design-kpi-note">{detail}</p>:null}
 </article>;
}
export function ReferenceDate({value}:{value?:string}){return <CalendarPopover initialLabel={value}/>;}
export function Photo({index=0,className=''}:{index?:number;className?:string}){return <PropertyVisual index={index} className={`reference-photo ${className}`}/>;}

/** Shared gold-line / circular-node / soft-area chart used on every market graph. */
export function MarketLine({series}:{series:{month:string;simulated_median_usd:number}[]}){
 if(series.length<2)return <p className="empty-text">Run a market report to see the six-month trend.</p>;
 const vals=series.map(x=>x.simulated_median_usd),min=Math.min(...vals)*.975,max=Math.max(...vals)*1.025,height=130;
 const points=vals.map((v,i)=>[24+i*572/(vals.length-1),height-((v-min)/(max-min||1))*95]);
 const path=points.map(([x,y],i)=>`${i?'L':'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(' ');
 const fill=`${path} L596 140 L24 140 Z`;
 return <div className="reference-market-chart"><svg viewBox="0 0 620 154" role="img" aria-label="Six-month synthetic median asking price trend">
  <defs><linearGradient id="reference-gold-fill" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#d9ab55" stopOpacity=".34"/><stop offset="1" stopColor="#d9ab55" stopOpacity=".02"/></linearGradient></defs>
  {[32,76,120].map(y=><line key={y} x1="24" x2="596" y1={y} y2={y} stroke="#e9e1d5" strokeWidth="1"/>)}
  <path d={fill} fill="url(#reference-gold-fill)"/><path d={path} fill="none" stroke="#af7821" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
  {points.map(([cx,cy],i)=><circle key={i} cx={cx} cy={cy} r="5" fill="#aa7b28" stroke="#fff" strokeWidth="2"/>)}</svg>
  <div className="reference-market-months">{series.map((s,i)=><span key={`${s.month}-${i}`}>{new Intl.DateTimeFormat('en-US',{month:'short',timeZone:'UTC'}).format(new Date(`${s.month}-01T12:00:00Z`))}</span>)}</div>
 </div>;
}
