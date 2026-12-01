#!/usr/bin/env python3
from pathlib import Path
import re, base64, subprocess, tempfile

MARK = 'DN_POSHAN_DECIMAL_20261201_V1'

HELPER = r'''
// DN_POSHAN_DECIMAL_20261201_V1
var dnPrecisionWriting = false;

function dnParse(value){
 const t=String(value??'').trim();
 if(t.length>256)return null;
 const m=t.match(/^([+-]?)(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d+))?$/);
 if(!m)return null;
 const f=m[3]??m[4]??'',e=Number(m[5]||0);
 if(!Number.isInteger(e)||Math.abs(e)>400)return null;
 let z=BigInt((m[2]||'0')+f)*(m[1]==='-'?-1n:1n);
 let p=f.length-e;
 if(p<0){z*=10n**BigInt(-p);p=0}
 return [z,p];
}

function dnParts(v){return dnParse(v)||[0n,0]}

function dnText(z,p,trim=true){
 const neg=z<0n;
 let x=String(neg?-z:z).padStart(p+1,'0');
 if(p)x=x.slice(0,-p)+'.'+x.slice(-p);
 if(trim&&p)x=x.replace(/0+$/,'').replace(/\.$/,'');
 return (neg?'-':'')+x;
}

function dnAdd(a,b,sign=1n){
 const [x,p]=dnParts(a),[y,q]=dnParts(b);
 const k=Math.max(p,q);
 return dnText(
  x*10n**BigInt(k-p)+sign*y*10n**BigInt(k-q),k
 );
}

function dnSub(a,b){return dnAdd(a,b,-1n)}

function dnMul(a,b){
 const [x,p]=dnParts(a),[y,q]=dnParts(b);
 return dnText(x*y,p+q);
}

function dnNonneg(v){
 return dnParts(v)[0]<0n?'0':dnAdd(v,0);
}

function dnRound(v,d){
 let [x,p]=dnParts(v);
 if(p<=d)return dnText(x*10n**BigInt(d-p),d,false);
 const k=10n**BigInt(p-d),neg=x<0n;
 const y=neg?-x:x;
 const z=y/k+(y%k*2n>=k?1n:0n);
 return dnText(neg?-z:z,d,false);
}

function dnPrecisionMap(){
 try{
  const fresh=JSON.parse(localStorage.getItem(storageKey)||'null');
  if(fresh?.grainDecimals18 &&
     typeof fresh.grainDecimals18==='object')
   return fresh.grainDecimals18;
 }catch(e){}
 return s.grainDecimals18||{};
}

function dnKeepPrecision(){
 if(!dnPrecisionWriting)
  s.grainDecimals18={...dnPrecisionMap()};
}

function grainDecimalPlaces(name){
 const k=dnKeys.includes(name)?name:dnKey(name);
 const d=dnPrecisionMap()[k];
 if(Number.isInteger(d)&&d>=0&&d<=5)return d;
 if(['जिरे','मोहरी','हळद'].includes(k))return 5;
 if(k==='मिरची')return 4;
 return 3;
}

function grainDecimal(value,name){
 return dnRound(value,grainDecimalPlaces(name));
}

function grainQuantityAdd(a,b,name){
 return grainDecimal(dnAdd(a,b),name);
}

function grainQuantityUse(days,beneficiaries,rate,name){
 return grainDecimal(dnMul(dnMul(days,beneficiaries),rate),name);
}

function grainQuantityBalance(opening,received,used,name){
 return grainDecimal(dnSub(dnAdd(opening,received),used),name);
}

function dnSelect(k,i){
 return `<select data-dn-precision="${i}"
 aria-label="${esc(dnLabel(k))} दशांश अंक">
 ${[0,1,2,3,4,5].map(d=>`<option value="${d}"
 ${grainDecimalPlaces(k)===d?'selected':''}>${d}</option>`).join('')}
 </select>`;
}
'''

