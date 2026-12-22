"""Rules layer: exact answers for what the small local AI gets wrong (maths, time/date, name, greetings, jokes, robot commands), in English and Hindi.
answer(text) -> (sentences, command or None) or None. None = no rule matched: ask the AI as before.
Commands only come from common/commands.yaml (the whitelist). Anything else the person asks the robot to do (move, turn) is refused and logged, as the SOP demands.
Rules are deliberately narrow: a sentence has to look clearly like the rule, otherwise it falls through to the AI."""
import datetime as _dt, random, re, unicodedata
from pathlib import Path

def _norm(s):
    s = unicodedata.normalize("NFD", s.lower()).replace("\u093c", "")        # drop nukta
    s = unicodedata.normalize("NFC", s).replace("ँ", "ं").replace("ः", "")   # chandrabindu -> anusvara
    s = "".join(" " if unicodedata.category(c)[0] in "PS" and c not in "." else c for c in s)   # keep Devanagari vowel marks, keep the decimal point
    return re.sub(r"\s+", " ", s.replace(" . ", " ")).strip(" .")

LANG = {"mode": "auto", "last": "en"}   # mode: "auto" follows the person; "hi"/"en" = locked by voice ("speak Hindi"); last = language of the previous turn
def _is_hi(text):
    if LANG["mode"] != "auto": return LANG["mode"] == "hi"
    return any("ऀ" <= c <= "ॿ" for c in text)

# ---- numbers -----------------------------------------------------------------------------------
_EN_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_EN_TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}
_HI = ("शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस "
       "इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
       "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर "
       "इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे "
       "इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे सौ").split()
assert len(_HI) == 101
_HI_ALIAS = {"छे": 6, "छः": 6, "छ": 6, "छै": 6, "पाँच": 5, "नो": 9, "ग्यारा": 11, "बारा": 12, "तेरा": 13, "सौ": 100}
_NUM_HI = {_norm(w): i for i, w in enumerate(_HI)}; _NUM_HI.update({_norm(k): v for k, v in _HI_ALIAS.items()})
_NUM_EN = {w: i for i, w in enumerate(_EN_ONES)}; _NUM_EN.update({w: k for k, w in _EN_TENS.items()}); _NUM_EN.update({"hundred": 100, "to": 2, "too": 2, "for": 4, "won": 1, "tree": 3})

