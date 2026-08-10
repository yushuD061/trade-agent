import { existsSync, readFileSync } from 'node:fs'
import { basename, resolve } from 'node:path'

const dist=resolve(process.cwd(),'dist'),entry=resolve(dist,'customer.html')
if(!existsSync(entry))throw new Error('customer.html is missing')
const forbidden=[
  ['/api/email','internal email API'],['/api/knowledge','knowledge administration API'],['/api/archive','archive administration API'],['/api/trade','trade administration API'],['email_admin','email administrator identifier'],['approval_key','internal approval identifier'],['cost_price','internal cost field'],['purchase_cost','internal cost field'],['internal_margin','internal margin field'],
]
const queue=[entry],seen=new Set(),violations=[]
while(queue.length){const file=queue.shift();if(seen.has(file))continue;seen.add(file);const source=readFileSync(file,'utf8');for(const[needle,label]of forbidden)if(source.toLocaleLowerCase().includes(needle))violations.push(`${basename(file)} contains ${label} (${needle})`);for(const match of source.matchAll(/(?:src|href|import\s*\(|from\s*)[=(]?['"]?(\/vue-static\/assets\/[^'"\s>)]+)/g)){const relative=match[1].replace('/vue-static/','');const target=resolve(dist,relative);if(existsSync(target))queue.push(target)}}
if(violations.length)throw new Error(`Customer bundle isolation audit failed:\n${violations.join('\n')}`)
console.log(`Audited ${seen.size} customer entry files; no internal API or cost/approval identifiers found`)