REGISTER = r'''
function dnUsed(g,m,d,f,data){
 if(data.holiday?.[d]==='सुट्टी')return '0';
 const manual=data.manual?.[d]?.[f];
 if(manual!==undefined)return dnAdd(manual,0);
 const date=m+'-'+String(d).padStart(2,'0');
 const entry=s.ledger[key(g,date)];
 if(!entry)return '0';
 if(f==='खर्च')return dnAdd(entry.total,0);
 let total='0';
 for(const item of (entry.items||compute(entry))){
  if(registerIngredientName(item.registerName||item.name)===f)
   total=dnAdd(total,item.qty);
 }
 return total;
}

function regValues(g,m,depth=0){
 const data=regMonth(g,m);
 const prev=regData[regId(g,regPrev(m))];
 const prevBal=prev&&depth<240?
  regValues(g,regPrev(m),depth+1).balance:{};

 const opening={},total={},used={},balance={};
 const count=new Date(+m.slice(0,4),+m.slice(5),0).getDate();

 for(const f of regFields){
  opening[f]=dnAdd(data.opening?.[f]??prevBal[f],0);
  total[f]=dnAdd(opening[f],data.received?.[f]);
  used[f]='0';
  for(let d=1;d<=count;d++)
   used[f]=dnAdd(used[f],dnUsed(g,m,d,f,data));
  balance[f]=dnSub(total[f],used[f]);
 }
 return {opening,total,used,balance};
}
'''

LIVE_TOTALS = r'''
const updateOpeningTotals=()=>{
 const base=regValues(g,m),data=regMonth(g,m);
 const values={
  opening:{...base.opening},
  received:{...(data.received||{})}
 };
 document.querySelectorAll('#content .reg-input[data-kind]').forEach(el=>{
  const f=el.dataset.field,k=el.dataset.kind;
  if(k==='opening'&&!el.dataset.userEdited&&
     data.opening[f]===undefined)return;
  values[k][f]=el.value.trim()||'0';
 });
 const totals={};
 for(const f of regFields)
  totals[f]=dnAdd(values.opening[f],values.received[f]);

 document.querySelectorAll('#content .reg-calculated-total').forEach(cell=>{
  const f=cell.dataset.totalField;
  cell.textContent=regFmt(totals[f],f);
 });
 return totals;
};

const updateMonthlySummary=()=>{
 const totals=updateOpeningTotals();
 const data=regMonth(g,m);
 const sums=Object.fromEntries(regFields.map(f=>[f,'0']));
 const count=new Date(+m.slice(0,4),+m.slice(5),0).getDate();

 for(let d=1;d<=count;d++){
  for(const f of regFields){
   const el=Array.from(document.querySelectorAll('#content .reg-daily'))
    .find(x=>x.dataset.day===String(d)&&x.dataset.field===f);

   const value=el?
    (el.value.trim()||'0'):
    dnUsed(g,m,d,f,data);

   sums[f]=dnAdd(sums[f],value);
  }
 }

 document.querySelectorAll('#content .reg-calculated-used').forEach(cell=>{
  const f=cell.dataset.usedField;
  cell.textContent=regFmt(sums[f],f);
 });

 document.querySelectorAll('#content .reg-calculated-balance').forEach(cell=>{
  const f=cell.dataset.balanceField;
  cell.textContent=regFmt(dnSub(totals[f],sums[f]),f);
 });
};
'''

DATE_BALANCE = r'''
function balanceAtDate(g,date){
 if(!weekday(date))return null;
 const m=date.slice(0,7),day=Number(date.slice(8));
 const data=regData[regId(g,m)];
 if(!data)return null;

 const previous=regData[regId(g,regPrev(m))];
 const old=previous?regValues(g,regPrev(m)).balance:{};
 const result={};

 for(const f of regFields){
  const opening=data.opening?.[f]??old[f];
  const receivedOn=data.receiptDate&&
   data.receiptDate.slice(0,7)===m?
   Number(data.receiptDate.slice(8)):1;

  const received=receivedOn<=day?data.received?.[f]:0;
  let used='0';

  for(let d=1;d<=day;d++)
   used=dnAdd(used,dnUsed(g,m,d,f,data));

  result[f]=dnSub(dnAdd(opening,received),used);
 }
 return result;
}
'''

