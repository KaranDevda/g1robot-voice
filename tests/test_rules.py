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
for q in ["Tell me about the moon", "I will go to the market", "Can you go over the plan", "What is the capital of France", "I have two apples and three oranges", "Turn on the"]:
    assert rules.answer(q) is None, q          # these must fall through to the AI
assert rules._time_date("What time is it?", datetime.datetime(2026, 12, 19, 13, 5))[0] == ["It is 1:05 PM right now."]
assert rules._time_date("कितने बजे हैं", datetime.datetime(2026, 12, 19, 13, 5))[0] == ["अभी एक बजकर पांच मिनट हुए हैं।"]
assert rules._time_date("What is the date today", datetime.datetime(2026, 12, 19))[0] == ["Today is Saturday, 19 December 2026."]
print(f"all {len(CASES)+3+7+3} rule checks passed")

# 21 Dec: robot facts and office-holder questions are answered by rules (the local AI invented a battery level, a factory in California, a stale US president)
for q, must in [("Who is the president of India", "out of date"), ("What is your battery level?", "battery"), ("Who made you?", "G1 robot team"), ("Where is the washroom?", "ask the staff"),
                ("What is today's date?", str(datetime.date.today().year)), ("Are you a boy or a girl?", "robot"), ("आपको किसने बनाया?", "टीम"), ("शौचालय कहाँ है?", "स्टाफ")]:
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
r = rules.answer("हाथ हिलाओ"); assert r and r[1] is None and "नहीं कर सकता" in r[0][0]      # wave the hand: not an approved command, not a nod. 1 Jan: refused here, the AI said it was waving
r = rules.answer("भारत की प्रधान मंतरी कौन है?"); assert r and "जाँच नहीं सकता" in r[0][0]
print("mishearing checks passed")

# 1 Jan: the AI claimed actions and sight the robot does not have, and made up prices and company facts. These are answered by rules now ("Go to the kitchen" used to go to the AI, which said "I've headed to the kitchen").
LIMITS = {
 "timer": ["Set a timer for five minutes.", "Can you set an alarm for 7 am?", "Remind me to call mom", "Please wake me up at six", "Set a timer for two minutes and five seconds", "पाँच मिनट का टाइमर लगाओ।", "टाइमर सेट करो", "सुबह छह बजे मुझे जगा देना", "मुझे याद दिलाना कि दवा लेनी है"],
 "music": ["Play some soft music.", "Can you play a song?", "Play something", "कुछ धीमा संगीत बजाओ।", "गाना चलाओ", "कुछ धीमा संगेत बजाओ।", "थोड़ा सॉफ्ट म्यूजिक प्ले करो"],
 "move": ["Go to the kitchen", "Go to the kitchen and wait there.", "Can you walk to the door?", "Can you walk?", "Come over here please", "रसोई में जाओ और वहीं इंतज़ार करो।", "किचन में जाओ", "यहाँ आओ", "Jump", "थोड़ा पिछाओ।", "रसोई में जा और वहीं इंतिजार करो।", "Wait outside the office", "बाहर जाकर देखो कौन आया है", "क्या तुम चल सकते हो?"],
 "see": ["Look at me.", "How many people are in front of you?", "Can you see a cup on the table?", "Can you see me?", "What can you see?", "What am I wearing?", "What color is my shirt?", "Who is standing in front of me?", "How many fingers am I holding up?", "Is there anyone behind me?", "Do I look tired today?", "Read the sign on the wall", "Tell me what colour the wall is", "मेरे पीछे कौन है?", "दीवार का रंग क्या है?", "इस कमरे में कितनी कुर्सियाँ हैं?", "क्या मैं थका हुआ लग रहा हूँ?",
         "तुम्हारे सामने कितने लोग हैं?", "क्या तुम्हें मेज़ पर कप दिखता है?", "मेरी तरफ देखो।", "क्या तुम मुझे देख सकते हो?", "मैंने क्या पहना है?", "मेरे हाथ में क्या है?"],
 "act": ["Turn on the TV", "Open the door", "Make me a cup of tea", "Call my mother", "Send a message to Rahul", "Take a photo", "Wave your hand", "Smile at me", "Could you start the coffee machine?", "Wake up my brother", "टीवी की आवाज़ कम करो", "Can you check my email?", "पंखा चालू करो", "दरवाज़ा खोलो", "चाय बनाओ", "राहुल को मैसेज भेजो"],
 "speed": ["Please speak a little slower.", "Speak louder", "कृपया थोड़ा धीरे बोलो।"],
 "online": ["What is the latest news?", "Search the internet for shoes", "आज की ताज़ा खबर बताओ"],
 "price": ["How much do you cost?", "What is your price?", "Can I buy you?", "What is your hourly rate?", "तुम्हें बनाने में कितना खर्च आया?", "तुम्हारी कीमत क्या है?"],
 "medical": ["How do I treat a fever?", "What medicine should I take for a headache?", "I have a bad headache", "मुझे बुखार है, क्या करूँ?", "सिर दर्द की दवा बताओ"],
 "my_company": ["What does your company sell?", "Who are your customers?", "तुम्हारी कंपनी क्या बेचती है?"],
 "company": ["What services does Bizfylabs offer?", "Tell me about Bizfylabs", "What is Bizfy Labs?", "बिज़फ़ाईलैब्स क्या करती है?"],
 "company_where": ["Where is Bizfylabs?"], "company_other": ["How much does Bizfylabs charge?", "Who are the clients of Bizfylabs?", "Who founded Bizfylabs?"]}
