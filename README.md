<p align="center">
  <img src="brand/logo-mascot-full.png" alt="لحظة بلحظة — Gold Moment by Moment" width="720">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Web%20API-009688?logo=fastapi&logoColor=white">
  <img alt="LightGBM" src="https://img.shields.io/badge/AI-LightGBM%20%2B%20scikit--learn-F7931E">
  <img alt="Telegram" src="https://img.shields.io/badge/Telegram-Bot-26A5E4?logo=telegram&logoColor=white">
  <img alt="SQLite" src="https://img.shields.io/badge/DB-SQLite-003B57?logo=sqlite&logoColor=white">
</p>

<p align="center">
  <a href="#ar"><b>🇪🇬 العربية</b></a> &nbsp;•&nbsp; <a href="#en"><b>🇬🇧 English</b></a>
</p>

<p align="center"><img src="docs/screenshots/hero.jpg" alt="الصفحة الرئيسية" width="900"></p>

---

<a id="ar"></a>
<div dir="rtl">

# 🥇 لحظة بلحظة — أسعار الذهب في مصر

**صاحب المشروع:** الحسن جمال

منظومة كاملة بتتابع أسعار الذهب في مصر **كل دقيقة**، وبتبعت تقارير ورسومات على **تيليجرام**، وبتتوقع **سعر بكرة** بالذكاء الاصطناعي، وبتحلل السوق: **الوقت ده مناسب للبيع ولا الشراء؟** ده غير **موقع** تفاعلي للعملاء، الشخصية الكرتونية بتاعته هي محور التصميم.

