"""
lexicons.py — Keyword/phrase lexicons for the rule-based classifier.

Each category maps to a list of (pattern, weight) tuples. Weights are
additive: a message can match multiple patterns in one category.
A normalised total >= CATEGORY_THRESHOLD triggers that category.

Arabic patterns use normalised forms (alef=ا, ya=ي) — callers must
normalise the text before matching. See arabic.py.

Weights are calibrated so that:
  - One strong signal (weight 3) alone triggers a category
  - Two weak signals (weight 1-2) together trigger a category
  - Generic words (weight 0.5) only contribute when there are other signals
"""

from __future__ import annotations

CATEGORY_THRESHOLD = 2.5

# Format: {"category": [(pattern_string, weight), ...]}
# Patterns are regex; all are compiled case-insensitively at runtime.

LEXICONS: dict[str, list[tuple[str, float]]] = {
    "order_status": [
        # English
        (r"\bwhere\s+is\s+my\s+order\b", 3.0),
        (r"\border\s+status\b", 2.5),
        (r"\btrack(?:ing)?\s+(?:my\s+)?order\b", 2.5),
        (r"\bhas\s+(?:my\s+)?order\s+(?:shipped|been\s+sent)\b", 2.5),
        (r"\bwhen\s+(?:will|is)\s+(?:my\s+)?(?:order|package|parcel)\b", 2.0),
        (r"\bstill\s+waiting\b", 1.5),
        (r"\bnot\s+(?:received|arrived|delivered)\b", 1.5),
        (r"\border\s+(?:number|id|#)\b", 1.0),
        (r"\bdelivery\s+date\b", 1.0),
        # Arabic (normalised)
        (r"اين\s+طلبي", 3.0),
        (r"وين\s+طلبي", 3.0),
        (r"حالة\s+(?:الطلب|طلبي)", 2.5),
        (r"تتبع\s+(?:الطلب|الشحنة)", 2.5),
        (r"لم\s+(?:يصل|استلم)\s+(?:الطلب|الشحنة|الحزمة)", 2.5),
        (r"متى\s+(?:يصل|يوصل)", 2.0),
        (r"لسه\s+(?:جي|واصل|وصل)", 1.5),
        (r"رقم\s+(?:الطلب|الاوردر)", 1.0),
    ],
    "refund_request": [
        # English
        (r"\brefund\b", 3.0),
        (r"\bmoney\s+back\b", 3.0),
        (r"\bchargeback\b", 3.5),     # high weight — legal threat
        (r"\bdispute\b", 2.5),
        (r"\breverse\s+(?:the\s+)?(?:charge|payment|transaction)\b", 2.5),
        (r"\bcancel(?:lation)?\s+(?:my\s+)?order\b", 2.0),
        (r"\bcompensation\b", 2.0),
        (r"\bcredit\s+(?:my\s+)?(?:account|card)\b", 2.0),
        (r"\bI\s+want\s+my\s+money\b", 2.5),
        (r"\bpaypal\s+dispute\b", 3.0),
        # Arabic
        (r"(?:ارجاع|استرداد)\s+(?:المبلغ|الفلوس|النقود|الاموال)", 3.0),
        (r"ارجع\s+(?:لي|لنا)\s+فلوسي", 3.0),
        (r"استرداد\s+(?:مبلغ|مبالغ)", 2.5),
        (r"(?:الغاء|إلغاء)\s+(?:الطلب|الاوردر)", 2.0),
        (r"حقي\s+(?:ارجع|استرد)", 2.0),
        (r"(?:تعويض|تعويضي)", 2.0),
        (r"مش\s+راضي\s+(?:وعايز|وابي)\s+(?:فلوسي|مبلغي)", 2.5),
    ],
    "shipping_issue": [
        # English
        (r"\bdamaged\b", 2.5),
        (r"\bbroken\b", 2.0),
        (r"\bwrong\s+(?:item|product|address|house|door)\b", 2.5),
        (r"\bmissing\s+(?:item|part|pieces?|from)\b", 2.5),
        (r"\blost\s+(?:in\s+transit|package|shipment)\b", 3.0),
        (r"\bpackag(?:e|ing)\s+(?:was\s+)?(?:damaged|torn|open|crushed|broken|tampered)\b", 2.5),
        (r"\bdelivered\s+to\s+(?:wrong|different)\b", 2.5),
        (r"\bnot\s+delivered\b", 2.0),
        (r"\btracking\s+says\s+delivered\b", 2.0),
        (r"\bwrong\s+address\b", 2.5),
        (r"\b(?:received|got)\s+(?:wrong|broken|damaged|incorrect)\b", 2.5),
        (r"\bitem\s+was\s+(?:broken|damaged|missing)\b", 2.5),
        (r"\bsealed?\s+(?:broken|open|tampered)\b", 2.5),
        (r"\btampered\b", 2.5),
        (r"\bdelivery\s+photo\b", 2.5),
        (r"\bcourier\b", 1.5),
        (r"\bshipped?\s+to\s+wrong\b", 2.5),
        (r"\btracking\s+(?:shows?|says?|shows?\s+as)\s+delivered\b", 3.0),
        (r"\bshows?\s+delivered\s+but\b", 3.0),
        (r"\bnever\s+received\s+it\b", 2.0),
        (r"\bwas\s+NOT\s+(?:delivered|received)\b", 2.5),
        (r"\breceived\s+(?:wrong|different|incorrect|right|blue|red|green|black|white)\b", 2.5),
        (r"\bordered\s+.+\s+but\s+received\b", 2.5),
        # Arabic
        (r"(?:مكسور|تالف|متضرر)", 2.5),
        (r"(?:غلط|خطا|مختلف)\s+(?:المنتج|العنصر|الغرض|العنوان)", 2.5),
        (r"(?:ضاع|مفقود|فقد)\s+(?:الطلب|الشحنة|الحزمة)", 3.0),
        (r"الشحنة\s+(?:تالفة|مكسورة|مفتوحة)", 2.5),
        (r"(?:وصل|جه)\s+(?:غلط|خطا)", 2.0),
        (r"لم\s+تصل\s+(?:الشحنة|الحزمة)", 2.0),
        (r"(?:وصل|جه)\s+(?:الى|لـ)\s+(?:عنوان|مكان)\s+(?:غلط|خطا)", 2.5),
        (r"مشكلة\s+(?:في\s+)?الشحن", 2.5),
        (r"شركة\s+الشحن", 1.5),
        (r"طلبت\s+.+\s+ووصل", 2.5),
        (r"طلبت\s+(?:لون|مقاس|نوع)\s+.+\s+ووصل", 3.0),
    ],
    "product_question": [
        # English
        (r"\bhow\s+(?:do\s+I|to)\s+(?:use|install|set\s+up)\b", 2.5),
        (r"\bdoes\s+(?:this|it|the\s+product)\s+(?:work|fit|come)\b", 2.0),
        (r"\bwhat\s+(?:size|colour|color|material|spec|weight|limit|dimension)\b", 2.0),
        (r"\bcompatib(?:le|ility)\b", 2.0),
        (r"\binstructions?\b", 1.5),
        (r"\bmanual\b", 1.5),
        (r"\bwarranty\b", 2.0),
        (r"\bspecification\b", 1.5),
        (r"\bavailable\s+in\b", 1.5),
        (r"\bdo\s+you\s+(?:have|sell|carry)\b", 2.0),
        (r"\bwhat\s+is\s+(?:included|in\s+the\s+box)\b", 2.0),
        (r"\bdoes\s+(?:it|this)\s+(?:work|support|fit|come)\b", 2.0),
        (r"\bweight\s+(?:limit|capacity|maximum)\b", 2.5),
        (r"\bwhat\s+(?:are\s+the\s+)?(?:specs|specifications|dimensions|measurements)\b", 2.5),
        (r"\bheight\s+adjustment\b", 2.5),
        (r"\bwill\s+(?:it|this)\s+(?:work|fit|be\s+compatible)\b", 2.5),
        (r"\bwill\s+the\s+(?:phone\s+case|case)\s+fit\b", 2.5),
        (r"\bphone\s+case\b", 1.5),
        (r"\bfit\s+(?:an?\s+)?(?:iphone|samsung|phone|device)\b", 2.5),
        (r"\bwhat\s+(?:are\s+)?the\s+(?:shipping\s+costs?|shipping\s+fees?)\b", 2.0),
        (r"\bdo\s+you\s+ship\s+(?:to|internationally)\b", 2.5),
        (r"\bshipping\s+(?:time|cost|fee)\s+to\b", 2.0),
        (r"\bhow\s+much\s+(?:is|does)\s+(?:shipping|delivery)\b", 2.0),
        (r"\bwhat\s+(?:is\s+the\s+)?warranty\b", 2.5),
        (r"\bdoes\s+(?:the\s+)?warranty\s+cover\b", 2.5),
        (r"\bhow\s+do\s+I\s+claim\s+warranty\b", 2.5),
        (r"\bdiscount\s+(?:for|on)\s+(?:bulk|large|wholesale)\b", 2.0),
        (r"\bbulk\s+(?:order|discount|price)\b", 2.0),
        (r"\bwholesale\s+price\b", 2.0),
        (r"\bminimum\s+order\b", 2.0),
        # Arabic
        (r"(?:كيف|طريقة)\s+(?:استخدام|الاستخدام|التركيب|التشغيل)", 2.5),
        (r"هل\s+(?:يعمل|يتوافق|متوفر|عندكم|لديكم)", 2.5),
        (r"ما\s+(?:هي\s+)?(?:المقاسات|المواصفات|المواد|المواصفات)", 2.0),
        (r"الضمان\b", 2.0),
        (r"(?:متوفر|متاح)\s+(?:بمقاس|بالمقاس|بالاحجام)", 2.5),
        (r"(?:الالوان|الموديلات)\s+(?:المتوفرة|المتاحة)", 1.5),
        (r"المقاس\s+(?:الكبير|الصغير|المتوسط)", 2.5),
        (r"(?:مواصفات|تفاصيل)\s+(?:المنتج|الجهاز|الشنطة|الحقيبة)", 2.5),
        (r"خصم\s+(?:كميات|جملة|الكميات)", 2.5),
        (r"اقل\s+كمية\s+(?:للطلب|للشراء)", 2.5),
        (r"هل\s+(?:توصلون|تشحنون)\s+(?:الى|لـ)", 2.5),
        (r"تكلفة\s+الشحن\s+(?:الى|لـ)", 2.0),
        (r"كيف\s+(?:اشغل|اشغله|استخدم)", 2.5),
        (r"دليل\s+(?:الاستخدام|استخدام)", 2.5),
    ],
    "complaint": [
        # English
        (r"\bterrible\b", 2.5),
        (r"\bawful\b", 2.0),
        (r"\bworst\s+(?:experience|service|product)\b", 3.0),
        (r"\bunacceptable\b", 2.5),
        (r"\bscam\b", 3.5),
        (r"\bfraud\b", 3.5),
        (r"\blawyer\b", 3.5),
        (r"\bsue\b", 3.5),
        (r"\bvery\s+disappointed\b", 2.5),
        (r"\bextremely\s+(?:unhappy|frustrated|upset|dissatisfied)\b", 2.5),
        (r"\bnever\s+(?:buying|shopping|using)\s+(?:from|here|again)\b", 2.5),
        (r"\bstay\s+away\b", 2.5),
        (r"\bcomplete\s+waste\b", 2.5),
        (r"\bpoor\s+(?:quality|service|support)\b", 2.0),
        (r"\bripped\s+off\b", 3.0),
        (r"\bworst\s+(?:online|in-store|shopping|buying)\b", 3.0),
        (r"\bnever\s+(?:buying|shopping|ordering)\s+(?:from|again|here)\b", 2.5),
        (r"\bleave\s+(?:bad|negative|1-star)\s+reviews?\b", 2.5),
        (r"\bbad\s+reviews?\s+everywhere\b", 2.5),
        (r"\bignored\s+for\s+\d+\s+(?:days?|weeks?)\b", 2.5),
        (r"\bno\s+(?:one\s+)?responds?\b", 1.5),
        (r"\bformal\s+complaint\b", 2.5),
        (r"\bconsumer\s+protection\b", 2.5),
        # Arabic
        (r"(?:نصب|احتيال|غش)", 3.5),
        (r"محامي\b", 3.5),
        (r"اسيء\s+(?:الاستخدام|المعاملة)", 2.5),
        (r"تجربة\s+(?:سيئة|فظيعة|مروعة)", 3.0),
        (r"مش\s+(?:معقول|محتمل|طبيعي)", 2.0),
        (r"خدمة\s+(?:سيئة|فظيعة|ضعيفة)", 2.5),
        (r"لن\s+(?:اشتري|اتعامل|اتعامل)\s+(?:مرة\s+)?اخرى", 2.5),
        (r"(?:غاضب|محبط|منزعج)\s+جدا", 2.0),
        (r"حقوق\s+المستهلك", 2.5),
    ],
    "spam": [
        # English
        (r"\bBuy\s+now\b", 2.0),
        (r"\bCongratulations?\b", 1.5),
        (r"\byou\s+(?:have\s+)?(?:won|won!)\b", 2.5),
        (r"\b(?:click\s+here|click\s+the\s+link)\b", 2.0),
        (r"\bprize\b", 1.5),
        (r"\bfree\s+(?:gift|offer|trial|money)\b", 2.0),
        (r"\blimited\s+time\s+offer\b", 2.0),
        (r"\bunsubscribe\b", 1.5),
        (r"\bmarketing@\b", 2.0),
        (r"\bno-reply@\b", 1.5),
        # Arabic
        (r"(?:ربح|فاز|جائزة|هدية)\s+(?:مجانية|قيمة)", 2.5),
        (r"عرض\s+(?:محدود|حصري|مميز)", 2.0),
        (r"اضغط\s+(?:هنا|الرابط)", 2.0),
        (r"انت\s+(?:الفائز|ربحت)", 2.5),
    ],
}

