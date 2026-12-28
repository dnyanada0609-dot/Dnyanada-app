#!/usr/bin/env python3
"""Patch the supplied CCE frame only; no browser storage or Firebase writes."""
import argparse, hashlib, pathlib, re, shutil
MARK='DN_CCE_DASH_SUMMARY_REPAIR_20261228_V1'

def patch(s):
    if MARK in s: return s
    def replace(old,new):
        nonlocal s
        if s.count(old)!=1: raise ValueError('Expected exactly one anchor: '+old[:100])
        s=s.replace(old,new,1)
    # Remove three detached fragments of obsolete print functions, retaining real CSS/scripts.
    start=s.index("</body></html>');w.document.close();return;")
    end=s.index('<style id="gy-hide-duplicate-marks-student-dropdown">',start)
    s=s[:start]+s[end:]
    pattern=r"</body></html>';\s*\}\s*function download\(name\)\{.*?window\.gyDownloadStudentMarks=download;window\.gyPrintMarksA4=printMarks;\s*\}\)\(\);</script>"
    s,n=re.subn(pattern,'',s,flags=re.S)
    if n!=2: raise ValueError(f'Expected two detached download fragments, got {n}')
    replace('<body>\n<div class="toolbar">','<body class="gy-cce-menu-mode">\n<div class="toolbar">')
    replace('<style id="gy-cce-six-menu-style">','<style id="gy-cce-six-menu-style">\n/* '+MARK+' */\n@media screen {body.gy-cce-menu-mode > .toolbar, body.gy-cce-section-mode > nav.tabs {display:none!important} body.gy-cce-menu-mode #gyCceMenu{display:block!important;visibility:visible!important}}')
    # Summary filters must not change the active marks record or school class.
    replace("const master=by('setupClass'),mt=by('marksTermSelect');if(master&&master.value!==g){master.value=g;master.dispatchEvent(new Event('change',{bubbles:true}))}\n if(mt&&mt.value!==t){mt.value=t;mt.dispatchEvent(new Event('change',{bubbles:true}))}","// Summary selection is read-only; never change the active marks student or term.")
    replace("const term=by('gySummaryTerm');if(term&&!term.dataset.userChanged)term.value=by('marksTermSelect')?.value||'1';","const term=by('gySummaryTerm');if(term&&!term.dataset.userChanged){term.value=by('marksTermSelect')?.value||'1';term.dataset.userChanged='1';}")
    # Use exactly the same grade function as the marks sheet and all 11 fields per row.
    replace("grade:p>=91?'अ-१':p>=81?'अ-२':p>=71?'ब-१':p>=61?'ब-२':p>=51?'क-१':p>=41?'क-२':''","grade:gradeFor(p)")
    # Include maximum-only subjects in overall denominator, as the marks sheet does;
    # keep their obtained cells blank until an actual mark is entered.
    replace("if(!got.some(v=>v!==''))return null;const m=sum(max),n=sum(got);","const entered=got.some(v=>v!=='');const m=sum(max),n=sum(got);")
    replace("return {a:sum(got.slice(0,8)),b:sum(got.slice(8)),total:n,max:m,grade:gradeFor(p)};","return {a:sum(got.slice(0,8)),b:sum(got.slice(8)),total:n,max:m,entered,grade:gradeFor(p)};")
    replace("cells.push(m.a,m.b,m.total,m.grade);max+=m.max;got+=m.total;valid++;","cells.push(...(m.entered?[m.a,m.b,m.total,m.grade]:['','','','']));max+=m.max;got+=m.total;if(m.entered)valid++;")
    replace("cells.push(valid?max:'',valid?got:'',max?(100*got/max).toFixed(1)+'%':'',max?gradeFor(100*got/max):'');","cells.push(max||'',valid?got:'',valid&&max?(100*got/max).toFixed(1)+'%':'',valid&&max?gradeFor(100*got/max):'');")
    return s

def main():
    p=argparse.ArgumentParser();p.add_argument('html',type=pathlib.Path);p.add_argument('--output',type=pathlib.Path);a=p.parse_args()
    original=a.html.read_text(encoding='utf-8'); result=patch(original);out=a.output or a.html
    if out==a.html and result!=original:
        backup=a.html.with_suffix(a.html.suffix+'.bak');
        if not backup.exists(): shutil.copy2(a.html,backup)
    out.write_text(result,encoding='utf-8');print('CCE patch OK:',out,hashlib.sha256(result.encode()).hexdigest())
if __name__=='__main__':main()
