from pathlib import Path
import sys
import re
import base64
import subprocess
import tempfile

MARK = "DN_CCE_FINAL_THREE_FIXES_20261203"

if len(sys.argv) != 4:
    raise SystemExit(
        "Usage: python cce_final_three_fixes.py "
        "INPUT NOTES_HTML OUTPUT"
    )

src, bank, dst = map(Path, sys.argv[1:])

if dst.resolve() in (src.resolve(), bank.resolve()):
    raise SystemExit("Original files must remain unchanged")


def replace_once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(
            "Anchor differs: " + old[:100]
        )
    return s.replace(old, new, 1)


def check_js(js):
    subprocess.run(
        ["node", "--check"],
        input=js,
        text=True,
        check=True
    )


def patch_cce(cce):

    if MARK in cce:
        raise SystemExit("Patch already applied")

    opening = '<script id="gy-notes-subject-workflow">'

    if cce.count(opening) != 1:
        raise SystemExit("Main notes screen not found")

    start = cce.index(opening) + len(opening)
    end = cce.index("</script>", start)

    js = cce[start:end]

    # FIX 1: Physical education print

    js = replace_once(
        js,
        "if(a.includes('शारीरिक'))",
        "if(a.includes('शारीरिक')||"
        "a==='शा.शिक्षण'||"
        "a==='शा.शि'||"
        "a==='शाशिक्षण'||"
        "a==='शाशि')"
    )

    js = replace_once(
        js,
        "'कार्यानुभव','शा. शिक्षण','आवड छंद'",
        "'कार्यानुभव','शारीरिक शिक्षण','आवड छंद'"
    )

    # FIX 2: Male and female note pairs

    old = (
        "function options(sub){let result=[];"
        "if(typeof descriptiveNotes==='undefined')"
        "return result;"
        "Object.keys(descriptiveNotes).forEach(k=>{"
        "if(cat(k)!==sub)return;"
        "(descriptiveNotes[k]||[]).forEach(v=>{"
        "let t=String(v?.text||v||'').trim();"
        "if(t&&!result.includes(t))result.push(t)"
        "})});return result;}"
    )

    new = r"""
    const gyFinalNoteLabels = new Map();

    function gyFinalStudentGender(){
      const st=records()[state.roll-1]||{};
      const g=String(st.gender||st.sex||'').trim();

      if(/^(मुलगी|मुली|स्त्री|female|girl|f)$/i.test(g))
        return 'female';

      if(/^(मुलगा|मुले|पुरुष|male|boy|m)$/i.test(g))
        return 'male';

      return 'unknown';
    }

    function gyFinalGrade(){
      return gyNWGrade(
        getClass(records()[state.roll-1]||{})
      );
    }

    function gyFinalPair(sub,t){
      const rows=gyPrimaryNotesV1[sub]||[];

      const exact=rows.find(
        p=>p[0]===t||p[1]===t
      );

      if(exact)return exact;

      return [
        gyGenderNote(t,'male'),
        gyGenderNote(t,'female')
      ];
    }

    function gyFinalNoteLabel(t){
      const p=gyFinalNoteLabels.get(t);

      return p
        ? esc(p[0])+'<br>'+esc(p[1])
        : esc(t);
    }

    function options(sub){
      const result=[];
      const seen=new Set();

      gyFinalNoteLabels.clear();

      if(typeof descriptiveNotes==='undefined')
        return result;

      const gender=gyFinalStudentGender();

      function add(pair,original){
        const text=gender==='female'
          ? pair[1]
          : gender==='male'
            ? pair[0]
            : original;

        if(!text)return;

        if(seen.has(text)){
          if(!gyFinalNoteLabels.has(text))
            gyFinalNoteLabels.set(text,pair);
          return;
        }

        seen.add(text);
        result.push(text);
        gyFinalNoteLabels.set(text,pair);
      }

      Object.keys(descriptiveNotes).forEach(k=>{
        if(cat(k)!==sub)return;

        (descriptiveNotes[k]||[]).forEach(v=>{
          const t=String(v?.text||v||'').trim();
          if(t)add(gyFinalPair(sub,t),t);
        });
      });

      if(['1','2','3'].includes(gyFinalGrade())){
        (gyPrimaryNotesV1[sub]||[]).forEach(
          p=>add(p,p[0])
        );
      }

      state.draft.forEach(n=>{
        if(n.subject===sub&&n.text&&!seen.has(n.text)){
          seen.add(n.text);
          result.push(n.text);
          gyFinalNoteLabels.set(
            n.text,gyFinalPair(sub,n.text)
          );
        }
      });

      return result;
    }
    """

    js = replace_once(js, old, new)

    js = replace_once(
        js,
        "+esc(t)+'</button>'",
        "+gyFinalNoteLabel(t)+'</button>'"
    )

    check_js(js)

    cce = cce[:start] + js + cce[end:]

    # FIX 3: Marks labels only.
    # No calculation or column changes.

    editor = r"""
(function(){
  'use strict';

  const KEY='gyanadaCCEMarksLabelsV1';
  const headerIndexes=[0,1,2,3,4,5,6,7,9,10,11];

  function grade(){
    return document.getElementById(
      'gyMarksClassFilter'
    )?.value ||
    document.getElementById(
      'setupClass'
    )?.value || '1';
  }

  function read(){
    try{
      return JSON.parse(
        localStorage.getItem(KEY)||'{}'
      )||{};
    }catch(e){
      return {};
    }
  }

  function save(id,value){
    const all=read();
    const g=grade();

    if(!all[g])all[g]={};

    all[g][id]=value;

    try{
      localStorage.setItem(
        KEY,JSON.stringify(all)
      );
    }catch(e){
      alert('नाव सेव्ह करता आले नाही.');
    }
  }

  function editable(cell,id){
    if(!cell)return;

    let span=cell.querySelector(
      '.gy-final-edit-label'
    );

    if(!span){
      const original=cell.textContent.trim();

      span=document.createElement('span');
      span.className='gy-final-edit-label';
      span.dataset.original=original;
      span.dataset.labelId=id;

      cell.textContent='';
      cell.appendChild(span);

      span.contentEditable='true';
      span.spellcheck=false;
      span.title='नाव बदलण्यासाठी येथे क्लिक करा';

      span.addEventListener('keydown',e=>{
        if(e.key==='Enter'){
          e.preventDefault();
          span.blur();
        }
      });

      span.addEventListener('blur',()=>{
        const value=span.textContent.trim();

        span.textContent=value;
        save(id,value);
      });

      span.addEventListener('paste',e=>{
        e.preventDefault();

        const value=e.clipboardData
          .getData('text/plain')
          .replace(/[\r\n]+/g,' ');

        document.execCommand(
          'insertText',false,value
        );
      });
    }

    if(document.activeElement===span)return;

    const data=read()[grade()]||{};

    const value=Object.prototype
      .hasOwnProperty.call(data,id)
      ? data[id]
      : span.dataset.original;

    if(span.textContent!==value)
      span.textContent=value;
  }

  function apply(){
    const table=document.getElementById('marksTable');

    if(!table)return;

    const headers=table.querySelectorAll(
      'thead tr:nth-child(2) th'
    );

    headerIndexes.forEach(i=>{
      editable(headers[i],'tool-'+i);
    });

    table.querySelectorAll(
      'tbody td.subject-name'
    ).forEach((cell,i)=>{
      editable(cell,'subject-'+i);
    });
  }

  function init(){

    const table=document.getElementById('marksTable');

    if(!table)return;

    apply();

    const observer=new MutationObserver(apply);

    observer.observe(table,{
      childList:true,
      subtree:true
    });

    document.addEventListener('change',e=>{
      if([
        'gyMarksClassFilter',
        'setupClass'
      ].includes(e.target.id)){
        setTimeout(apply,100);
      }
    });

    window.addEventListener('beforeprint',()=>{
      if(document.activeElement?.classList
        .contains('gy-final-edit-label')){
        document.activeElement.blur();
      }
      apply();
    });
  }

  if(document.readyState==='loading'){
    document.addEventListener(
      'DOMContentLoaded',init
    );
  }else{
    init();
  }

})();
"""

    check_js(editor)

    style = """
<style id="gy-final-label-editor-css">
@media screen{
  #marksTable .gy-final-edit-label{
    display:inline-block;
    min-width:8px;
    min-height:12px;
    cursor:text;
    outline:1px dashed #6191b0;
    outline-offset:1px;
  }

  #marksTable .gy-final-edit-label:focus{
    outline:2px solid #17669a;
    background:#fff9d9;
  }

  #marksTable .gy-final-edit-label:empty:before{
    content:'✎';
    color:#17669a;
  }
}

@media print{
  #marksTable .gy-final-edit-label{
    outline:none!important;
    background:transparent!important;
  }

  #marksTable .gy-final-edit-label:before{
    content:none!important;
  }
}
</style>
"""

    injection = (
        "\n<!-- " + MARK + " -->\n"
        + style
        + "\n<script>\n"
        + editor
        + "\n</script>\n"
    )

    return cce + injection


