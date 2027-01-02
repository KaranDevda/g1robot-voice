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
        "*": ["times", "multiplied", "multiply", "गुणा", "गुना", "गुन", "गुणन", "टाइम्स", "गुणाकार"],
        "/": ["divided", "divide", "over", "भाग", "भागा", "भाजित"]}
_OP_OF = {_norm(w): op for op, ws in _OPS.items() for w in ws}
_SYM = {"+": "+", "-": "-", "x": "*", "×": "*", "*": "*", "/": "/", "÷": "/"}
_OPWORD = {"en": {"+": "plus", "-": "minus", "*": "times", "/": "divided by"}, "hi": {"+": "जोड़", "-": "घटा", "*": "गुणा", "/": "भाग"}}

def _maths(text):
    hi = _is_hi(text); t = text.lower()
    t = re.sub(r"(?<=\d)\s*([+\-x×*/÷])\s*(?=\d)", lambda m: " " + {"+": "plus", "-": "minus", "x": "times", "×": "times", "*": "times", "/": "divided", "÷": "divided"}[m.group(1)] + " ", t)   # "2+2" -> "2 plus 2"
    t = _norm(t)
    _op = "गुणा|गुना|गुन|जमा|जोड़|जोड|प्लस|घटा|माइनस|भाग"      # 22 Dec: 'सात' (7) is often heard as 'साथ' ('with'); next to a maths word it can only mean seven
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
    ask_time = re.search(r"\bwhat([' ]?s| is) the time\b|\bwhat time\b|\bcurrent time\b|\btell me the time\b|\bwhat time is it\b|कितने बजे|समय क्या|टाइम क्या|क्या समय|क्या टाइम|समय बताओ|टाइम बताओ", t)
    ask_date = re.search(r"\bwhat([' ]?s| is)( the)? (today'? ?s? )?(date|day)\b|\bwhich day\b|\bwhat day\b|\btoday'? ?s date\b|\b(the |today'? ?s )?date today\b|\bwhat is the date\b|आज कौन सा दिन|आज क्या दिन|आज की तारीख|आज कौनसा दिन|आज कौन सी तारीख|आज क्या तारीख|तारीख क्या", t)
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
 (r"\b(dance|sing|walk to me|come to me|follow me|come here|bring me|pick up|carry|fetch)\b|नाचो|डांस|गाना गाओ|(?<![ऀ-ॿ])गाओ|मेरे पास आओ|मेरे साथ चलो|उठाओ|लेकर आओ",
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

# ---- limits and fixed facts: what the small AI claimed or made up (1 Jan tests) ------------------
# It said "I've set a 5-minute timer", "I've headed to the kitchen", "You're giving me a big smile", "$30 a month". Keep these answers TRUE: when a part is connected (camera, timer, motors), change its line here and in g1voice.SYSTEM.
_A = {  # kind: (English, Hindi)
 "timer": ("I cannot set timers, alarms or reminders yet. Please use your phone for that.", "मैं अभी टाइमर, अलार्म या रिमाइंडर नहीं लगा सकता। इसके लिए कृपया अपना फ़ोन इस्तेमाल कीजिए।"),
 "music": ("I cannot play music or videos yet. I can tell you a joke if you like.", "मैं अभी संगीत या वीडियो नहीं चला सकता। आप चाहें तो मैं एक चुटकुला सुना सकता हूँ।"),
 "move": ("I cannot move or go anywhere yet. I can talk, switch the light on and off, and nod.", "मैं अभी चल नहीं सकता और कहीं जा नहीं सकता। मैं बात कर सकता हूँ, लाइट चालू बंद कर सकता हूँ और सिर हिला सकता हूँ।"),
 "see": ("I cannot see yet, because my camera is not connected.", "मैं अभी देख नहीं सकता, क्योंकि मेरा कैमरा जुड़ा हुआ नहीं है।"),
 "act": ("I cannot do that yet. Right now I can talk, switch the light on and off, and nod.", "मैं अभी यह नहीं कर सकता। अभी मैं बात कर सकता हूँ, लाइट चालू बंद कर सकता हूँ और सिर हिला सकता हूँ।"),
 "speed": ("I cannot change how fast or how loud I speak yet.", "मैं अभी अपनी आवाज़ की रफ़्तार या ऊँचाई नहीं बदल सकता।"),
 "online": ("I have no internet here, so I cannot look things up.", "मेरे पास यहाँ इंटरनेट नहीं है, इसलिए मैं कुछ खोज नहीं सकता।"),
 "price": ("I do not know my price. Please ask the team.", "मुझे अपनी कीमत नहीं पता। कृपया टीम से पूछ लीजिए।"),
 "medical": ("I am not a doctor, so I should not give medical advice. Please ask a doctor, and if it is serious, call the emergency number now.", "मैं डॉक्टर नहीं हूँ, इसलिए इलाज की सलाह नहीं दे सकता। कृपया डॉक्टर से पूछिए, और अगर हालत गंभीर है तो तुरंत आपातकालीन नंबर पर फ़ोन कीजिए।"),
 "my_company": ("I do not have information about the company yet. Please ask the staff.", "मेरे पास अभी कंपनी की जानकारी नहीं है। कृपया स्टाफ से पूछ लीजिए।"),
 "company": ("Bizfylabs is an AI engineering company. It builds AI automation, AI agents and custom AI systems for businesses.", "बिज़फ़ाईलैब्स एक ए आई इंजीनियरिंग कंपनी है। यह कारोबारों के लिए ए आई ऑटोमेशन, ए आई एजेंट और कस्टम ए आई सिस्टम बनाती है।"),
 "company_where": ("Bizfylabs has its main office in Dubai, and its engineering team is in Indore, India.", "बिज़फ़ाईलैब्स का मुख्य दफ़्तर दुबई में है, और इसकी इंजीनियरिंग टीम इंदौर में है।"),
 "company_other": ("I do not know that about Bizfylabs. Please ask the team.", "बिज़फ़ाईलैब्स के बारे में मुझे यह नहीं पता। कृपया टीम से पूछ लीजिए।"),
}
_ASK = r"^((hey|ok|okay|g1|hi|hello|please|now|then|and|so|just|kindly|robot|can you|could you|will you|would you|i want you to|i need you to|you can|you should|let s) )*"   # the polite start of a request
_LIMITS_EN = [  # (kind, pattern on normalised text); "I'm" is "i m" and "what's" is "what s" here
 ("timer", _ASK + r"(set|start|put|make|create|add|cancel|stop|give me) .*\b(timer|alarm|reminder|countdown)\b|" + _ASK + r"(remind me|wake me( up)?) (to|about|in|at|when|tomorrow|after|on)\b|\btimer for\b"),
 ("music", _ASK + r"(play|put on|start|stream|pause) .*\b(music|songs?|playlist|radio|videos?|movie|film|tune|album|jazz|youtube|spotify)\b|\bplay (me )?something\b"),
 ("speed", _ASK + r"(speak|talk|say it|say that|go) .*\b(slower|slowly|faster|quicker|louder|quieter|softer|loudly|softly)\b|" + _ASK + r"(turn|increase|raise|lower|reduce|change) .*\b(volume|voice)\b"),
 ("move", _ASK + r"(go|walk|run|move|come|head|drive|get)( back| over| straight| closer| outside| inside| up| down| out)* (to|into|in|towards?|near|outside|inside|upstairs|downstairs|closer|away|out of|there|here)\b(?!.*\b(sleep|bed|next|previous|point|questions?|topics?|beginning|start|end|story|subject|details?|conclusion|part)\b)"),
 ("move", r"^(hey |g1 )*(can|could|do|are) you (able to )?(walk|move|run|drive|climb|jump|fly|swim)( (around|fast|slowly|now|yet|please|anywhere|with me|by yourself|(to|into|towards?|up|down) .*|your \w+))*$|" + _ASK + r"wait (outside|inside|there|by|near|at|in the|in my)\b|" + _ASK + r"(sit down|stand up|jump|turn around|lie down|stand (here|there|next|behind|by)\b.*)$"),
 ("see", _ASK + r"(look|stare|watch|glance) (at|over|behind|around|here|there|up|down|outside|me|this|that)\b(?! (it this way|the bigger|the big picture|numbers|history))"),
 ("see", r"\b(can|could|do|did|are) you (still |even |really |actually )?(see|seeing|watch|watching|looking|recogni[sz]e) (me|us|my|him|her|them|this|that|it|a|an|the|any|anyone|anybody|anything|someone|people|who|what is|what s|what i m|what i am|how many|at)\b(?! (point|problem|difference|reason|movies?|films?|news|future))|^(hey |g1 |so )*can you see$|\bwhat (can|do|are) you (see|seeing|looking)\b"),
 ("see", r"\bhow many \w+( \w+)? (are|do you see|can you see|am i|is)\b.*\b(in front of|around you|near you|behind you|here|in this room|in the room|on (the|this) table|holding|showing)\b"),
 ("see", r"\bwhat (am i|are we|is he|is she) (wearing|holding|doing|showing|pointing)\b|\bwhat colou?r (is|are) (my|this|that|his|her|the wall)\b|^(hey |g1 |so )*how do i look( today| now)?$|\bam i (smiling|wearing|standing|sitting|holding)\b|\b(who|what)( is| s| are) (here|this person|that person|(standing |sitting )?(in front of|next to|behind|beside|near) (you|me)|in my hand|on (the|this) table|in (the|this) room)\b"),
 ("see", r"\b(is|are) there (a |an |any )?(one |people |person |someone |somebody |anyone |anybody |anything |something )(standing |sitting )?(here|behind|in front|near|next to|beside|around|in (this|the) room)\b|\bdo i look\b|" + _ASK + r"(read|describe|tell me|count) .*\b(sign|label|paper|screen|board|page|photo|picture|wall|room|people here|shirt|dress)\b|\bwhat colou?r (is|are)? ?(the|this|that|my) (wall|shirt|door|chair|table|room|car|bag|pen)\b|\b(recogni[sz]e|remember) my face\b"),
 ("act", _ASK + r"(smile|wink|blink|dim the|brighten the|wake up (my|the|him|her|them)|vacuum|sweep|mop|(start|run) the (\w+ )?(machine|fan|car|engine|tv|ac|washing machine|dishwasher))\b|" + _ASK + r"(check|read|open) (my|the) .*\b(email|emails|mail|messages?|calendar|phone)\b"),
 ("my_company", r"\b(your|this) (company|organi[sz]ation)\b|\byour business\b|\byour (customers?|clients?|boss|owner|investors?)\b"),
 ("act", _ASK + r"(turn|switch) (on|off) (the |my |your |a )?(?!(the|my|your|a|light|lights|led|lamp|bulb)\b)\w+"),
 ("act", _ASK + r"(open|close|shut|lock|unlock|clean|wash|cook|wave|clap|push|pull|lift|throw|hug|grab|hold|touch|shake|water) (the|my|your|this|that|me|a|an|hands?|at|to)\b(?! (mind|heart|idea|topic|conversation|thought|question))"),
 ("act", _ASK + r"(make|get|give|bring|buy|order|book) (me |us )?(a |an |some |the )?(cup of |glass of |bottle of |hot |cold )*(tea|coffee|water|food|pizza|lunch|dinner|breakfast|snacks?|taxi|cab|uber|ticket|tickets|table|hotel|flight|room|hug|high five)\b"),
 ("act", _ASK + r"((call|phone|ring|text|email|message) (my|the|him|her|them|mom|mum|dad|a|an|\w+ (on|for me))|send .*\b(message|email|mail|text|sms|whatsapp)|take .*\b(photo|picture|selfie|video)|record (me|this|a|my)|save (this|my))\b"),
 ("online", _ASK + r"(search|look up|look it up|google|browse|check)\b.*\b(online|internet|web|google|news|score|stock|price)\b|\b(latest|today s|current) (news|score|stock price|headlines)\b"),
 ("price", r"\bhow much (do|does|are|is|would) (you|this robot|the robot|it) (cost|to buy|to rent|worth|sell)\b|\bhow much (are|is) (you|this robot|the robot)$|\b(what( is| s)|tell me) (your|this robot s|the robot s) (hourly |monthly |daily )?(price|cost|rate|fee|charges?)\b|\b(can|could) i (buy|rent|hire) (you|this robot)\b|\bare you (for sale|expensive|free to use)\b"),
]
_SYMPTOM = r"(fever|headache|pain|cough|cold|flu|infection|injury|wound|burn|diabetes|blood pressure|stomach ache|vomiting|diarrh\w+|rash|allergy|asthma|depression|covid|dengue|malaria|cancer)"
_LIMITS_EN.append(("medical", rf"\b(treat|cure|heal|medicines?|tablets?|pills?|dose|dosage|antibiotics?|remed(y|ies)|get rid of|should i (take|do)|what to (take|do))\b.*\b{_SYMPTOM}s?\b|\b{_SYMPTOM}s?\b.*\b(medicines?|tablets?|pills?|treatment|should i (take|do)|what (do|can) i (take|do))\b|\b(i have|i ve got|i am having|i m having|i feel|my \w+ has|he has|she has) (a |an |got |some )*((high|bad|severe|strong|chest|back|stomach|really) )*(fever|headache|chest pain|pain|stomach ache)\b|\bhow (much|many) (paracetamol|ibuprofen|aspirin|insulin|medicine)\b"))
_HI_HOW = r"कैसे|कैसा|क्यों|कब|कहानी|कविता"      # 'how/why/when ...' or a story request is a question for the AI, not an order
_LIMITS_HI = [  # the voice-to-text spells these words in several ways, so the patterns take the variants
 ("timer", r"(टाइमर|टाईमर|अलार्म|रिमाइंडर|रिमाइन्डर)(?!.*(क्या (है|होता)))|याद दिला ?(ना|ओ|दो|देना|इए|दीजिए)|(?=.*(बजे|मिनट|घंटे|सुबह|कल)).*मुझे .*(जगा|उठा) ?(ना|ओ|दो|देना)"),
 ("music", r"(संगीत|संगेत|संगित|म्यूजिक|गाना|गाने|रेडियो|वीडियो|विडियो|फिल्म|भजन).*(बजा|चला|चालू|लगा|प्ले|सुना) ?(ओ|ना|दो|इए|एं|कर|करो|दीजिए|$)"),
 ("act", r"(टीवी|टी वी|रेडियो|मोबाइल).*(आवाज|वॉल्यूम)"),
 ("move", r"(जाकर|जाके) (देखो|देखिए|देख लो|लाओ|बैठो|रुको)"),
 ("speed", r"(धीरे|धीमे|धीमा|तेज|जोर से|स्लो|जल्दी|ऊंचा).*(बोल|बात कर|बोलो|बोलिए)|(आवाज|वॉल्यूम).*(कम|ज्यादा|तेज|बढा|घटा|धीमी)"),
 ("move", r"(में|तक|पास|बाहर|अंदर|ऊपर|नीचे|वहां|वहीं|यहां|इधर|उधर|की तरफ|की ओर|किचन|रसोई|कमरे|दरवाजे).*(?<!सो )(?<!रुक )(?<!चुप )(?<!हो )(जाओ|जाइए|जाइये|चलो|चलिए|आओ|आइए|आ जाओ|भागो|दौडो)(?![ऀ-ॿ])"),
 ("move", r"(आगे|पीछे|कदम|बा[एईयंए]\S*|दा[एईयं]\S*|लेफ्ट|राइट|सीधे|गोल).*(बढो|बढा|बढिए|बढाए|बढाइए|मुडो|मुडिए|मुड|मुडे|मोडो|घूमो|घूम|हटो|खिसको|आओ|जाओ|चलो|चलिए)(?![ऀ-ॿ]*(कर|ना ))|(क्या )?(तुम|आप) (चल|दौड|भाग|उड|कूद|हिल) (सकते|सकती|पाते)|पिछाओ|(रसोई|किचन|कमरे|दरवाजे) (में|तक|पे|पर) जा (और|$)|^(खडे हो जाओ|बैठ जाओ|कूदो|दौडो|घूमो|भागो)$"),
 ("see", r"(मेरी|इस|उस|मेरे|इसकी|इधर|यहां|उधर|वहां|सामने).*देख(ो|िए|ना|ें|िये)(?![ऀ-ॿ])|(तुम|आप|तुम्हें|आपको|तुम्हे).*(देख (सकते|सकती|रहे|रही|पा)|दिख(ता|ती|ते|ाई| रहा| रही| रहे))|(मेज|मेज़|टेबल|सामने|कमरे|यहां|मेरे हाथ).*(दिख(ता|ती|ते|ाई| रहा| रही| रहे))"),
 ("see", r"(सामने|आसपास|आस पास|कमरे में|यहां|पीछे) कितन[ेीा]|कितने (लोग|आदमी|बच्चे|इंसान).*(सामने|यहां|कमरे में|आसपास)|(सामने|यहां|मेरे साथ|कमरे में) कौन (है|हैं|खडा|बैठा)|(मेरे हाथ में|मेज पर|टेबल पर) क्या|मैंने क्या पहना|मेर[ीेा] (शर्ट|कपडे|कपडों|कमीज).*(रंग|कलर)|मैं कैसा (लग|दिख)|मैं कैसी (लग|दिख)"),
 ("act", r"(पंखा|पंखे|फैन|टीवी|टी वी|एसी|ए सी|दरवाजा|दरवाजे|खिडकी|गेट|हीटर|मोबाइल|फोन).*(चालू|चला ?(ओ|दो)|बंद|ऑन|ऑफ|खोल|लगाओ|मिलाओ|कर दो)|(हाथ|हाथों|पैर).*(हिला|मिला|उठा|ऊपर)(ओ| दो|इए|एं)|(चाय|कॉफी|काफी|खाना|पानी|टैक्सी|टिकट|पिज्जा).*(बना|ला|मंगा|मंगवा|बुक|ऑर्डर|दे) ?(ओ|दो|इए|कर|करो)(?![ऀ-ॿ])|(मैसेज|संदेश|ईमेल|मेल|एसएमएस).*(भेज|कर दो|करो)|(फोटो|तस्वीर|सेल्फी).*(खींच|ले लो|लो$|निकाल)|(फोन|कॉल) (करो|लगाओ|कर दो|मिलाओ)|ताली बजा"),
 ("online", r"(ताजा|आज की|आज के|लेटेस्ट).*(खबर|खबरें|समाचार|न्यूज|स्कोर)|(गूगल|इंटरनेट|ऑनलाइन).*(खोज|ढूंढ|देख|सर्च)"),
 ("price", r"(तुम्हारी|आपकी|तुम्हारा|आपका|रोबोट की|रोबोट का) (कीमत|दाम|प्राइस|रेट)|(तुम|आप) कितने (के|का|रुपए|रुपये|में)|(तुम्हें|आपको) खरीद"),
 ("price", r"(तुम्हें|आपको|तुम्हारे|आपके|तुम्हे) .*(खर्च|खर्चा|कीमत|पैसे) "),
 ("my_company", r"(तुम्हारी|आपकी|इस) कंपनी|(तुम्हारे|आपके) (ग्राहक|मालिक|बॉस)|(तुम्हारा|आपका) (मालिक|बॉस)"),
 ("see", r"(मेरे|मेरी|मेरा) (पीछे|सामने|बगल|पास) (कौन|क्या|कितने)|(मेरा|मेरी) (चेहरा|शक्ल).*(पहचान|देख|याद)|मैं .*(लग|दिख) (रहा|रही) (हूं|हूँ)|(दीवार|कमीज|शर्ट|दरवाजे|कुर्सी|कमरे) का (रंग|कलर)"),
 ("timer", r"(मिनट|घंटे|सेकंड) (बाद|में) .*(बता|जगा|उठा|बोल) ?(ना|ओ|दो|देना)(?![ऀ-ॿ])"),
 ("medical", r"(बुखार|सिरदर्द|सिर दर्द|सर दर्द|दर्द|खांसी|जुकाम|उल्टी|दस्त|डायबिटीज|शुगर|चोट|मलेरिया|डेंगू|कैंसर|बीपी).*(दवा|दवाई|गोली|इलाज|ठीक कैसे|कैसे ठीक|क्या करूं|क्या करना|क्या लूं|क्या खाऊं|उपचार)|(दवा|दवाई|गोली|इलाज).*(बुखार|दर्द|खांसी|जुकाम)|(मुझे|मेरे|मेरी|मेरा).*(बुखार|दर्द|उल्टी) (है|हैं|हो|हुआ|आ)"),
]
_BIZFY = r"\bbi[sz]+ ?(i ?)?(f|ph)\w* ?(labs?|laps?|lapse)?\b|\bbusy ?fy\b|\bbusy labs?\b|बि[जस]\S{0,3} ?[फव]\S* ?(लैब्?स?|लेब्?स?)?"
def _company(t):
    if re.search(r"\b(where|located|location|offices?|based|address|headquarters?)\b|कहां|ऑफिस|दफ्तर|पता", t): return "company_where"
    if re.search(r"\b(who|when|how much|how many|price|prices|cost|costs|charge|salary|clients?|customers?|revenue|founded|owner|ceo|founder|employees|phone|number|email|jobs?|hiring|projects?|support|payment|refund|guarantee)\b|किसने|कौन|कब|कितन|कीमत|दाम|मालिक|ग्राहक|क्लाइंट|नंबर|नौकरी", t) and not re.search(r"\bwho (is|are) biz\w*( labs?)?$|कौन सी (सेवा|सर्विस)", t): return "company_other"
    return "company"
_FACTS = [  # simple fixed facts the small AI got wrong; only things that do not change
 (r"\b(how many|number of) months\b.*\byear\b|(साल|वर्ष) में कितने (महीने|मास|माह)|कितने (महीने|माह) .*(साल|वर्ष) में", "There are twelve months in a year.", "एक साल में बारह महीने होते हैं।"),
 (r"\bhow many days\b.*\bweek\b|(सप्ताह|हफ्ते|हफ्ता) में कितने दिन", "There are seven days in a week.", "एक सप्ताह में सात दिन होते हैं।"),
 (r"\bhow many days\b.*\byear\b|(साल|वर्ष) में कितने दिन", "There are 365 days in a year, and 366 in a leap year.", "एक साल में तीन सौ पैंसठ दिन होते हैं, और लीप वर्ष में तीन सौ छियासठ।"),
 (r"\bhow many weeks\b.*\byear\b|(साल|वर्ष) में कितने (सप्ताह|हफ्ते)", "There are about fifty-two weeks in a year.", "एक साल में लगभग बावन सप्ताह होते हैं।"),
 (r"\bhow many hours\b.*\bday\b|दिन में कितने घंटे", "There are twenty-four hours in a day.", "एक दिन में चौबीस घंटे होते हैं।"),
 (r"\bhow many minutes\b.*\bhour\b|घंटे में कितने मिनट", "There are sixty minutes in an hour.", "एक घंटे में साठ मिनट होते हैं।"),
 (r"\bnational bird\b.*\bindia\b|\bindia\b.*\bnational bird\b|(भारत|हमारा|हमारे|देश).*राष्ट्रीय पक्षी", "The national bird of India is the peacock.", "भारत का राष्ट्रीय पक्षी मोर है।"),
 (r"\bnational animal\b.*\bindia\b|\bindia\b.*\bnational animal\b|(भारत|हमारा|हमारे|देश).*राष्ट्रीय (पशु|जानवर)", "The national animal of India is the tiger.", "भारत का राष्ट्रीय पशु बाघ है।"),
 (r"\bnational flower\b.*\bindia\b|\bindia\b.*\bnational flower\b|(भारत|हमारा|हमारे|देश).*राष्ट्रीय (फूल|पुष्प)", "The national flower of India is the lotus.", "भारत का राष्ट्रीय फूल कमल है।"),
 (r"\b(tallest|highest) (mountain|peak)\b.*\bindia\b|भारत.*(सबसे (ऊंचा|ऊंची|बडा)).*(पहाड|पर्वत|चोटी)", "The highest mountain in India is Kangchenjunga.", "भारत का सबसे ऊँचा पर्वत कंचनजंगा है।"),
 (r"\b(tallest|highest) (mountain|peak)\b.*\b(world|earth)\b|(दुनिया|विश्व).*(सबसे (ऊंचा|ऊंची|बडा)).*(पहाड|पर्वत|चोटी)", "The highest mountain in the world is Mount Everest.", "दुनिया का सबसे ऊँचा पर्वत माउंट एवरेस्ट है।"),
 (r"\bhow many states\b.*\bindia\b|भारत में कितने राज्य", "India has twenty-eight states and eight union territories.", "भारत में अट्ठाईस राज्य और आठ केंद्र शासित प्रदेश हैं।"),
]
def _limits(text):
    t = _norm(text); hi = _is_hi(text); hit = None
    if re.search(_BIZFY, t): hit = _A[_company(t)]
    if not hit:
        for rx, en, hin in _FACTS:
            if re.search(rx, t): hit = (en, hin); break
    if not hit:
        pats = [] if re.search(_HI_HOW, t) else _LIMITS_HI
        if re.search(_HI_HOW, t): pats = [p for p in _LIMITS_HI if p[0] in ("medical", "price") or (p[0] == "see" and re.search(r"मैं कैस", t))]
        for kind, rx in _LIMITS_EN + pats:
            if re.search(rx, t): hit = _A[kind]; REJECTED.append(text) if kind in ("move", "act") else None; break
    return ([hit[1] if hi else hit[0]], None) if hit else None

# Second net: the AI's own sentences, checked before they are spoken. A claim of an action or of sight is replaced by the true answer, because the robot never does these things through the AI.
_I = r"\bi( m| am| ve| have| ll| will| d)?( just| already| now| going to| about to| currently| also| happily| gladly)* "
_CLAIMS_EN = [
 ("timer", _I + r"(set|setting|start|started|starting|put) .*\b(timer|alarm|reminder|countdown)\b|\b(timer|alarm|reminder) (is|has been|s) (now )?(set|started|running)\b|" + _I + r"(remind|wake) you\b"),
 ("music", _I + r"(play|playing|played|put on|queue|queued|start|started) .*\b(music|song|songs|track|tune|playlist|melody)\b|\bmy (music|song) (library|collection)\b|\b(here s|enjoy) (some|a|the) .*\b(music|song|tune)\b"),
 ("move", _I + r"(walk|walking|walked|head|headed|heading|moved|moving|run|running|step|stepping|stepped|turned|turning) (over |back |right |straight |slowly )*(to|towards?|into|forward|back|left|right|around|outside|inside|closer)\b(?! (a|the|our|another|next) (topic|point|question|subject|story))|" + _I + r"(go|going|went|gone|come|coming|be right|wait|waiting|be waiting|arrived|am) (over |back |right )*(to|in|into|at|there in) (the|your|my) (kitchen|door|room|hall|hallway|office|table|window|garden|bedroom|living room|other room)\b|" + _I + r"(be right there|come over|be right back|on my way|wait (outside|inside|there|by the|at the|in the))\b|\bi m on my way\b"),
 ("see", r"\bi( m| am)?( just| now| also| still)? (can |could )?(only )?(not )?(see|seeing|looking( right| straight)? at|look at|watching|notice|noticing) (you|your|a|an|any|anyone|anybody|one|two|three|four|five|several|some|someone|\d+|the (cup|table|person|people|room|door))\b(?! (later|soon|again|tomorrow|next|point|lot of|re (interested|curious|asking|thinking|trying|looking for)|are (interested|curious|asking|thinking|trying)))|\byou( re| are) (giving me|smiling|wearing|standing|sitting|holding|looking (great|good|lovely|happy|tired|nice))\b|\bi (can )?see (that )?you( re| are) (wearing|holding|smiling|standing|sitting)\b|\blet me (take|have) a (closer |quick |good )?look\b|\bi (can only|don t|do not) see (you|anyone|anybody|any (people|person|one|cup|object)|the (light|room|people|person))\b|\b(you do look|you look|d say you( re| are| look| do look)) (a bit |a little |very |really |so |quite )*(tired|happy|sad|great|good|lovely|nice|young|old)\b|\bthe (sign|label|wall) (on .* )?(says|reads|is)\b|\bfrom (here|where i m standing)\b.*\b(see|view)\b"),
 ("act", r"\bi( ve| have)( just| already| now| gone ahead and)* (sent|called|emailed|texted|booked|ordered|opened|closed|locked|unlocked|turned (on|off|up|down)|switched (on|off)|cleaned|cooked|recorded|saved|waved)\b|\bi (just )?(sent|called|emailed|texted|booked|ordered) (the|your|you|a|an|my|it|them|him|her)\b(?! (by|g1))|\bi( m| am)( just| now)? (waving|opening|closing|calling|sending|booking|ordering|turning (on|off)|switching (on|off)|recording)\b|\bi( ll| will)( just| now)? (send|call|book|order|open|close|turn (on|off)|switch (on|off)|wave) (the|your|you|a|an|my|it|them|him|her)\b(?! (by|g1|karan|friend))|\bi( ll| will| can)( just| now)? try to (turn|switch|wake|rouse|open|close|call|send|start|play|move|walk|go|find the|dim|adjust the|reach)\b"),
 ("online", r"\bi( ve| have)?( just)? (checked|searched|looked it up|looked that up|googled)\b.*\b(online|internet|web|news)\b|\blet me (check|search|look)\b.*\b(online|internet|web|library|news|weather)\b"),
]
_CLAIMS_HI = [
 ("timer", r"(टाइमर|अलार्म|रिमाइंडर).*(लगा|सेट|शुरू|चालू).*(दिया|दूंगा|रहा|देता|दूँगा|गया)|मैं .*याद दिला ?(दूंगा|ऊंगा)"),
 ("music", r"(संगीत|गाना|गाने|म्यूजिक|धुन).*(बजाता|बजाऊंगा|बजा रहा|चला रहा|चलाता|लगाता|बजा दिया|बजा दूंगा|चला दिया|बज रहा) ?(हूं|है|$)?"),
 ("move", r"मैं .*(में|तक|पास|बाहर|अंदर|आगे|पीछे|बाएं|दाएं|बाईं|दाईं|वहां|वहीं|रसोई|किचन|कदम|तरफ).*(जाऊंगा|जाता हूं|जा रहा हूं|चला गया|पहुंच गया|आ रहा हूं|आता हूं|आ गया|चलता हूं|चल रहा हूं|बढ रहा हूं|बढता हूं|बढूंगा|मुड रहा हूं|मुडता हूं|मुड गया|मुडूंगा)"),
 ("see", r"(मैं|मुझे).*(देख रहा हूं|देख सकता हूं|देख पा रहा|दिख रहा|दिख रही|दिख रहे|दिखाई दे रह|नजर आ रह)|(आप|तुम) .*(मुस्कुरा रहे|पहने हुए|खडे हैं|बैठे हैं)"),
 ("act", r"मैंने .*(भेज दिया|खोल दिया|बंद कर दिया|चालू कर दिया|बुक कर|ऑर्डर कर|फोन कर दिया|कॉल कर)|मैं .*(हाथ हिला रहा|भेज रहा|खोल रहा|फोन कर रहा|बुक कर)"),
]
def honest(sentence, question=""):
    """The true answer to say INSTEAD of this AI sentence, if the sentence claims an action or sight the robot does not have; else None. Stories and poems are left alone ('I walked to the door' is fine there)."""
    q, t = _norm(question), _norm(sentence)
    if re.search(r"\b(story|stories|poem|pretend|imagine|role ?play|dialogue|joke|riddle|write|how (do|can|should|would) (i|you|we) say|translate)\b|कहानी|कविता|शायरी|अनुवाद|कल्पना", q): return None
    hi = any("ऀ" <= c <= "ॿ" for c in t)
    if hi and re.search(r"नहीं|नही |ने जा रहा|बता(ने|ता|ऊंगा)|समझा", t): return None
    for kind, rx in (_CLAIMS_HI if hi else _CLAIMS_EN):
        if re.search(rx, t): return _A[kind][1 if hi else 0]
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

_HEARD = [(r"प्र[दध]ान ?मं(?:त्री|तरी)", "प्रधानमंत्री"), (r"(?<![ऀ-ॿ])[उऊ](?:[ँं]?चा|च्छा|च्चा)(?![ऀ-ॿ])", "ऊँचा"), (r"(?<![ऀ-ॿ])कुणा(?![ऀ-ॿ])", "गुणा"), (r"^\s*(?:शेर|सेर|सर) ही ?लाओ", "सिर हिलाओ"), (r"सिर् ?हिलाओ", "सिर हिलाओ"), (r"(भारत (?:के|की|का) )(?!प्रधान|मुख्य|राष्ट्र|वित्त|गृह|रक्षा|विदेश)[प्रव][ऀ-ॿ]{2,8}मंत्री", r"\1प्रधानमंत्री"), (r"बैटर(?![ऀ-ॿ])", "बैटरी")]
def _heard(text):
    """Hindi words Whisper keeps spelling wrong (real recordings, 22 Dec and 2 Jan), put right before the rules look at them."""
    text = unicodedata.normalize("NFC", text)
    for rx, good in _HEARD: text = re.sub(rx, good, text)
    return text

def answer(text):
    """Returns (sentences, command|None), or None to let the AI answer."""
    if not text or not text.strip(): return None
    text = _heard(text)
    for rule in (_language, _command, _maths, _time_date, _smalltalk, _limits, _faq):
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