## 📑 المحتويات
- [المميزات](#ar-features)
- [لقطات من الموقع والبوت](#ar-shots)
- [إزاي المنظومة شغالة](#ar-arch)
- [موديلات الذكاء الاصطناعي ودقتها](#ar-ai)
- [المؤشرات بكلام بسيط](#ar-glossary)
- [بوت تيليجرام](#ar-bot)
- [الموقع](#ar-web)
- [التثبيت والتشغيل](#ar-install)
- [الإعدادات](#ar-config)
- [هيكل المشروع](#ar-tree)
- [التشغيل اليومي والصيانة](#ar-ops)
- [النشر على النت](#ar-deploy)
- [الاختبارات](#ar-tests)
- [مشاكل شائعة وحلولها](#ar-faq)

<a id="ar-features"></a>
## ✨ المميزات

| | الجزء | بيعمل إيه |
|---|---|---|
| 📡 | **سحب الأسعار** | كل 60 ثانية بيسحب أسعار عيار 24 و21 و18 و14، والجنيه الذهب، والأونصة، ودولار الصاغة من [golden-circle.net](https://golden-circle.net/ar/prices)، وبيسجلها بالتاريخ والساعة. ولو الـ API وقع، بيقرا الأسعار من صفحة HTML. |
| 🗄️ | **التخزين** | قاعدة بيانات SQLite فيها كل قراءة لحظية، وسعر يومي من 2020 (أكتر من 2,500 يوم)، وكل توقع، وكل إشارة، وكل عملية تدريب، وكل المشتركين. |
| 📊 | **تقرير كل ساعة** | رسالة منسقة بنظام 12 ساعة، ومعاها 3 رسومات (عيار 24 و21 و18) من أول اليوم لحد وقت الإرسال. |
| 🔮 | **توقع بكرة** | Ensemble من LightGBM وExtraTrees وRidge بيتوقع السعر بالرقم، ومعاه نطاق مرجّح 80%. |
| 🧠 | **بيع ولا شراء؟** | درجة من −100 لـ +100 بتجمع موديل AI ومؤشرات فنية، ومعاها الأسباب بكلام بسيط وعدّاد بصري. |
| 🔁 | **تدريب وتقييم ذاتي يومي** | الموديلات بتتدرب كل يوم على البيانات الجديدة، وبتقارن توقعاتها بالواقع. ولو لقت نفسها بتغلط، بتقلل تأثيرها لوحدها. |
| 👥 | **بوت للعملاء** | اشتراك واحد بزرار Start، وتقارير تلقائية، وأوامر أدمن، وحماية من الضغط. |
| 🌐 | **موقع تفاعلي** | شخصية كرتونية بتتفاعل مع السوق، وعملة ذهب سائلة (WebGL)، وميزان بفيزياء حقيقية، ورسم تفاعلي، وحاسبة. |

<a id="ar-shots"></a>
## 📸 لقطات

| الأسعار | حركة السعر |
|---|---|
| ![](docs/screenshots/prices.jpg) | ![](docs/screenshots/chart.jpg) |
| **ميزان السوق** | **سعر بكرة** |
| ![](docs/screenshots/scale.jpg) | ![](docs/screenshots/tomorrow.jpg) |
| **الحاسبة** | **الموبايل** |
| ![](docs/screenshots/calc.jpg) | <img src="docs/screenshots/mobile.jpg" width="260"> |

**رسومات تيليجرام:**

| تقرير الساعة | تحليل السوق | توقع بكرة |
|---|---|---|
| ![](docs/screenshots/telegram-chart.png) | ![](docs/screenshots/telegram-signal.png) | ![](docs/screenshots/telegram-forecast.png) |

### 🧑‍🎨 الشخصية (Mascot)

<p align="center"><img src="brand/logo-mascot-512.png" width="220"></p>

الشخصية مرسومة SVG (`brand/mascot.svg`) ومستوحاة من صاحب المشروع، وليها 3 حالات بتتغير مع السوق:

<p align="center"><img src="docs/screenshots/mascot-moods.png" width="760"></p>

مرسومة بأسلوب حبر بإيد (خطوط فيها اهتزاز طبيعي بسيط)، ورافعة سبيكة الدهب بإيد، وإيدها التانية فاضية عشان تلوّح وتشاور.

| الحالة | امتى بتظهر | الحركة |
|---|---|---|
| 😄 `happy` | السعر طالع أكتر من 0.15% من أول اليوم | بتنط وبترفع السبيكة |
| 🙂 `calm` | السوق هادي | بتتمايل بهدوء |
| 😅 `worried` | السعر نازل أكتر من 0.15% | بترتعش، والعرق بينقط، وعينيها بتلف |
| 😴 `sleep` | الأسعار متوقفة (الجهاز نايم أو النت فاصل) | عينيها مقفولة، وراسها مايلة، وطالع منها Zzz |

**أفعال بتحصل في وقتها:**
- 👋 **بتسلّم** على الزائر أول ما يفتح الصفحة.
- 🗣️ **بقها بيتحرك** مع كل جملة جديدة في فقاعة الكلام.
- 👉 **بتشاور** لما تقول «بص تحت».
- 🎉 **بتنط فرحانة** لو السعر طلع والزائر فاتح الصفحة.
- لما تدوس عليها بتلوّح أو تنط وتقولك معلومة جديدة.
- طول الوقت بتتنفس، وبترمش، وعينيها بتتبع الماوس.

كل الحركات بتقف لو الزائر مفعّل «تقليل الحركة» في جهازه.

<a id="ar-arch"></a>
## 🏗️ إزاي المنظومة شغالة

```mermaid
flowchart LR
    GC[(golden-circle.net<br/>API + HTML)] -->|كل دقيقة| SC[scraper.py]
    SC --> DB[(SQLite<br/>data/gold.db)]
    DB --> FE[features.py<br/>هندسة الخصائص]
    FE --> FC[forecast.py<br/>توقع بكرة]
    FE --> SG[signals.py<br/>بيع ولا شراء]
    FC --> SG
    FC & SG --> EV[evaluation.py<br/>تقييم ذاتي يومي]
    EV -->|معاملات ثقة| FC & SG
    DB & FC & SG --> RP[report.py + charts.py]
    RP --> TG[bot.py<br/>تيليجرام]
    TG --> U1((الأدمن))
    TG --> U2((المشتركين))
    DB & FC & SG --> WEB[web.py<br/>FastAPI]
    WEB --> SITE[web/<br/>الموقع]
    SITE --> V((الزوار))
```

### دورة يوم كامل

```mermaid
gantt
    title يوم في حياة البوت (بتوقيت القاهرة)
    dateFormat HH:mm
    axisFormat %H:%M
    section كل دقيقة
    سحب الأسعار وتخزينها :active, 00:00, 24h
    section بالليل
    تحميل السعر اليومي التاريخي :03:00, 15m
    إعادة التدريب والتقييم الذاتي :03:30, 20m
    section الصبح
    تقرير صحة الموديل (للأدمن) :09:00, 10m
    تحليل بيع/شراء :10:00, 10m
    section العصر
    تحليل بيع/شراء :16:00, 10m
    section بالليل
    توقع سعر بكرة :21:00, 10m
    تحليل بيع/شراء :21:05, 10m
```

> التقرير الساعي بيوصل للأدمن كل ساعة، وللمشتركين من 8 ص لـ 11 م بس.

### لما عميل يطلب حاجة من البوت

```mermaid
sequenceDiagram
    actor C as العميل
    participant B as bot.py
    participant K as الكاش
    participant R as report.py
    participant T as Telegram API
    C->>B: /predict
    B->>B: حد الطلبات (6/دقيقة)
    B->>K: فيه توقع جاهز؟
    alt موجود (أقل من 10 دقايق)
        K-->>B: التقرير + file_id للصورة
    else مش موجود
        B->>R: ابني التقرير
        R-->>B: نص + صورة
    end
    B->>T: ابعت (الصورة بالـ file_id من غير رفع)
    T-->>C: 🔮 توقع بكرة
```

<a id="ar-ai"></a>
## 🤖 موديلات الذكاء الاصطناعي ودقتها

### 1) توقع سعر بكرة (`gold/forecast.py`)
- **الهدف:** العائد اللوغاريتمي لسعر عيار 24 بكرة. عيار 21 و18 بيتحسبوا بنفس النسبة الثابتة (0.875 و0.75)، فالتوقعات متسقة مع بعض.
- **الموديل:** Ensemble من LightGBM وExtraTrees وRidge. الأوزان بتتحدد حسب الأداء في اختبار walk-forward.
- **الحماية من المبالغة:** لو الموديل مش بيغلب افتراض «بكرة = النهارده»، التوقع بيتسحب ناحيته تلقائيًا.
- **النطاق المرجّح:** من توزيع الأخطاء الحقيقية، ومتعدّل حسب التقلب الحالي.

### 2) بيع ولا شراء (`gold/signals.py`)
مصنّفين LightGBM (متوسط 3 seeds):
- احتمال إن السعر بكرة **يطلع** أكتر من فرق البيع والشراء.
- احتمال إن السعر بكرة **ينزل** أكتر من فرق البيع والشراء.

وبعدين بيتجمعوا مع 7 عوامل تانية في درجة واحدة:

| العامل | الوزن |
|---|---|
| الذكاء الاصطناعي | 40% |
| توقع بكرة | 15% |
| اتجاه السعر | 12% |
| قوة اندفاع السعر | 8% |
| مؤشر الغلاء والرخص | 7% |
| مكان السعر في نطاقه | 6% |
| مصر مقابل العالم | 6% |
| حركة آخر 6 ساعات | 6% |

| الدرجة | القرار |
|---|---|
| +30 أو أكتر | 🟢🟢 شراء قوي |
| من +10 لـ +30 | 🟢 مناسب للشراء |
| من −10 لـ +10 | 🟡 انتظار |
| من −30 لـ −10 | 🔴 مناسب للبيع / استنى قبل ما تشتري |
| −30 أو أقل | 🔴🔴 بيع قوي / أجّل الشراء |

### 📏 الدقة بصراحة (اختبار على بيانات ماشافهاش الموديل)

| المقياس | النتيجة |
|---|---|
| اتجاه توقع بكرة (آخر 365 يوم) | **≈ 59%** صح |
| خطأ القيمة مقارنة بـ «بكرة = النهارده» | تقريبًا نفس الخطأ، لأن حركة الذهب اليومية قريبة من العشوائية |
| توقع الصعود القوي (AUC، آخر 3 سنين) | **0.63**، وأقل فترة 6 شهور 0.55 |
| توقع النزول القوي (AUC، آخر 3 سنين) | **0.62**، وأقل فترة 6 شهور 0.58 |
| لما الموديل يكون واثق (صعود) | بيصيب **42%** مقابل 35% بالصدفة |
| لما الموديل يكون واثق (نزول) | بيصيب **36%** مقابل 27% بالصدفة |

> جرّبنا آفاق 5 و10 و20 يوم ومكانش فيها أي ميزة ثابتة، فالموديل مركّز على الغد. كل الأرقام دي بتتحسب من جديد مع كل تدريب يومي.

### 🔁 التقييم الذاتي (`gold/evaluation.py`)
كل يوم الساعة 3:30 ص:
1. إعادة تدريب على كل البيانات، بما فيها بيانات النهارده.
2. مقارنة التوقعات اللي اتبعتت فعلًا بالأسعار الحقيقية.
3. لو نسبة الإصابة الحية أقل من 52%، معامل الثقة بينزل (85% أو 60% أو 30%)، وتأثير الموديل في القرار بيقل لوحده، ولما الأداء يتحسن بيرجع.
4. لو جودة التدريب الجديد وقعت أكتر من 0.04 عن اللي قبله، بيتبعت تحذير للأدمن.

<a id="ar-glossary"></a>
## 📖 المؤشرات بكلام بسيط

| الاسم في الموقع | الاسم الفني | يعني إيه؟ |
|---|---|---|
| اتجاه السعر | EMA 20/50 | بنقارن متوسط السعر في آخر 20 يوم بمتوسطه في آخر 50 يوم. لو الأقصر أعلى يبقى السوق طالع، ولو أقل يبقى نازل. |
| قوة اندفاع السعر | MACD | السعر بيتحرك بنَفَس قوي ولا بدأ يهدى، زي عربية بتدوس بنزين ولا بتفرمل. |
| مؤشر الغلاء والرخص | RSI 14 | رقم من 0 لـ 100. فوق 70 يعني السعر طلع كتير وممكن ينزل، وتحت 30 يعني نزل كتير وممكن يطلع. |
| مكان السعر في نطاقه | Bollinger Bands | المدى الطبيعي اللي السعر بيتحرك فيه آخر 20 يوم. لما يلمس الحد الأعلى غالبًا يهدى، ولما يلمس الأدنى غالبًا يرتد. |
| مصر مقابل العالم | Local Premium | بنحوّل سعر الأونصة العالمي لسعر الجرام بالجنيه ونقارنه بسعر الصاغة. لو الفرق أكبر من العادي، السعر المحلي غالبًا ينزل يقرّب. |
| حركة آخر 6 ساعات | Intraday Momentum | اتجاه السعر من القراءات اللحظية. |

> الموقع فيه زرار **؟** جنب كل مؤشر بيعرض الشرح ده للزائر.

<a id="ar-bot"></a>
## 🤖 بوت تيليجرام

أي حد يفتح البوت ويدوس **Start** بيبقى مشترك، والأدمن بيوصله إشعار «👤 مشترك جديد».

| الأمر | لمين | بيعمل إيه |
|---|---|---|
| `/now` | الكل | السعر دلوقتي |
| `/report` | الكل | التقرير الكامل مع 3 رسومات |
| `/chart` | الكل | رسومات النهارده |
| `/predict` | الكل | توقع بكرة مع رسم |
| `/signal` | الكل | تحليل بيع ولا شراء مع العدّاد |
| `/accuracy` | الكل | دقة التوقعات اللي فاتت مقارنة بالواقع |
| `/site` | الكل | لينك الموقع |
| `/stop` و`/start` | الكل | إيقاف التقارير التلقائية أو تشغيلها |
| `/health` | 🔒 الأدمن | تقرير صحة موديل الذكاء الاصطناعي |
| `/stats` | 🔒 الأدمن | عدد المشتركين |
| `/broadcast نص` | 🔒 الأدمن | رسالة لكل المشتركين |

**الحماية:** حد أقصى 6 أوامر في الدقيقة لكل عميل. والتقارير التقيلة بتتبني مرة واحدة وتتوزع على الكل، والصور بتترفع مرة واحدة وبعد كده بتتبعت بالـ `file_id`. واللي يعمل بلوك بيتشال من القايمة تلقائيًا، والبوت بيتجاهل الجروبات.

<a id="ar-web"></a>
## 🌐 الموقع

بيشتغل مع البوت على **http://localhost:8000**.

| القسم | الفكرة |
|---|---|
| البداية | الشخصية قدام عملة ذهب سائلة (WebGL) بتعكس الضوء، وفقاعة كلام بتتغير، وأرقام بتدحرج، واسم صاحب الموقع. |
| الأسعار | كروت للعيارات فيها sparkline، ومؤشر بيوضح مكان السعر بين أدنى وأعلى سعر في اليوم. |
| حركة السعر | رسم SVG تفاعلي بـ crosshair: النهارده وأسبوع وشهر و3 شهور وسنة، والوقت بنظام 12 ساعة. |
| ميزان السوق | ميزان بيميل بفيزياء (spring) ناحية الشراء أو البيع، وجنبه شرح كل عامل. |
| سعر بكرة | شريط النطاق المرجّح عليه علامة للنهارده وعلامة لبكرة. |
| الحاسبة | تمن الشراء أو البيع لأي وزن. |
| وضع نهاري/ليلي | زرار ☀️/🌙 في الهيدر. الاختيار بيتحفظ في المتصفح، ولو الزائر مختارش بيتبع إعداد جهازه. الرسم والشخصية والميزان بيتظبطوا مع الوضعين. |
| سهم لأعلى | بيظهر بعد ما تنزل شوية، وحواليه حلقة بتتملي مع تقدمك في الصفحة. |

### ⚡ السرعة

| | قبل | بعد |
|---|---|---|
| `/api/live` | 55 ms | **4 ms** |
| حجم الصفحة (HTML + CSS + JS) | 65 KB | **22 KB** (GZip) |
| طلبات أول شاشة | 5 | **1** (`/api/bootstrap`) |
| الزيارة التانية | تحميل كامل | الملفات متخزنة في المتصفح |
| التوقع والتحليل | ممكن يستنى الموديل | بيتحدثوا في الخلفية، والزائر عمره ما يستنى |

### 🔌 الـ API

| المسار | الوصف |
|---|---|
| `GET /api/bootstrap` | كل بيانات أول شاشة في طلب واحد |
| `GET /api/live` | السعر الحالي والتغيرات |
| `GET /api/today` | قراءات النهارده للرسم |
| `GET /api/history?days=30` | السعر اليومي لعدد أيام |
| `GET /api/forecast` | توقع بكرة |
| `GET /api/signal` | تحليل بيع ولا شراء مع شرح العوامل |
| `GET /api/meta` | اسم البوت وصاحب الموقع |

<a id="ar-install"></a>
## 🚀 التثبيت والتشغيل

```bash
pip install -r requirements.txt
```

1. **اعمل البوت:** افتح [@BotFather](https://t.me/BotFather) وابعت `/newbot`، وخد التوكن.
2. انسخ `.env.example` باسم `.env` وحط التوكن في `TELEGRAM_BOT_TOKEN`.
3. ابعت `/start` للبوت، وبعدين شغّل الأمر ده وحط الرقم اللي يطلع في `TELEGRAM_CHAT_ID`:
   ```bash
   python main.py chatid
   ```
4. الإعداد (تحميل التاريخ، وتدريب الموديلات، ورسالة تجربة):
   ```bash
   python main.py setup
   ```
5. التشغيل الدائم:
   ```bash
   run.bat
   ```
6. اختياري: التشغيل التلقائي مع الويندوز:
   ```bash
   powershell -ExecutionPolicy Bypass -File install_autostart.ps1
   ```

<a id="ar-config"></a>
## ⚙️ الإعدادات (`.env`)

| المتغير | الافتراضي | الوصف |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — | توكن البوت |
| `TELEGRAM_CHAT_ID` | — | الـ chat id بتاع الأدمن |
| `SCRAPE_EVERY_SECONDS` | `60` | كل قد إيه يسحب السعر |
| `REPORT_HOURS` | `*` | ساعات التقرير للأدمن |
| `SUBSCRIBER_REPORT_HOURS` | `8-23` | ساعات التقرير للمشتركين |
| `PREDICTION_TIME` | `21:00` | ميعاد توقع بكرة |
| `SIGNAL_TIMES` | `10:00,16:00,21:05` | مواعيد التحليل |
| `RETRAIN_TIME` | `03:30` | ميعاد إعادة التدريب |
| `MODEL_REPORT_TIME` | `09:00` | تقرير صحة الموديل للأدمن |
| `RATE_LIMIT_PER_MIN` | `6` | حد الأوامر لكل عميل في الدقيقة |
| `WEB_ENABLED` | `1` | تشغيل الموقع |
| `WEB_HOST` | `127.0.0.1` | `0.0.0.0` عشان أجهزة الشبكة توصله |
| `WEB_PORT` | `8000` | بورت الموقع |
| `OWNER_NAME` | `الحسن جمال` | اسم صاحب الموقع |

<a id="ar-tree"></a>
## 🗂️ هيكل المشروع

```text
مشروع الذهب/
├── main.py                  ← نقطة التشغيل (run / setup / train / report / web …)
├── run.bat                  ← تشغيل دائم مع إعادة تشغيل تلقائي
├── install_autostart.ps1    ← تشغيل مع الويندوز
├── requirements.txt · .env.example
├── gold/
│   ├── config.py            ← كل الإعدادات
│   ├── db.py                ← SQLite (ticks, daily, predictions, signals, model_runs, subscribers)
│   ├── scraper.py           ← سحب الأسعار + التاريخ
│   ├── features.py          ← هندسة الخصائص والمؤشرات
│   ├── forecast.py          ← موديل توقع بكرة
│   ├── signals.py           ← موديل بيع ولا شراء + الشرح المبسط
│   ├── evaluation.py        ← التقييم الذاتي ومعاملات الثقة
│   ├── charts.py            ← رسومات تيليجرام
│   ├── report.py            ← بناء التقارير والبث للمشتركين
│   ├── bot.py               ← أوامر البوت والاشتراكات
│   ├── telegram_client.py   ← Telegram Bot API
│   ├── web.py               ← FastAPI للموقع
│   └── fmt.py               ← نظام 12 ساعة والتواريخ بالعربي
├── web/                     ← index.html · styles.css · app.js
├── brand/                   ← الشعار والشخصية (SVG/PNG) + ملفات التصدير
├── docs/screenshots/        ← صور الـ README
├── tests/                   ← test_dry_run.py · test_bot.py
├── data/                    ← gold.db + الرسومات + الموديلات (بتتعمل تلقائيًا)
└── logs/                    ← gold.log
```

<a id="ar-ops"></a>
## 🛠️ التشغيل اليومي والصيانة

```bash
python main.py report     # ابعت التقرير الساعي لنفسك دلوقتي
python main.py predict    # توقع بكرة
python main.py signal     # تحليل بيع ولا شراء
python main.py health     # صحة الموديل
python main.py train      # تدريب وتقييم ذاتي يدوي
python main.py export     # تصدير كل البيانات CSV في data/export
python main.py web        # تشغيل الموقع لوحده
python main.py repair     # فحص وإصلاح البيانات: أيام ناقصة، تكرار، أسعار فعلية للتوقعات
python main.py catchup    # تعويض المهام اللي فاتت يدويًا
```

### 😴 لما الجهاز ينام أو يتقفل
- **مهمة «التعويض» (`gold/maintenance.py`)** بتشتغل بعد التشغيل بدقيقتين وكل 30 دقيقة، وبتعوّض أي حاجة فاتت: السعر الرسمي للأيام الناقصة، وإعادة التدريب لو عدّى عليه أكتر من 20 ساعة، وتوقع بكرة لو عدّت 9 م ومتبعتش، وتقرير صحة الموديل.
- المهام اليومية ليها مهلة 6 ساعات: لو الجهاز صحي بعد ميعادها بشوية، بتتنفذ برضه.
- تقرير 12 بالليل بقى **ملخص اليوم اللي خلص**.
- الموقع بيقول للزائر بوضوح لو السعر مش لحظي: الشارة بتبقى «متوقف»، وبيظهر «آخر تحديث من ساعتين»، والشخصية بتقولها.
- ⚠️ **القراءات بالدقيقة وقت نوم الجهاز مش ممكن تترجع**، لأن المصدر مفيهوش تاريخ لحظي (بس سعر واحد لكل يوم، وده بيتجاب تلقائيًا). عشان كده الأفضل الجهاز يفضل صاحي.

- **اللوج:** `logs/gold.log` (بيتقسم تلقائيًا كل 5 MB).
- **إيقاف التشغيل التلقائي:** `Unregister-ScheduledTask -TaskName GoldPricesBot`
- **تعديل الشخصية:** عدّل `brand/mascot.svg`، وصدّر الصور من `brand/render-mascot.html`.

<a id="ar-deploy"></a>
## 🌍 النشر على النت

### الوضع الحالي: لينك فوري (شغال تلقائيًا)
- `gold/tunnel.py` بيشغّل `tools/cloudflared.exe` (النسخة الرسمية من Cloudflare، وتوقيعها اتأكد منه) مع البوت.
- اللينك على شكل `https://xxxx.trycloudflare.com` وبيتحفظ في `data/public_url.txt`.
- **اللينك بيتغير مع كل إعادة تشغيل**، والبوت بيبعتلك الجديد تلقائيًا على تيليجرام. والعملاء ياخدوه بالأمر `/site`، وكمان بيظهرلهم في رسالة الترحيب.
- لو cloudflared وقف، بيرجع يشتغل لوحده.
- بيستخدم بروتوكول `http2`، لأنه في الاختبار كان أسرع 3 لـ 5 مرات من `quic` على شبكات مصر.
- لإيقاف النشر: `TUNNEL_ENABLED=0` في `.env`.

> 💡 لو اللينك الجديد مش بيفتح من جهازك إنت بس، فده كاش DNS عند الراوتر. استنى شوية، أو غيّر DNS الجهاز لـ `1.1.1.1`. العملاء على شبكات تانية مش بيتأثروا.

### ☁️ على Render المجاني (من غير فيزا)
- `render.yaml` بيجهز خدمة واحدة مجانية فيها كل حاجة؛ اللينك ثابت: `https://<الاسم>.onrender.com`.
- هارد Render المجاني بيتمسح، فالداتا والموديلات بتتحفظ كل 10 دقايق في **ريبو GitHub خاص** (`DATA_REPO`) كـ Release، وبترجع لوحدها لما السيرفر يقوم (`gold/cloud_store.py`). لو الاسترجاع فشل، الرفع بيتقفل عشان منكتبش داتا فاضية فوق الحقيقية.
- البذرة الأولى من جهازك: حط `DATA_REPO` و`DATA_REPO_TOKEN` في `.env` وشغّل `python main.py cloud-backup`.
- السيرفر بيزور نفسه كل 5 دقايق عشان مايناموش؛ ويفضل كمان مراقب خارجي مجاني (cronjob.org أو UptimeRobot) على `/api/meta`.
- ⚠️ وقّف البوت على جهازك قبل ما Render يشتغل (تيليجرام مش بيسمح بنسختين).

### ☁️ على سيرفر مجاني 24/7 (من غير جهازك)
مجهّز في فولدر `deploy/` لأي سيرفر Ubuntu (مثلًا Oracle Cloud Always Free أو Google Cloud e2-micro):
```bash
bash deploy/push.sh ubuntu@<IP السيرفر> <مسار مفتاح SSH> [دومين اختياري]
```
- بيرفع الكود وقاعدة البيانات والموديلات وملف `.env`، ويشغّل `deploy/setup.sh` على السيرفر.
- **لينك ثابت مجاني بـ HTTPS** من غير شراء دومين: `https://<IP-بشرط>.sslip.io` (بيستخدم Caddy).
- المشروع بيشتغل كخدمة systemd: بيقوم مع الإقلاع، وبيرجع لوحده لو وقع، وبياخد نسخة احتياطية يومية من قاعدة البيانات (آخر 14 يوم في `/opt/gold/backups`).
- اللوج: `sudo journalctl -u gold -f` • إعادة التشغيل: `sudo systemctl restart gold`.
- ⚠️ بعد الرفع وقّف البوت على جهازك، لأن تيليجرام مش بيسمح لنسختين من نفس البوت.

### للينك ثابت باسمك (موصى بيه للعملاء)
1. **Named Tunnel:** اشتري دومين وضيفه على حساب Cloudflare مجاني، وبعدين `cloudflared tunnel login` و`cloudflared tunnel create gold`. ساعتها اللينك يفضل ثابت زي `lahza-gold.com`.
2. **سيرفر VPS:** انقل المشروع وشغّل `python main.py run`، وحط قدامه Nginx وشهادة HTTPS. وده الحل الوحيد اللي بيخلي الموقع شغال وجهازك مقفول.

<a id="ar-tests"></a>
## ✅ الاختبارات

```bash
python -m tests.test_dry_run   # كل الرسائل والرسومات من غير إرسال
python -m tests.test_bot       # 17 سيناريو بمستخدمين وهميين
```

<a id="ar-faq"></a>
## ❓ مشاكل شائعة

| المشكلة | الحل |
|---|---|
| البوت مش بيرد | اتأكد إن البرنامج شغال (`logs/gold.log`)، وإن التوكن صح. |
| مفيش تقرير بالليل للعملاء | ده مقصود. غيّر `SUBSCRIBER_REPORT_HOURS`. |
| «لسه مفيش توقعات اتقاس دقتها» | طبيعي في أول يومين، لأن كل توقع لازم يستنى يومه يخلص. |
| الموقع مش بيفتح من الموبايل | خلي `WEB_HOST=0.0.0.0` واستخدم IP الجهاز. |
| خط منقط في الرسم | الجهاز كان مقفول في الفترة دي، فمفيش قراءات. |

> ⚠️ **تنويه:** كل التوقعات والتحليلات آلية وإحصائية، وللمساعدة في القرار بس، **مش نصيحة استثمارية**.

</div>

---

<a id="en"></a>

# 🥇 Gold Moment by Moment — Egyptian Gold Prices

**Owner:** Alhassan Gamal

An end-to-end system that tracks gold prices in Egypt **every minute**, sends reports and charts on **Telegram**, forecasts **tomorrow's price** with machine learning, and answers **"is now a good time to buy or sell?"**. It also includes an interactive **website** for customers, built around an animated mascot.

## 📑 Contents
- [Features](#en-features) · [Architecture](#en-arch) · [AI models & accuracy](#en-ai) · [Indicator glossary](#en-glossary)
- [Telegram bot](#en-bot) · [Website](#en-web) · [Install](#en-install) · [Configuration](#en-config) · [Operations](#en-ops) · [Deploy](#en-deploy) · [Tests](#en-tests)

<a id="en-features"></a>
## ✨ Features

| | Component | What it does |
|---|---|---|
| 📡 | **Scraper** | Every 60 s it pulls 24k/21k/18k/14k gram prices, the gold pound, the ounce, and the gold-market USD rate from [golden-circle.net](https://golden-circle.net/ar/prices) via its JSON API, falling back to the HTML page if the API fails. |
| 🗄️ | **Storage** | SQLite holds every tick, daily prices since 2020 (2,500+ days), predictions, signals, training runs, and subscribers. |
| 📊 | **Hourly report** | A formatted message in 12-hour time plus three line charts (24/21/18) covering the day so far. |
| 🔮 | **Next-day forecast** | A LightGBM + ExtraTrees + Ridge ensemble, with an 80% likely range. |
| 🧠 | **Buy / sell analysis** | A −100…+100 score that blends ML classifiers with technical factors, explained in plain Arabic. |
| 🔁 | **Daily retrain + self-check** | Retrains on new data nightly, compares live predictions with reality, and automatically lowers its own weight when it's wrong. |
| 👥 | **Public bot** | One-tap subscription, automatic broadcasts, admin commands, and rate limiting. |
| 🌐 | **Website** | A market-reactive mascot, a WebGL molten-gold coin, a physics-based balance scale, an interactive chart, a calculator, light/dark themes (saved per visitor, follows the OS by default), and a back-to-top button with a scroll-progress ring. |

<a id="en-arch"></a>
## 🏗️ Architecture

```mermaid
flowchart LR
    GC[(golden-circle.net)] -->|every minute| SC[scraper]
    SC --> DB[(SQLite)]
    DB --> FE[features]
    FE --> FC[forecast]
    FE --> SG[signals]
    FC --> SG
    FC & SG --> EV[daily self-evaluation]
    EV -->|trust factors| FC & SG
    DB & FC & SG --> RP[reports + charts]
    RP --> TG[Telegram bot] --> U((admin + subscribers))
    DB & FC & SG --> WEB[FastAPI] --> SITE[website] --> V((visitors))
```

**Daily schedule (Cairo time):** scrape every minute · 03:00 history sync · 03:30 retrain + self-check · 09:00 model health (admin) · 10:00 / 16:00 / 21:05 buy-sell analysis · 21:00 next-day forecast · hourly report every hour (subscribers 08:00–23:00).

<a id="en-ai"></a>
## 🤖 AI models & honest accuracy (walk-forward, unseen data)

| Metric | Result |
|---|---|
| Next-day direction (last 365 days) | **≈ 59%** correct |
| Price error vs. "tomorrow = today" | About the same (daily gold moves are close to a random walk) |
| Big-rise classifier AUC (3 years) | **0.63** (worst 6-month window 0.55) |
| Big-drop classifier AUC (3 years) | **0.62** (worst 6-month window 0.58) |
| Confident "rise" calls | **42%** hit vs. 35% base rate |
| Confident "drop" calls | **36%** hit vs. 27% base rate |

The models predict the 24k next-day log-return. 21k and 18k are derived from fixed purity ratios, which keeps all three forecasts consistent. Horizons of 5, 10, and 20 days showed no stable edge, so the system focuses on the next day. If live accuracy drops below 52%, trust factors (85% / 60% / 30%) automatically dampen the model's influence until it recovers.

<a id="en-glossary"></a>
## 📖 Indicator glossary

| Site label (Arabic) | Technical name | Meaning |
|---|---|---|
| اتجاه السعر | EMA 20/50 | Short-term average vs. long-term average: is the market trending up or down? |
| قوة اندفاع السعر | MACD | Is the move gaining or losing momentum? |
| مؤشر الغلاء والرخص | RSI 14 | 0–100. Above 70 means overbought (may drop); below 30 means oversold (may bounce). |
| مكان السعر في نطاقه | Bollinger Bands | Where the price sits within its normal 20-day range. |
| مصر مقابل العالم | Local premium | The Egyptian price vs. the global ounce converted to EGP per gram. |
| حركة آخر 6 ساعات | Intraday momentum | Direction of the last 6 hours of minute ticks. |

<a id="en-bot"></a>
## 🤖 Telegram bot

Public: `/now` `/report` `/chart` `/predict` `/signal` `/accuracy` `/stop` `/start`
Admin only: `/health` `/stats` `/broadcast <text>`

Safeguards: a 6 commands/min per-user limit, cached heavy reports, images uploaded once and reused via `file_id`, auto-removal of users who block the bot, and private chats only.

<a id="en-web"></a>
## 🌐 Website & performance

The site runs with the bot at **http://localhost:8000**. API endpoints: `/api/bootstrap` (everything for the first screen in one call), `/api/live`, `/api/today`, `/api/history?days=N`, `/api/forecast`, `/api/signal`, `/api/meta`.

| | Before | After |
|---|---|---|
| `/api/live` | 55 ms | **4 ms** |
| Page weight (HTML + CSS + JS) | 65 KB | **22 KB** (GZip) |
| First-screen requests | 5 | **1** |
| Model endpoints | could block | refreshed in the background (stale-while-revalidate) |

<a id="en-install"></a>
## 🚀 Install

```bash
pip install -r requirements.txt
cp .env.example .env        # add TELEGRAM_BOT_TOKEN
python main.py chatid       # after sending /start to your bot → TELEGRAM_CHAT_ID
python main.py setup        # history + training + test message
run.bat                     # run forever (auto-restart)
```

Optional autostart on Windows logon: `powershell -ExecutionPolicy Bypass -File install_autostart.ps1`

<a id="en-config"></a>
## ⚙️ Configuration
All settings live in `.env`. See the table in the Arabic section or `.env.example` (bot token, admin chat id, schedule times, subscriber hours, rate limit, web host/port, owner name).

<a id="en-ops"></a>
## 🛠️ Operations

```bash
python main.py report | predict | signal | health | train | export | web
```

Logs are in `logs/gold.log`. Data is in `data/gold.db`. To edit the mascot, change `brand/mascot.svg` and re-export the images with `brand/render-mascot.html`.

<a id="en-deploy"></a>
## 🌍 Deploy
- **Current setup — instant public link:** `gold/tunnel.py` runs the official, signature-verified `tools/cloudflared.exe` alongside the bot and publishes a `*.trycloudflare.com` URL. The URL changes on every restart. The new one is saved to `data/public_url.txt`, sent to the admin on Telegram, and available to customers through `/site`. The tunnel auto-restarts and uses `http2`, which tested 3–5× faster than `quic` here. Disable it with `TUNNEL_ENABLED=0`.
- **Permanent domain:** create a Cloudflare named tunnel (`cloudflared tunnel login` → `cloudflared tunnel create gold`).
- **VPS:** `python main.py run` behind Nginx with HTTPS.

<a id="en-tests"></a>
## ✅ Tests

```bash
python -m tests.test_dry_run   # every message & chart, nothing sent
python -m tests.test_bot       # 17 simulated-user scenarios
```

> ⚠️ **Disclaimer:** All forecasts and analyses are automated statistical estimates meant to support decisions. They are **not financial advice**.

<p align="center"><img src="brand/logo-mascot-128.png" width="64"><br><sub>Built for <b>Alhassan Gamal</b> · لحظة بلحظة</sub></p>
