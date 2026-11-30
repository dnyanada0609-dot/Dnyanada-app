#!/usr/bin/env python3
"""Scoped nutrition patch. Run on assembled teacher HTML, after account isolation.
Does not deploy or access Firebase. Fails before writing if source anchors differ.
"""
from pathlib import Path
import re, base64, sys, subprocess, tempfile

MARK='DN_POSHAN_18_SLOTS_20261130_V1'
SLOTS="['तांदूळ','मुगडाळ','तूरडाळ','मसूरडाळ','मटकी','चवळी','हरभरा','वाटाणा','मुग','सोयावडी','जिरे','मोहरी','हळद','मिरची','तेल','मीठ','कांदा लसूण','गरम मसाला']"
LABELS="['तांदूळ','मूगडाळ','तूरडाळ','मसूरडाळ','मटकी','चवळी','हरभरा','वाटाणा','मूग','सोयावडी','जिरे','मोहरी','हळद','मिरची पावडर','तेल','मीठ','कांदा लसूण','गरम मसाला']"
HELPER=r'''
// DN_POSHAN_18_SLOTS_20261130_V1: fixed storage identities; editable display names.
const dnKeys=__SLOTS__,dnDefaults=__LABELS__;
const dnOwn=(o,k)=>Object.prototype.hasOwnProperty.call(o||{},k);
function dnCanonical(x){const v=String(x||'').trim();return ({'मूग':'मुग','मूगडाळ':'मुगडाळ','मूग डाळ':'मुगडाळ','तूर डाळ':'तूरडाळ','मसूर डाळ':'मसूरडाळ','सोयाबीन वडी':'सोयावडी','सोया वडी':'सोयावडी','चवळी दाणे':'चवळी','हरभरा डाळ':'हरभरा','मिरची पूड':'मिरची','मिरची पावडर':'मिरची','तिखट':'मिरची'})[v]||v}
function dnSlots(){let latest=s.grainSlots18;try{const p=JSON.parse(localStorage.getItem(storageKey)||'null');if(Array.isArray(p?.grainSlots18))latest=p.grainSlots18}catch(e){}return Array.isArray(latest)&&latest.length===18?latest.map(x=>String(x??'')):dnDefaults.slice()}
function dnLabel(k){const i=dnKeys.indexOf(k);return i<0?k:dnSlots()[i]}
function dnKey(x){const v=String(x||'').trim();if(!v)return '';const i=dnSlots().indexOf(v);return i>=0?dnKeys[i]:dnCanonical(v)}
function dnRate(g,k){const r=s.rates[g]||{};if(dnOwn(r,k))return r[k];const alt=[dnLabel(k),dnDefaults[dnKeys.indexOf(k)],...Object.keys(r).filter(x=>dnCanonical(x)===k)];for(const a of alt)if(a&&dnOwn(r,a))return r[a];return ''}
function dnActive(k){return !dnKeys.includes(k)||!!dnLabel(k)}
function dnSpices(){return dnKeys.slice(10).filter(dnActive)}
function dnSavedMenu(g,date){const m=date.slice(0,7),all=s.menuByGroup||{},own=all[g+'|'+m],shared=all['1 ते 8|'+m];const pick=(kind,fallback)=>{const source=own||shared;return Array.isArray(source?.[kind])?source[kind]:fallback};return {meals:pick('meals',[...new Set([...baseMeals,...(s.menus.meals||[])])]),pulses:[...new Set(pick('pulses',[...basePulses,...(s.menus.pulses||[])]).map(dnKey))].filter(k=>dnKeys.slice(1,10).includes(k)&&dnActive(k)),spices:dnSpices()}}
function dnDeleteDay(g,date){
 const k=key(g,date),m=date.slice(0,7),d=Number(date.slice(8));
 if(!confirm('निवडलेल्या गटाची '+date+' ची आजची नोंद व संबंधित दैनिक नोंदी काढायच्या आहेत? इतर दिनांक आणि धान्य प्राप्ती कायम राहतील.'))return;
 const previousS=JSON.stringify(s),previousReg=JSON.stringify(regData),oldInputs=localStorage.getItem(FORM_B_INPUT_KEY);
 try{delete s.entries[k];delete s.ledger[k];s.deletedEntryDays??={};s.deletedEntryDays[k]=true;const rd=regData[regId(g,m)];if(rd){delete rd.manual?.[d];delete rd.holiday?.[d]}
 const inputs=JSON.parse(oldInputs||'{}');if(inputs[m])delete inputs[m][g];
 if(!regSave()||!save())throw Error('save');if(oldInputs!==null)localStorage.setItem(FORM_B_INPUT_KEY,JSON.stringify(inputs));
 }catch(e){s=JSON.parse(previousS);regData=JSON.parse(previousReg);try{regSave();save();if(oldInputs!==null)localStorage.setItem(FORM_B_INPUT_KEY,oldInputs)}catch(_){}alert('नोंद काढता आली नाही. पुन्हा तपासा.');return}
 renderEntry(g,date);$('entryStatus').textContent='निवडलेल्या दिनांकाची नोंद काढली. पुन्हा नोंद भरता येईल.';
}
'''.replace('__SLOTS__',SLOTS).replace('__LABELS__',LABELS)
RATE=r'''function rateTab(){
 const names=dnSlots();
 $('content').innerHTML=`<div class="note">१८ निश्चित रकाने. नाव बदला किंवा काढा; क्रमांक बदलणार नाही. जुन्या नोंदी सुरक्षित राहतील. प्रमाण किलोमध्ये भरा.</div><div class="cooking-rates"><h3>प्रति विद्यार्थी शिजवण्याचा दर (₹)</h3><div class="row">${groups.map((g,i)=>`<div class="field"><label>इयत्ता ${esc(g)} — दर ₹</label><input type="number" min="0" step="0.01" id="cook-${i+1}" value="${esc(s.cookingRates?.[g]??'')}"></div>`).join('')}</div></div><div class="scroll"><table class="threecols"><thead><tr><th>अ.नं.</th><th>धान्य / पदार्थ</th><th>१ ते ५ (किलो)</th><th>६ ते ८ (किलो)</th><th>काढा</th></tr></thead><tbody>${dnKeys.map((k,i)=>`<tr><td>${i+1}</td><td><input data-name="${i}" value="${esc(names[i])}" ${i===0?'readonly':''}></td>${groups.map(g=>`<td><input type="number" min="0" step="any" data-g="${g}" data-row="${i}" value="${esc(dnRate(g,k))}"></td>`).join('')}<td>${i===0?'':`<button type="button" class="remove" data-dn-clear="${i}">काढा</button>`}</td></tr>`).join('')}</tbody></table></div><div class="actions"><button class="action" id="saveRates" style="background:#ffd54f;color:#111">धान्य प्रमाण ब्राउझरला सेव्ह करा</button></div><div id="rateStatus" class="status" role="status"></div>`;
 document.querySelectorAll('[data-dn-clear]').forEach(b=>b.onclick=()=>{document.querySelector(`[data-name="${b.dataset.dnClear}"]`).value=''});
 $('saveRates').onclick=()=>{const labels=dnKeys.map((k,i)=>document.querySelector(`[data-name="${i}"]`).value.trim());const filled=labels.filter(Boolean);const normalized=filled.map(dnCanonical);if(new Set(normalized).size!==normalized.length||labels.some((x,i)=>x&&dnKeys.includes(dnCanonical(x))&&dnCanonical(x)!==dnKeys[i])){$('rateStatus').textContent='नावे वेगवेगळी ठेवा; दुसऱ्या निश्चित रकान्याचे नाव वापरू नका.';return}
 const changes={};for(const g of groups){changes[g]={...s.rates[g]};for(let i=0;i<18;i++){const v=document.querySelector(`[data-g="${g}"][data-row="${i}"]`).value;if(v!==''&&(!Number.isFinite(+v)||+v<0)){$('rateStatus').textContent='वैध दशांश प्रमाण भरा.';return}if(labels[i])changes[g][dnKeys[i]]=v}}
 const cooks=groups.map((g,i)=>$('cook-'+(i+1)).value);if(cooks.some(v=>v!==''&&(!Number.isFinite(+v)||+v<0))){$('rateStatus').textContent='शिजवण्याचा वैध दर भरा.';return}
 s.grainSlots18=labels;s.rates=changes;s.cookingRates=Object.fromEntries(groups.map((g,i)=>[g,cooks[i]===''?'':+cooks[i]]));if(save()){$('rateStatus').textContent='धान्य प्रमाण व १८ रकान्यांची नावे सेव्ह झाली.';}
 };
}
'''

