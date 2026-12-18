"""Predefined Kemon Achen messages for patients and families, in Bengali, Banglish and English.

One template per message; the same business logic sends it in the reader's language. Drug names, doses, phone
numbers, readings, facility names and 999 are passed in unchanged (English digits), so translation never alters a
clinical or financial detail. AI-written texts (the weekly summary, village doctor replies) are not translated here.

NOT YET REVIEWED: the Bengali wording of clinical, consent and emergency messages must be checked by a doctor and a
native reviewer before real use.
"""

from sqlalchemy.orm import Session

from app import config
from app.db.models import LangPref

LANGS = ("bn", "banglish", "en")
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def ascii_digits(text: str) -> str:
    """'৩' -> '3', '১৬৫/১০০' -> '165/100'. Used before matching commands, never on text sent to the AI."""
    return text.translate(BN_DIGITS)


def lang_of(s: Session, phone: str) -> str:
    pref = s.get(LangPref, phone)
    lang = pref.lang if pref else config.SMS_DEFAULT_LANG
    return lang if lang != "bn" or config.UNICODE_SMS else "banglish"  # the carrier cannot deliver Bengali yet


def set_lang(s: Session, phone: str, lang: str) -> None:
    s.merge(LangPref(phone=phone, lang=lang))


def say(s: Session, phone: str, key: str, **kw) -> str:
    return text(lang_of(s, phone), key, **kw)


def text(lang: str, key: str, **kw) -> str:
    t = T[key]
    return t.get(lang, t["banglish"]).format(**kw)


# Words a patient may send to pick a language.
LANG_WORDS = {"BANGLA": "bn", "BANGLA LIKHA": "bn", "বাংলা": "bn", "BANGLISH": "banglish", "ENGLISH": "en", "ইংরেজি": "en"}