def modify(h):
 if MARK in h:
  return h

 if 'DN_POSHAN_18_SLOTS_20261130_V1' not in h:
  raise ValueError('Previous nutrition patch missing')

 if any(x in h for x in
        ('OIL_KG_PER_LITRE','oilToKg','oilToLitres')):
  raise ValueError('Unexpected old oil conversion code')

 def one(a,b):
  nonlocal h
  if h.count(a)!=1:
   raise ValueError('Anchor mismatch: '+a[:100])
  h=h.replace(a,b,1)

 def region(a,b,new):
  nonlocal h
  i=h.index(a)
  j=h.index(b,i+len(a))
  h=h[:i]+new+'\n'+h[j:]

 region('function grainDecimalPlaces(name){',
        'function grainCount(value){',HELPER)

 one('function save(){try{',
     'function save(){try{dnKeepPrecision();')

 one('return grainDecimal(n(v),name)',
     'return grainDecimal(dnNonneg(v),name)')

 one('const qty=people*n(dnRate(e.group,name));',
     'const qty=dnMul(people,dnRate(e.group,name));')

 one('<th>६ ते ८ (किलो)</th><th>काढा</th>',
     '<th>६ ते ८ (किलो)</th><th>दशांश अंक</th><th>काढा</th>')

 one(""".join('')}<td>${i===0?""",
     """.join('')}<td>${dnSelect(k,i)}</td><td>${i===0?""")

 one("if(save()){$('rateStatus')",
     """s.grainDecimals18=Object.fromEntries(
       dnKeys.map((k,i)=>[k,Number(
        document.querySelector(`[data-dn-precision="${i}"]`).value
       )])
      );
      dnPrecisionWriting=true;
      const dnSaved=save();
      dnPrecisionWriting=false;
      if(dnSaved){$('rateStatus')""")

 one('const regFmt=(x,name)=>grainDecimal(regNum(x),name);',
     'const regFmt=(x,name)=>grainDecimal(dnAdd(x,0),name);')

 region('function regValues(g,m,depth=0){',
        'function regBuild(g,m){',REGISTER)

 a='type="number" step="${10**(-grainDecimalPlaces(f))}"'
 if h.count(a)!=2:
  raise ValueError('Register input anchors mismatch')
 h=h.replace(a,'type="text" inputmode="decimal"')

 one('data.opening[f]!==undefined?data.opening[f]:v.opening[f]',
     'data.opening[f]!==undefined?data.opening[f]:regFmt(v.opening[f],f)')

 one('const persist=()=>{const data=regMonth(g,m);',
     """const persist=()=>{
      const inputs=document.querySelectorAll(
       '#content .reg-input[data-kind],#content .reg-daily'
      );
      for(const el of inputs){
       if(el.value.trim()&&!dnParse(el.value)){
        alert('वैध दशांश प्रमाण भरा.');
        el.focus();return;
       }
      }
      const data=regMonth(g,m);""")

 h,n=re.subn(
  r'else data\[el\.dataset\.kind\]\[el\.dataset\.field\]=[^;}]+(?=\})',
  'else data[el.dataset.kind][el.dataset.field]=v',h
 )
 if n!=1:
  raise ValueError('Manual stock save anchor mismatch')

 one('else data.manual[d][f]=regNum(el.value)',
     'else data.manual[d][f]=el.value.trim()')

 region('const updateOpeningTotals=()=>{',
        "document.querySelectorAll('#content .reg-input[data-kind],#content .reg-daily').forEach(el=>el.addEventListener",
        LIVE_TOTALS)

 a=h.index('function riceTab(){')
 b=h.index("const FORM_B_SAVE_KEY=",a)
 r=h[a:b]

 r=r.replace(
  "let running=regNum(v.opening['तांदूळ']),pendingReceipt=0",
  "let running=v.opening['तांदूळ'],pendingReceipt='0'"
 )
 r,n=re.subn(
  r'const used=.+?;const receipt=.+?;const previous=running;',
  """const used=holiday?'0':dnUsed(g,m,d,'तांदूळ',data);
  const receipt=(data.receiptDate||m+'-01')===date?
   dnAdd(data.received['तांदूळ'],0):'0';
  const previous=running;""",r
 )
 if n!=1:
  raise ValueError('Rice daily calculation mismatch')

 r=r.replace('pendingReceipt+=receipt',
             'pendingReceipt=dnAdd(pendingReceipt,receipt)')

 old='running=Math.round((previous+credited-used)*1000)/1000'
 if old not in r:
  raise ValueError('Rice rounding anchor missing')

 r=r.replace('const credited=receipt+pendingReceipt;pendingReceipt=0;',
             "const credited=dnAdd(receipt,pendingReceipt);pendingReceipt='0';")
 r=r.replace(old,'running=dnSub(dnAdd(previous,credited),used)')

 for x in ('previous','credited','used','running'):
  r=r.replace('regFmt('+x+')',
              "regFmt("+x+",'तांदूळ')")

 r=r.replace('regFmt(previous+credited)',
             "regFmt(dnAdd(previous,credited),'तांदूळ')")

 r=r.replace("credited?regFmt","dnParts(credited)[0]!==0n?regFmt")
 r=r.replace("entry?regFmt(used",
             "(entry||data.manual?.[d]?.['तांदूळ']!==undefined)?regFmt(used")

 h=h[:a]+r+h[b:]

 one('const expense=regNum(v.used[ledgerName]);',
     'const expense=v.used[ledgerName];')

 one('td(esc(rateText))+td(regFmt(v.opening[ledgerName]))',
     """td(rateText===''?'':regFmt(rateText,ledgerName))+
     td(regFmt(v.opening[ledgerName],ledgerName))""")

 one('regFmt(regMonth(g,month).received?.[ledgerName])',
     'regFmt(regMonth(g,month).received?.[ledgerName],ledgerName)')

 one('regFmt(v.total[ledgerName])',
     'regFmt(v.total[ledgerName],ledgerName)')

 one('td(regFmt(expense))+td(regFmt(v.total[ledgerName]-expense))',
     'td(regFmt(expense,ledgerName))+td(regFmt(v.balance[ledgerName],ledgerName))')

 region('function balanceAtDate(g,date){',
        'function importBalances(){',DATE_BALANCE)

 one("const format=x=>{let v=Math.round((Number(x)||0)*1000)/1000;return v.toLocaleString('en-IN',{maximumFractionDigits:3})};",
     "const format=(x,name)=>grainDecimal(x,name);")

 one('b.values[k].previous=String(Math.max(0,Number(values[f])||0));',
     'b.values[k].previous=dnNonneg(values[f]);b.values[k].previousAuto=true;')

 one("esc(v.previous??'')",
     "esc(v.previousAuto?format(v.previous,name):(v.previous??''))")

 a=h.index('function importBalances(){')
 b=h.index('</script>',a)
 r=h[a:b]

 newrefresh=r'''
 const refresh=()=>{
  for(const name of names){
   let total='0';
   for(const g of groups){
    const v=b.values[rowKey(g,name)]||{};
    const net=dnNonneg(dnSub(v.required,v.previous));
    const cell=[...document.querySelectorAll('[data-net]')]
     .find(el=>el.dataset.net===g+'|'+name);
    if(cell)cell.textContent=format(net,name);
    total=dnAdd(total,net);
   }
   const cell=[...document.querySelectorAll('[data-total]')]
    .find(el=>el.dataset.total===name);
   if(cell)cell.textContent=format(total,name);
  }
 };
'''
 r,n=re.subn(r'const refresh=\(\)=>\{[^\n]*',
             lambda _:newrefresh,r)
 if n!=1:
  raise ValueError('Demand refresh mismatch')

 r=r.replace(
  'b.values[k][input.dataset.field]=input.value;',
  """if(input.dataset.field==='previous')
       b.values[k].previousAuto=false;
     b.values[k][input.dataset.field]=input.value;"""
 )

 r=r.replace(
  "balanceMonth=e.target.value;balanceMode='month';",
  """if(!e.target.value)return;
     balanceMonth=e.target.value;balanceMode='month';
     importBalances();return;"""
 )
 r=r.replace(
  "balanceDate=e.target.value;balanceMode='date';",
  """if(!e.target.value)return;
     balanceDate=e.target.value;balanceMode='date';
     importBalances();return;"""
 )

 h=h[:a]+r+h[b:]

 return h