def modify(h):
 if MARK in h:return h
 def one(a,b):
  nonlocal h
  n=h.count(a)
  if n!=1:raise ValueError(f'expected one anchor, found {n}: {a[:100]}')
  h=h.replace(a,b,1)
 def region(start,end,new):
  nonlocal h
  a=h.index(start); b=h.index(end,a+len(start)); h=h[:a]+new+h[b:]
 # Install after state initialization; legacy state is kept, including extra old names.
 one('function schoolInfo(){',HELPER+'\nfunction schoolInfo(){')
 one('if(r.date&&!s.entries[k])','if(r.date&&!s.entries[k]&&!s.deletedEntryDays?.[k])')
 one("function registerIngredientName(name){const clean=String(name||'').trim();return registerAliases[clean]||clean}","function registerIngredientName(name){return dnKey(name)}")
 one("const baseSpices=['जिरे','मोहरी','हळद','मिरची','तेल','मीठ'];","const baseSpices=dnDefaults.slice(10);")
 one("const extraGrains=['तांदूळ','मुगडाळ','तूरडाळ','मसूरडाळ','मटकी','चवळी','हरभरा','वाटाणा','मूग','सोयावडी','हरभरा डाळ','जिरे','मोहरी','हळद','मिरची','तेल','मीठ'];","const extraGrains=dnDefaults.slice();")
 one("spices=['जिरे','मोहरी','हळद','मिरची','तेल','मीठ'];","spices=['जिरे','मोहरी','हळद','मिरची','तेल','मीठ','कांदा लसूण','गरम मसाला'];")
 # Maintain recorded ingredient identities; amounts never recomputed solely for a label edit.
 one("return ['तांदूळ',e.pulse,...(e.extra?[e.extra]:[]),...(e.spices||[])].filter((x,i,a)=>x&&a.indexOf(x)===i)","return [...new Set(['तांदूळ',e.pulse,...(e.extra?[e.extra]:[]),...(e.spices||[])].map(dnKey))].filter(x=>x&&dnActive(x))")
 one("const qty=people*n(r[name]??r[registerIngredientName(name)]);return {name,registerName:registerIngredientName(name),unit:'किलो',rate:n(r[name]??r[registerIngredientName(name)]),qty,cost:qty*n(s.prices[name]??s.prices[registerIngredientName(name)])}","const qty=people*n(dnRate(e.group,name));return {name:dnLabel(name),registerName:name,unit:'किलो',rate:n(dnRate(e.group,name)),qty,cost:qty*n(s.prices[name]??s.prices[dnLabel(name)])}")
 # Keep saved menus authoritative, and show saved month/group choices.
 region('function mergedMenu(g,date){','function menuTab()',"function mergedMenu(g,date){return dnSavedMenu(g,date)}\n")
 one("${optionField('pulse','कडधान्य',mergedMenu(g,date).pulses,e.pulse)}","<div class=\"field\"><label for=\"pulse\">कडधान्य</label><select id=\"pulse\"><option value=\"\">निवडा</option>${mergedMenu(g,date).pulses.map(k=>`<option value=\"${esc(k)}\" ${dnKey(e.pulse)===k?'selected':''}>${esc(dnLabel(k))}</option>`).join('')}</select></div>")
 one("${spices.map((x,i)=>`<label><input type=\"checkbox\" data-spice=\"${esc(x)}\" ${(e.spices||spices).includes(x)?'checked':''}>${esc(x)}</label>`).join('')}","${dnSpices().map(x=>`<label><input type=\"checkbox\" data-spice=\"${esc(x)}\" ${(e.spices||spices).map(dnKey).includes(x)?'checked':''}>${esc(dnLabel(x))}</label>`).join('')}")
 one("<button type=\"submit\" class=\"action\">सबमिट – आजची नोंद सेव्ह करा</button>","<button type=\"submit\" class=\"action\">सबमिट – आजची नोंद सेव्ह करा</button><button type=\"button\" class=\"remove\" id=\"dnDeleteDay\">आजची नोंद डिलीट करा</button>")
 one("$('entryGroup').onchange=ev=>", "$('dnDeleteDay').onclick=()=>dnDeleteDay(g,date);$('entryGroup').onchange=ev=>")
 # Existing submit/send workflow retained. On re-submit, a previously sent entry is regenerated.
 one("s.entries[key(g,date)]=item;if(holiday)","const wasSent=!!s.ledger[key(g,date)]||!!s.deletedEntryDays?.[key(g,date)];s.entries[key(g,date)]=item;if(holiday)")
 one("delete rd.holiday[Number(date.slice(8))];regSave()}if(save())", "delete rd.holiday[Number(date.slice(8))];if(wasSent){const rows=compute(item);s.ledger[key(g,date)]={...item,day:weekday(date),items:rows,total:rows.reduce((a,x)=>a+x.cost,0)+n(s.cookingRates?.[g])*n(item.beneficiaries),sentAt:new Date().toISOString()};}regSave()}if(save())")
 # Saved menu list and reliable editing of an empty row; retain original storage key.
 one("<div class=\"status\" id=\"menuStatus\" role=\"status\"></div>","<div class=\"status\" id=\"menuStatus\" role=\"status\"></div><div class=\"section-card\"><h3>सेव्ह केलेले मेनू कार्ड</h3>${Object.keys(s.menuByGroup).filter(k=>s.menuByGroup[k]?.meals?.some(Boolean)).sort().reverse().map(k=>`<button type=\"button\" class=\"action secondary\" data-dn-menu=\"${esc(k)}\">${esc(k.replace('|',' — '))}</button>`).join('')||'अद्याप मेनू कार्ड नाही'}</div>")
 one("$('saveMenu').onclick=()=>{capture();s.menuMonth=month;if(save())$('menuStatus').textContent='मेनू कार्ड ब्राउझरमध्ये सेव्ह झाले.'};","$('saveMenu').onclick=()=>{capture();s.menuMonth=month;if(save()){render();$('menuStatus').textContent='मेनू कार्ड ब्राउझरमध्ये सेव्ह झाले.'}};")
 one("$('menuGroup').onchange=e=>", "document.querySelectorAll('[data-dn-menu]').forEach(b=>b.onclick=()=>{const [gg,mm]=b.dataset.dnMenu.split('|');g=gg;month=mm;menuTab.group=g;s.menuMonth=month;render()});$('menuGroup').onchange=e=>")
 # Keep previous register financial columns after the 18 material columns.
 region('function rateTab(){','function formBTab()',RATE)
 one("const registerNames=['दिनांक','मेनू','लाभार्थी','तांदूळ','मुगडाळ','तूरडाळ','मसूरडाळ','मटकी','चवळी','हरभरा','वाटाणा','मुग','सोयावडी','जिरे','मोहरी','हळद','मिरची','तेल','मीठ','पूरक','इंधन खर्च','खर्च','शेरा'];","const registerNames=['दिनांक','मेनू','लाभार्थी',...dnKeys,'पूरक','इंधन खर्च','खर्च','शेरा'];")
 one('const regFields=registerNames.slice(3,22);','const regFields=registerNames.slice(3,-1);')
 # Modify only live register markup, not the unused original sample or oil handling.
 a=h.index('function regBuild(');b=h.index('function ledgerTab()',a);r=h[a:b]
 r=r.replace('colspan="23"','colspan="25"').replace('colspan="6">जि.','colspan="8">जि.').replace('colspan="9">कामाचे','colspan="11">कामाचे').replace('<th>२३</th>','<th>२५</th>').replace('colspan="7">शाळा व्यवस्थापन','colspan="9">शाळा व्यवस्थापन')
 r=r.replace('${esc(f)}</th>','${esc(dnLabel(f))}</th>')
 r=r.replace('return html}', '''const wrap=document.createElement('div');wrap.innerHTML=html;const t=wrap.querySelector('table');for(const [i,k] of dnKeys.entries()){if(dnActive(k))continue;const j=i+3;for(const row of t.rows){if(row.cells.length===25&&row!==t.tHead.rows[4])row.cells[j].textContent='';else if(row.cells.length===23)row.cells[i+1].textContent='';}}return wrap.innerHTML}''')
 if 'return wrap.innerHTML' not in r:raise ValueError('register return not found')
 h=h[:a]+r+h[b:]
 # Bold/dark only live print stylesheet, retain paper size.
 one('border:.35pt solid #222!important;text-align:center;vertical-align:middle','border:.6pt solid #111!important;font-weight:700!important;color:#000;text-align:center;vertical-align:middle')
 # Form B uses exactly the same fixed keys; no duplicate oil row. Blank slots retain their number.
 region('const formBItems=[','function formBMonthBeneficiaries',"const formBItems=dnKeys.map(k=>[k,k,'','']);\n")
 one('const v=totals[g],rate=s.rates?.[g]?.[ledgerName];','const v=totals[g],rate=dnRate(g,ledgerName);')
 one('const expense=b*d*regNum(rateText);','const expense=regNum(v.used[ledgerName]);')
 one('${td(esc(name))}${groupCells(groups[0],ledgerName,r1)}${groupCells(groups[1],ledgerName,r2)}','${td(esc(dnLabel(name)))}${dnActive(name)?groupCells(groups[0],ledgerName,r1)+groupCells(groups[1],ledgerName,r2):Array(16).fill(\'<td></td>\').join(\'\')}')
 # Demand storage keys remain canonical. Retain the previous synonymous saved values.
 one('const names=[...new Set(formBItems.map(item=>item[0]))];','const names=dnKeys.slice();')
 one('const v=b.values[rowKey(g,name)]||{};',"const v=b.values[rowKey(g,name)]??(b.values[rowKey(g,name)]={...(b.values[rowKey(g,({'सोयावडी':'सोयाबीन वडी','मिरची':'तिखट'})[name]||name)]||{})});")
 one('const rows=names.map((name,i)=>{','const rows=names.map((name,i)=>{if(!dnActive(name))return `<tr><td>${i+1}</td>${Array(9).fill(\'<td></td>\').join(\'\')}</tr>`;')
 one('class="demand-name">${esc(name)}','class="demand-name">${esc(dnLabel(name))}')
 one('if(!regFields.includes(f))continue;','if(!dnActive(name)||!regFields.includes(f))continue;')
 # Center: retain old report keys, notably मूग, and do not discard old hidden values on save.
 one("const CENTER_REPORT_GRAINS=['तांदूळ','मुगडाळ','तूरडाळ','मसूरडाळ','मटकी','चवळी','हरभरा','वाटाणा','मूग','सोयावडी','हरभरा डाळ','जिरे','मोहरी','हळद','मिरची','तेल','मीठ'];","const CENTER_REPORT_GRAINS=dnKeys.map(k=>k==='मुग'?'मूग':k);\nfunction dnCenterLabel(k){return dnLabel(k==='मूग'?'मुग':k)}")
 one("const grainList=['तांदूळ','मुगडाळ','तूरडाळ','मसूरडाळ','मटकी','चवळी','हरभरा','वाटाणा','मूग','सोयावडी','हरभरा डाळ','जिरे','मोहरी','हळद','मिरची','तेल','मीठ'];","const grainList=CENTER_REPORT_GRAINS.slice();")
 one("const rows=report&&report.formBRows;", "if(!dnCenterLabel(grain))return '';const rows=report&&report.formBRows;")
 one("const values={};editor.querySelectorAll('[data-formb-cell]')", "const values={...(data.formBRows||{})};editor.querySelectorAll('[data-formb-cell]')")
 # Center editor and final report use stable keys with a separate visible label.
 h=h.replace('${esc(item[0])}</th>','${esc(dnCenterLabel(item[0]))}</th>')
 one("const rows=items.map((item,i)=>`<tr><th>${i+1}</th>", "const rows=items.map((item,i)=>!dnCenterLabel(item[0])?`<tr><th>${i+1}</th>${Array(17).fill('<td></td>').join('')}</tr>`:`<tr><th>${i+1}</th>")
 one('const body=items.map((item,i)=>{','const body=items.map((item,i)=>{if(!dnCenterLabel(item[0]))return `<tr><th>${i+1}</th>${Array(17).fill(\'<td></td>\').join(\'\')}</tr>`;')
 one('const rows=grainList.map((grain,i)=>{','const rows=grainList.map((grain,i)=>{if(!dnCenterLabel(grain))return `<tr><td>${i+1}</td>${Array(9).fill(\'<td></td>\').join(\'\')}</tr>`;')
 h=h.replace('${esc(grain)}</th>','${esc(dnCenterLabel(grain))}</th>').replace('${esc(grain)}</h3>','${esc(dnCenterLabel(grain))}</h3>')
 one('const grain=grainList[i];if(!grain)return;','const grain=grainList[i];if(!grain||!dnCenterLabel(grain))return;')
 # Any center list text occurrences use display labels, but not data/storage keys.
 h=h.replace('${esc(grain)}</td>','${esc(dnCenterLabel(grain))}</td>')
 h=h.replace('निश्चित धान्य यादी (तांदूळ ते मीठ) — १७ पदार्थ.','निश्चित १८ रकाने — धान्य प्रमाणानुसार नावे.').replace('${i+1}. ${esc(name)}</td>','${i+1}. ${esc(dnCenterLabel(name))}</td>').replace('data-grain="${i}"',"data-grain=\"${i}\" ${dnCenterLabel(name)?'':'disabled'}")
 return h

