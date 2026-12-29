from pathlib import Path
import re,base64,sys
MARK='DN_MASIK_PRINT_EDIT_20261229'
JS=r'''(()=>{'use strict';
function init(){
const p=document.getElementById('gyStudentMonthlyPage'), t=document.getElementById('tbl_TEACHER'), section=document.getElementById('excel_TEACHER');
if(!p||!t||!section)return;
const key='two_excel_new_TEACHER', extraKey=key+'_extra_pages_v1', basic=p.querySelector('.gy-new-fields');
const read=(k,f)=>{try{return JSON.parse(localStorage.getItem(k)||'null')??f}catch(e){return f}};
const cells=x=>Array.from(x.querySelectorAll('td,th'));
const snap=x=>cells(x).map(c=>[c.dataset.pos,c.innerHTML]);
const restore=(x,a)=>{if(!Array.isArray(a))return;const m=new Map(a);cells(x).forEach(c=>{if(m.has(c.dataset.pos))c.innerHTML=m.get(c.dataset.pos)})};
const editable=x=>cells(x).forEach(c=>c.contentEditable='true');
const template=t.cloneNode(true);editable(t);restore(t,read(key,[]));
const tools=section.querySelector('.new-tools'), holder=document.createElement('div');holder.id='dn-masik-extra';section.append(holder);
const meta=document.createElement('div');meta.className='dn-masik-meta';tools.after(meta);
function sync(){meta.replaceChildren();basic.querySelectorAll('label').forEach(l=>{const d=document.createElement('div');d.textContent=l.textContent.trim()+' : '+(l.querySelector('input')?.value||'');meta.append(d)})}
function save(){try{localStorage.setItem(key,JSON.stringify(snap(t)));localStorage.setItem(extraKey,JSON.stringify([...holder.querySelectorAll('table')].map(snap)));return true}catch(e){alert('माहिती सेव्ह झाली नाही: '+e.message);return false}}
function add(data){const wrap=document.createElement('div');wrap.className='new-scroll';const x=template.cloneNode(true);x.removeAttribute('id');editable(x);if(data)restore(x,data);else cells(x).filter(c=>!c.classList.contains('heading')).forEach(c=>{if(c.getAttribute('data-pos'))c.textContent=''});const b=document.createElement('button');b.type='button';b.textContent='हे अतिरिक्त पान काढा';b.onclick=()=>{if(confirm('हे अतिरिक्त पान काढायचे?')){wrap.remove();save()}};wrap.append(b,x);holder.append(wrap)}
for(const a of read(extraKey,[]))add(a);
const button=(label,fn)=>{const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=fn;tools.append(b)};
button('+ पान क्रमांक २ जोडा',()=>{add();save()});
section.addEventListener('input',save);p.addEventListener('input',sync);p.addEventListener('change',sync);sync();
const oldPage=window.monthlyPage;window.monthlyPage=function(){const r=oldPage?.apply(this,arguments);sync();return r};
const oldSave=window.saveNewTwo;window.saveNewTwo=function(n){if(n!=='TEACHER')return oldSave?.apply(this,arguments);if(save())alert('माहिती सेव्ह झाली.')};
function clean(node){const x=node.cloneNode(true);x.querySelectorAll('input,select,textarea').forEach((e,i)=>{const orig=node.querySelectorAll('input,select,textarea')[i];const span=document.createElement('span');span.textContent=orig.value;e.replaceWith(span)});x.querySelectorAll('[contenteditable]').forEach(e=>e.removeAttribute('contenteditable'));x.querySelectorAll('button').forEach(e=>e.remove());return x}
function print(){window.gyNewMonthlySave?.();if(!save())return;sync();const out=document.createElement('div');const first=document.createElement('section');first.className='sheet';const title=document.createElement('h2');title.textContent='मासिक पत्रक — पान १ : विद्यार्थी माहिती';first.append(title);for(const child of p.children){if(child.classList.contains('gy-new-top')||child.classList.contains('gy-new-note'))continue;first.append(clean(child))}const sig=document.createElement('div');sig.className='signatures';sig.textContent='वर्गशिक्षक                                      मुख्याध्यापक';first.append(sig);out.append(first);for(const table of [t,...holder.querySelectorAll('table')]){const page=document.createElement('section');page.className='sheet teacher';const h=document.createElement('h2');h.textContent='मासिक पत्रक — पान २ : शिक्षक माहिती';page.append(h,clean(meta),clean(table));out.append(page)}const frame=document.createElement('iframe');frame.style.cssText='position:fixed;left:-10000px;top:0;width:1400px;height:850px;border:0';document.body.append(frame);frame.onload=()=>{setTimeout(()=>{frame.contentWindow.focus();frame.contentWindow.print()},350)};frame.srcdoc='<!doctype html><html lang="mr"><meta charset="utf-8"><style>@page{size:legal landscape;margin:10mm}*{box-sizing:border-box;font-weight:bold!important}body{margin:0;font-family:Arial,sans-serif;color:black}h2{text-align:center;font-size:12pt;margin:0 0 4px}.sheet+.sheet{break-before:page}.gy-new-fields,.dn-masik-meta,.gy-new-section>div{display:grid;grid-template-columns:repeat(4,1fr);gap:2px;font-size:8pt}label{display:block}label span{display:block;border-bottom:1px solid #aaa}table{border-collapse:collapse;width:100%;table-layout:fixed}td,th{border:0.5px solid black;padding:1px;text-align:center;overflow-wrap:anywhere;font-size:6pt;line-height:1.1}tr{break-inside:avoid}h3{font-size:9pt;margin:3px 0}.signatures{white-space:pre-wrap;text-align:center;font-size:9pt;margin-top:5px}.teacher td,.teacher th{font-size:7pt}</style><body>'+out.innerHTML+'</body></html>'}
window.gyNewMonthlyPrint=print;const oldPrint=window.printNewTwo;window.printNewTwo=function(n){return n==='TEACHER'?print():oldPrint?.apply(this,arguments)};
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();'''

def patch(s):
 if MARK in s:return s
 for x in ('gyStudentMonthlyPage','tbl_TEACHER','excel_TEACHER','gy-excel-exact-print-js'):
  if x not in s:raise ValueError('Missing '+x)
 pos=s.lower().rfind('</body>');assert pos>=0
 return s[:pos]+'<style id="'+MARK+'-css">.dn-masik-meta{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;padding:10px;font-weight:bold}#dn-masik-extra .new-scroll{margin-top:15px}#excel_TEACHER td,#excel_TEACHER th{font-weight:bold}</style><script id="'+MARK+'">'+JS+'</script>\n'+s[pos:]
def main():
 p=Path(sys.argv[1]);s=p.read_bytes();m=list(re.finditer(rb'<script\b[^>]*\bid="dn-payload"[^>]*>([A-Za-z0-9+/=]+)</script>',s));assert len(m)==1;m=m[0];payload=base64.b64decode(m[1],validate=True);f=list(re.finditer(rb'\bmasikFrame:\s*"([A-Za-z0-9+/=]+)"',payload));assert len(f)==1;f=f[0];old=base64.b64decode(f[1],validate=True).decode();new=patch(old);updated=payload[:f.start(1)]+base64.b64encode(new.encode())+payload[f.end(1):];p.write_bytes(s[:m.start(1)]+base64.b64encode(updated)+s[m.end(1):]);print('PASS: masikFrame only')
if __name__=='__main__':main()