def main():
 p=Path('www/index.html')
 original=p.read_text(encoding='utf-8')

 payload=re.search(
  r'<script\b[^>]*\bid="dn-payload"[^>]*>([A-Za-z0-9+/=]+)</script>',
  original
 )

 body=base64.b64decode(
  payload.group(1),validate=True
 ).decode() if payload else original

 pattern=re.compile(r'(\bposhanFrame:\s*")([A-Za-z0-9+/=]+)(")')
 hits=list(pattern.finditer(body))
 if len(hits)!=1:
  raise ValueError('Nutrition module mismatch')

 m=hits[0]
 old=base64.b64decode(m.group(2),validate=True).decode()
 new=modify(old)

 with tempfile.TemporaryDirectory() as td:
  for i,js in enumerate(re.findall(
   r'<script\b[^>]*>([\s\S]*?)</script>',new,re.I
  )):
   f=Path(td)/f'{i}.js'
   f.write_text(js,encoding='utf-8')
   subprocess.run(['node','--check',str(f)],check=True)

 assert MARK in new
 assert 'DN_POSHAN_18_SLOTS_20261130_V1' in new

 body=body[:m.start(2)]+base64.b64encode(
  new.encode()
 ).decode()+body[m.end(2):]

 result=(
  original[:payload.start(1)]+
  base64.b64encode(body.encode()).decode()+
  original[payload.end(1):]
 ) if payload else body

 tmp=p.with_suffix('.decimal.tmp')
 tmp.write_text(result,encoding='utf-8')
 tmp.replace(p)

 print('OK: Nutrition decimal patch applied.')
 print('Existing storage keys retained.')
 print('No Firebase deployment performed.')

if __name__=='__main__':
 try:
  main()
 except Exception as e:
   raise SystemExit('STOP: '+str(e))
