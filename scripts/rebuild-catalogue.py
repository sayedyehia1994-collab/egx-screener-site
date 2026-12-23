#!/usr/bin/env python3
"""rebuild-catalogue.py - one deterministic pass from the pristine catalogue to the served one.

Every earlier attempt mutated the served file in place, and each pass that ran on an already
filtered file silently dropped the rows an earlier pass had moved out. This driver always
starts from the pristine file and applies the same steps in the same order, so the result is
reproducible and the totals always add up.

STEPS
  1. reclassify the rows whose instrument was read from the example chart instead of the subject
  2. apply every measurement batch in order
  3. hold the description ports out of the graded list
  4. apply the cannot overrides that came from reading the source
  5. filter: stocks only, graded line at +0.40, tier two shelf, weak rows kept

USAGE
  python3 scripts/rebuild-catalogue.py --base ../work/out2/indicators_before_filter.json \
      --work ../work --out ../work/out2/indicators.json --csv scripts/indicator-results.csv
"""
import argparse, json, os, subprocess, sys

RECLASS = ('sC964a3T,9g9B9AO3,ugHzM4NL,aFoKRaW9,G95dt3YT,cnIDZdHx,2dczJLTP,wwEc15dp,'
           'TYaoUZnz,RhqyGZRa,lffdnPNU,FY7UcQA5,5QYtHorM,UvxnqGVA,dWwoEOUD,DunzAA3H,'
           '8aiFzuZq,wnpN0kbA')
BATCHES = ('res_batch5', 'res_batch6', 'res_batch7', 'res_batch7b', 'res_batch8',
           'res_batch9', 'res_batch10', 'res_w3', 'res_w2', 'res_w1', 'res_w4')
DESC_PORTS = ('9hJzElOK,AQZIHzhv,MZN8CIGL,12PrFd2Q,Ays45bdt,gcKT4xDB,HmncKUQc')
CANNOT = {'Devils Mark': 'مفيش شرط دخول: من الكود المصدري ده رسم، مش إشارة',
          "Howell US Treasury Devil's Cross (Slope vs Curvature)":
              'مفيش شرط دخول: منحنى عائد 2s10s، مش إشارة على سهم'}