T: dict[str, dict[str, str]] = {
    "reminder": {
        "bn": "আশ্বাস: কেমন আছেন? ওষুধ খাওয়ার সময় হয়েছে: {dose}। ৩ খেয়েছি, ১ ভালো আছি, ২ ভালো লাগছে না",
        "banglish": "Kemon achen? Oshudh: {dose}. 1 bhalo 2 kharap 3 kheyechi",
        "en": "Ashwas: How are you? Time for your medicine: {dose}. 3 taken, 1 fine, 2 unwell",
    },
    "taken": {
        "bn": "ধন্যবাদ। ওষুধ খাওয়ার তথ্য সংরক্ষণ করা হয়েছে।",
        "banglish": "Dhonnobad! Oshudh kheyechen, note korlam.",
        "en": "Thank you. Your dose is recorded.",
    },
    "already_taken": {
        "bn": "এই ডোজ আগেই নোট করা আছে।",
        "banglish": "Ei dose age-i note kora ache.",
        "en": "This dose is already recorded.",
    },
    "fine": {
        "bn": "শুনে ভালো লাগল। ভালো থাকুন।",
        "banglish": "Shune bhalo laglo. Bhalo thakun.",
        "en": "Glad to hear it. Take care.",
    },
    "danger": {
        "bn": "এখনই হাসপাতালে যান: {facility}। অ্যাম্বুলেন্স 999। পরিবারকে জানানো হয়েছে।",
        "banglish": "Ekhoni hospital e jan: {facility}. Ambulance 999. Poribar ke janano holo.",
        "en": "Go to hospital now: {facility}. Ambulance 999. Your family has been told.",
    },
    "unwell_told": {
        "bn": "ধন্যবাদ। আপনার পরিবার ও গ্রামের ডাক্তারকে জানানো হয়েছে। বেশি খারাপ লাগলে 999।",
        "banglish": "Dhonnobad. Apnar poribar o gramer daktar ke janano holo. Beshi kharap lagle 999.",
        "en": "Thank you. Your family and village doctor have been told. If it gets worse, call 999.",
    },
    "consent_ok": {
        "bn": "ধন্যবাদ {name}। কেমন আছেন চালু হলো। ওষুধের সময় SMS আসবে, উত্তর দিন: ৩ খেয়েছি, ১ ভালো, ২ খারাপ।",
        "banglish": "Dhonnobad {name}. Kemon Achen chalu. Oshudher somoy SMS asbe, uttor din: 1 bhalo 2 kharap 3 kheyechi.",
        "en": "Thank you {name}. Kemon Achen has started. You will get an SMS at medicine time; reply 3 taken, 1 fine, 2 unwell.",
    },
    "consent_bad": {
        "bn": "আশ্বাস: কোডটি মেলেনি। আবার কোডটি পাঠান।",
        "banglish": "Ashwas: code mileni. Abar code ta reply korun.",
        "en": "Ashwas: that code did not match. Please send the code again.",
    },
    "family_welcome": {
        "bn": "আশ্বাস কেমন আছেন: {name} এর ওষুধ মনে করানো শুরু হলো। ওষুধ না খেলে বা খারাপ লাগলে আপনাকে SMS করব। সপ্তাহে একবার সারাংশ পাঠাব।",
        "banglish": "Ashwas Kemon Achen: {name} er oshudh mone korano shuru holo. Oshudh na khele ba kharap lagle apnake SMS korbo. Soptahe ekbar summary pathabo.",
        "en": "Ashwas Kemon Achen: medicine reminders for {name} have started. We will text you if a dose is missed or they feel unwell, and send a weekly summary.",
    },
    "family_missed": {
        "bn": "কেমন আছেন: {name} পরপর ২ বার ওষুধের SMS এর উত্তর দেননি। একবার ফোন করুন।",
        "banglish": "Kemon Achen: {name} porpor 2 bar oshudher SMS er uttor denni. Ekbar phone korun.",
        "en": "Kemon Achen: {name} has not answered 2 medicine reminders in a row. Please give them a call.",
    },
    "family_red": {
        "bn": "আশ্বাস জরুরি: {name} জানিয়েছেন {what}। এখনই হাসপাতালে নিন: {facility}। অ্যাম্বুলেন্স 999।",
        "banglish": "Ashwas RED: {name} jananen {what}. Ekhoni hospital e nin: {facility}. Ambulance 999.",
        "en": "Ashwas urgent: {name} reports {what}. Take them to hospital now: {facility}. Ambulance 999.",
    },
    "family_red_reading": {
        "bn": "আশ্বাস জরুরি: {name} এর {reading}। এখনই হাসপাতালে নিন: {facility}। অ্যাম্বুলেন্স 999।",
        "banglish": "Ashwas RED: {name} er {reading}. Ekhoni hospital e nin: {facility}. Ambulance 999.",
        "en": "Ashwas urgent: {name}'s reading is {reading}. Take them to hospital now: {facility}. Ambulance 999.",
    },
    "family_unwell": {
        "bn": "কেমন আছেন: {name} জানিয়েছেন {what}। গ্রামের ডাক্তারকেও জানানো হয়েছে।",
        "banglish": "Kemon Achen: {name} jananen {what}. Gramer daktar khoj niben.",
        "en": "Kemon Achen: {name} reports {what}. Their village doctor has been told too.",
    },
    "family_help": {
        "bn": "আশ্বাস: {name} আপনার সাহায্য চাইছেন। একবার ফোন করুন: {phone}",
        "banglish": "Ashwas: {name} apnar sahajjo chacchen. Ekbar phone korun: {phone}",
        "en": "Ashwas: {name} is asking for your help. Please call: {phone}",
    },
    "help_sent": {
        "bn": "আপনার পরিবারকে জানানো হয়েছে। জরুরি হলে 999।",
        "banglish": "Apnar poribar ke janano holo. Jorure 999.",
        "en": "Your family has been told. In an emergency call 999.",
    },
    "stopped": {
        "bn": "আশ্বাস কেমন আছেন বন্ধ হলো। আর কোনো SMS যাবে না। সব তথ্য মুছতে লিখুন: MUCHUN",
        "banglish": "Ashwas Kemon Achen bondho holo. Ar kono SMS jabe na. Shob tottho muchte reply: MUCHUN",
        "en": "Ashwas Kemon Achen has stopped. No more SMS. To delete all your data, reply MUCHUN",
    },
    "stopped_family": {
        "bn": "আশ্বাস কেমন আছেন বন্ধ হলো। আর কোনো SMS যাবে না।",
        "banglish": "Ashwas Kemon Achen bondho holo. Ar kono SMS jabe na.",
        "en": "Ashwas Kemon Achen has stopped. No more SMS.",
    },
    "deleted": {
        "bn": "আশ্বাস: আপনার সব কেমন আছেন তথ্য মুছে ফেলা হয়েছে।",
        "banglish": "Ashwas: apnar shob Kemon Achen tottho muche fela holo.",
        "en": "Ashwas: all your Kemon Achen data has been deleted.",
    },
    "family_hint": {
        "bn": "আশ্বাস কেমন আছেন: সারাংশ চাইলে লিখুন SUMMARY।",
        "banglish": "Ashwas Kemon Achen: summary chaile pathan SUMMARY.",
        "en": "Ashwas Kemon Achen: for a summary, send SUMMARY.",
    },
    "help": {
        "bn": "আশ্বাস: ৩ = ওষুধ খেয়েছি, ১ = ভালো, ২ = খারাপ। রিডিং: BP 140/90, SUGAR 7.5। OSHUDH = ওষুধের তালিকা। STOP = বন্ধ। ভাষা: BANGLA / BANGLISH / ENGLISH। জরুরি 999",
        "banglish": "Ashwas: 3=oshudh kheyechi 1=bhalo 2=kharap. Reading: BP 140/90, SUGAR 7.5, OXY 95, JOR 101. OSHUDH=oshudher talika. STOP=bondho. Jorure 999",
        "en": "Ashwas: 3 = taken, 1 = fine, 2 = unwell. Readings: BP 140/90, SUGAR 7.5. OSHUDH = my medicines. STOP = stop. Language: BANGLA / BANGLISH / ENGLISH. Emergency 999",
    },
    "meds": {"bn": "আপনার ওষুধ: {items}", "banglish": "Apnar oshudh: {items}", "en": "Your medicines: {items}"},
    "no_meds": {"bn": "কোনো ওষুধ নেই।", "banglish": "Kono oshudh nei.", "en": "No medicines."},
    "lang_set": {"bn": "আশ্বাস: এখন থেকে SMS বাংলায় আসবে।", "banglish": "Ashwas: ekhon theke SMS Banglish e asbe.",
                 "en": "Ashwas: messages will now come in English."},
    "reading_ok": {"bn": "{reading} নোট হলো। ধন্যবাদ।", "banglish": "{reading} note holo. Dhonnobad.",
                   "en": "{reading} recorded. Thank you."},
    "reading_high": {
        "bn": "{reading} বেশি। ৫ মিনিট বিশ্রাম নিয়ে আবার মেপে পাঠান। গ্রামের ডাক্তারকে জানানো হয়েছে। ডাক্তারের পরামর্শ: 16263। জরুরি 999।",
        "banglish": "{reading} beshi. 5 minit bishram niye abar mepe pathan. Gramer daktar ke janano holo. Daktarer poramorsho: 16263. Jorure 999.",
        "en": "{reading} is high. Rest 5 minutes and measure again. Your village doctor has been told. Doctor advice: 16263. Emergency 999.",
    },
    "reading_red": {
        "bn": "{reading}: বিপদ। এখনই হাসপাতালে যান: {facility}। অ্যাম্বুলেন্স 999।",
        "banglish": "{reading}: bipod. Ekhoni hospital e jan: {facility}. Ambulance 999.",
        "en": "{reading}: danger. Go to hospital now: {facility}. Ambulance 999.",
    },
    # USSD (shown in the simulator; the carrier gets the ASCII Banglish version)
    "ussd_root": {
        "bn": "আশ্বাস\n১. আমার ওষুধ\n২. ওষুধ খেয়েছি\n৩. কেমন আছেন\n৪. প্রেসার / সুগার\n৫. পরিবারের সাহায্য\n৬. নিকটস্থ হাসপাতাল\n৭. সাবস্ক্রিপশন\n৮. ভাষা পরিবর্তন\n০. বের হয়ে যান",
        "banglish": "Ashwas Kemon Achen\n1 Amar oshudh\n2 Oshudh kheyechi\n3 Kemon achen\n4 Reading (BP/Sugar)\n5 Poribarer sahajjo\n6 Nikoti hospital\n7 Subscription\n8 Bhasha\n0 Ber hon",
        "en": "Ashwas\n1 My medicines\n2 I took my medicine\n3 How are you\n4 BP / Sugar\n5 Family help\n6 Nearest hospital\n7 Subscription\n8 Language\n0 Exit",
    },
    "ussd_checkin": {"bn": "কেমন আছেন?\n১. ভালো আছি\n২. ভালো লাগছে না", "banglish": "Kemon achen?\n1 bhalo\n2 kharap",
                     "en": "How are you?\n1 Fine\n2 Unwell"},
    "ussd_reading": {"bn": "১. প্রেসার (BP)\n২. সুগার", "banglish": "1 BP\n2 Sugar", "en": "1 Blood pressure\n2 Sugar"},
    "ussd_bp": {"bn": "BP লিখুন, যেমন 140/90", "banglish": "BP likhun, jemon 140/90", "en": "Enter BP, like 140/90"},
    "ussd_bp_again": {"bn": "বুঝিনি। লিখুন যেমন 140/90", "banglish": "Bujhini. Likhun jemon 140/90",
                      "en": "Not understood. Enter like 140/90"},
    "ussd_sugar": {"bn": "সুগার লিখুন (mmol/L), যেমন 7.5", "banglish": "Sugar likhun (mmol/L), jemon 7.5",
                   "en": "Enter sugar (mmol/L), like 7.5"},
    "ussd_sugar_again": {"bn": "বুঝিনি। লিখুন যেমন 7.5", "banglish": "Bujhini. Likhun jemon 7.5",
                         "en": "Not understood. Enter like 7.5"},
    "ussd_hospital": {"bn": "নিকটস্থ হাসপাতাল: {facility}। অ্যাম্বুলেন্স 999।",
                      "banglish": "Nikoti hospital: {facility}. Ambulance 999.",
                      "en": "Nearest hospital: {facility}. Ambulance 999."},
    "ussd_subscription": {"bn": "কেমন আছেন চালু আছে। বন্ধ করতে SMS এ লিখুন STOP।",
                          "banglish": "Kemon Achen chalu ache. Bondho korte SMS e likhun STOP.",
                          "en": "Kemon Achen is on. To stop, send STOP by SMS."},
    "ussd_lang": {"bn": "ভাষা\n১. বাংলা\n২. Banglish\n৩. English", "banglish": "Bhasha\n1 Bangla\n2 Banglish\n3 English",
                  "en": "Language\n1 Bangla\n2 Banglish\n3 English"},
    "ussd_not_on": {"bn": "আশ্বাস: কেমন আছেন চালু নেই। গ্রামের ডাক্তারের সাথে কথা বলুন।",
                    "banglish": "Ashwas: Kemon Achen chalu nei. Gramer daktarer sathe kotha bolun.",
                    "en": "Ashwas: Kemon Achen is not on. Please talk to your village doctor."},
    "ussd_bye": {"bn": "ধন্যবাদ।", "banglish": "Dhonnobad.", "en": "Thank you."},
}

