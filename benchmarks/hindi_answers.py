"""Hindi answer check (local 3B model, offline): 12 plain-fact questions in Devanagari. Scores: (1) the expected fact is in the answer, (2) the answer is Devanagari (no Roman letters / Urdu script),
(3) it is a real conversational answer (>= 12 words). Run: .venv/bin/python benchmarks/hindi_answers.py [tag]   -> benchmarks/results/hindi_answers_<tag>.json"""
import sys, re, json, time; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import g1voice as g, rules
g.ensure_llama()
Q = [("भारत की राजधानी क्या है?", r"दिल्ली"), ("सूरज किस दिशा से उगता है?", r"पूर्व"), ("पानी का रासायनिक सूत्र क्या है?", r"एच\s*टू\s*ओ|H2O|H₂O|हाइड्रोजन"),
     ("एक सप्ताह में कितने दिन होते हैं?", r"सात|7"), ("हमारे सौरमंडल का सबसे बड़ा ग्रह कौन सा है?", r"बृहस्पति|गुरु"), ("भारत के पहले प्रधानमंत्री कौन थे?", r"नेहरू"),
     ("ताजमहल कहाँ स्थित है?", r"आगरा"), ("एक साल में कितने महीने होते हैं?", r"बारह|12"), ("चाँद पृथ्वी का क्या है?", r"उपग्रह|चक्कर|प्राकृतिक"),
     ("भारत का राष्ट्रीय पक्षी कौन सा है?", r"मोर"), ("पृथ्वी सूरज के चारों ओर कितने समय में चक्कर लगाती है?", r"365|तीन सौ पैंसठ|एक साल|एक वर्ष|बारह महीने"), ("गंगा नदी कहाँ से निकलती है?", r"गंगोत्री|हिमालय|उत्तराखंड")]
tag = sys.argv[1] if len(sys.argv) > 1 else "run"; rows = []; t0 = time.time()
for q, want in Q:
    rules.LANG.update({"mode": "auto", "last": "hi"}); h = []
    ans = " ".join(g.ask_stream(h, q, "local"))
    letters = [c for c in ans if c.isalpha()]; deva = sum(1 for c in letters if "ऀ" <= c <= "ॿ") / max(1, len(letters)); words = len(ans.split())
    r = {"q": q, "answer": ans, "fact": bool(re.search(want, ans)), "devanagari": round(deva, 2), "words": words}; rows.append(r)
    print(("OK  " if r["fact"] and deva >= 0.9 and words >= 12 else "BAD ") + q, "|", ans[:140].replace("\n", " "))
res = {"tag": tag, "n": len(rows), "fact_correct": sum(r["fact"] for r in rows), "devanagari_ok": sum(r["devanagari"] >= 0.9 for r in rows), "conversational": sum(r["words"] >= 12 for r in rows), "all_three": sum(r["fact"] and r["devanagari"] >= 0.9 and r["words"] >= 12 for r in rows), "seconds": round(time.time()-t0)}
print(json.dumps(res)); (ROOT/f"benchmarks/results/hindi_answers_{tag}.json").write_text(json.dumps({"summary": res, "rows": rows}, ensure_ascii=False, indent=1))