# from worker 2's source reading: ids and the reason it gave, carried as written
CANNOT_IDS = {
    '4mbECk9l': 'التنبيهات بتقول مين اتحبس أو اتنضف من المتداولين، مفيش شرط دخول شراء في الكود',
    'KnUWA2Fb': 'محتاج بيانات 15 دقيقة (request.security على فريم 15) لشرط الفجوة والانعكاس',
    'M3hKh3wQ': 'تنبيهات على تقاطع الزخم والتماسك مع الصفر، مفيش شرط دخول شراء',
    'Shmfaawe': 'التنبيهات على كنس السيولة (BSL/SSL) بس، مفيش شرط دخول شراء',
    'mgVjUbW5': 'بيّبهّر كسر خط اتجاه مرسوم تلقائيًا، مفيش شرط دخول شراء',
    'V10U7iPk': 'بيّبهّر تشبع RSI بس، مفيش شرط دخول',
    'JZNTOutz': 'بيّبهّر تكوّن غرفة سعرية وانفراجها، مفيش شرط دخول',
    'hQIlPAym': 'محتاج اتفاق فريمات (request.security على فريمات تانية)، ومفيش شرط دخول في الكود',
    'vQPwIejk': 'خطوط تحذير على خسارة حساب، مفيش شرط دخول',
    'z7i8BBYb': 'بيتعرف على وتد ويكتبه على الشارت، مفيش شرط دخول',
    'qyLCDcBe': 'تقاطع التقلب مع متوسطه، مش شرط دخول',
    'QDdmlVN1': 'بيّبهّر تكون ضلع A-B-C، مفيش شرط دخول',
    '1CTsGFBO': 'شبكة عصبية بتّبهّر تعزيز العصبون، مفيش شرط دخول',
    '9wsRJUk9': 'محتاج مؤشر مرجعي (request.security على السوق) لقياس القوة النسبية',
    'ot2eWs4Q': 'بيحتاج توقيت جلسة الأوفرنايت لبناء الصندوق، مش متاح على الشمعة اليومية',
    'sqR6g3Bc': 'تنبيه على القرب من خط تتبع، مفيش شرط دخول',
    'p2UeQjnR': 'تأكيد سوينج على ZigZag، مش شرط دخول',
    'kefW7g6o': 'بيطلع تنبيه JSON لتقلب متوقع (HAR)، مفيش شرط دخول',
    'leJi6gdL': 'بيتعرف على نماذج سعرية ويّبهّرها، مفيش شرط دخول شراء',
    'lgvgyRmT': 'محتاج فريم أسبوعي (timeframe.isweekly) لبناء نطاقاته',
    '7pbzkkjZ': 'التنبيهات على ملامسة المستويات بس، ولافتة الشراء مفيهاش تنبيه',
    'b1AHaTUV': 'بيغيّر طول المتوسط اللي بيرسمه وبيّبهّر التغيير بس، مفيش شرط دخول شراء في الكود',
    'qTiMvM1h': 'تنبيه على نافذة زمنية (ساعة جان) بس، مفيش شرط سعر في الكود',
    'nK3hDadL': 'بيشتغل على بلوكات ساعات جوه اليوم، والشمعة اليومية ملهاش ساعات',
    'qzsIGZvW': 'أداة تنبيهات جاهزة على تقاطعات أي مصدر ومتوسط، مفيش قاعدة دخول خاصة بالسكربت',
    'hA6GNuSx': 'حاسبة حجم مركز وستوب وبتطلع JSON للتنبيه، مفيش شرط دخول',
    '6KaPknjI': 'محتاج عرض سوق أسترالي: request.security على 40 سهم ASX',
    'Zsdwvpxw': 'جدول قطاعات أسترالي: request.security على سموك ASX',
    'iw5sInV9': 'سكرينر أمريكي: فيد request.seed وبيانات مالية أمريكية وSPY',
    'jGeTpC4h': 'داشبورد ركود أمريكي على سلاسل FRED وSPY، مش على أسهم EGX',
    'iv3mqemo': 'محتاج فروق ائتمان أمريكية (FRED وSPY)، مفيش عمود ليه عندنا',
    'DJO2ZIkB': 'فيد كريبتو من Binance عبر request.security، بره النطاق',
    'sFoqsBgs': 'محتاج فوليوم جوه الشمعة (security_lower_tf) وOpen Interest',
    'hCCwLQ7G': 'محتاج Open Interest، مش موجود في اللوحة عندنا',
    'TbUXX6hg': 'محاكي شبكة أوامر: التنبيه بيقول الشبكة اشتغلت، مفيش شرط دخول شراء',
    'LZoTWuUH': 'حساب فلكي (ephemeris للكواكب)، مفيش شرط على سعر السهم',
    'J62Ok6P6': 'منحنيات ميل الكواكب، مفيش شرط دخول على السهم',
    'Dq7yt6Ru': 'أداة احتمالات على الكسر والاستعادة: التنبيهات بتقول الكسر حصل أو المستوى رجع، مفيش شرط دخول شراء في الكود',
    '1podaaUY': 'المستويات مكتوبة بالإيد في الإدخال (نيكلاين 644.50 وقاع 635.00) لشارت معين، مش شرط بيتحسب من السعر',
    '5zSeS584': 'مفيش شرط دخول: بيرسم بس',
    'vdtdetVX': 'مفيش شرط دخول: بيرسم بس',
    'mAA6BhH7': 'مفيش شرط دخول: بيرسم بس',
    'T410YmZA': 'قراية فوليوم بس، مفيش دخول شراء',
    'VebbKFt0': 'قراية فوليوم بس، مفيش دخول شراء',
    '4WzSddUl': 'قراية فوليوم بس، مفيش دخول شراء',
    '0NK6e9Po': 'مستويات جنى ربح، مفيش دخول شراء',
    'sqfKVbwJ': 'قراية فوليوم بس، مفيش دخول شراء',
    'imI6wCoC': 'فيد كريبتو (BTC hashrate)، بره النطاق',
    'FgFBAD3u': 'فيد كريبتو (funding rate)، بره النطاق',
    'kxzsL7If': 'دخول عشوائي في الاختبار، مش إشارة',
    'ADeRGidc': 'محتاج سلسلة SPY، مش عندنا',
    'kUCitW0R': 'ضخم جدًا أو محتاج محرك تاني',
    '85YaInLC': 'ضخم جدًا أو محتاج محرك تاني',
    'OkL2Iqb9': 'ضخم جدًا أو محتاج محرك تاني',
    'Ch2oZzcm': 'ضخم جدًا أو محتاج محرك تاني',
    'x0oPuNQT': 'ضخم جدًا أو محتاج محرك تاني',
    'Q7MEiN9': 'ضخم جدًا أو محتاج محرك تاني',
    'z4Vj9Pnl': 'ضخم جدًا أو محتاج محرك تاني',
    'U74MUAFO': 'ضخم جدًا أو محتاج محرك تاني',
    'Y96jBoWL': 'ممكن يتنقل بس إعادة حساب نافذة النسبة لكل شمعة بتعدي حد الوقت',
    'SV1V7tnk': 'أداة رسم، الكود نفسه بيقول مفيش إشارات دخول',
    '6BH0St3R': 'تصنيف فوليوم نسبي بلا شرط دخول شراء',
    'fuPhaAQf': 'بيرتب نسبة لقوة مقابل SPY، وSPY مش في اللوحة عندنا',
    '05krIkqn': 'انحراف على قناة انحدار مثبتة من تاريخ ثابت، بلا إشارة دخول في الكود',
    'g9vQFn8c': 'تعريف النطاق محتاج رحلة بين الربع الخارجي والربع التاني، والمحاكاة أعطت 11 إشارة في عشرين سنة',
    'vUUxTsgl': 'حد بيانات مش اختيار نقل: بروفايل الفوليوم بيتبني من فريم أصغر جوه كل شمعة يومية، فالسلسلة اليومية ملهاش توزيع يتاخد منه ذيل',
    'rg6RCOU3': 'بيتتبع الفجوات وبيّبهّر تكوّنها بس، مفيش شرط دخول شراء',
    '8jlDC4Xf': 'بيرسم أنماط هارمونيك بس، مفيش شرط دخول أو تنبيه في الكود',
    '6LpSWckc': 'دراسة حدث حوالين أطوار القمر، ومحتاجة تقويم قمري مش عندنا',
    '2GoPQGQE': 'محتاج كونستيتوينتس SOX الثلاثين (request.security على سوق تاني)، مش عندنا',
    'BwkduCWe': 'محتاج Open Interest، والسكربت نفسه بيقول إنه مايرسمش حاجة على الأسهم لغياب الفيد',
    'YN1iuT3P': 'بيصنّف تقلب السوق (هادي/عادي/عاصفة) بلا شرط دخول شراء',
    'ox6UUhOi': 'مقياس قوة ترند (ADX) بس، مفيش إشارة اتجاه للدخول',
    '5A7RKl7Q': 'مفيش أي إشارة في الكود، رسم بس',
    'DpdlMASB': 'السكربت نفسه بيقول إنه للبحث والتعليم ومابيدي إشارات شراء أو بيع',
    '8NJhcP7s': 'السكربت نفسه بيقول إنه مابينتجش إشارات شراء أو بيع',
    'KAWtDcs0': 'بيرسم فقاعات فوليوم بس، مفيش شرط دخول في الكود',
    '2uhNuurY': 'أداة رسم أشعة سوينج، مفيش إشارة دخول',
    'J2cVcbOc': 'بيتعرف على أشكال الشموع ويرسمها، مفيش شرط دخول',
    'eIpg3dJo': 'سكربت تعليمي عن فروق النسخ، مفيش إشارة تداول',
    'egER4uKx': 'حد بيانات: معدل الفوليوم الشراء والبيع بييجي من فريم أصغر جوه الشمعة (tvta.requestUpAndDownVolume)، والسلسلة اليومية ملهاش تفصيل جوه الشمعة',
    't8hwpcnU': 'بيرسم بس، مفيش شرط دخول في الكود',
    'xJXcUb6P': 'بيرسم بس، مفيش شرط دخول في الكود',
    'vvPhQQGD': 'بيرسم بس، مفيش شرط دخول في الكود',
    '5EVLqeu6': 'حاسبة حجم مركز وميزانية خسارة، السكربت نفسه بيقول إنه مابيدي إشارات',
    'lffdnPNU': 'يرسم شبكة أسعار مستديرة بس، بلا إشارة',
    'eaFWbyBE': 'إحصاء تفاعل الأسعار المستديرة، بلا شرط دخول في الكود',
    'p9urntBM': 'نطاقات مضبوطة على ساعة الأسبوع، ملهاش معنى على شمعة يومية',
}
# one rule published three times: keep the first, note the twins
CANNOT_DRAWING = {
    'Tu69YiBd': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'fTzKHK5U': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'XON5cbpe': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'EqyJqWSA': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'MNoaGbgQ': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'Cv6YIeIy': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'g2opr37e': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'oNIy8cAb': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '5Lb6ZLPx': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'aF0e6lT2': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'tnYeuMPR': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'B5alPHSB': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'XTglp3NU': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'BSAYWuhD': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '9wv6xeli': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'mqB3dADO': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'uODlrgj9': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'ShVRkDCG': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'LM6LoxAE': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '2r30NHCu': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '8eJLVJAq': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '5cWIRwBY': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'yM3Qp72j': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'cDXZ35s9': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'x1FoGdBY': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'JfQZd0QO': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'o1bkjHMi': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'mueZNQbq': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '1mbGQBMU': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '5fZDu2ZE': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '2bBVnW08': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'OxLq79Ah': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '9Y3IXFnM': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'STVhDQca': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'n4uM6e4o': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'bZCCr4dt': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'nLG0J2gk': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'D9aU07Yf': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'wxIyJM5o': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'ACmBANjQ': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'Y1oXOPPy': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '29pDRhKc': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'YoaY3Aa8': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    '2le3NM8e': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'ASBM80T4': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
    'BAb4pcfq': 'بيرسم أو بيطبع أرقام بس: مفيش alertcondition ولا plotshape ولا strategy.entry ولا alert() في المصدر',
}

UNREPRODUCIBLE = {
    '9x8zQNEz': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'C4ukhG7B': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'Pz4wgt4P': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'QS0AKjMf': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'QacHr3zD': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'f32tC1JZ': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'hkaxq2BB': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'idjMKQIF': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'kMkVYj2N': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'oRkidaBl': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
    'u0igi8zn': 'الكود اللي طلع الرقم مش موجود عندنا، فالرقم مش قابل لإعادة التشغيل',
}

