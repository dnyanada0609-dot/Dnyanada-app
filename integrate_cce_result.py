from pathlib import Path
import base64,re,sys
from patch_cce_result import patch,MARK
p=Path(sys.argv[1]); original=p.read_bytes()
def one(rx,s):
    matches=list(re.finditer(rx,s));
    if len(matches)!=1: raise ValueError('Expected exactly one payload/frame')
    return matches[0]
m=one(rb'<script\b[^>]*\bid="dn-payload"[^>]*>([A-Za-z0-9+/=]+)</script>',original)
payload=base64.b64decode(m[1],validate=True)
f=one(rb'\bcceFrame:\s*"([A-Za-z0-9+/=]+)"',payload)
old=base64.b64decode(f[1],validate=True).decode('utf-8'); new=patch(old)
for marker in ('DN_CCE_STABLE_NOTES_20261126','DN_CCE_CUM_ID_20261126_V1','DN_CCE_FINAL_THREE_FIXES_20261203','DN_CCE_PRIMARY_NOTES_20261203_V1'):
    if marker not in old or old.count(marker)!=new.count(marker): raise ValueError('Marker mismatch: '+marker)
assert MARK in new
updated=payload[:f.start(1)]+base64.b64encode(new.encode())+payload[f.end(1):]
result=original[:m.start(1)]+base64.b64encode(updated)+original[m.end(1):]
p.write_bytes(result)
print('PASS: CCE only; other payload bytes unchanged')
