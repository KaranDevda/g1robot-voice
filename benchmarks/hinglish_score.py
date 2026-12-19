"""Fair Hinglish scoring (V04 follow-up). Whisper prints Hindi in Devanagari, but the references are Roman, so plain WER is meaningless.
Both sides are turned into a rough sound key (Devanagari -> Roman -> consonant skeleton) before WER.
Lenient on purpose: it forgives spelling and vowel differences, so it tells 'heard the right words' from 'heard something else'. It is NOT a meaning check.
Usage: .venv/bin/python benchmarks/hinglish_score.py [results json]"""
import json, re, sys, statistics as st, unicodedata
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
_cons = "कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह"
_roman = ["k","kh","g","gh","n","ch","chh","j","jh","n","t","th","d","dh","n","t","th","d","dh","n","p","ph","b","bh","m","y","r","l","v","sh","sh","s","h"]
C = dict(zip(_cons, _roman)); assert len(_cons) == len(_roman)
V = {"अ":"a","आ":"aa","इ":"i","ई":"ee","उ":"u","ऊ":"oo","ए":"e","ऐ":"ai","ओ":"o","औ":"au","ऑ":"o","ऋ":"ri"}
M = {"ा":"aa","ि":"i","ी":"ee","ु":"u","ू":"oo","े":"e","ै":"ai","ो":"o","ौ":"au","ॉ":"o","ृ":"ri","ं":"n","ँ":"n","ः":"h"}
def deva_to_roman(s):
    s = unicodedata.normalize("NFD", s).replace("\u093c", ""); out = []; i = 0
    while i < len(s):
        ch = s[i]; nxt = s[i+1] if i+1 < len(s) else ""
        if ch in C:
            out.append(C[ch])
            if nxt == "\u094d": i += 1
            elif nxt in M: out.append(M[nxt]); i += 1
            else: out.append("a")
        elif ch in V: out.append(V[ch])
        elif ch in M: out.append(M[ch])
        else: out.append(ch)
        i += 1
    return "".join(out)
ALIAS = {"g1": "jeevan", "g": "jeevan", "ji": "jeevan"}
def key(word):
    w = deva_to_roman(word).lower()
    w = re.sub(r"[^a-z0-9]", "", w)
    w = ALIAS.get(w, w)
    w = re.sub(r"(ph)", "f", w); w = re.sub(r"(ck|q)", "k", w); w = re.sub(r"w", "v", w); w = re.sub(r"z", "j", w)
    w = re.sub(r"(?<=[^aeiou])h", "", w)           # kh, bh, dh ... -> k, b, d
    w = re.sub(r"[aeiou]", "", w)                  # consonant skeleton
    return re.sub(r"(.)\1+", r"\1", w) or "_"
def words(s):
    s = unicodedata.normalize("NFKC", s)
    s = "".join(" " if unicodedata.category(c)[0] in "PS" else c for c in s)  # keep Devanagari vowel marks
    return [key(w) for w in s.split()]
def wer(ref, hyp):
    r, h = words(ref), words(hyp); d = list(range(len(h)+1))
    for i in range(1, len(r)+1):
        prev, d[0] = d[0], i
        for j in range(1, len(h)+1):
            cur = d[j]; d[j] = min(d[j]+1, d[j-1]+1, prev+(r[i-1] != h[j-1])); prev = cur
    return d[len(h)]/max(1, len(r))
if __name__ == "__main__":
    f = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT/"benchmarks/results/stt_real_17dec_preroll450.json"
    rows = [o for o in json.load(open(f)) if o.get("lang") == "hinglish" and not o.get("summary")]
    print(f"{f.name}: Hinglish, sound-key WER (lenient) vs plain WER")
    for model in sorted({o["model"] for o in rows}):
        for wl in sorted({o["whisper_lang"] for o in rows if o["model"] == model}):
            s = [o for o in rows if o["model"] == model and o["whisper_lang"] == wl]
            print(f"{model:16} -l {wl}  n={len(s)}  plain {100*st.mean(o['wer'] for o in s):6.1f}%   sound-key {100*st.mean(wer(o['ref'], o['hyp']) for o in s):5.1f}%")