def transform(path):
 original=path.read_text(encoding='utf-8')
 payload=re.search(r'<script\b[^>]*\bid="dn-payload"[^>]*>([A-Za-z0-9+/=]+)</script>',original)
 body=base64.b64decode(payload.group(1),validate=True).decode() if payload else original
 for name in ('poshanFrame','centerPoshanFrame'):
  pattern=re.compile(r'(\b'+name+r':\s*")([A-Za-z0-9+/=]+)(")')
  hits=list(pattern.finditer(body))
  if len(hits)!=1:raise ValueError(f'{name}: expected one encoded module, got {len(hits)}')
  m=hits[0]; old=base64.b64decode(m.group(2),validate=True).decode(); new=modify(old)
  # Syntax checks all inline scripts before writing anything.
  with tempfile.TemporaryDirectory() as td:
   for i,script in enumerate(re.findall(r'<script\b[^>]*>([\s\S]*?)</script>',new,re.I)):
    f=Path(td)/f'{i}.js'; f.write_text(script,encoding='utf-8');subprocess.run(['node','--check',str(f)],check=True,capture_output=True)
  body=body[:m.start(2)]+base64.b64encode(new.encode()).decode()+body[m.end(2):]
  print(f'{name}: 18 fixed slots, syntax OK')
 result=original[:payload.start(1)]+base64.b64encode(body.encode()).decode()+original[payload.end(1):] if payload else body
 if result!=original:
  tmp=path.with_suffix('.poshan.tmp');tmp.write_text(result,encoding='utf-8');tmp.replace(path)
 print('Nutrition-only patch complete. No network or Firebase changes.')

if __name__=='__main__':
 try:transform(Path(sys.argv[1] if len(sys.argv)>1 else 'www/index.html'))
 except subprocess.CalledProcessError as e:
  print(e.stderr.decode(errors='replace'),file=sys.stderr);sys.exit('STOP: JavaScript syntax validation failed; original file not changed')
 except Exception as e:sys.exit('STOP: '+str(e))
