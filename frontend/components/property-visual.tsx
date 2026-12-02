import {House} from 'lucide-react';
const visuals=['/property-01.jpg','/property-02.jpg','/property-03.jpg','/property-04.jpg'];
export function PropertyVisual({index=0,className=''}:{index?:number;className?:string}){
 return <div className={`property-visual ${className}`} style={{backgroundImage:`linear-gradient(180deg,rgba(9,35,28,.02),rgba(9,35,28,.08)),url(${visuals[Math.abs(index)%visuals.length]})`}} role="img" aria-label="Illustrative residential architecture photograph"><span className="property-visual-icon"><House size={15}/></span></div>;
}
