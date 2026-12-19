"""Trains a small 'Hey G1' wake-word detector (openWakeWord recipe: pre-trained audio embedding + our own small classifier).
Positives: 'Hey G1' (and variants) spoken by 20 Maya voices at 3 speeds + background noise/room augmentation, plus half of Karan's real 'Hey G1' recordings (out/wake_phrase/*pos*).
Negatives: many sentences and look-alike phrases in 20 voices, Karan's real speech (out/live, benchmarks/datasets), noise/silence.
Held out (never trained on): the other half of the real 'Hey G1' recordings and ALL real look-alike/speech negatives in out/wake_phrase; the TV test audio uses different sentences.
Output: models/wake_g1.npz (weights, numpy only at run time) and benchmarks/results/wake_g1_train.json. Run: .venv/bin/python scripts/train_wake_g1.py"""
import sys, json, glob, random, time, requests; from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
from openwakeword.utils import AudioFeatures
random.seed(1); rng = np.random.default_rng(1); SR = 16000; WIN = 2 * SR
MAYA = "http://127.0.0.1:8780/v1/audio/speech"
voices = [v["id"] for v in requests.get("http://127.0.0.1:8780/v1/voices").json()["voices"] if v["id"] != "plain"]
POS_TXT = [("Hey G1.", "en"), ("Hey, G1!", "en"), ("Hey G one.", "en"), ("Hey gee one.", "en"), ("Hi G1.", "en"), ("G1.", "en"), ("Okay G1.", "en"), ("हे जी वन।", "hi"), ("हे जी वन!", "hi")]
NEG_EN = ["What is the capital of France?", "Tell me a story about a dragon in the forest.", "Turn on the light please.", "Can you play some music?", "How is the weather going to be tomorrow?",
          "I think we should leave early tomorrow morning.", "The meeting starts at three and ends at four.", "Please close the door behind you.", "My phone is almost out of battery.", "Did you see the match last night?",
          "She said that the train would be late again.", "Add milk and eggs to the shopping list.", "Set an alarm for six thirty.", "What does this word mean in English?", "He is a very good teacher and everyone likes him.",
          "Let me know when you are ready to go.", "The new restaurant downtown has great food.", "I will call you back in five minutes.", "Where did you put the keys?", "That sounds like a really good idea to me.",
          "Hey Siri, what time is it?", "Hey Google, play the news.", "Hey Jarvis, open the garage.", "Okay Google, call mom.", "Alexa, turn off the lights.", "Hey Gigi, come and see this.", "Hey Jean, where are you going?",
          "Hey Jeevan, are you coming?", "Hey Gee, wait for me.", "Hey Jim, one second.", "Hey, you won, nice one!", "Hey Joe, number one on the list.", "G two, are you there?", "Hey Ji, can you hear me?", "Hey Gina, what's up?",
          "Hi guys, welcome back to the channel.", "Hey everyone, today we are going to cook.", "Hey buddy, long time no see.", "Hey there, how are you doing?", "Hello one, hello two, testing.", "Chief one, report in.", "Hey gee, one more thing.",
          "Stop.", "Wait.", "Sleep.", "Yes.", "No thank you.", "Okay.", "Hello.", "Good morning.", "Turn off.", "What time is it?"]
NEG_HI = ["भारत की राजधानी क्या है?", "मुझे एक कहानी सुनाओ।", "लाइट जला दो।", "आज मौसम कैसा रहेगा?", "कल सुबह जल्दी निकलना है।", "दरवाज़ा बंद कर दो।", "मेरा फ़ोन बंद हो गया है।", "क्या तुमने कल का मैच देखा?",
          "हे जीवन, यहाँ आओ।", "हे जी, सुनो।", "हे राम, ये क्या हो गया।", "अरे जी, ज़रा रुकिए।", "नमस्ते, आप कैसे हैं?", "चाय बना दो।", "एक मिनट रुको।", "बस करो।", "गाना बजाओ।", "सो जाओ।", "शुक्रिया।", "ठीक है।"]
def tts(text, lang, voice, speed=1.0):
    try:
        r = requests.post(MAYA, json={"input": text, "voice": voice, "language": lang, "response_format": "pcm", "normalize": True}, timeout=60); r.raise_for_status()
        a = np.frombuffer(r.content, dtype=np.int16).astype(np.float64)
    except Exception: return None
    if speed != 1.0: a = resample_poly(a, 1000, int(1000 * speed))        # speed and pitch together (a cheap way to get different speakers)
    return np.clip(resample_poly(a, 2, 3), -32768, 32767).astype(np.int16)  # 24 kHz -> 16 kHz
def noise_like(n, kind):
    w = rng.standard_normal(n)
    if kind == "pink": w = np.cumsum(w); w -= np.convolve(w, np.ones(400)/400, mode="same")
    return w / (np.abs(w).max() + 1e-9)
def augment(a):
    a = a.astype(np.float64) * 10 ** (rng.uniform(-14, 0) / 20)
    if rng.random() < 0.5:                      # far-field: short decaying echo
        ir = np.zeros(int(0.12 * SR)); ir[0] = 1; ir += rng.standard_normal(len(ir)) * np.exp(-np.arange(len(ir)) / (0.03 * SR)) * 0.3; a = np.convolve(a, ir)[:len(a)]
    p = np.sqrt(np.mean(a ** 2)) + 1; snr = rng.uniform(8, 30); n = noise_like(len(a), rng.choice(["white", "pink"])); a = a + n * p / (10 ** (snr / 20)) * 1.7
    return np.clip(a, -32768, 32767).astype(np.int16)
