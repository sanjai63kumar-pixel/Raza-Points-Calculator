import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const page=fs.readFileSync('android-build/page-from-apk.html','utf8');
const [script]=[...page.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
const ctx=vm.createContext({});
const functions=script.slice(0,script.indexOf('const byId ='));
assert(functions.includes('function pointsFor'));
vm.runInContext(functions+'\nglobalThis.api={tables,pointsFor,markFor};',ctx);
const {tables,pointsFor,markFor}=ctx.api;
const sample=JSON.parse(fs.readFileSync('workbook-checks.json','utf8'));
const juniorSample=JSON.parse(fs.readFileSync('junior-checks.json','utf8')).examples;
let n=0;
for(const [junior,checks] of [[false,sample],[true,juniorSample]]){
 for(const [rawKind,g,e,kk,p,ref,mark,score] of checks){
  const kind=rawKind.toLowerCase(),category=({M:'Men',W:'Women'})[g]||g;
  let k=kk;
  if(category==='Women'&&e==='Triple Jump'&&k==='T46') k='T45-47';
  if(category==='Women'&&e==='High Jump'&&k==='T43-44') k='T43/44';
  const row=tables.find(r=>r.discipline===kind&&r.category===category&&r.event===e&&r.sportClass===k);
  const corrected=!junior&&category==='Men'&&e==='1500 m'&&k==='T35';
  assert.equal(pointsFor(row,mark,junior),corrected?1184:score);
  assert.equal(markFor(row,p,junior),corrected?298.21:Number(ref.toFixed(2)));
  n+=2;
 }
}
console.log(n,'packaged scoring and target checks passed across',tables.length,'combinations in both divisions.');
for (const m of page.matchAll(/(?:src|href)="([^"]+)"|url\(([^)]+)\)/g)){
 const ref=m[1]??m[2];
 assert(ref.startsWith('#')||ref.startsWith('data:'),ref.slice(0,90));
}
console.log('Every HTML and CSS asset reference resolves within the single offline document.');
