from pathlib import Path
import base64, re, html, sys
p=Path(sys.argv[1])
s=p.read_text(encoding="utf-8")
m=re.search(r'(<script\b[^>]*\bid="dn-payload"[^>]*>)([A-Za-z0-9+/=]+)(</script>)',s)
assert m
d=base64.b64decode(m[2]).decode()
for frame,label,file in [
 ("centerAggregationFrame","शालेय पोषण आहार किर्द","MDM_Register.html"),
 ("centerPoshanFrame","समग्र शिक्षा अभियान किर्द","DNYANADA_Samagra_Shiksha_Register_V38_Restored.html")]:
 h=Path(file).read_text(encoding="utf-8")
 h=h.replace("dnyanada_samagra_cashbook_preview_v1","dn_register_mdm_v1" if frame=="centerAggregationFrame" else "dn_register_samagra_v1")
 # Existing account-scoped storage is inherited explicitly by static frame.
 if frame=="centerAggregationFrame":
  rx=r'(<iframe\b[^>]*\bid="'+frame+r'"[^>]*\bsrcdoc=")([^"]*)(")'
  old=re.search(rx,d,re.S); assert old
  prior=html.unescape(old[2])
  boot=re.search(r'<script>\(function\(\)\{\s*const host=top\.__dnAccount;.*?</script>',prior,re.S)
  assert boot, "Account boot missing"
  h=re.sub(r'<head\b[^>]*>',lambda x:x[0]+boot[0],h,count=1,flags=re.I)
  d=d[:old.start(2)]+html.escape(h,quote=True)+d[old.end(2):]
 else:
  rx=r'(\b'+frame+r':\s*")([A-Za-z0-9+/=]+)(")'
  old=re.search(rx,d); assert old
  d=d[:old.start(2)]+base64.b64encode(h.encode()).decode()+d[old.end(2):]
 rx=r'<button\b[^>]*\bdata-open="'+frame+r'"[^>]*>.*?</button>'
 def button(x):
  t=x[0]
  t=re.sub(r'(aria-label|title)="[^"]*"',lambda a:a[1]+'="'+label+'"',t)
  t=re.sub(r'<span[^>]*>.*?</span>','<span>'+label+'</span>',t,flags=re.S)
  return t.replace('style="','style="background:#fff!important;color:#143c62!important;border:1px solid #111!important;border-radius:8px;display:flex!important;align-items:center;justify-content:center;font-size:clamp(11px,3vw,20px);font-weight:bold;opacity:1!important;')
 d,n=re.subn(rx,button,d,count=1,flags=re.S); assert n==1
s=s[:m.start(2)]+base64.b64encode(d.encode()).decode()+s[m.end(2):]
p.write_text(s,encoding="utf-8")
print("PASS: two register frames replaced")