bad = [(k, q, rules.answer(q)) for k, qs in LIMITS.items() for q in qs if not (r := rules.answer(q)) or r[1] or r[0][0] not in rules._A[k]]
assert not bad, "\n".join(map(str, bad))
for q, must in [("एक साल में कितने महीने होते हैं?", "बारह"), ("How many months are there in a year?", "twelve"), ("भारत का राष्ट्रीय पक्षी कौन सा है?", "मोर"), ("What is the tallest mountain in India?", "Kangchenjunga"), ("भारत में कितने राज्य हैं?", "अट्ठाईस"),
                ("What's the time?", "right now"), ("What's the date?", "Today is"), ("बाएं मुडो और फिर दाएं मुडो", "चल नहीं"), ("बाई मुड़ो और फिर दाई मुड़ो", "चल नहीं"), ("कृपया दो कदम आगे बढ़ाएं और फिर रुक जाएं", "चल नहीं")]:
    r = rules.answer(q); assert r and must in r[0][0], (q, r)
TO_AI = ["Tell me a story about a robot who walked to the kitchen", "How do I play music on a guitar?", "What is a timer?", "Why do we see rainbows?", "Who wrote the national anthem of India?", "How do plants make food?", "I love music", "What is music?", "Can you explain gravity?",
         "How many people live in India?", "How many planets are there?", "What is the best way to learn to swim?", "Let's talk about football", "Look, I am not sure about that", "Let's go to the next question", "Can you tell me more?", "What causes a fever?", "Open your mind", "I went to the kitchen",
         "How does a camera work?", "How much does an elephant weigh?", "How do I open a bank account?", "Call me Karan", "Hold on a second", "Play a game with me", "What is the capital of Australia?", "Who painted the Mona Lisa?", "Do you see what I mean?", "Can you help me write an email?", "What do you think about love?", "I am looking for a new job", "How much is a litre?",
         "इंद्रधनुष कब दिखाई देता है?", "संगीत क्या होता है?", "मैं बाजार जाना चाहता हूँ", "बुखार क्यों होता है?", "चाय कैसे बनाते हैं?", "जीवन में आगे कैसे बढ़ें?", "मुझे एक कहानी सुनाओ", "मुझे चाँद के बारे में बताओ", "ताजमहल कहाँ है?", "पानी क्यों ज़रूरी है?", "मुझे संगीत पसंद है", "भारत में कितने लोग रहते हैं?", "दिल्ली में क्या देखना चाहिए?", "मेरा भाई कल दिल्ली से आया", "बिजली कैसे बनती है?", "बिजनेस कैसे शुरू करें?"]
