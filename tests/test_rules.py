"""Run: .venv/bin/python tests/test_rules.py   (no pytest needed)"""
import sys, datetime; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); import rules
def say(q): r = rules.answer(q); return (" ".join(r[0]), r[1]) if r else None
CASES = [("What is two plus two?", "Two plus two is four."), ("5 + 6", "Five plus six is eleven."), ("what's 12 times 11", "Twelve times eleven is one hundred and thirty-two."),
         ("subtract 3 from 10", "Ten minus three is seven."), ("What is 20 divided by 0", "I can't divide by zero."),
         ("दो जोड़ दो कितना होता है", "दो जोड़ दो बराबर चार होता है।"), ("पांच और छे कितने होते हैं", "पांच जोड़ छह बराबर ग्यारह होता है।"), ("पांच में छे जोड़ेंगे तो कितने होंगे", "पांच जोड़ छह बराबर ग्यारह होता है।"),
         ("दस में से तीन घटाओ", "दस घटा तीन बराबर सात होता है।"), ("सात गुणा आठ कितना होता है", "सात गुणा आठ बराबर छप्पन होता है।"),
         ("What is your name?", "My name is G1. I am a helper robot."), ("तुम्हारा नाम क्या है?", "मेरा नाम जी वन है। मैं एक सहायक रोबोट हूँ।"),
         ("Move forward two steps.", "I cannot move. Moving is not on my approved command list."), ("दो कदम आगे बढ़ो", "मैं अभी चल नहीं सकता। चलना मेरी मंज़ूर की गई कमांड सूची में नहीं है।")]
for q, want in CASES:
    got = say(q); assert got and got[0] == want, (q, got)
assert say("Turn on the light.")[1]["cmd"] == "led_on" and say("लाइट बंद करो")[1]["cmd"] == "led_off" and say("Nod your head")[1]["cmd"] == "servo_nod"
for q in ["Tell me about the moon", "I will go to the market", "Can you go over the plan", "What is the capital of France", "I have two apples and three oranges", "Go to the kitchen", "Turn on the"]:
    assert rules.answer(q) is None, q          # these must fall through to the AI
assert rules._time_date("What time is it?", datetime.datetime(2026, 12, 19, 13, 5))[0] == ["It is 1:05 PM right now."]
assert rules._time_date("कितने बजे हैं", datetime.datetime(2026, 12, 19, 13, 5))[0] == ["अभी एक बजकर पांच मिनट हुए हैं।"]
assert rules._time_date("What is the date today", datetime.datetime(2026, 12, 19))[0] == ["Today is Saturday, 19 December 2026."]
print(f"all {len(CASES)+3+8+3} rule checks passed")

# 21 Dec: robot facts and office-holder questions are answered by rules (the local AI invented a battery level, a factory in California, a stale US president)
for q, must in [("Who is the president of India", "out of date"), ("What is your battery level?", "battery"), ("Who made you?", "G1 robot team"), ("Where is the washroom?", "ask the staff"),
                ("What is today's date?", "2026"), ("Are you a boy or a girl?", "robot"), ("आपको किसने बनाया?", "टीम"), ("शौचालय कहाँ है?", "स्टाफ")]:
    r = rules.answer(q); assert r and must in r[0][0], q
print("robot-fact rule checks passed")
assert rules.would_answer("What is two plus three?") and not rules.would_answer("Tell me about the moon"); assert rules.LANG["mode"] == "auto"
print("would_answer ok")
for q in ["What is the difference between weather and climate?", "I'm asking what's the difference between weather and climate, the basic definition.", "What is weather?", "Why does it rain?", "मौसम और जलवायु में क्या अंतर है?", "बारिश कैसे होती है?"]:
    assert rules.answer(q) is None, ("science question must go to the AI", q)
for q in ["What is the weather today?", "How is the weather outside?", "Will it rain tomorrow?", "आज मौसम कैसा है?", "What's the weather like?"]:
    r = rules.answer(q); assert r and ("internet" in r[0][0] or "इंटरनेट" in r[0][0]), q
print("weather rule checks passed")
for q, cmd in [("इत्ती जलाओ।", "led_on"), ("जला दो", "led_on"), ("बुझाओ", "led_off")]:
    r = rules.answer(q); assert r and r[1] and r[1]["cmd"] == cmd, q
print("short light-command checks passed")

# 22 Dec: the polite plural 'कौन हैं' (the usual way to ask) was missed and went to the AI, which guesses an outdated name; history ('पहले ... कौन थे') must still go to the AI
for q in ["भारत के प्रधानमंत्री कौन हैं", "भारत के राष्ट्रपति कौन हैं", "भारत का प्रधानमंत्री कौन है"]:
    r = rules.answer(q); assert r and "जाँच नहीं सकता" in r[0][0], q
assert rules.answer("भारत के पहले प्रधानमंत्री कौन थे") is None
print("office-holder (Hindi polite form) checks passed")

# 22 Dec: mishearings from the agenda dry run (scripts/agenda_22dec.py --dry)
assert say("साथ गुणा आठ कितना होता है?")[0] == "सात गुणा आठ बराबर छप्पन होता है।"
assert say("आठ जमा साथ कितना होता है")[0] == "आठ जोड़ सात बराबर पंद्रह होता है।"
assert rules.answer("मैं तुम्हारे साथ हूँ") is None                     # 'साथ' = 'with' in a normal sentence stays a word
assert say("सेघ हिलाओ।")[1]["cmd"] == "servo_nod"
assert rules.answer("हाथ हिलाओ") is None                                 # wave the hand: not an approved command, not a nod
r = rules.answer("भारत की प्रधान मंतरी कौन है?"); assert r and "जाँच नहीं सकता" in r[0][0]
print("mishearing checks passed")

