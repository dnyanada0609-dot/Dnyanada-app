from pathlib import Path
import argparse, base64, re

def replace(data, new):
    assert b'id="teacherTable"' in new and b'masik_teacher_extra_v1' in new
    matches=list(re.finditer(rb'<script\b[^>]*\bid="dn-payload"[^>]*>([A-Za-z0-9+/=]+)</script>',data))
    if len(matches)!=1: raise ValueError('Expected exactly one dn-payload')
    m=matches[0]; payload=base64.b64decode(m[1],validate=True)
    frames=list(re.finditer(rb'\bmasikFrame:\s*"([A-Za-z0-9+/=]+)"',payload))
    if len(frames)!=1: raise ValueError('Expected exactly one masikFrame')
    f=frames[0]; old=base64.b64decode(f[1],validate=True)
    if old==new: return data
    updated=payload[:f.start(1)]+base64.b64encode(new)+payload[f.end(1):]
    return data[:m.start(1)]+base64.b64encode(updated)+data[m.end(1):]

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('index');a.add_argument('--html',default=str(Path(__file__).with_name('Masik_Release.html')));a.add_argument('--apply',action='store_true');args=a.parse_args()
    p=Path(args.index); data=p.read_bytes(); new=Path(args.html).read_bytes(); out=replace(data,new)
    if args.apply:
        backup=p.with_name(p.name+'.masik-backup');
        if not backup.exists(): backup.write_bytes(data)
        tmp=p.with_name(p.name+'.masik-tmp');tmp.write_bytes(out);tmp.replace(p)
    print('PASS: masikFrame only; '+('applied' if args.apply else 'dry run, no changes'))
