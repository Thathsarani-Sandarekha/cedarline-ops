'use client';
import {useMemo,useState} from 'react';
import {Search,SlidersHorizontal,MapPin,BedDouble,Bath,House,ChevronDown} from 'lucide-react';
import type {Property} from '@/lib/api';
import {money} from '@/lib/api';
import {PropertyVisual} from './property-visual';
import {Status} from './status';
export function PropertyCatalog({properties}:{properties:Property[]}){
 const [query,setQuery]=useState('');const [city,setCity]=useState('all');const [price,setPrice]=useState('all');
 const cities=Array.from(new Set(properties.map(p=>p.city))).sort();
 const results=useMemo(()=>properties.filter(p=>{
 const search=`${p.street_address} ${p.city} ${p.listing_ref} ${p.property_type}`.toLowerCase();
 return search.includes(query.toLowerCase())&&(city==='all'||p.city===city)&&(price==='all'||p.price_usd<=Number(price));
 }),[properties,query,city,price]);
 return <><div className="catalog-toolbar"><label className="filter-search"><Search size={19}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search by address, city, or listing" aria-label="Search properties"/></label><label className="select-wrap"><span className="visually-hidden">City</span><MapPin size={16}/><select value={city} onChange={e=>setCity(e.target.value)}><option value="all">All cities</option>{cities.map(c=><option key={c}>{c}</option>)}</select></label><label className="select-wrap"><SlidersHorizontal size={16}/><span className="visually-hidden">Maximum price</span><select value={price} onChange={e=>setPrice(e.target.value)}><option value="all">Any price</option><option value="300000">Up to $300k</option><option value="500000">Up to $500k</option><option value="750000">Up to $750k</option><option value="1000000">Up to $1M</option></select></label></div>
 <div className="results-line"><strong>{results.length} properties</strong><span>Browse and compare available listings</span></div>
 {results.length?<div className="property-grid">{results.map((p,i)=><article key={p.id} className="property-card"><PropertyVisual index={i}/><div className="property-info"><div className="property-price-row"><strong>{money(p.price_usd)}</strong><Status value={p.status}/></div><h2>{p.street_address}</h2><p><MapPin size={14}/>{p.city}, {p.state_code}</p><div className="property-features"><span><BedDouble size={16}/>{p.bedrooms} beds</span><span><Bath size={16}/>{p.bathrooms} baths</span><span><House size={15}/>{p.property_type}</span></div></div></article>)}</div>:<div className="card empty-state"><House size={32}/><h2>No properties match your filters</h2><button className="secondary-btn" onClick={()=>{setQuery('');setCity('all');setPrice('all')}}>Clear filters</button></div>}</>;
}