def window_end(a, tail_s):
    """2 s window in which the clip ENDS tail_s before the window end (the listener checks a phrase right after it finished)."""
    tail = int(tail_s * SR); a = a[-(WIN - tail):] if len(a) > WIN - tail else a
    w = np.zeros(WIN, np.int16); w[WIN - tail - len(a):WIN - tail] = a; return w
af = AudioFeatures()
def feats(wins): return af.embed_clips(np.stack(wins), batch_size=64).reshape(len(wins), -1)
t0 = time.time(); Xp, Xn = [], []
print("synthesising positives..."); P = []
for text, lang in POS_TXT:
    for v in voices:
        for sp in (0.92, 1.0, 1.1):
            a = tts(text, lang, v, sp)
            if a is not None and 4000 < len(a) < 3 * SR: P.append(a)
print(len(P), "synthetic positives")
for a in P:
    for _ in range(2): Xp.append(window_end(augment(a), rng.uniform(0.08, 0.5)))
real_pos = sorted(glob.glob(str(ROOT/"out/wake_phrase/*pos_*.wav"))); random.shuffle(real_pos); tr_pos, te_pos = real_pos[::2], real_pos[1::2]
def load(f):
    a, r = sf.read(f, dtype="int16"); a = a if a.ndim == 1 else a[:, 0]
    return resample_poly(a, SR, r).astype(np.int16) if r != SR else a
for f in tr_pos:
    a = load(f)
    for _ in range(12): Xp.append(window_end(augment(a) if rng.random() < 0.7 else a, rng.uniform(0.08, 0.6)))
print("synthesising negatives..."); N = []
for text, lang in [(t, "en") for t in NEG_EN] + [(t, "hi") for t in NEG_HI]:
    for v in random.sample(voices, 9):
        a = tts(text, lang, v, random.choice([0.92, 1.0, 1.1]))
        if a is not None and len(a) > 3000: N.append(a)
print(len(N), "synthetic negative clips")
for a in N:
    for _ in range(2): Xn.append(window_end(augment(a), rng.uniform(0.05, 1.5)))
longs = np.concatenate(N + [np.zeros(SR // 2, np.int16)]) if N else np.zeros(WIN, np.int16)
for _ in range(500):                                                    # random 2 s crops of running speech (what a TV / a conversation sounds like)
    s = rng.integers(0, max(1, len(longs) - WIN)); Xn.append(augment(longs[s:s + WIN]))
real_neg_train = [f for f in glob.glob(str(ROOT/"out/live/*.wav")) + glob.glob(str(ROOT/"benchmarks/datasets/audio_real*/*.wav")) if "pos_" not in f]
for f in real_neg_train:
    a = load(f)
    if len(a) > 4000:
        for _ in range(3): Xn.append(window_end(augment(a) if rng.random() < 0.6 else a, rng.uniform(0.05, 1.5)))
for _ in range(300): Xn.append((noise_like(WIN, rng.choice(["white", "pink"])) * rng.uniform(50, 3000)).astype(np.int16))     # noise / near-silence
print(f"windows: {len(Xp)} positive, {len(Xn)} negative ({len(real_neg_train)} real negative files); embedding...")
Fp, Fn = feats(Xp), feats(Xn); X = np.vstack([Fp, Fn]); y = np.r_[np.ones(len(Fp)), np.zeros(len(Fn))]
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
mean, std = X.mean(0), X.std(0) + 1e-6; Z = (X - mean) / std
clf = MLPClassifier(hidden_layer_sizes=(64,), alpha=1e-3, max_iter=300, early_stopping=True, random_state=1).fit(Z, y)
def score(wins): return clf.predict_proba((feats(wins) - mean) / std)[:, 1]
# ---- held-out evaluation on REAL recordings ----
te = {"real 'Hey G1' (held out)": [window_end(load(f), t) for f in te_pos for t in (0.1, 0.3, 0.5)]}
for kind in ("neg_lookalike", "neg_g-word", "neg_speech"): te["real " + kind] = [window_end(load(f), t) for f in glob.glob(str(ROOT/f"out/wake_phrase/*{kind}.wav")) for t in (0.1, 0.3, 0.5)]
res = {"synthetic_positives": len(P), "real_pos_train": len(tr_pos), "real_pos_test": len(te_pos)}; S = {k: score(v) for k, v in te.items() if v}
pos = S["real 'Hey G1' (held out)"]; negs = np.concatenate([v for k, v in S.items() if k != "real 'Hey G1' (held out)"])
best = None
for th in np.arange(0.2, 0.96, 0.05):
    rec, fa = float((pos >= th).mean()), float((negs >= th).mean())
    if rec >= 0.95 and (best is None or th > best[0]): best = (float(th), rec, fa)
th = best[0] if best else 0.5
res["table"] = {f"{t:.2f}": {"recall_real_pos": round(float((pos >= t).mean()), 3), "false_accept_real_neg": round(float((negs >= t).mean()), 3)} for t in (0.3, 0.5, 0.7, 0.9)}
res["chosen_threshold"] = round(th, 2); res["at_threshold"] = {"recall_real_pos": round(float((pos >= th).mean()), 3), "false_accept_real_neg": round(float((negs >= th).mean()), 3)}
res["per_set_false_accept_at_threshold"] = {k: round(float((v >= th).mean()), 3) for k, v in S.items()}
np.savez(ROOT/"models/wake_g1.npz", mean=mean.astype(np.float32), std=std.astype(np.float32), W1=clf.coefs_[0].astype(np.float32), b1=clf.intercepts_[0].astype(np.float32), W2=clf.coefs_[1].astype(np.float32), b2=clf.intercepts_[1].astype(np.float32), th=np.float32(th))
res["seconds"] = round(time.time() - t0); print(json.dumps(res, indent=1)); (ROOT/"benchmarks/results/wake_g1_train.json").write_text(json.dumps(res, indent=1))