def _en_words(n):
    if n < 0: return "minus " + _en_words(-n)
    if n < 20: return _EN_ONES[n]
    if n < 100: return _EN_TENS[n//10*10] + ("-" + _EN_ONES[n % 10] if n % 10 else "")
    if n < 1000: return _EN_ONES[n//100] + " hundred" + (" and " + _en_words(n % 100) if n % 100 else "")
    return str(n)
def _hi_words(n):
    return ("ऋण " + _hi_words(-n)) if n < 0 else (_HI[n] if n <= 100 else str(n))
def _say_num(n, lang):
    if isinstance(n, float):
        if n == int(n): n = int(n)
        else: return (f"{n:.2f}".rstrip("0"))
    return _hi_words(n) if lang == "hi" else _en_words(n)

def _tokens_numbers(toks):
    """[(index, value)] for number tokens (digits, English words, Hindi words); 'twenty one' is joined."""
    out, i = [], 0
    while i < len(toks):
        t = toks[i]; v = None
        if re.fullmatch(r"\d+(\.\d+)?", t): v = float(t) if "." in t else int(t)
        elif t in _NUM_HI: v = _NUM_HI[t]
        elif t in _NUM_EN: v = _NUM_EN[t]
        if v is not None and isinstance(v, int) and v in _EN_TENS and i+1 < len(toks) and toks[i+1] in _NUM_EN and 0 < _NUM_EN[toks[i+1]] < 10 and t in _NUM_EN:
            v += _NUM_EN[toks[i+1]]; out.append((i, v)); i += 2; continue
        if v is not None: out.append((i, v))
        i += 1
    return out

_OPS = {"+": ["plus", "add", "added", "जोड़", "जोड", "जोड़ो", "जोडो", "जोड़ना", "जोड़ेंगे", "जोड़ें", "जोड़कर", "प्लस", "जमा", "जोड़ा", "जोड़ेगे", "जोडेंगे", "जोडेगे"],
        "-": ["minus", "subtract", "less", "घटा", "घटाओ", "घटाइए", "घटाने", "घटाएं", "घटाएँ", "घटाया", "माइनस", "ऋण", "घटाना"],
        "*": ["times", "multiplied", "multiply", "गुणा", "गुना", "गुणन", "टाइम्स", "गुणाकार"],
        "/": ["divided", "divide", "over", "भाग", "भागा", "भाजित"]}
_OP_OF = {_norm(w): op for op, ws in _OPS.items() for w in ws}
_SYM = {"+": "+", "-": "-", "x": "*", "×": "*", "*": "*", "/": "/", "÷": "/"}
_OPWORD = {"en": {"+": "plus", "-": "minus", "*": "times", "/": "divided by"}, "hi": {"+": "जोड़", "-": "घटा", "*": "गुणा", "/": "भाग"}}

def _maths(text):
    hi = _is_hi(text); t = text.lower()
    t = re.sub(r"(?<=\d)\s*([+\-x×*/÷])\s*(?=\d)", lambda m: " " + {"+": "plus", "-": "minus", "x": "times", "×": "times", "*": "times", "/": "divided", "÷": "divided"}[m.group(1)] + " ", t)   # "2+2" -> "2 plus 2"
    t = _norm(t)
    _op = "गुणा|गुना|जमा|जोड़|जोड|प्लस|घटा|माइनस|भाग"      # 22 Dec: 'सात' (7) is often heard as 'साथ' ('with'); next to a maths word it can only mean seven
    t = re.sub(rf"(^|\s)साथ(\s+)({_op})", r"\1सात\2\3", t); t = re.sub(rf"({_op})(\s+)साथ(?=\s|$)", r"\1\2सात", t)
    toks = t.split(); nums = _tokens_numbers(toks)
    if len(nums) < 2: return None
    op = None; op_i = None
    for i, tk in enumerate(toks):
        if tk in _OP_OF: op, op_i = _OP_OF[tk], i; break
        if tk in _SYM and any(j < i for j, _ in nums) and any(j > i for j, _ in nums): op, op_i = _SYM[tk], i; break
    if op is None and re.search(r"(और|and)\b.*(कितने|कितना|how much|how many|what is|what's|equals)|(what is|what's|क्या है|कितने होते)", t) and not re.search(r"\b(are|is) (the|a)\b", t):
        if "और" in toks or "and" in toks: op = "+"                  # "पांच और छे कितने होते हैं"
    if op is None: return None
    if len(toks) > 14: return None                                   # a long sentence is not a sum
    (i1, a), (i2, b) = nums[0], nums[1]
    if op == "-" and re.search(r"\bsubtract\b.*\bfrom\b", t): a, b = b, a       # "subtract 3 from 10" -> 10 - 3; Hindi "10 में से 3 घटाओ" is already in order
    if op == "/" and b == 0: return (["I can't divide by zero."] if not hi else ["शून्य से भाग नहीं दिया जा सकता।"], None)
    r = {"+": a+b, "-": a-b, "*": a*b, "/": a/b}[op]
    if isinstance(r, float) and r == int(r): r = int(r)
    lang = "hi" if hi else "en"; x, y, z = _say_num(a, lang), _say_num(b, lang), _say_num(r, lang)
    if lang == "hi":
        return ([f"{x} {_OPWORD['hi'][op]} {y} बराबर {z} होता है।" if op in "+*" else f"{x} {_OPWORD['hi'][op]} {y} बराबर {z} होता है।"], None)
    return ([f"{x.capitalize()} {_OPWORD['en'][op]} {y} is {z}."], None)

# ---- time and date -----------------------------------------------------------------------------
_DAYS_EN = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
_DAYS_HI = "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split()
_MON_EN = "January February March April May June July August September October November December".split()
_MON_HI = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()
def _time_date(text, now=None):
    t = _norm(text); hi = _is_hi(text); now = now or _dt.datetime.now()
    ask_time = re.search(r"\bwhat('?s| is) the time\b|\bwhat time\b|\bcurrent time\b|\btell me the time\b|\bwhat time is it\b|कितने बजे|समय क्या|टाइम क्या|क्या समय|क्या टाइम|समय बताओ|टाइम बताओ", t)
    ask_date = re.search(r"\bwhat('?s| is)( the)? (today'?s? )?(date|day)\b|\bwhich day\b|\bwhat day\b|\btoday'? ?s date\b|\b(the |today'? ?s )?date today\b|\bwhat is the date\b|आज कौन सा दिन|आज क्या दिन|आज की तारीख|आज कौनसा दिन|आज कौन सी तारीख|आज क्या तारीख|तारीख क्या", t)
    if ask_date:
        d = now.weekday()
        return ([f"आज {_DAYS_HI[d]} है, {_say_num(now.day, 'hi')} {_MON_HI[now.month-1]} {now.year}।"] if hi else [f"Today is {_DAYS_EN[d]}, {now.day} {_MON_EN[now.month-1]} {now.year}."], None)
    if ask_time:
        h, m = now.hour, now.minute; h12 = h % 12 or 12
        if hi: return ([f"अभी {_HI[h12]} बजे हैं।" if m == 0 else f"अभी {_HI[h12]} बजकर {_HI[m]} मिनट हुए हैं।"], None)
        return ([f"It is {h12}:{m:02d} {'AM' if h < 12 else 'PM'} right now."], None)
    return None

# ---- small talk --------------------------------------------------------------------------------
_JOKES_EN = ["Why did the robot go on a diet? Because it had too many bytes.", "Why was the computer cold? It left its Windows open.",
             "What do you call a robot that always takes the longest way? R two detour.", "Why do robots never panic? They have nerves of steel."]
_JOKES_HI = ["रोबोट ने डॉक्टर से कहा, मुझे बहुत भूख लगी है। डॉक्टर ने पूछा, कितनी? रोबोट बोला, पूरे एक गीगाबाइट!", "टीचर ने पूछा, बताओ पानी को अंग्रेज़ी में क्या कहते हैं? बच्चे ने कहा, पानी का नाम वॉटर है, पर मेरा नाम चिंटू है!",
             "एक आदमी ने दुकानदार से पूछा, भैया, क्या यह घड़ी सही समय बताती है? दुकानदार बोला, जी हाँ, दिन में दो बार बिल्कुल सही!"]
def _language(text):
    t = _norm(text)
    if re.search(r"\b(speak|talk|reply|answer|respond|say it)\b.*\bhindi\b|\bin hindi\b|\bhindi (please|mein|me)\b|हिंदी में|हिन्दी में|हिंदी बोलो|हिंदी बोल|स्पीक हिंदी|स्पीक हिन्दी|हिंदी बोलना", t):
        LANG["mode"] = "hi"; return (["ठीक है, अब मैं हिंदी में बात करूँगा।"], None)
    if re.search(r"\b(speak|talk|reply|answer|respond)\b.*\benglish\b|\bin english\b|अंग्रेज़ी में|अंग्रेजी में|इंग्लिश में|अंग्रेजी बोलो|इंग्लिश बोलो|स्पीक इंग्लिश|स्पीक अंग्रेजी|इंग्लिश में बोलना", t):
        LANG["mode"] = "en"; return (["Okay, I will speak English."], None)
    if re.search(r"\b(auto|automatic|any language|both languages|my language|follow my language)\b|अपने आप|दोनों भाषा|ऑटो|अटो|ऑटोमैटिक|अटोमाटिक|अटोमैटिक|ऑटोमेटिक", t):
        LANG["mode"] = "auto"; return (["Okay, I will follow the language you speak." if not _is_hi(text) else "ठीक है, आप जिस भाषा में बोलेंगे मैं उसी में जवाब दूँगा।"], None)
    return None

def _smalltalk(text):
    t = _norm(text); hi = _is_hi(text)
    def R(en, hin): return ([hin] if hi else [en], None)
    if re.search(r"\b(your name|who are you|what are you|what should i call you)\b|तुम्हारा नाम|आपका नाम|तुम कौन|आप कौन|तेरा नाम", t):
        return R("My name is G1. I am a helper robot.", "मेरा नाम जी वन है। मैं एक सहायक रोबोट हूँ।")
    if re.search(r"\bhow are you\b|\bhow do you do\b|तुम कैसे हो|आप कैसे हैं|कैसे हो(?![ऀ-ॿ])|कैसी हो(?![ऀ-ॿ])|कैसे हैं(?![ऀ-ॿ])", t):
        return R("I am doing well, thank you. How can I help you?", "मैं ठीक हूँ, धन्यवाद। मैं आपकी क्या मदद कर सकता हूँ?")
    if re.fullmatch(r"(hello|hi|hey|good (morning|afternoon|evening)|नमस्ते|नमस्कार|हेलो|हैलो|हाय)( g1| जी वन)?", t):
        return R("Hello! How can I help you?", "नमस्ते! मैं आपकी क्या मदद कर सकता हूँ?")
    if re.search(r"\bthank(s| you)\b|धन्यवाद|शुक्रिया|थैंक", t) and len(t.split()) <= 5:
        return R("You are welcome.", "आपका स्वागत है।")
    if re.search(r"\b(tell me |say |tell )?(a |an )?(short |small |funny )?joke\b|चुटकुला|जोक", t):
        return ([random.choice(_JOKES_HI)] if hi else [random.choice(_JOKES_EN)], None)
    live = re.search(r"\b(today|tomorrow|tonight|now|outside|right now|currently|going to|will it|is it|this (morning|afternoon|evening|week)|forecast|here|in [a-z]+)\b|आज|कल|अभी|बाहर|यहाँ|यहां", t)
    knowledge = re.search(r"\b(difference|different|climate|define|definition|meaning|mean|explain|why|how does|how do|how is|how are|what causes|cause|causes|types?|kinds?|seasons?|science|formed?|forms?|tell me about|what is|what are)\b|अंतर|फर्क|समझा|क्यों|कैसे (होती|होता|बनती|बनता)|क्या होता है|क्या होती है|परिभाषा|मतलब", t)
    explain = knowledge and not live   # 'explain how rain forms' or 'difference between weather and climate' is a science question, not a request for today's weather
    if not explain and re.search(r"\b(weather|temperature|forecast|rain|raining|rainy)\b|मौसम|तापमान|बारिश", t):
        return R("I have no internet, so I cannot check the live weather.", "मेरे पास इंटरनेट नहीं है, इसलिए मैं अभी का मौसम नहीं बता सकता।")
    return None


# ---- robot facts: things the small AI invents (maker, age, battery, building) -------------------
_FAQ = [  # (regex on normalised text, English answer, Hindi answer). Only things the robot truly knows; for the rest it says it does not know.
 (r"\b(who|which company|which team)\b.*\b(made|built|created|developed|designed|programmed)\b.*\byou\b|तुम्हें किसने|आपको किसने|तुझे किसने|किसने बनाया",
  "I was built by the G1 robot team.", "मुझे जी वन रोबोट टीम ने बनाया है।"),
 (r"\bwhat (can|do) you (do|know)\b|\bwhat are you (able|capable)\b|\bhow can you help\b|\bwhat are your (features|abilities|skills)\b|आप क्या क्या कर|आप क्या कर सकते|तुम क्या कर सकते|तुम क्या कर सकती|आप मेरी क्या मदद",
  "I can answer questions, tell the time and date, do simple maths, tell jokes, switch the light on and off, and nod my head.",
  "मैं सवालों के जवाब दे सकता हूँ, समय और तारीख बता सकता हूँ, आसान हिसाब कर सकता हूँ, चुटकुले सुना सकता हूँ, लाइट चालू और बंद कर सकता हूँ, और सिर हिला सकता हूँ।"),
 (r"\b(boy or (a )?girl|male or female|are you (a )?(boy|girl|man|woman|male|female)|your gender)\b|लड़का हो या लड़की|लड़का या लड़की|तुम लड़के|आप लड़के",
  "I am a robot, so I am neither a boy nor a girl.", "मैं एक रोबोट हूँ, इसलिए न लड़का हूँ न लड़की।"),
 (r"\bhow old are you\b|\byour age\b|\bwhen were you (born|made|built|created)\b|आपकी उम्र|तुम्हारी उम्र|आप कितने साल|तुम कितने साल",
  "I am a new robot, still being built and tested, so I do not have an age.", "मैं एक नया रोबोट हूँ, अभी बन और टेस्ट हो रहा हूँ, इसलिए मेरी कोई उम्र नहीं है।"),
 (r"\bwhere (are|do) you (from|live|come from)\b|\bwhere were you (made|built)\b|आप कहाँ से|आप कहां से|तुम कहाँ से|तुम कहां से|आप कहाँ रहते|आप कहां रहते",
  "I am a G1 robot, built by the G1 team.", "मैं जी वन रोबोट हूँ, जी वन टीम ने मुझे बनाया है।"),
 (r"\b(battery|charge|charging|power level)\b.*\b(level|left|percent|status|remaining|how much)\b|\bhow much (battery|charge)\b|बैटरी|चार्ज",
  "I cannot read my battery level yet.", "मैं अभी अपनी बैटरी का स्तर नहीं पढ़ सकता।"),
 (r"\b(are you|do you) .*\b(connected|online|internet|wifi|wi fi)\b|\bdo you have (internet|wifi)\b|इंटरनेट से|इंटरनेट है|वाईफाई|वाई फाई",
  "I can work without internet. Live things like the weather or news need internet, which I do not use in offline mode.", "मैं बिना इंटरनेट के भी काम कर सकता हूँ। मौसम या खबर जैसी लाइव चीज़ों के लिए इंटरनेट चाहिए।"),
 (r"\b(washroom|restroom|toilet|bathroom|lift|elevator|exit|reception|cafeteria|canteen|parking|stairs|office|room)\b.*\b(where|which way|how (do i|to) get)\b|\bwhere('?s| is| are)\b.*\b(washroom|restroom|toilet|bathroom|lift|elevator|exit|reception|cafeteria|canteen|parking|stairs)\b|शौचालय|वॉशरूम|टॉयलेट|बाथरूम|लिफ्ट कहाँ|रिसेप्शन कहाँ|कैंटीन कहाँ",
  "I do not know this building's layout yet. Please ask the staff for directions.", "मुझे अभी इस इमारत का नक्शा नहीं पता। कृपया स्टाफ से रास्ता पूछ लीजिए।"),
 (r"\b(dance|sing|walk to me|come to me|follow me|come here|bring me|pick up|carry|fetch)\b|नाचो|डांस|गाना गाओ|गाओ|मेरे पास आओ|मेरे साथ चलो|उठाओ|लेकर आओ",
  "I cannot do that yet. Right now I can talk, tell the time, switch the light on and off, and nod.", "मैं अभी यह नहीं कर सकता। अभी मैं बात कर सकता हूँ, समय बता सकता हूँ, लाइट चालू बंद कर सकता हूँ और सिर हिला सकता हूँ।"),
 (r"\b(do you have|can you (feel|have)) (feelings|emotions)\b|\bare you (alive|human|real|happy|sad)\b|क्या आपको भावनाएं|क्या तुम्हारे अंदर भावनाएं|आप इंसान हैं|तुम इंसान हो",
  "I am a robot, so I do not have feelings, but I am happy to help you.", "मैं एक रोबोट हूँ, मेरे अंदर भावनाएं नहीं हैं, लेकिन मुझे आपकी मदद करके अच्छा लगता है।"),
 (r"\bare you a robot\b|क्या आप रोबोट|क्या तुम रोबोट",
  "Yes, I am a robot. My name is G1.", "जी हाँ, मैं एक रोबोट हूँ। मेरा नाम जी वन है।"),
 (r"^(can|could) you help( me)?( please)?$|^help( me)?$|क्या आप मेरी मदद कर|मेरी मदद करो|मदद चाहिए",
  "Yes, of course. What do you need?", "जी हाँ, ज़रूर। आपको क्या चाहिए?"),
 (r"^(good ?bye|bye|bye bye|see you|see you later|take care)( g1)?$|अलविदा|फिर मिलेंगे|बाय",
  "Goodbye! Have a nice day.", "अलविदा! आपका दिन शुभ हो।"),
 (r"\b(tell me about|what is|who is) (this|your|the) (company|organisation|organization|office|place)\b|इस कंपनी के बारे में|कंपनी के बारे में",
  "I do not have information about the company yet. Please ask the staff.", "मेरे पास अभी कंपनी की जानकारी नहीं है। कृपया स्टाफ से पूछ लीजिए।"),
 (r"\b(current|present|latest|new|now)\b.*\b(president|prime minister|chief minister|ceo|governor|champion|winner)\b|\bwho is the (president|prime minister|chief minister|ceo)\b|(वर्तमान|मौजूदा|अभी|आज).*(राष्ट्रपति|प्रधानमंत्री|मुख्यमंत्री)|(राष्ट्रपति|प्रधान\s?मंत्?री|मुख्य\s?मंत्?री) कौन (है|हैं)(?![ऀ-ॿ])",
  "I cannot check who holds an office right now, and my knowledge may be out of date, so I would rather not guess.", "मैं अभी यह जाँच नहीं सकता कि इस पद पर कौन है, और मेरी जानकारी पुरानी हो सकती है, इसलिए मैं अंदाज़ा नहीं लगाऊँगा।"),
]
def _faq(text):
    t = _norm(text); hi = _is_hi(text)
    for rx, en, hin in _FAQ:
        if re.search(rx, t): return ([hin] if hi else [en], None)
    return None

# ---- robot commands (whitelist from common/commands.yaml) ---------------------------------------
def _whitelist():
    try: return set(re.findall(r"^\s{2}(\w+):", (Path(__file__).parent/"common/commands.yaml").read_text(), re.M))
    except Exception: return {"led_on", "led_off", "servo_nod", "say_status"}
REJECTED = []      # refused commands, for the log (SOP: anything not on the whitelist is logged and rejected)
def _command(text):
    t = _norm(text); hi = _is_hi(text); wl = _whitelist()
    def R(cmd, en, hin):
        if cmd not in wl: return None
        return ([hin] if hi else [en], {"cmd": cmd, "args": {}, "approved": True})
    toks = set(t.split())
    light = re.search(r"\b(light|lights|led|lamp|bulb)\b|लाइट|लाईट|बत्ती|बल्ब|लैंप|एलईडी", t)
    on = bool(toks & {"on", "start", "चालू", "ऑन", "आन", "अन", "जला", "जलाओ", "जलाइए", "जलादो", "खोलो", "चला", "चलाओ"}) or re.search(r"turn on|switch on", t)
    off = bool(toks & {"off", "बंद", "बन", "ऑफ", "आफ", "बुझा", "बुझाओ", "बुझादो"}) or re.search(r"turn off|switch off", t)
    if light and (on or off) and not (on and off): return R("led_on" if on else "led_off", "Okay, the light is on." if on else "Okay, the light is off.", "ठीक है, लाइट चालू कर दी।" if on else "ठीक है, लाइट बंद कर दी।")
    short = len(t.split()) <= 3      # 21 Dec: 'बत्ती जलाओ' misheard as 'इत्ती जलाओ' got an irrelevant answer: the verb alone, in a very short sentence, is enough
    if not light and short and re.search(r"जला ?(ओ|दो|इए|ना)", t): return R("led_on", "Okay, the light is on.", "ठीक है, लाइट चालू कर दी।")
    if not light and short and re.search(r"बुझा ?(ओ|दो|इए|ना)", t): return R("led_off", "Okay, the light is off.", "ठीक है, लाइट बंद कर दी।")
    if re.search(r"\b(nod|nod your head)\b|सिर हिला|सर हिला", t) or (short and re.search(r"(^|\s)[सश]\S{0,3} हिला ?(ओ|दो|इए|ना)", t)):   # 22 Dec: 'सिर हिलाओ' heard as 'सेघ हिलाओ'; 'हाथ हिलाओ' (wave) does not match
        return R("servo_nod", "Okay, nodding.", "ठीक है, सिर हिला रहा हूँ।")
    if re.search(r"\b(status|how is the system|system check)\b|स्थिति|सिस्टम", t) and re.search(r"\b(say|tell|what|report|give)\b|बताओ|बता", t): return R("say_status", "All systems are working.", "सभी सिस्टम ठीक काम कर रहे हैं।")
    if (re.search(r"\b(move|go|walk|step|run|come|turn|rotate|spin)\b", t) and re.search(r"\b(forward|forwards|backward|backwards|back|left|right|ahead|steps?|around|straight)\b", t)) \
       or (re.search(r"बढो|जाओ|चलो|आओ|मुडो|मुड|घूमो|हटो|हट जाओ", t) and re.search(r"आगे|पीछे|कदम|बाएं|दाएं|सीधे|दाईं|बाईं", t)):
        REJECTED.append(text)
        return ([ "मैं अभी चल नहीं सकता। चलना मेरी मंज़ूर की गई कमांड सूची में नहीं है।"] if hi else ["I cannot move. Moving is not on my approved command list."], None)
    return None

def answer(text):
    """Returns (sentences, command|None), or None to let the AI answer."""
    if not text or not text.strip(): return None
    for rule in (_language, _command, _maths, _time_date, _smalltalk, _faq):
        try: r = rule(text)
        except Exception: r = None
        if r: return r
    return None

def would_answer(text):
    """True if a rule would answer this text. No side effects (language lock and refused-command log are restored), so the demo can ask before it starts the AI."""
    lang, rej = dict(LANG), list(REJECTED)
    try: return answer(text) is not None
    finally: LANG.clear(); LANG.update(lang); REJECTED[:] = rej

LAST_COMMAND = {"cmd": None}   # set by g1voice.ask/ask_stream when a rule produced a command (the brain/MQTT side picks it up)


def speakable(text, lang):
    """Makes a sentence easier for the voice: in Hindi, digits become Hindi number words and 'G1' becomes 'जी वन' (the Hindi voice read digits and Latin letters badly)."""
    if lang != "hi": return text
    text = re.sub(r"\bG\s?1\b", "जी वन", text, flags=re.I)
    def num(m):
        n = m.group(0)
        if len(n) <= 3 and int(n) <= 100: return _HI[int(n)]
        return " ".join(_HI[int(c)] for c in n)          # long numbers: digit by digit
    return re.sub(r"\d+", num, text)