# Daily questions: (question, option words) in the same order as service.MENUS, which holds the categories.
MENU_WORDS = {
    "bn": {
        "unwell": ("কী খারাপ লাগছে?", ["মাথা ঘোরা", "বুকে ব্যথা", "জ্বর", "শ্বাসকষ্ট", "অন্য"]),
        "bp": ("আজ কেমন আছেন?", ["ভালো", "মাথা ব্যথা/ঘোরা", "বুকে ব্যথা", "শ্বাসকষ্ট", "হাত-পা অবশ/কথা জড়ানো"]),
        "sugar": ("আজ কেমন আছেন?", ["ভালো", "খুব পিপাসা/প্রস্রাব", "ঘাম/কাঁপুনি", "অজ্ঞান ভাব"]),
        "fever": ("আজ কেমন আছেন?", ["জ্বর কমেছে", "জ্বর আছে", "শ্বাসকষ্ট", "খেতে/পান করতে পারছে না", "খিঁচুনি"]),
    },
    "en": {
        "unwell": ("What feels wrong?", ["dizzy", "chest pain", "fever", "short of breath", "something else"]),
        "bp": ("How are you today?", ["fine", "headache/dizzy", "chest pain", "short of breath", "weak arm or leg/slurred speech"]),
        "sugar": ("How are you today?", ["fine", "very thirsty/passing urine often", "sweating/shaking", "confused"]),
        "fever": ("How are you today?", ["fever is down", "still fever", "short of breath", "cannot eat or drink", "fits"]),
    },
}
SYMPTOM_WORDS = {
    "bn": {"dizziness": "মাথা ঘোরা", "chest_pain": "বুকে ব্যথা", "fever": "জ্বর", "breathless": "শ্বাসকষ্ট",
           "unwell": "খারাপ লাগছে", "other": "অন্য সমস্যা", "stroke_sign": "হাত-পা অবশ/কথা জড়ানো",
           "thirst": "খুব পিপাসা/প্রস্রাব", "shaky": "ঘাম/কাঁপুনি", "confused": "অজ্ঞান ভাব",
           "cant_drink": "খেতে/পান করতে পারছে না", "convulsion": "খিঁচুনি"},
    "en": {"dizziness": "dizziness", "chest_pain": "chest pain", "fever": "fever", "breathless": "shortness of breath",
           "unwell": "feeling unwell", "other": "another problem", "stroke_sign": "weak arm or leg/slurred speech",
           "thirst": "thirst/passing urine often", "shaky": "sweating/shaking", "confused": "confusion",
           "cant_drink": "cannot eat or drink", "convulsion": "fits"},
}
BN_NUM = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
