from pathlib import Path
import sys
import re
import json
import html
import base64

MARK = "DN_CCE_PRIMARY_NOTES_20261203_V1"

if len(sys.argv) != 4:
    raise SystemExit(
        "Usage: python cce_notes_safe_patch.py "
        "INPUT NOTES_HTML OUTPUT"
    )

src, bank, dst = map(Path, sys.argv[1:])

if dst.resolve() in (src.resolve(), bank.resolve()):
    raise SystemExit("Original files must remain unchanged")

subjects = [
    "मराठी", "गणित", "परिसर अभ्यास / विज्ञान",
    "इंग्रजी", "कला", "कार्यानुभव", "शारीरिक शिक्षण"
]
expected = [120, 88, 111, 122, 109, 96, 97]

raw = bank.read_text(encoding="utf-8-sig")

sections = re.findall(
    r'<section class="subject" data-sub="(\d+)"[^>]*>'
    r'(.*?)</section>',
    raw, re.S
)

if len(sections) != 7:
    raise SystemExit("Expected exactly seven subjects")

data = {}

for idx, section in sections:
    i = int(idx)
    if not 0 <= i < 7 or subjects[i] in data:
        raise SystemExit("Invalid subject")

    pairs = re.findall(
        r'<div class="male"><b>.*?</b>\s*'
        r'<span>(.*?)</span></div>\s*'
        r'<div class="female"><b>.*?</b>\s*'
        r'<span>(.*?)</span></div>',
        section, re.S
    )

    if len(pairs) != expected[i]:
        raise SystemExit(
            f"Wrong note count: {subjects[i]}"
        )

    data[subjects[i]] = [
        [html.unescape(a).strip(),
         html.unescape(b).strip()]
        for a, b in pairs
    ]

if sum(map(len, data.values())) != 743:
    raise SystemExit("Expected 743 note pairs")

def replace_once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit(
            "Original CCE anchor differs: " + old[:60]
        )
    return s.replace(old, new, 1)

def patch_cce(s):
    if MARK in s:
        raise SystemExit("Patch already exists")

    payload = json.dumps(
        data, ensure_ascii=False
    ).replace("<", "\\u003c")

    js = r"""
// DN_CCE_PRIMARY_NOTES_20261203_V1
const gyPrimaryNotesV1 = __DATA__;
const gyPrimaryExactV1 = new Map();

Object.values(gyPrimaryNotesV1).forEach(rows => {
  rows.forEach(pair => {
    pair.forEach(t => {
      if (!gyPrimaryExactV1.has(t)) {
        gyPrimaryExactV1.set(t, pair);
      } else {
        const old = gyPrimaryExactV1.get(t);
        if (!old || old[0] !== pair[0] ||
                    old[1] !== pair[1]) {
          gyPrimaryExactV1.set(t, null);
        }
      }
    });
  });
});

function gyPrimaryClassV1(){
  return ['1','2','3'].includes(
    document.getElementById('setupClass')?.value
  );
}

function gyPrimaryRenderV1(subject, host){
  if (!gyPrimaryClassV1()) return false;

  const key = gySocialAliases.has(subject)
    ? 'समाजशास्त्र' : subject;

  const old = descriptiveNotes[key] || [];
  const extra = gyPrimaryNotesV1[key] || [];

  const seen = new Set();
  const norm = t => String(t).trim()
    .replace(/[.।]+$/, '').trim();

  const signature = (a,b) =>
    JSON.stringify([norm(a),norm(b)]);

  let next = old.reduce(
    (m,n) => Math.max(m, Number(n.id)||0), 0
  );

  function addButton(id, male, female, original, isNew){
    const b = document.createElement('button');
    b.className = 'note-option';

    const a = document.createElement('span');
    const c = document.createElement('span');

    a.style.display = 'block';
    c.style.display = 'block';

    a.textContent = id + '. ' + male;
    c.textContent = female;

    b.appendChild(a);
    b.appendChild(c);

    b.onclick = () => {
      const gender = gyNoteGender();
      const text = isNew
        ? (gender === 'female' ? female : male)
        : gyGenderNote(original);
      addDescriptiveNote(subject, text);
    };

    host.appendChild(b);
  }

  old.forEach(n => {
    const male = gyGenderNote(n.text, 'male');
    const female = gyGenderNote(n.text, 'female');

    seen.add(signature(male, female));

    addButton(
      n.id, male, female, n.text, false
    );
  });

  extra.forEach(([male, female]) => {
    const sig = signature(male, female);

    if (seen.has(sig)) return;
    seen.add(sig);

    addButton(
      ++next, male, female, male, true
    );
  });

  return true;
}
"""

    js = js.replace("__DATA__", payload)

    anchor = "function gyGenderNote(value){"

    s = replace_once(
        s, anchor,
        js + "\n" +
        "function gyGenderNote(value, explicitGender){"
    )

    s = replace_once(
        s,
        " const gender=gyNoteGender();",
        " const gender=explicitGender||gyNoteGender();"
    )

    anchor = " if(gender==='unknown')return result;"

    s = replace_once(
        s, anchor,
        anchor + """
 if(gyPrimaryClassV1()){
   const exact = gyPrimaryExactV1.get(result.trim());
   if(exact === null) return result;
   if(exact) return gender==='female'
      ? exact[1] : exact[0];
 }
"""
    )

    anchor = (
        "function renderAvailableNotes(){\n"
        " gyEnsureSocialNotesPermanent();"
    )

    s = replace_once(
        s, anchor,
        anchor + """
 const primarySubject =
   document.getElementById('noteSubject').value;
 const primaryHost =
   document.getElementById('availableNotes');
 if(gyPrimaryClassV1()){
   primaryHost.innerHTML='';
   if(gyPrimaryRenderV1(
       primarySubject, primaryHost
   )) return;
 }
"""
    )

    return s

source = src.read_bytes()

pattern = rb"""(?<![\w$])(?:["']cceFrame["']|cceFrame)\s*:\s*(["'])([A-Za-z0-9+/=]+)\1"""

matches = list(re.finditer(pattern, source))

if len(matches) == 1:
    m = matches[0]
    cce = base64.b64decode(
        m.group(2), validate=True
    ).decode("utf-8")

    patched = patch_cce(cce)

    encoded = base64.b64encode(
        patched.encode("utf-8")
    )

    output = (
        source[:m.start(2)] +
        encoded +
        source[m.end(2):]
    )

elif not matches:
    cce = source.decode("utf-8")

    if "function renderAvailableNotes(){" not in cce:
        raise SystemExit("CCE source not found")

    output = patch_cce(cce).encode("utf-8")

else:
    raise SystemExit("Multiple CCE payloads found")

dst.write_bytes(output)

print("PASS: 7 subjects and 743 source pairs")
print("Original input files unchanged")
print("Output:", dst)
print("No deployment performed")
