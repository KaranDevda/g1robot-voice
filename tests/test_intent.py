"""Sleep / stop / off words in English, Hindi and Hinglish (and that normal sentences are NOT taken as sleep). Run: .venv/bin/python tests/test_intent.py"""
import importlib.util, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("demo05", ROOT/"demos/05_offline_assistant.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sleep = ["Sleep.", "Stop.", "go to sleep", "Goodbye", "that's all", "never mind", "रुको", "सो जाओ।", "सो जा", "सो जाइए", "अलविदा", "बस करो।", "बस हो गया", "चुप रहो", "रुक जाइए", "गुड नाइट", "बाय बाय", "स्लीप", "ruko", "so jao", "good night", "ठीक है बस", "बस इतना ही।"]
off = ["turn off", "shut down", "power off", "बंद कर दो", "शट डाउन", "टर्न ऑफ"]
chat = ["Turn off the light", "What time is it?", "Tell me about the moon", "लाइट बंद करो", "मुझे चाँद के बारे में बताओ", "Stop the music and tell me a story about a dragon in a big forest",
        "आज मौसम कैसा है", "सोना कितने का है", "what is two plus three"]
bad = 0
for t in sleep: r = m.intent(t); bad += r != "sleep"; print(("PASS" if r == "sleep" else "FAIL"), "sleep:", t, "->", r)
for t in off: r = m.intent(t); bad += r != "off"; print(("PASS" if r == "off" else "FAIL"), "off:", t, "->", r)
for t in chat: r = m.intent(t); bad += r != "chat"; print(("PASS" if r == "chat" else "FAIL"), "chat:", t, "->", r)
for t, want in [("Stop.", True), ("Wait.", True), ("रुको", True), ("रुकिए ज़रा", True), ("What is two plus three", False), ("Tell me about the moon", False)]:
    r = m.interrupt_only(t); bad += r != want; print(("PASS" if r == want else "FAIL"), "interrupt_only:", t, "->", r)
print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(1 if bad else 0)