# Apply previously created primary notes patch.

with tempfile.TemporaryDirectory() as folder:

    temp = Path(folder) / "primary.html"

    previous = Path(__file__).with_name(
        "cce_notes_safe_patch.py"
    )

    subprocess.run(
        [
            sys.executable,
            str(previous),
            str(src),
            str(bank),
            str(temp)
        ],
        check=True
    )

    source = temp.read_bytes()


pattern = rb"""(?<![\w$])(?:["']cceFrame["']|cceFrame)\s*:\s*(["'])([A-Za-z0-9+/=]+)\1"""

matches = list(re.finditer(pattern, source))

if len(matches) == 1:

    m = matches[0]

    cce = base64.b64decode(
        m.group(2), validate=True
    ).decode("utf-8")

    patched = patch_cce(cce)

    output = (
        source[:m.start(2)]
        + base64.b64encode(
            patched.encode("utf-8")
        )
        + source[m.end(2):]
    )

elif not matches:

    cce = source.decode("utf-8")

    if "gy-notes-subject-workflow" not in cce:
        raise SystemExit("CCE source not found")

    output = patch_cce(cce).encode("utf-8")

else:
    raise SystemExit("Multiple CCE frames found")

dst.write_bytes(output)

print("PASS: Physical education print mapping")
print("PASS: Male and female note display patch")
print("PASS: Marks subject label editor")
print("PASS: Assessment tools label editor")
print("PASS: Original input files unchanged")
print("PASS: No deployment")
