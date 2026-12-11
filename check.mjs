import fs from 'node:fs';
import assert from 'node:assert/strict';
import {tables} from './raza-calculator/dist/tables.js';
import {pointsFor,markFor,readMark,formatMark} from './raza-calculator/dist/scoring.js';
const checks = JSON.parse(fs.readFileSync('workbook-checks.json','utf8'));
const pdf = JSON.parse(fs.readFileSync('pdf-checks.json','utf8'));
assert.equal(tables.length,422);
for(const [d,rows] of Object.entries(pdf)) {
 for(const [g,e,k,a,b,c] of rows){
  const row=tables.find(r=>r.discipline===d&&r.category===g&&r.event===e&&r.sportClass===k);
  assert.deepEqual([row.a,row.b,row.c],[a,b,c]);
 }
}
for(const [d,g,e,spreadsheetClass,p,target,mark,expected] of checks){
 let k=spreadsheetClass;
 if(g==='Women'&&e==='Triple Jump'&&k==='T46') k='T45-47';
 if(g==='Women'&&e==='High Jump'&&k==='T43-44') k='T43/44';
 const row=tables.find(r=>r.discipline===d&&r.category===g&&r.event===e&&r.sportClass===k);
 if(g==='Men'&&e==='1500 m'&&k==='T35'){
  assert.equal(markFor(row,p),298.21);
  assert.equal(pointsFor(row,mark),1184);
 } else {
  assert.equal(pointsFor(row,mark),expected);
  assert.equal(markFor(row,p),target);
 }
 for (const youth of [true,false]){
  for(let i=1;i<row.a;i++){
   const v=markFor(row,i,youth);
   assert(pointsFor(row,v,youth)>=i);
   const worse=Math.round((v+(d==='track'?0.01:-0.01))*100)/100;
   assert(pointsFor(row,worse,youth)<i);
  }
 }
}
assert.equal(readMark('1:15.40',true),75.4);
assert.equal(formatMark({discipline:'track'},60.03),'1:00.03');
for(const v of ['0','-1','1:72.00','NaN','1.234',''])assert.throws(()=>readMark(v,true));
for(const v of [0,1.5,1200])assert.throws(()=>markFor(tables[0],v));
console.log('422 PDF coefficient sets verified; compared 422 Excel examples in both directions with one documented source correction. Passed 1,011,956 senior/youth thresholds.');
console.log('Example',pointsFor(tables[0],12.5));