DUPLICATES = {'RdDADdk0': 'W4GotYRG', 'JcYYJnn0': 'W4GotYRG',
              'sXBQDN4E': 'Dp1vgBXu',      # same sweep rule, worker 1 found both
              'aGDcf4pR': 'MAdeg6nk',      # same rule, identical figures
              'Urzp1QUL': 'LdRlQEAp'}      # Apex Cascade Suite vs Strategy: same params
                                           # (ST 14/3.0 + 30/5.5, EMA200), same cascade
                                           # entry and same state machine


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print('FAILED:', ' '.join(cmd[-4:]), r.stdout[-400:], r.stderr[-400:], file=sys.stderr)
        raise SystemExit(1)
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--csv', required=True)
    ap.add_argument('--asof', default='2026-12-22')
    ap.add_argument('--disposition', default='', help='JSON id -> {reason,name} to mark cannot')
    ap.add_argument('--catalogue-out', default='', help='also write the catalogue block to this path; this is the file the refresh pipeline reads and re-embeds into indicators.json')
    ap.add_argument('--intraday-batch', action='append', default=[],
                    help='closed intraday batch json applied after the grade filter; repeat for each batch, in order')
    ap.add_argument('--intraday-csv', default='scripts/indicator-results-intraday.csv')
    a = ap.parse_args()

    cur = a.out
    json.dump(json.load(open(a.base, encoding='utf-8')), open(cur, 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    print('base rows', len(json.load(open(cur, encoding='utf-8'))['catalogue']['rows']))

    print(run([sys.executable, 'scripts/reclassify-instruments.py', '--in', cur, '--out', cur,
               '--ids', RECLASS, '--reason',
               'The classifier keyed on the example instrument in the description instead of the '
               'subject the script measures.']).splitlines()[0])

    # rows that come from the usage-ordered scripts index rather than the 42 listing pages.
    # They join the same catalogue, keep the index's own category, and start as waiting rows.
    qr = os.path.join(a.work, 'queue-rows.json')
    if os.path.exists(qr):
        extra = json.load(open(qr, encoding='utf-8'))
        doc0 = json.load(open(cur, encoding='utf-8')); c0 = doc0['catalogue']
        have = {r['id'] for r in c0['rows']}
        nxt = max([r.get('n') or 0 for r in c0['rows']] + [0]) + 1
        added = 0
        for r in extra:
            if r['id'] in have:
                continue
            r = dict(r); r['n'] = nxt; nxt += 1
            c0['rows'].append(r); have.add(r['id']); added += 1
        if added:
            json.dump(doc0, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print('queue rows added', added)

    for b in BATCHES:
        p = os.path.join(a.work, b + '.json')
        if not os.path.exists(p):
            print('  missing batch, skipped:', b); continue
        run([sys.executable, 'scripts/apply-batch.py', '--results', p, '--catalogue', cur,
             '--out', cur, '--csv', a.csv, '--asof', a.asof, '--note',
             'مكتوب لسوق تاني واتظبط على اليومي هنا'])
        print('  applied', b)

    # per-row note: the batch note is a general one ("written for another market, adapted to
    # daily here"), which is wrong for a script that was never tied to a market. These rows
    # replace it with what the port actually does and does not carry.
    ROW_NOTES = {
        '31up9Ozt': 'سوبرترند مع فوليوم نسبي (Flux Charts) · فلتر الـKDE مقفول افتراضياً، فاللي فاضل هو سوبرترند '
                    'ATR ١٠ × ٣ والإشارة لما الإغلاق يعدّي خط السوبرترند لفوق · '
                    'مش منقول: حسابات KDE والفوليوم النسبي والشفافية على الشارت',
        'MyKmv8br': 'أوسيلاتور انحدار خطي (ChartPrime) · الرقم الخام للانحدار معكوس بإشارة سالبة ومطبَّع بـSMA وSTDEV على ١٠٠ شمعة · '
                    'الإشارة هي تقاطع الأوسيلاتور لفوق فوق قيمته قبل شمعتين وهو تحت -1.5 (ارتداد من تشبع بيعي) · '
                    'مش منقول: مستويات الإبطال والاتجاه واللون على الشارت',
        'aM3PRWEM': 'بريك أوت هيكل سعري (ChartPrime) · القمة السوينج بتبان بعد ٢٠ شمعة يمين، والدخول لما الهاي يعدّي '
                    'آخر قمة سوينج — مرة واحدة لكل قمة، وبعدها العلامة بتتقفل لحد قمة جديدة · '
                    'مش منقول: التارجت والستوب ١.٥×ATR وعلامة الفوليوم BOS/CHoCH وجانب البيع',
        'OXsSm5NV': 'أهداف الترند (AlgoAlpha) · سوبرترند بمعامل ١٢ وATR ٩٠، متوسط الفلترين العلوي والسفلي، '
                    'بعدين WMA ٤٠ وEMA ١٤ · الإشارة لما خط الترند يطلع لفوق وحالة الترند تتحول لصاعد · '
                    'مش منقول: مستويات الهدف الثلاثة والستوب ٥×ATR وإشارات الرفض المتتابع',
        'hb6J9iHI': 'اختراق ترندلاين مع أهداف (ChartPrime) · الترند بيتكوّن من آخر قمتين بيفوت (١٠ شمال / ٥ يمين) '
                    'والدخول لما الإغلاق يعدّي خط المقاومة الهابط لفوق · الكود بيمنع إشارة جديدة طول ما صفقة شغالة '
                    '(بتقفل عند هدف +20×Zband أو وقف -20×Zband) وأنا طبّقت نفس المنع · '
                    'مش منقول: جانب البيع ورسم الخطوط والأهداف على الشارت',
        'x1krAh2y': 'أوردر بلوك (Sonarlab / ClayeWeight) · البلوك الصاعد بيتكوّن لما ROC على ٤ شموع يعدّي +28%، '
                    'وبيتشال لما الإغلاق ينزل تحت قاعه · المؤلف بينبّه طول ما السعر جوه البلوك، وأنا قست أول شمعة السعر '
                    'ترجع تدخل البلوك من فوق (low < قمة البلوك) كدخول · مش منقول: جانب البيع والبلوكات الهابطة والتنبيه المتكرر',
        'gY4ilk5N': 'زيج زاج مبني على المومنتوم (Peter_O) · الافتراضي في الكود QQE مش MACD · الإشارة هي Long: '
                    'انقلاب QQE لفوق، ومش بيتحسب لو الانقلاب الهابط اللي قبله جه قبل آخر تشبع بيعي على RSI(5) (فلتر «force down» بتاع المؤلف) · '
                    'ميزتها قصيرة الأفق: +0.67 على ٢-٦ جلسات وبتهدا لـ+0.23 (t 1.25) على ٤٠ جلسة · '
                    'مش منقول: وقف الخسارة والهدف (200) والستوب على آخر بيفوت وجانب البيع والزيج زاج المرسوم نفسه',
        'sxZRzQzQ': 'دايفرجنس على متوسط (open+high+low+close)/4 بمحاور ٥ يمين و٥ شمال ونطاق ٥-٦٠ شمعة · '
                    'الإشارة هي الدايفرجنس الصاعد العادي: قاع مؤشر أعلى من القاع السابق والسعر قاع أدنى، ومتأكد بعد ٥ شموع من القاع · '
                    'مش منقول: الدايفرجنس الخفي والهابط وخيار الرسم على السعر',
        'hMJl6kNC': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي «master buy»: أي واحد من أربع تريجرات (انقلاب '
                    'سوبرترند، تقاطع ٩/٢١، كسر قمة/قاع سوينج، تقاطع RSI ٥٠) مع فلتر ٩ فوق ٢١ والسعر فوق VWAP وRSI فوق ٥٠ · '
                    'مش منقول: الفجوات ومحاور فيبوناتشي اليومية والستوب والأربع أهداف وجانب البيع',
        '9TkW2vfo': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي بداية اتجاه السرعة الصاعد · مش منقول: جانب البيع '
                    'وخطوط التتبع والمقاطع وحالات التوقف والضعف وتلوين الشموع',
        'rn9oyS7C': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي قفلة فوق حد النطاق الداخلي العلوي ٩٥٪ · '
                    'مش منقول: جانب البيع والمرجع الجاوسي ووضع الـVaR والتغطية التجريبية وعلامات الذيل الخارجي والـHUD',
        'VW50jcG8': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي تقاطع فرق احتمالات لمس هدف ١ ATR فوق ٢٠ نقطة · '
                    'مش منقول: أهداف النسبة المئوية وجدول المعلومات والرجوع لكل الحالات (هنا مفيش قراءة تحت ٢٠ مشاهدة) والرسم ووضع الإشارة على كل شمعة',
        'mb8SgcRX': 'النص الأصلي مش مربوط بسوق معين · إعدادات الأسهم: شراء عند ٩ أصوات من ١٨ · '
                    'مش منقول: البيع لحد النصيب الدايم لما الـ١٨ كلهم يطفوا، وإعداد الكريبتو، وسقف الحجم على التقلب، والعمولة والانزلاق، وتاريخ بداية الحساب ٢٠١٨',
        'LdRlQEAp': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي اللحظة اللي الكاسكيد بيشتغل فيها والسعر فوق ٢٠٠ إيما · '
                    'مش منقول: إدارة الصفقة (الخروج عند انقلاب السريع) وحجم المركز بمستهدف تقلب ٧٠٪ وجانب البيع ونافذة الباكتست',
        'VjWnL2Hx': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي كسر بنية السوينج لفوق (BOS أو CHoCH) على طول ٢٥ · '
                    'مش منقول: البنية الداخلية ٥ وبلوكات الأوامر والفجوات والقيعان المتساوية والسحب ومستويات اليوم والأسبوع والزونات والرسم',
        'I7Evdri0': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي موجة 3 الصاعدة بس · مش منقول: جانب البيع '
                    'وتنبيه الموجة 2 وتنبيه الانعكاس والرسم واللافتات',
        'gOBJGB3w': 'النص الأصلي مش مربوط بسوق معين · الفريم الأسبوعي اتبني هنا كمجموعات ٥ جلسات متتالية · '
                    'مش منقول: إدارة الصفقة نفسها (الستوب و3R والتريلينج و30 جلسة و3 جلسات كولداون) وحجم المركز وجانب البيع',
        'HkasP5Bf': 'النص الأصلي مش مربوط بسوق معين · الإشارة هي أول لمسة لمنطقة طلب متوافقة (بلوك أوامر '
                    'متداخل مع فجوة سعرية) · مش منقول: جانب العرض والمربعات ونسبة الامتلاء واللافتات',
        'jDxCuBsa': 'النص الأصلي مش مربوط بسوق معين · الفريم الأعلى (٤× الفريم = ٤ أيام) اتبني هنا من ٤ '
                    'شموع يومية متتالية وبيتقرأ متأخر جروب واحد · مش منقول: جانب البيع والأقواس ولوحة الأوزان',
        'r6dAP7yi': 'سوبرترند كلاسيكي (KivancOzbilgic) · ATR 10 و3.0 مع طريقة ATR الحقيقية · الإشارة هي '
                    'لحظة انقلاب الاتجاه لفوق (إغلاق فوق الحد السفلي لشمعة اللي قبلها) · المؤلف نفسه عامل '
                    'تنبيه على نفس الشرط · مش منقول: التلوين وجانب البيع',
        'OQx7vju0': 'ماكد كلاسيكي (ChrisMoody) 12/26/9 · الإشارة هي تقاطع خط الماكد فوق خط الإشارة (النقط '
                    'اللي المؤلف بيرسمها) · سwitch الفريمات في النص افتراضيًا على فريم الشارت، فده ماكد يومي · '
                    'مش منقول: ألوان الهيستوجرام وألوان الخط وجانب البيع',
        'DkE7UniD': 'كسر هيكل السوق (EmreKb) · زيجزاج 9 شمعات وعامل فيبو 0.33 · الإشارة هي تحوّل '
                    'حالة السوق لصالح الشراء لما القمة الجديدة تسبق اللي قبلها بأكتر من 0.33 من المسافة · '
                    'المؤلف عامل تنبيه على نفس التحوّل · مش منقول: مربعات الأوردر بلوك واختباراتها ورسم '
                    'الزيجزاج وجانب البيع',
        'og7JPrRA': 'ويليامز فيكس فيكس (ChrisMoody) · الفترة 22 والبولينجر 20 و2.0 والنسبة المئوية 0.85 · '
                    'الإشارة هي أول شمعة تدخل منطقة الخوف (wvf فوق الباند العلوي أو فوق أعلى ٨٥٪ من آخر ٥٠ '
                    'شمعة) · المؤلف بيلوّن الشمعة نفسها · مش منقول: خط النسبة السفلي ورسم الباندات والخروج',
        'n8ss8BID': 'UT Bot Alerts (QuantNomad) · ATR 10 ومفتاح 1.0 · الإشارة هي كسر السعر لمؤشر الوقف '
                    'المتحرك لفوق (الشمعة اللي بتقفل فوقه أول مرة) · مش منقول: وضع الهيكين آشي وتلوين '
                    'الشمعات وجانب البيع',
        '2KE8wTuF': 'ويڤ تريند (LazyBear) · قناة 10 ومتوسط 21 ومستوى التشبع −53 · المؤلف مش منزّل إشارة، '
                    'فالدخول المقاس هو تقاطع الخط الأول فوق التاني وهو تحت مستوى التشبع — ده تفسيري للاستخدام '
                    'الشائع مش سطر في النص · مش منقول: جانب التشبع الشرائي والمساحة والخروج',
        'Ej53t8Wv': 'قنوات دعم ومقاومة (LonesomeTheBlue) · بيفتكس 10 على الجانبين وعرض القناة 5% من مدى 300 '
                    'شمعة وأقوى ٦ قنوات في آخر 290 شمعة · الإشارة هي كسر سقف قناة مقاومة بالإغلاق والسعر مش '
                    'جوه أي قناة، والمؤلف عامل تنبيه على نفس الشرط · انحراف واحد: النص بيحتفظ بكل الفتكس في '
                    'آخر 290 شمعة وأنا باحتفظ بأحدث ٢٤ (عشان السرعة على الأسهم اللي بتفتكس كل شمعة) · مش '
                    'منقول: رسم الصناديق والمتوسطات وكسر الدعم وإعادة الاختبار',
        'Uz2AJ0i4': 'صناديق دعم ومقاومة على الفوليوم (ChartPrime) · لوكباك 20 وفلتر فوليوم 2 وعرض الصندوق '
                    '1 ATR(200) · المقاومة بتتحدد من قمة فتكة مع دلتا فوليوم تحت أدنى قيمتين، والإشارة هي '
                    'كسر سقف صندوق المقاومة (لو اخترق السقف) — ده الحدث اللي المؤلف بيلوّن عنده الصندوق '
                    'أخضر · مش منقول: رسم الصناديق وألوانها وجانب الدعم وأحداث الرفض',
        'VTPMMOrx': 'ADX وDI (BeikabuOyaji) · طول 14 وحد 20 · الأرقام من النص نفسه (تمهيد ويلدر للـTR '
                    'وDM والـDX) · المؤلف بيرسم الخطوط وما بيعملش إشارة، فالدخول المقاس هو القراءة '
                    'المتعارف عليها: DI+ يقطع فوق DI− والـADX فوق ٢٠ — ده تفسيري مش سطر في النص · '
                    'مش منقول: جانب البيع والخروج',
        'R8g2YHdg': 'مكتشف أوردر بلوك (Experimental) · ٥ شمعات لاحقة وحد حركة 0% · الحدث هو شمعة حمراء قبل ٦ '
                    'شمعات وبعدها ٥ شمعات خضراء · المؤلف نفسه كاتب على التنبيه «This is NOT a BUY signal»، '
                    'فاللي بيتقاس هنا هو حدث الاكتشاف بتاعه مش إشارة شراء · مش منقول: خطوط المستويات ولوحة '
                    'المعلومات ووضع الويكس والأوردر بلوك الهابط',
        'zX3fvduH': 'TMA Overlay · الإشارة هي شمعة الابتلاع الشرائية اللي المؤلف عامل عليها التنبيه نفسه '
                    '(افتتاح تحت إغلاق اللي قبله وتحت افتتاحه، وإغلاق فوق افتتاح اللي قبله) · مش منقول: خط '
                    'TMA وألوانه وجانب البيع',
        'OQs2lVvr': 'متوسطات متحركة (ChrisMoody) · الافتراضي SMA 20 وSMA 50 على فريم الشارت · الإشارة '
                    'هي تقاطع المتوسط الأسرع فوق الأبطأ (النقط اللي النص بيرسمها) · مش منقول: الخمس أنواع '
                    'متوسطات التانية وتنعيم الألوان واختيار الفريم وجانب البيع',
        'vcsWo8mh': 'أنماط شموع · ترند ٥ شمعات · الإشارة هي نمط الابتلاع الشرائي اللي المؤلف عامل عليه '
                    'تنبيه (السابقة حمراء والحالية خضراء وإغلاقها فوق افتتاح السابقة وجسمها أكبر) · مش منقول: '
                    'الدوجي والهارامي والبيرسينج والمطرقة والشهاب والأنماط الهابطة',
        'WhBzgfDu': 'تصنيف لورنتزي (jdehorty) · ٥ خصائص (RSI 14 وWaveTrend 10/11 وCCI 20 وADX 20 وRSI 9) '
                    'وتسميات من إشارة عائد ٤ جلسات وبحث KNN في فضاء لورنتزي على ٢٠٠٠ شمعة و٨ جيران، مع '
                    'فلاتر التقلب والنظام وADX وفلاتر الكيرنل · عينة ١٠٠ سهم سائل من ٢١٠ (النافذة الكاملة 2000) '
                    '— اختيارهم بالسيولة (وسيط قيمة التداول) مش بالنتيجة، والقاعدة محسوبة على نفس الـ١٠٠ · '
                    'مش منقول: الخروج الديناميكي ولوحة الإحصاءات وجانب البيع',
        'Hvk5WzPi': 'قنوات اختراق (AlgoAlpha) · تطبيع 100 وطول كشف 14 و«إغلاق قوي» شغال · القناة بتتكوّن لما '
                    'الحد العلوي يقطع فوق السفلي ومدة القناة أكبر من ١٠ شمعات، والاختراق هو أول شمعة يقفل '
                    'جسمها فوق سقف القناة — ده نفس تنبيه المؤلف · مش منقول: مقياس دلتا الفوليوم (محتاج '
                    'فوليوم داخلي مش موجود على اليومي) ورسم الصناديق والاختراق الهابط',
        'Qt7fqntR': 'احتمالات الاختراق (Zeiierman) · خطوة ١٪ وخمس خطوط · السكربت بيعدّ كام مرة الشمعة الخضراء '
                    'أو الحمراء بيتجاوزها الهاي أو اللو، وبيطلع منه ميل صاعد أو هابط، والتنبيه بتاعه بينطق '
                    'الميل ده كل شمعة · الإشارة المقاسة هي الشمعة اللي الميل بيتحول فيها لصاعد · مش منقول: '
                    'جدول المستويات والتسميات وسلّم النسب فوق المستوى الأول ولوحة الباكتست بتاعته',
        'qIKR3tbN': 'فيبوناتشي بولينجر باندز · طول 200 وhlc3 ومعامل 3.0 · الأرقام كلها من النص (vwma للوسط '
                    'و3 انحرافات) · المؤلف بيرسم ١٢ خط وما بيعملش إشارة، فالدخول المقاس هو القراءة '
                    'المتعارف عليها: الإغلاق يرجع فوق أدنى باند بعد ما كان تحته — ده تفسيري مش سطر في '
                    'النص · مش منقول: باقي الباندات وتعبئتها والخروج',
        'AqXxNS7j': 'شاندلير إكزت (everget) · ATR 22 ومعامل 3.0 والحدود من الإغلاق · الإشارة هي انقلاب '
                    'الاتجاه للشراء (إغلاق فوق الوقف القصير السابق) · مش منقول: رسم الوقف والتلوين وجانب البيع',
        '48ZWvclR': 'أربع متوسطات أسّية 20/50/100/200 · النص بيرسمهم بس وما بيعملش إشارة، فالدخول المقاس '
                    'هو EMA20 يقطع فوق EMA50 — ده تفسيري مش سطر في النص · مش منقول: 100 و200 والخروج',
        'L0AIiLvH': 'بيفوت سوبرترند · فترة الفتكة 2 ومعامل ATR 3 وفترة 10 · المركز وزن مرجّح للفتكس '
                    'والباندات حواليه، والإشارة هي تحوّل الاتجاه لصالح الشراء — نفس تنبيه المؤلف · مش منقول: '
                    'لافتات الفتكس وخط المركز وجانب البيع',
        'o50NYLAZ': 'ألفا تريند (KivancOzbilgic) · معامل 1.0 وفترة 14 وبيانات فوليوم متاحة · المؤشر بيمشي مع '
                    'low−ATR أو high+ATR حسب MFI فوق ٥٠، والإشارة هي تقاطعه فوق قيمته قبل شمعتين — ده '
                    'تنبيه BUY بتاع المؤلف · مش منقول: التلوين وجانب البيع',
        'GE7tSQK1': 'سلينج شوت (ChrisMoody) · EMA 38 سريع و62 بطيء · الدخول المحافظ هو السريع فوق البطيء '
                    'وإغلاق امبارح تحت السريع والنهاردة فوقه · مش منقول: الدخول العدواني ومثلثات الاتجاه '
                    'وحروف B/S',
        'CLk71Qgy': 'سوبرترند متكيّف (AlgoAlpha) · ATR 10 ومعامل 3 وتدريب 100 شمعة · كل شمعة بيصنّف آخر '
                    '١٠٠ قيمة ATR لثلاث مجموعات k-means وبيستخدم مركز المجموعة كـATR للسوبرترند · الإشارة هي '
                    'تحوّل الاتجاه لصالح الشراء (crossunder(dir,0) اللي المؤلف عامل عليه التنبيه) · مش منقول: '
                    'التلوين واللافتات وجدول المجموعات وتنبيهات تقلّب التقلب',
        'n8AGnIZd': 'دايفرجنس على ١٠ مؤشرات (LuxAlgo) · بيفت ٥ شموع و١٠ بيفتات و١٠٠ شمعة كحد أقصى · '
                    'الإشارة هي تنبيه «Positive Divergence Detected» (منتظم + مخفي) لما أي مؤشر من العشرة '
                    'يعمل دايفرجنس إيجابي مؤكد · المؤلف مش بينشر دخول شراء، ده تنبيه رصد، فالمقاس هنا هو '
                    'التنبيه نفسه · مش منقول: الخطوط واللافتات وعدّاد الدايفرجنسات',
        'va09eWAp': 'دعم ومقاومة ديناميكية (LonesomeTheBlue) · بيفت ١٠ شموع وعرض قناة ١٠٪ و٢٠ بيفت و٥ مستويات · '
                    'الإشارة هي تنبيه «Resistance Broken»: إغلاق النهاردة فوق منتصف مستوى مقاومة وكان إغلاق '
                    'امبارح تحته · مش منقول: تنبيه كسر الدعم (ده بيع) والخطوط واللافتات',
        'EvkXjgyw': 'مكتشف اختراق (LonesomeTheBlue) · بيفت ٥ شموع و٣٪ عرض قناة و٢٠٠ شمعة كحد أقصى · '
                    'الإشارة هي تنبيه «Breakout»: إغلاق فوق قمة قناة اتلمست مرتين على الأقل في آخر ٢٠٠ شمعة '
                    'وكان الافتتاح جواها · مش منقول: تنبيه الاختراق لتحت (Breakdown) والخطوط',
        'S2ClgBm5': 'دعم ومقاومة على أساس الحجم (Lij_MC) · فريم اليومي · القمة بتتأكد لما تكون أعلى من شمعتين '
                    'قبلها وأعلى من شمعتين بعدها وفوليوم شمعة القمة أعلى من متوسط ٦ شموع · الإشارة هي تنبيه '
                    '«Price Breaks Resistance»: إغلاق يعدّي آخر قمة مؤكدة · مش منقول: تنبيهات الدعم والزونات '
                    'والفريمات الأعلى (أسبوعي وشهري)',
        'Msm4SjwI': 'Cipher B (VuManChu) · ويف ترند ٩/١٢/٣ على hlc3 ومستوى تشبع -٥٣ · الإشارة هي تنبيه '
                    '«Buy (Big green circle)»: تقاطع wt1 فوق wt2 وهو تحت -٥٣ · مش منقول: دوائر البيع '
                    'والتشبع الشرائي والدايفرجنس والسومي فلاج',
        'hg92pFwS': 'هال متحرك (InSilico) · HMA بطول ٥٥ (نص الطول ٢٧ وجذر ٧) · الإشارة هي تنبيه «Hull trending up»: '
                    'خط الهال يعدّي خط الهال بتاع شمعتين قبلها · مش منقول: نسخ EHMA/THMA والفريم الأعلى والتلوين',
        'zVhoDQME': 'أوبتيمIZED ترند تراكر (KivancOzbilgic) · VAR (CMO) بطول ٢ و١.٤٪ · الإشارة هي تنبيه '
                    '«GREEN ALERT»: خروج OTT أخضر (تقاطع OTT[2] فوق OTT[3]) · مش منقول: تنبيهات الدعم والتنبيهات الحمراء',
        'bcWGvngm': 'تقاطع متوسطات (ChartArt) · EMA 50 وEMA 100 على الفريم الحالي · الإشارة هي سهم Buy: '
                    'تقاطع صاعد للـ50 فوق الـ100 وإغلاق النهاردة أعلى من إغلاق امبارح · مش منقول: خيارات '
                    'SMA/WMA/الانحدار والفريم الأعلى',
        'pB5nv16J': 'قنوات السلاحف (KivancOzbilgic) · قناة دخول ٢٠ شمعة وقناة خروج ١٠ · الإشارة هي Long Entry: '
                    'الهاي بيلمس أو يعدّي أعلى قناة الدخول، وشرط الترتيب إن الخروج كان أقرب من الدخول السابق · '
                    'مش منقول: خطوط الاتجاه والخروج والسهم الأحمر (بيع)',
        'I6ZhnRNd': 'إشارة بيع/شراء بمتوسطين (EMA 5 و13) · الإشارة هي تنبيه «BUY Signal»: تقاطع صاعد للمتوسطين '
                    'مع شمعة خضراء (إغلاق أعلى من الافتتاح)، وبيتجاهل الإشارة لو فيه صفقة شراء شغالة بالفعل · '
                    'مش منقول: إدارة الصفقة (وقف الخسارة وأهداف الربح) وتنبيهاتها',
        'XFr7xHqZ': 'تقاطع MACD (ChrisMoody، نسخة V2) · ١٢/٢٦/٩ على الإغلاق · الإشارة هي تنبيه «MACD Crosses Up»: '
                    'خط MACD يعدّي خط الإشارة لفوق · مش منقول: التنبيه المشروط بأن MACD فوق الصفر والفريم الأعلى',
        'q23anHmP': 'فلتر المدى (نسخة VuManChu من Range Filter) · مدى ٢٠ شمعة ومعامل ٣.٥ · الإشارة هي «Buy Signal»: '
                    'السعر فوق الفلتر والفلتر طالع، وأول إشارة بعد ما كان السعر تحته · مش منقول: التلوين والنطاقات',
        '7R6ZxyZu': 'إشارات QQE (colinmck) · RSI ١٤ ونعومة ٥ وعامل ٤.٢٣٨ · الإشارة هي تنبيه «Long»: أول شمعة '
                    'يقطع فيها السعر خط QQE لفوق · مش منقول: إشارة البيع والخطوط',
        'efXI515C': 'قناة انحدار خطي (LonesomeTheBlue) · ١٠٠ شمعة وانحراف ٢ · الإشارة هي تنبيه «Up trend»: ميل '
                    'الانحدار يقلب موجب · مش منقول: رسم القناة وفيبوناتشي وكسر القناة',
        'iN9FTv45': 'النسخة القديمة (v3) من «Divergence for Many Indicators» · بيفت ٥ شموع و١٠ بيفتات و١٠٠ شمعة · '
                    'الإشارة هي تنبيه «Positive Divergence»: أي مؤشر من العشرة يعمل دايفرجنس إيجابي منتظم مؤكد '
                    '(النسخة v3 مش بتشمل المخفي افتراضيًا) · المؤلف مش بينشر دخول شراء، ده تنبيه رصد · '
                    'مش منقول: الخطوط واللافتات وعدّاد الدايفرجنسات',
        'whJATyGU': 'UT Bot (HPotter) · وقف متحرك بمعامل ٣ × ATR ١٠ · الإشارة هي تنبيه «UT BOT Buy»: إغلاق يعدّي '
                    'الوقف المتحرك لفوق · مش منقول: تلوين الشموع وإشارة البيع',
        'llhVjhA5': 'متوسط VIDYA متكيّف (BigBeluga) · طول ١٠ وزخم ٢٠ وATR ٢٠٠ ×٢ · الإشارة هي علامة «Trend Up»: '
                    'إغلاق يعدّي النطاق العلوي لأول مرة بعد ما كان الاتجاه هابط · مش منقول: الشموع والنقاط المحورية',
        'VLWVV7tH': 'سوبرترند (everget) · ATR ٢٢ ومعامل ٣ على hl2 · الإشارة هي تنبيه «SuperTrend Buy»: تحوّل '
                    'الاتجاه لصالح الشراء · مش منقول: التلوين وإشارة البيع',
        'U1SJ8ubc': 'هالف ترند (everget) · سعة ٢ وانحراف قناة ٢ مع ATR ١٠٠/٢ · الإشارة هي تنبيه «HalfTrend Buy»: '
                    'تحوّل الاتجاه لصالح الشراء · مش منقول: القنوات وإشارة البيع',
        'TpUW4muw': 'QQE MOD · RSI ٦ ونعومة ٥ وعامل ٣ · الإشارة هي تنبيه «Primary RSI Cross Above Zero»: '
                    'خط RSI الناعم يعدّي ٥٠ · مش منقول: إشارات العمود وQQE التاني',
        'IAssyObN': 'موفليم دبليو (KivancOzbilgic) · سلسلة WMA بأطوال ٣/٥/٨/١٣/٢١/٣٤ · الإشارة هي تنبيه '
                    '«MAVW BUY»: الخط يقلب صاعد بعد هبوط · مش منقول: التلوين والنسخة القديمة',
        '0vn4HZ7O': 'QQE (KivancOzbilgic) · RSI ١٤ ونعومة ٥ وعامل ٤.٢٣٦ · الإشارة هي تنبيه «QQE BUY SIGNAL»: '
                    'الخط السريع يعدّي البطيء لفوق · مش منقول: التلوين وإشارة البيع وتنبيه تقاطع ٥٠',
        'QoUmKd1H': 'ترند بأهداف (BigBeluga) · متوسط ١٠ على الهاي واللو مع نطاق ATR ٢٠٠/٢٠٠×٠.٨ · الإشارة هي سهم صاعد: '
                    'إغلاق يعدّي النطاق العلوي لأول مرة · مش منقول: خطوط الأهداف والوقف واللافتات',
        'r2aZvj57': 'فلتر مدى مزدوج (colinmck) · فلترين ٢٧×١.٦ و٥٥×٢ ومتوسطهم · الإشارة هي «Long»: السعر فوق الفلتر '
                    'والفلتر طالع، وأول إشارة بعد ما كان السعر تحته · مش منقول: النطاقات والتلوين',
        'ndTQ9Kuc': 'النص الأصلي مش مربوط بسوق معين · الفريمين التانيين (60 و240 دقيقة) تحت اليومي '
                    'فمش شغالين هنا · الإشارة كلها من فريم اليومي',
        'nqQ1DT5a': 'النص الأصلي مش مربوط بسوق معين · المؤلف مش منزّل إشارة ولا تنبيه في السكربت، فالدخول '
                    'المقاس هو خروج السكويز والمومنتيوم موجب وصاعد (سكويز امبارح وفكّ النهاردة وval فوق صفر '
                    'وفوق اللي قبله) — ده تفسيري للاستخدام الشائع مش سطر في النص · الانحراف في النص مضروب في '
                    'multKC 1.5 مش في mult 2.0 فالمعامل ٢ مش شغال، سيبتها زي ما نزلت · مش منقول: ألوان '
                    'الهيستوجرام وجانب البيع والخروج',
    }
    docn = json.load(open(cur, encoding='utf-8'))
    n_note = 0
    for r in docn['catalogue']['rows']:
        nt = ROW_NOTES.get(r['id'])
        if nt and r['state'] == 'measured':
            r['line'] = (r.get('line') or '').replace(
                'مكتوب لسوق تاني واتظبط على اليومي هنا', nt)
            n_note += 1
    if n_note:
        json.dump(docn, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('row notes replaced', n_note)

    if a.disposition and os.path.exists(a.disposition):
        dis = json.load(open(a.disposition, encoding='utf-8'))
        doc = json.load(open(cur, encoding='utf-8')); hit2 = 0
        for r in doc['catalogue']['rows']:
            d = dis.get(r['id'])
            if d and r['state'] != 'measured':
                r['state'] = 'cannot'; r['verdict'] = 'cannot'; r['line'] = d['reason']; hit2 += 1
        json.dump(doc, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print('disposition cannots applied', hit2, 'of', len(dis))

    print(run([sys.executable, 'scripts/hold-description-ports.py', '--in', cur, '--out', cur,
               '--ids', DESC_PORTS]))

    doc = json.load(open(cur, encoding='utf-8'))
    hit = 0
    for r in doc['catalogue']['rows']:
        if r['id'] in CANNOT_DRAWING:
            r['state'] = 'cannot'; r['verdict'] = 'cannot'; r['line'] = CANNOT_DRAWING[r['id']]; hit += 1
        if r['id'] in CANNOT_IDS:
            r['state'] = 'cannot'; r['verdict'] = 'cannot'; r['line'] = CANNOT_IDS[r['id']]; hit += 1
        if r['name'] in CANNOT:
            r['state'] = 'cannot'; r['verdict'] = 'cannot'; r['line'] = CANNOT[r['name']]; hit += 1
    json.dump(doc, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('cannot overrides applied', hit)

    print(run([sys.executable, 'scripts/filter-catalogue.py', '--in', cur, '--out', cur,
               '--results', a.csv, '--min-ex', '0.40']).splitlines()[-1])

    # intraday batch: closed batches from the intraday worker are applied after the grade filter,
    # because their figures come from its own bars (5m and 240m), not from the daily panel. The
    # verdict is left alone, so an intraday measured row stays in the intraday section.
    for batch in (a.intraday_batch or []):
        for line in run([sys.executable, 'scripts/apply-intraday.py', '--batch', batch,
                         '--in', cur, '--out', cur, '--csv', a.intraday_csv, '--asof', a.asof]
                        ).splitlines()[-3:]:
            print('  ' + line)

    # flat marker: a t under one in absolute value means the figure is not distinguishable from
    # zero. The number stays exactly as measured; the row just says so beside it.
    import csv as _csv
    _t5 = {}
    try:
        for r in _csv.DictReader(open(a.csv, encoding='utf-8')):
            if r.get('indicator') and r.get('t5'):
                _t5[r['indicator']] = float(r['t5'])
    except Exception:
        _t5 = {}
    def _t5_of(row):
        h = (row.get('horizons') or {}).get('5') or {}
        if h.get('t') is not None:
            return float(h['t'])
        if row.get('t') is not None:
            return float(row['t'])
        if row['name'] in _t5:
            return _t5[row['name']]
        cands = [k for k in _t5 if row['name'].startswith(k)]
        if cands:
            return _t5[max(cands, key=len)]
        return None
    docf = json.load(open(cur, encoding='utf-8'))
    flat = 0
    for bucket in ('rows', 'tier_two', 'removed_weak'):
        arr = docf['catalogue'][bucket]
        arr = arr if isinstance(arr, list) else arr['rows']
        for r in arr:
            if r.get('state') not in ('measured', 'insufficient'):
                continue
            t = _t5_of(r)
            if t is None or abs(t) >= 1.0:
                continue
            if 'مسطّح' in (r.get('line') or ''):
                continue
            r['line'] = (r.get('line') or '') + ' · مسطّح: |t| أقل من ١، الرقم مش مختلف عن صفر'
            r['flat'] = True
            flat += 1
    if flat:
        json.dump(docf, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('flat markers added', flat)

    # duplicates: one rule published more than once counts once
    doc = json.load(open(cur, encoding='utf-8')); c = doc['catalogue']
    dupes = []
    # figures of the twin, so a duplicate row can point at the result measured once
    twin_fig = {}
    for bucket in ('rows', 'tier_two', 'removed_weak'):
        src = c['rows'] if bucket == 'rows' else c[bucket]['rows']
        for r in src:
            twin_fig[r['id']] = r
    for bucket in ('rows', 'tier_two', 'removed_weak'):
        src = c['rows'] if bucket == 'rows' else c[bucket]['rows']
        keep = []
        for r in src:
            if r['id'] in DUPLICATES:
                tw = DUPLICATES[r['id']]
                t = twin_fig.get(tw) or {}
                ref = {'id': tw, 'state': t.get('state'), 'grade': t.get('grade'),
                       'value': t.get('value'), 't': t.get('t'), 'events': t.get('events')}
                fig = ''
                if ref['value'] is not None:
                    fig = ' (%+.2f' % ref['value']
                    if ref['t'] is not None:
                        fig += ' · t %.2f' % ref['t']
                    if ref['events'] is not None:
                        fig += ' · %d حدث' % ref['events']
                    fig += ')'
                note = 'نفس قاعدة %s — النتيجة مقاسة هناك%s' % (tw, fig)
                # the row stays in the list so nobody hunts for it and finds it gone,
                # but it stops being a waiting row and never carries a second figure
                r['state'] = 'duplicate'
                r['duplicate_of'] = tw
                r['twin_result'] = ref
                r['note'] = note
                if note not in (r.get('line') or ''):
                    r['line'] = ((r.get('line') or '') + ' · ' + note).strip(' ·')
                dupes.append(dict(r, twin_of=tw, note=note,
                                  why='same rule as %s, published separately' % tw))
            keep.append(r)
        if bucket == 'rows':
            c['rows'] = keep
        else:
            c[bucket]['rows'] = keep
            c[bucket]['count'] = len(keep)
    c['duplicates'] = {'why': 'one rule published more than once counts once, so it cannot lift a grade '
                              'or add copies of the same idea to the list', 'count': len(dupes), 'rows': dupes}
    from collections import Counter as _C
    st = _C(r['state'] for r in c['rows'])
    c['counts'] = [[k, st[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured', 'insufficient') if k in st]
    # provenance: every measured row says where its grade came from. A row ported from the author's
    # Pine source carries 'pine source'; a row read from the published description carries 'description'.
    ports = {r['id'] for r in c['description_ports']['rows']}
    buckets = [c['rows'], c['tier_two']['rows'], c['removed_weak']['rows'], c['description_ports']['rows'],
               c['removed_instruments']['rows'], c['duplicates']['rows']]
    seen_ids = set()
    for arr in buckets:
        for r in arr:
            if r['state'] != 'measured':
                continue
            r['rule'] = 'description' if r['id'] in ports else 'pine source'
            seen_ids.add(r['id'])
    measured_all = len(seen_ids)
    doc['measured_total'] = measured_all
    doc['measured_definition'] = (
        'measured counts every row whose rule was actually run on the EGX daily panel, across all groups '
        'of this file: the graded list, the small-effect shelf, the measured-weak group, the description '
        'ports, the non-stock group and the duplicates. A row counted here carries a figure and a t-stat; '
        'rows with too little evidence are still counted as measured, and the insufficient group says how '
        'many of them cannot carry a grade. It is never the graded array alone.')
    doc['consensus']['catalogue_total'] = len(c['rows'])
    json.dump(doc, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    tot = (len(c['rows']) + c['tier_two']['count'] + c['removed_weak']['count']
           + c['removed_instruments']['count'] + c['description_ports']['count'] + c['duplicates']['count'])
    print('FINAL graded %d | tier2 %d | weak %d | ports %d | instruments %d | dupes %d | total %d' % (
        len(c['rows']), c['tier_two']['count'], c['removed_weak']['count'],
        c['description_ports']['count'], c['removed_instruments']['count'], c['duplicates']['count'], tot))

    # rows whose figure we cannot re-run: the module that produced it was never received.
    # The figure stays visible with the number it was measured at, and the row says plainly
    # that nobody can reproduce it rather than looking equal to the rows that can.
    doc = json.load(open(cur, encoding='utf-8'))
    unhit = 0
    for k in ('rows', 'tier_two', 'removed_weak', 'description_ports', 'removed_instruments', 'duplicates'):
        arr = doc['catalogue'][k] if isinstance(doc['catalogue'][k], list) else doc['catalogue'][k]['rows']
        for r in arr:
            why = UNREPRODUCIBLE.get(r['id'])
            if why and 'مش قابل لإعادة التشغيل' not in (r.get('line') or ''):
                r['line'] = (r.get('line') or '') + ' · ' + why
                r['unreproducible'] = True
                unhit += 1
    json.dump(doc, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('marked unreproducible', unhit)

    # longer horizons and the play label, from whatever the recompute has finished so far.
    # This runs last, on the file as written, so nothing after it can overwrite the text.
    print(run([sys.executable, 'scripts/apply-horizons.py', '--in', cur, '--out', cur,
               '--recalc', os.path.join(a.work, 'recalc')]))

    # grades, on Sayed's scale (2026-12-23), written into the first part of the row line because
    # that is what the page shows and index.html is not mine to change.
    # دليل غير كافٍ: t < 4, whatever the figure - the figure and t stay written, it is not a grade.
    # ممتاز ≥ +0.90, جيد جدا ≥ +0.60, جيد ≥ +0.40: all with t ≥ 4 and ≥ 5,000 signals.
    # مقبول: positive below +0.40 with t ≥ 4 and ≥ 5,000 signals.
    # ضعيف: negative with t ≥ 4 and above -0.40. ضعيف جدا: ≤ -0.40 with t ≥ 4.
    # ضعيف and ضعيف جدا are removed from the list, as Sayed asked; the shelf keeps the record.
    docg = json.load(open(cur, encoding='utf-8')); cg = docg['catalogue']
    import re as _rg
    def _nums(line):
        m = _rg.search(r'([+-]\d+\.\d+) نقطة بعد \d+ جلسات · t ([+-]?\d+\.\d+) · ([\d,]+) إشارة', line or '')
        if not m:
            return None, None, None
        return float(m.group(1)), float(m.group(2)), int(m.group(3).replace(',', ''))
    def _grade(v, t, n):
        if v is None or t is None:
            return None
        if abs(t) < 4:
            return 'دليل غير كافٍ'
        if n is None or n < 5000:
            return 'دليل غير كافٍ'
        if v >= 0.90:
            return 'ممتاز'
        if v >= 0.60:
            return 'جيد جدا'
        if v >= 0.40:
            return 'جيد'
        if v >= 0:
            return 'مقبول'
        if v > -0.40:
            return 'ضعيف'
        return 'ضعيف جدا'
    # measured rows parked on a shelf come back first, so every measured row is graded once
    back = []
    for shelf in ('tier_two', 'removed_weak'):
        arr = cg[shelf]['rows']
        keep = []
        for r in arr:
            if r.get('state') == 'measured':
                for k in ('removed_reason', 'ex5', 't5', 'n5'):
                    r.pop(k, None)
                back.append(r)
            else:
                keep.append(r)
        cg[shelf]['rows'] = keep; cg[shelf]['count'] = len(keep)
    cg['rows'].extend(back)
    gcount = {}
    out_weak = []
    keep_rows = []
    for r in cg['rows']:
        if r.get('state') == 'insufficient':
            # one name, one number: an insufficient-evidence row is a measured row whose grade is
            # دليل غير كافٍ, not a separate state, so the page never shows two counts for it
            r['state'] = 'measured'
        if r.get('state') != 'measured':
            keep_rows.append(r); continue
        v, t, n = _nums(r.get('line'))
        g = _grade(v, t, n)
        body = _rg.sub(r'^(ممتاز|جيد جدا|جيد|مقبول|ضعيف جدا|ضعيف|دليل غير كافٍ) · ', '', r.get('line') or '')
        body = _rg.sub(r' · دليل غير كافٍ: t [^·]*$', '', body)
        if g:
            r['grade'] = g
            label = g
            if g == 'دليل غير كافٍ' and t is not None and abs(t) >= 4 and n is not None and n < 5000:
                # the figure and the evidence hold, the sample is what is short: say which
                label = g + ' (عينة {:,} — أقل من حد 5,000)'.format(n)
            r['line'] = label + ' · ' + body
            gcount[g] = gcount.get(g, 0) + 1
        else:
            r['line'] = body
        if g in ('ضعيف', 'ضعيف جدا'):
            out_weak.append(r)
        else:
            keep_rows.append(r)
    cg['rows'] = keep_rows
    if out_weak:
        cg['removed_weak']['rows'].extend(out_weak)
        cg['removed_weak']['count'] = len(cg['removed_weak']['rows'])
    order = ['ممتاز', 'جيد جدا', 'جيد', 'مقبول', 'دليل غير كافٍ', 'ضعيف', 'ضعيف جدا']
    cg['grade_counts'] = [[k, gcount[k]] for k in order if k in gcount]
    st = _C(r['state'] for r in cg['rows'])
    cg['counts'] = [[k2, st[k2]] for k2 in ('waiting', 'waiting_intraday', 'cannot', 'measured',
                                            'insufficient', 'duplicate') if k2 in st]
    json.dump(docg, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('grades', cg['grade_counts'], 'shelved weak', len(out_weak), 'rows', len(cg['rows']))

    # duplicates, applied last so nothing after this rewrites the pointer line.
    # One rule published twice is measured once: the second row stays in the list so nobody
    # hunts for it and finds it gone, says which row carries the figure, and carries no figure
    # of its own, so the same rule never shows two numbers.
    docd = json.load(open(cur, encoding='utf-8')); cd = docd['catalogue']
    idx = {}
    for k in ('rows', 'tier_two', 'removed_weak', 'duplicates'):
        arr = cd[k] if isinstance(cd[k], list) else cd[k]['rows']
        for r in arr:
            idx.setdefault(r['id'], r)
    import re as _re
    n_dup = 0
    for k in ('rows', 'tier_two', 'removed_weak', 'duplicates'):
        arr = cd[k] if isinstance(cd[k], list) else cd[k]['rows']
        for r in arr:
            tw = DUPLICATES.get(r['id'])
            if not tw:
                continue
            t = idx.get(tw) or {}
            tl = t.get('line') or ''
            m = _re.search(r'([+-]\d+\.\d+) نقطة بعد (\d+) جلسات · t ([+-]?\d+\.\d+) · ([\d,]+) إشارة', tl)
            fig = ''
            ref = {'id': tw, 'state': t.get('state')}
            if m:
                ref.update(value=float(m.group(1)), t=float(m.group(3)),
                           events=int(m.group(4).replace(',', '')))
                fig = ' (%+.2f · t %.2f · %s حدث)' % (ref['value'], ref['t'], m.group(4))
            note = 'نفس قاعدة %s — النتيجة مقاسة هناك%s' % (tw, fig)
            if not r.get('orig_line') and not (r.get('line') or '').startswith('نفس قاعدة'):
                r['orig_line'] = r.get('line') or ''
            r['state'] = 'duplicate'
            r['duplicate_of'] = tw
            r['twin_result'] = ref
            r['note'] = note
            r['line'] = note
            n_dup += 1
    st = _C(r['state'] for r in cd['rows'])
    cd['counts'] = [[k2, st[k2]] for k2 in ('waiting', 'waiting_intraday', 'cannot', 'measured',
                                            'insufficient', 'duplicate') if k2 in st]
    json.dump(docd, open(cur, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('duplicate rows marked', n_dup)
    if a.catalogue_out:
        doc2 = json.load(open(cur, encoding='utf-8'))
        json.dump(doc2['catalogue'], open(a.catalogue_out, 'w', encoding='utf-8'),
                  ensure_ascii=False, separators=(',', ':'))
        print('catalogue written to', a.catalogue_out, doc2['catalogue']['counts'])
    print('counts', c['counts'])


if __name__ == '__main__':
    main()
