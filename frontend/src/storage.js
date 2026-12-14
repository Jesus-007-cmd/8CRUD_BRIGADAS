export const labels={pending:'No verificado',same:'Revisado sin cambios',finding:'Hallazgo / cambio',na:'No aplica'};
export const siteKey=(site,period)=>'syh.react.v1:'+site+':'+period;
export const newItem=(f,n=false)=>({id:crypto.randomUUID?.()??'p'+Date.now().toString(36)+Math.random().toString(36).slice(2),category:f.id,name:n?'Nuevo punto':f.example,location:n?'':'Zona ficticia',status:'pending',notes:'',date:null,photos:{}});
export const monthNow=()=>new Date().toLocaleDateString('sv-SE').slice(0,7);
export function read(k){try{return JSON.parse(localStorage.getItem(k));}catch{return null;}}
export function write(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true;}catch{return false;}}
export function localLoad(site,month,formats){const [y,m]=month.split('-').map(Number);const prior=m===1?String(y-1)+'-12':y+'-'+String(m-1).padStart(2,'0');const prev=read(siteKey(site,prior));return read(siteKey(site,month))??(prev?.length?prev.flatMap(i=>{const f=formats.find(x=>x.id===i.category);return f?[{...newItem(f),name:i.name,location:i.location}]:[];}):formats.map(f=>newItem(f)));}
let database;
export async function evidence(key,blob){database??=new Promise((ok,no)=>{const r=indexedDB.open('syh-react-evidence-v1',1);r.onupgradeneeded=()=>r.result.createObjectStore('photos');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error);});const d=await database;
return new Promise((ok,no)=>{const t=d.transaction('photos',blob?'readwrite':'readonly'), s=t.objectStore('photos'), q=blob?s.put(blob,key):s.get(key);t.oncomplete=()=>ok(q.result);t.onerror=()=>no(t.error);t.onabort=()=>no(t.error);});}
export function download(data,name,mime='application/json'){const u=URL.createObjectURL(new Blob([data],{type:mime}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