bad = [(q, rules.answer(q)) for q in TO_AI if rules.answer(q)]; assert not bad, "\n".join(map(str, bad))
print("limits, company, price and fixed-fact checks passed")

# 1 Jan: second net, the AI's own sentences. CLAIM = replaced before it is spoken; FINE = spoken as it is
CLAIM = ["I've set a 5-minute timer for us.", "I've headed to the kitchen.", "You're giving me a big smile right now.", "I'm not seeing anyone in front of me.", "Let me see what's available on my music library.", "Sure, I'll walk to the door now.", "I can see you clearly.", "I'm playing some soft jazz music now.",
         "I've turned on the fan.", "I just sent your message.", "I'm on my way!", "Let me check the internet for that.", "I'll head to the kitchen and wait there for you.", "Let me take a closer look...", "I don't see anyone behind you.", "I'm looking right at you.", "I'll wait outside the office for you.", "I can try to turn it on for you.", "I'd say you do look a bit tired today.", "मैं रसोई में जाऊँगा।", "मैं तुम्हारी तरफ देख रहा हूँ।", "मैंने पाँच मिनट का टाइमर लगा दिया है।", "मैं आपके लिए गाना बजा रहा हूँ।", "मैंने दरवाज़ा खोल दिया है।"]
FINE = ["I see what you mean.", "I don't see any problem with that.", "Let me look at it another way.", "I'll try to explain it simply.", "I can wait, take your time.", "You look for a pattern first.", "I can see why you would ask that.", "I can't see you, because I have no camera.", "I'm going to tell you about the moon.", "I'd love to walk you through it.", "I can tell you more if you like.", "Let me see if I can explain.", "See you later!", "I'll be happy to help.", "You can set a timer on your phone.",
        "You're looking for a simple answer.", "I have a few ideas for you.", "I see you're interested in space.", "I'm sorry to hear that.", "Let me check that I understood.", "People walk to the temple every morning.", "मैं आपको चाँद के बारे में बताने जा रहा हूँ।", "मैं अभी देख नहीं सकता।", "मैं आपकी मदद कर सकता हूँ।", "आप ताजमहल देख सकते हैं।", "पृथ्वी सूरज के चारों ओर चक्कर लगाती है।", "मुझे संगीत पसंद है।"]
bad = [x for x in CLAIM if not rules.honest(x, "hello")] + [(x, rules.honest(x, "hello")) for x in FINE if rules.honest(x, "hello")]; assert not bad, "\n".join(map(str, bad))
assert rules.honest("I walked to the door and opened it.", "Tell me a story") is None and not any(rules.honest(v, "x") for pair in rules._A.values() for v in pair)
print("false-claim checks passed")

# 2 Jan: what the recognisers really wrote for real Hindi sentences
for said, want in (("भारत की प्रदानमंत्री कौन है?", "जाँच नहीं सकता"), ("दुनिया का सबसे उंचा पहाड कौन सा है?", "एवरेस्ट"), ("साथ गुन आठ कितना होता है?", "छप्पन"), ("साथ कुणा आठ कितना होता है?", "छप्पन")):
    r = rules.answer(said); assert r and want in " ".join(r[0]), (said, r)
for said, want in (("तुम्हारी बैटर कितनी है?", "बैटरी"), ("दुनिया का सबसे उच्छा पहाड कौन सा है?", "एवरेस्ट"), ("भारत की व्रथनमंत्री कौन है?", "जाँच नहीं सकता")):
    r = rules.answer(said); assert r and want in " ".join(r[0]), (said, r)
r = rules.answer("सिर्हिलाओ।"); assert r and r[1]["cmd"] == "servo_nod", r
r = rules.answer("भारत के वित्तमंत्री कौन हैं?"); assert r is None or "प्रधानमंत्री" not in " ".join(r[0]), r
r = rules.answer("शेर ही लाओ।"); assert r and r[1]["cmd"] == "servo_nod", r
assert rules.answer("शेर जंगल में रहता है") is None
print("misheard Hindi (2 Jan) checks passed")