# Urgency escalation triggers — matched after category is determined.
# These override the default urgency.
URGENCY_CRITICAL: list[str] = [
    r"\bchargeback\b",
    r"\blawyer\b",
    r"\bsue\b",
    r"\bfraud\b",
    r"\bscam\b",
    r"\bpaypal\s+dispute\b",
    r"نصب",
    r"احتيال",
    r"محامي",
    r"حقوق\s+المستهلك",
]

URGENCY_HIGH: list[str] = [
    r"\bthis\s+is\s+(?:urgent|time.sensitive)\b",
    r"\bI\s+need\s+this\s+(?:today|immediately|ASAP|right\s+now)\b",
    r"\bstill\s+waiting\s+(?:after|for)\s+\d+\s+(?:days?|weeks?)\b",
    r"\bfollow(?:\s+up|ing\s+up)\b",
    r"عاجل",
    r"ضروري\s+جدا",
    r"مستعجل",
    r"مازلت\s+(?:انتظر|استنى)",
]

# Sentiment word lists
NEGATIVE_WORDS_EN = [
    "terrible", "awful", "horrible", "worst", "bad", "poor", "disappointed",
    "frustrated", "angry", "upset", "unhappy", "disgusted", "ripped", "scam",
    "fraud", "broken", "damaged", "wrong", "missing", "lost", "never",
]
POSITIVE_WORDS_EN = [
    "great", "excellent", "amazing", "wonderful", "love", "perfect", "happy",
    "pleased", "satisfied", "thank", "thanks", "appreciate", "good", "nice",
]
NEGATIVE_WORDS_AR = [
    "سيء", "فظيع", "مروع", "سيئة", "محبط", "غاضب", "منزعج",
    "نصب", "احتيال", "مكسور", "تالف", "غلط", "ضاع", "لن",
]
POSITIVE_WORDS_AR = [
    "ممتاز", "رائع", "جميل", "شكرا", "احب", "مثالي", "سعيد",
    "راضي", "مرضي",
]
