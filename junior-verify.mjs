import assert from 'node:assert/strict';
import fs from 'node:fs';
import {tables} from './raza-calculator/dist/tables.js';
import {pointsFor,markFor} from './raza-calculator/dist/scoring.js';
const check=JSON.parse(fs.readFileSync('junior-checks.json'));
function rowFor(type,g,event,k) {
  const category=({W:'Women',M:'Men'})[g]??g;
  let sportClass=k;
  if(category==='Women' && event==='High Jump' && k==='T43-44') sportClass='T43/44';
  if(category==='Women' && event==='Triple Jump' && k==='T46') sportClass='T45-47';
  const result=tables.find(r=>r.discipline===type.toLowerCase() && r.category===category && r.event===event && r.sportClass===sportClass);
  assert.ok(result,[type,category,event,sportClass].join(' '));return result;
}
for(const [type,rows] of Object.entries(check.options)){
 for(const [g,e,k,a,b,c] of rows){
  const r=rowFor(type,g,e,k);assert.deepEqual([r.a,r.b,r.c],[a,b,c]);
 }
}
let mismatches=[];
for(const [type,g,e,k,p,t,m,s] of check.examples){
 const r=rowFor(type,g,e,k);
 if(markFor(r,p,true)!==Number(t.toFixed(2)) || pointsFor(r,m,true)!==s){
  mismatches.push([g,e,k,p,t,m,s,markFor(r,p,true),pointsFor(r,m,true)]);
 }
}
console.log('Youth workbook samples',check.examples.length,'discrepancies',mismatches);
assert.equal(check.examples.length,422);assert.equal(mismatches.length,0);
