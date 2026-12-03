'use client';
import {FormEvent,useState} from 'react';
import {useRouter} from 'next/navigation';
import {Check, Pencil, X} from 'lucide-react';
import type {BuyerProfile} from '@/lib/api';

export function BuyerProfileEditor({buyer}:{buyer:BuyerProfile}) {
  const router=useRouter();
  const [open,setOpen]=useState(false);
  const [name,setName]=useState(buyer.full_name);
  const [email,setEmail]=useState(buyer.email);
  const [phone,setPhone]=useState(buyer.phone||'');
  const [city,setCity]=useState(buyer.preferred_city||'');
  const [budget,setBudget]=useState(buyer.max_price_usd?.toString()||'');
  const [beds,setBeds]=useState(buyer.min_bedrooms?.toString()||'');
  const [consent,setConsent]=useState(buyer.consent_to_contact);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [success,setSuccess]=useState('');

  function cancel(){
    setOpen(false);setError('');
    setName(buyer.full_name);setEmail(buyer.email);setPhone(buyer.phone||'');
    setCity(buyer.preferred_city||'');setBudget(buyer.max_price_usd?.toString()||'');
    setBeds(buyer.min_bedrooms?.toString()||'');setConsent(buyer.consent_to_contact);
  }

  async function save(event:FormEvent<HTMLFormElement>){
    event.preventDefault();if(busy)return;
    setBusy(true);setError('');setSuccess('');
    try{
      const response=await fetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL||'http://localhost:8000'}/api/v1/leads/${encodeURIComponent(buyer.id)}/profile`,
        {method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({
          full_name:name.trim(),email:email.trim(),phone:phone.trim()||null,
          preferred_city:city.trim()||null,
          max_price_usd:budget.trim()?Number(budget):null,
          min_bedrooms:beds.trim()?Number(beds):null,
          consent_to_contact:consent,
        })}
      );
      const body=await response.json().catch(()=>({}));
      if(!response.ok) throw new Error(
        typeof body.detail==='string'?body.detail:'Could not save buyer details. Check the form and try again.');
      setSuccess('Buyer details saved.');setOpen(false);router.refresh();
    }catch(err){setError(err instanceof Error?err.message:'Could not save buyer details.');}
    finally{setBusy(false);}
  }

  return <div className="buyer-profile-editor">
    {!open?<button type="button" className="secondary-btn buyer-edit-toggle" onClick={()=>{setSuccess('');setOpen(true);}}><Pencil size={15}/> Edit buyer details</button>:null}
    {success&&!open?<p className="buyer-editor-feedback" role="status"><Check size={15}/> {success}</p>:null}
    {open?<form onSubmit={save} className="buyer-edit-form">
      <div className="buyer-editor-heading"><strong>Edit buyer details</strong><button className="buyer-editor-close" type="button" onClick={cancel} aria-label="Cancel editing"><X size={17}/></button></div>
      <div className="buyer-edit-grid">
        <label>Full name<input required minLength={2} maxLength={120} value={name} onChange={e=>setName(e.target.value)} autoComplete="name"/></label>
        <label>Email address<input type="email" required maxLength={255} value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email"/></label>
        <label>Phone number<input type="tel" maxLength={40} value={phone} onChange={e=>setPhone(e.target.value)} placeholder="+1 214 555 0101" autoComplete="tel"/></label>
        <label>Preferred city<input maxLength={80} value={city} onChange={e=>setCity(e.target.value)} placeholder="Dallas"/></label>
        <label>Maximum budget (USD)<input type="number" min={1} max={2000000000} value={budget} onChange={e=>setBudget(e.target.value)} placeholder="500000"/></label>
        <label>Minimum bedrooms<input type="number" min={0} max={50} value={beds} onChange={e=>setBeds(e.target.value)} placeholder="3"/></label>
      </div>
      <label className="checkbox-line buyer-edit-consent"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/><span>Customer has given permission for follow-up communications.</span></label>
      {error?<p className="notice error" role="alert">{error}</p>:null}
      <div className="buyer-edit-actions"><button disabled={busy} type="submit" className="primary-btn"><Check size={16}/>{busy?'Saving…':'Save changes'}</button><button type="button" onClick={cancel} className="secondary-btn">Cancel</button></div>
    </form>:null}
  </div>;
}
