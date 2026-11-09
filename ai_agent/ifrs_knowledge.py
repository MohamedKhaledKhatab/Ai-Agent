# -*- coding: utf-8 -*-
"""
قاعدة معرفة معايير IFRS — AI Agent
==================================
1) تحديد المعايير المطبقة على نشاط الشركة (من ملف Business Context)
2) توليد نص معرفي مضغوط يتحقن في System Prompt بتاع وكيل الحسابات
3) نقاط فحص عملية مربوطة بشاشات ERPNext
"""

import frappe

IFRS_STANDARDS = {
    "IFRS 1": {
        "name_en": "First-time Adoption of IFRS",
        "name_ar": "التطبيق الأول لمعايير IFRS",
        "rules": [
            "ميزانية افتتاحية بمعايير IFRS كاملة في تاريخ التحول",
            "إعادة تبويب وقياس الأرصدة الافتتاحية بأثر رجعي",
        ],
    },
    "IFRS 2": {
        "name_en": "Share-based Payment",
        "name_ar": "المدفوعات على أساس الأسهم",
        "rules": [
            "القياس بالقيمة العادلة في تاريخ المنح",
            "الاعتراف كمصروف على فترة الاستحقاق مقابل حقوق ملكية أو التزام",
        ],
    },
    "IFRS 3": {
        "name_en": "Business Combinations",
        "name_ar": "تجميع الأعمال (الاستحواذات)",
        "rules": [
            "تطبيق طريقة الشراء: تحديد المقتني وتاريخ الاستحواذ",
            "قياس الأصول والالتزامات المكتسبة بالقيمة العادلة",
            "الشهرة = المقابل المدفوع − صافي الأصول القابلة للتحديد؛ لا تُهلك بل تُختبر هبوطًا سنويًا (IAS 36)",
        ],
    },
    "IFRS 5": {
        "name_en": "Non-current Assets Held for Sale",
        "name_ar": "الأصول غير المتداولة المعدة للبيع والعمليات المتوقفة",
        "rules": [
            "تُقاس بالقيمة الدفترية أو القيمة العادلة ناقص تكاليف البيع أيهما أقل",
            "يتوقف الإهلاك من تاريخ التصنيف",
            "تُعرض منفصلة في الميزانية",
        ],
    },
    "IFRS 6": {
        "name_en": "Exploration for Mineral Resources",
        "name_ar": "الاستكشاف وتقييم الموارد المعدنية",
        "rules": [
            "مرونة في سياسة قياس نفقات الاستكشاف والتقييم",
            "اختبار هبوط إجباري عند وجود مؤشرات",
        ],
    },
    "IFRS 7": {
        "name_en": "Financial Instruments: Disclosures",
        "name_ar": "الأدوات المالية: الإفصاحات",
        "rules": [
            "إفصاح عن مخاطر الائتمان والسيولة ومخاطر السوق",
            "تحليل أعمار الأصول المالية المتأخرة وغير المنخفضة",
        ],
    },
    "IFRS 8": {
        "name_en": "Operating Segments",
        "name_ar": "قطاعات التشغيل",
        "rules": [
            "تحديد القطاعات كما تُدار داخليًا (رؤية الإدارة)",
            "إفصاح عن إيرادات ونتائج كل قطاع يتجاوز 10%",
        ],
    },
    "IFRS 9": {
        "name_en": "Financial Instruments",
        "name_ar": "الأدوات المالية",
        "rules": [
            "التصنيف والقياس: تكلفة مستهلكلة أو قيمة عادلة حسب نموذج العمل",
            "الهبوط بنموذج الخسائر الائتمانية المتوقعة ECL — وليس الخسائر المحققة فقط",
            "إلغاء الاعتراف عند انقضاء الحقوق التعاقدية في التدفقات",
        ],
        "erpnext_checks": [
            "مدينون متأخرون أكثر من 90 يوم بدون مخصص خسائر ائتمانية",
            "مخصص الديون المشكوك فيها محسوب بنسب منطقية حسب أعمار الديون (Aging)",
            "قروض وتسهيلات مسجلة بالتكلفة المستهلكة والفوائد مستحقة القيد",
        ],
    },
    "IFRS 10": {
        "name_en": "Consolidated Financial Statements",
        "name_ar": "القوائم المالية الموحدة (المجمعة)",
        "rules": [
            "التجميع إجباري عند وجود السيطرة (قوة + عوائد متغيرة + قدرة)",
            "استبعاد الأرصدة والمعاملات البينية بالكامل",
        ],
    },
    "IFRS 11": {
        "name_en": "Joint Arrangements",
        "name_ar": "الترتيبات المشتركة",
        "rules": [
            "عملية مشتركة: الاعتراف بحصة الأصول والالتزامات والإيرادات والمصروفات",
            "مشروع مشترك: المحاسبة بطريقة حقوق الملكية",
        ],
    },
    "IFRS 12": {
        "name_en": "Disclosure of Interests in Other Entities",
        "name_ar": "الإفصاح عن الحصص في كيانات أخرى",
        "rules": [
            "إفصاح عن طبيعة ومخاطر الحصص في الشركات التابعة والزميلة والمشتركة",
        ],
    },
    "IFRS 13": {
        "name_en": "Fair Value Measurement",
        "name_ar": "قياس القيمة العادلة",
        "rules": [
            "القيمة العادلة = سعر الخروج في معاملة منظمة بين أطراف السوق",
            "مستويات المدخلات: مستوى 1 (أسعار معلنة) ثم 2 ثم 3 (غير قابلة للملاحظة)",
        ],
    },
    "IFRS 14": {
        "name_en": "Regulatory Deferral Accounts",
        "name_ar": "حسابات التأجيل التنظيمي",
        "rules": [
            "خاص بالأنشطة الخاضعة لتنظيم أسعار عند التطبيق الأول فقط",
        ],
    },
    "IFRS 15": {
        "name_en": "Revenue from Contracts with Customers",
        "name_ar": "الإيراد من العقود مع العملاء",
        "rules": [
            "نموذج الخمس خطوات: تحديد العقد → الالتزامات → السعر → التوزيع → الاعتراف",
            "الإيراد يُعترف عند نقل السيطرة — نقطة زمنية أو عبر الزمن",
            "البيع على الخارطة / العقود طويلة الأجل: إيراد عبر الزمن بنسبة الإنجاز إذا تحققت الشروط",
            "المقابل المتغير (خصومات، غرامات، مرتجعات) يُقدَّر ويُخصم من الإيراد",
        ],
        "erpnext_checks": [
            "فواتير مبيعات بدون تسليم فعلي مقابل (إيراد معترف به مبكرًا)",
            "مبيعات آخر الفترة بمبالغ كبيرة — خطر تضخيم الإيراد (Cut-off)",
            "مرتجعات وخصومات مسجلة كمصروف بدل تخفيض الإيراد",
            "مشاريع/مقاولات بلا نسبة إنجاز معتمدة",
        ],
    },
    "IFRS 16": {
        "name_en": "Leases",
        "name_ar": "عقود الإيجار",
        "rules": [
            "المستأجر يعترف بأصل حق استخدام + التزام إيجار لكل العقود تقريبًا",
            "إهلاك أصل حق الاستخدام + فائدة على الالتزام (نموذج التمويل)",
            "استثناءات: عقود قصيرة الأجل (≤12 شهر) وأصول قليلة القيمة",
        ],
        "erpnext_checks": [
            "عقود إيجار طويلة مسجلة كمصروف إيجار فقط بدون أصل حق استخدام والتزام",
        ],
    },
    "IFRS 17": {
        "name_en": "Insurance Contracts",
        "name_ar": "عقود التأمين",
        "rules": [
            "قياس بالنموذج العام GMM: تدفقات نقدية مستقبلية + تعديل مخاطر + هامش خدمة تعاقدي",
        ],
    },
    "IFRS 18": {
        "name_en": "Presentation and Disclosures (2027)",
        "name_ar": "العرض والإفصاح في القوائم المالية (يستبدل IAS 1 من 2027)",
        "rules": [
            "فئات إلزامية في قائمة الدخل: تشغيلية، استثمارية، تمويلية",
            "مجاميع فرعية محددة: ربح التشغيل والربح قبل التمويل والضرائب",
        ],
    },
    "IFRS 19": {
        "name_en": "Subsidiaries without Public Accountability (2027)",
        "name_ar": "الشركات التابعة بدون مساءلة عامة: الإفصاحات (من 2027)",
        "rules": [
            "إفصاحات مخفضة اختيارية للشركات التابعة غير المدرجة",
        ],
    },
    "IAS 1": {
        "name_en": "Presentation of Financial Statements",
        "name_ar": "عرض القوائم المالية",
        "rules": [
            "افتراض الاستمرارية والإفصاح عن أي شك جوهري",
            "تبويب الأصول والالتزامات: متداول / غير متداول",
            "إفصاح عن السياسات المحاسبية الجوهرية والأحكام والتقديرات",
        ],
        "erpnext_checks": [
            "حسابات مصنفة تحت مجموعة غلط في شجرة الحسابات",
            "أرصدة مدينة في حسابات طبيعتها دائنة (أو العكس) بدون تفسير",
        ],
    },
    "IAS 2": {
        "name_en": "Inventories",
        "name_ar": "المخزون",
        "rules": [
            "القياس بالتكلفة أو صافي القيمة البيعية NRV أيهما أقل",
            "التكلفة تشمل الشراء + التحويل + التكاليف اللازمة للوصول للحالة والموقع الحاليين",
            "الطرق المقبولة: FIFO أو المتوسط المرجح — LIFO ممنوع",
            "الهبوط يُعترف به كمصروف فورًا",
        ],
        "erpnext_checks": [
            "أصناف قيمة تقييمها صفر أو سالبة في Stock Balance",
            "أصناف راكدة بدون حركة 180+ يوم — مرشحة لاختبار NRV",
            "طريقة التقييم موحدة ومعلنة في السياسات",
        ],
    },
    "IAS 7": {
        "name_en": "Statement of Cash Flows",
        "name_ar": "قائمة التدفقات النقدية",
        "rules": [
            "تبويب التدفقات: تشغيلية، استثمارية، تمويلية",
            "الفوائد والأرباح الموزعة تُصنف باتساق من فترة لأخرى",
        ],
    },
    "IAS 8": {
        "name_en": "Accounting Policies, Changes in Estimates and Errors",
        "name_ar": "السياسات المحاسبية والتغيرات في التقديرات والأخطاء",
        "rules": [
            "تغيير السياسة: بأثر رجعي",
            "تغيير التقدير: مستقبليًا",
            "الأخطاء الجوهرية: تصحيح بأثر رجعي مع إعادة عرض",
        ],
    },
    "IAS 10": {
        "name_en": "Events after the Reporting Period",
        "name_ar": "الأحداث اللاحقة لتاريخ الميزانية",
        "rules": [
            "أحداث معدِّلة (دليل على ظروف قائمة): تعديل القوائم",
            "أحداث غير معدِّلة: إفصاح فقط إذا كانت جوهرية",
        ],
    },
    "IAS 12": {
        "name_en": "Income Taxes",
        "name_ar": "ضرائب الدخل",
        "rules": [
            "الضريبة الحالية: المتوقع سداده عن الفترة",
            "الضريبة المؤجلة: عن الفروق المؤقتة بين القاعدة الضريبية والقيمة الدفترية",
            "أصول ضريبية مؤجلة عن الخسائر لا تُعترف إلا باحتمال تحقق ربح ضريبي",
        ],
        "erpnext_checks": [
            "فروق دفترية/ضريبية جوهرية على الأصول الثابتة بدون ضريبة مؤجلة",
            "مصروف ضريبة مقيد لا يطابق الإقرار أو التقدير",
        ],
    },
    "IAS 16": {
        "name_en": "Property, Plant and Equipment",
        "name_ar": "العقارات والآلات والمعدات",
        "rules": [
            "القياس الأولي بالتكلفة — تشمل كل ما هو لازم للتشغيل",
            "الإهلاك منهجيًا على العمر الإنتاجي؛ المكونات المختلفة تُفصل",
            "نموذج إعادة التقييم مسموح به باتساق لكل فئة",
            "إيقاف إهلاك الأصل المعد للبيع (IFRS 5) أو المستبعد",
        ],
        "erpnext_checks": [
            "أصول بدون جدول إهلاك أو نسبة إهلاك صفر",
            "أصول متوقفة عن العمل بقيمة دفترية عالية — اختبار هبوط (IAS 36)",
            "مصروفات صيانة جسيمة مرسملة دون استيفاء شروط الرسملة",
        ],
    },
    "IAS 19": {
        "name_en": "Employee Benefits",
        "name_ar": "مزايا الموظفين",
        "rules": [
            "مزايا قصيرة الأجل: مصروف عند الاستحقاق",
            "مكافأة نهاية الخدمة (خطط محددة المزايا): التزام مقدَّر بطريقة الوحدة الائتمانية المسقطة",
        ],
        "erpnext_checks": [
            "مكافآت نهاية خدمة مستحقة قانونًا بدون مخصص",
        ],
    },
    "IAS 20": {
        "name_en": "Government Grants",
        "name_ar": "المنح الحكومية",
        "rules": [
            "لا اعتراف إلا بتحقق معقول لاستيفاء الشروط واستلام المنحة",
            "منح الأصول: إيراد مؤجل يُوزع على العمر أو تخفيض قيمة الأصل",
        ],
    },
    "IAS 21": {
        "name_en": "Effects of Changes in Foreign Exchange Rates",
        "name_ar": "آثار التغيرات في أسعار صرف العملات الأجنبية",
        "rules": [
            "البنود النقدية تُقيم بسعر الإقفال في نهاية الفترة",
            "غير النقدية بالتكلفة: بسعر تاريخ المعاملة",
            "فروق التقييم في قائمة الدخل",
        ],
        "erpnext_checks": [
            "أرصدة بعملات أجنبية لم تُعاد قيمتها نهاية الفترة (Exchange Rate Revaluation)",
        ],
    },
    "IAS 23": {
        "name_en": "Borrowing Costs",
        "name_ar": "تكاليف الاقتراض",
        "rules": [
            "تكاليف اقتراض الأصول المؤهلة (تحتاج فترة طويلة للتجهيز) تُرسمل",
            "باقي تكاليف الاقتراض مصروف فوري",
        ],
    },
    "IAS 24": {
        "name_en": "Related Party Disclosures",
        "name_ar": "إفصاحات الأطراف ذات العلاقة",
        "rules": [
            "إفصاح عن طبيعة العلاقة والمعاملات والأرصدة مع الأطراف ذات العلاقة",
        ],
    },
    "IAS 26": {
        "name_en": "Retirement Benefit Plans",
        "name_ar": "خطط مزايا التقاعد",
        "rules": [
            "خاص بقوائم صناديق المعاشات نفسها وليس الشركات",
        ],
    },
    "IAS 27": {
        "name_en": "Separate Financial Statements",
        "name_ar": "القوائم المالية المنفصلة",
        "rules": [
            "الاستثمارات في التابعة والزميلة: بالتكلفة أو IFRS 9 أو حقوق الملكية",
        ],
    },
    "IAS 28": {
        "name_en": "Investments in Associates and Joint Ventures",
        "name_ar": "الاستثمارات في الشركات الزميلة والمشاريع المشتركة",
        "rules": [
            "طريقة حقوق الملكية: التكلفة + حصة الأرباح/الخسائر اللاحقة",
        ],
    },
    "IAS 29": {
        "name_en": "Hyperinflationary Economies",
        "name_ar": "التقارير في اقتصادات التضخم المفرط",
        "rules": [
            "إعادة تعبير القوائم بمؤشر عام لمستوى الأسعار",
        ],
    },
    "IAS 32": {
        "name_en": "Financial Instruments: Presentation",
        "name_ar": "الأدوات المالية: العرض",
        "rules": [
            "التصنيف التزام مقابل حقوق ملكية حسب جوهر التعاقد",
            "المركبة (كالسندات القابلة للتحويل) تُفصل لمكونين",
        ],
    },
    "IAS 33": {
        "name_en": "Earnings per Share",
        "name_ar": "ربحية السهم",
        "rules": [
            "ربحية أساسية ومخففة — إلزامي للشركات المدرجة فقط",
        ],
    },
    "IAS 34": {
        "name_en": "Interim Financial Reporting",
        "name_ar": "التقارير المالية المرحلية",
        "rules": [
            "حد أدنى لمحتوى التقارير المختصرة نصف السنوية",
        ],
    },
    "IAS 36": {
        "name_en": "Impairment of Assets",
        "name_ar": "هبوط قيمة الأصول",
        "rules": [
            "اختبار الهبوط إجباري عند وجود مؤشرات؛ وللشهرة والأصول غير محددة العمر سنويًا",
            "القيمة الاستردادية = الأعلى من قيمة الاستخدام أو القيمة العادلة ناقص تكاليف البيع",
            "الخسارة تُعترف بها فورًا في قائمة الدخل",
        ],
        "erpnext_checks": [
            "أصول ثابتة أو مخزون راكد بقيم دفترية عالية بدون اختبار هبوط",
        ],
    },
    "IAS 37": {
        "name_en": "Provisions, Contingent Liabilities and Assets",
        "name_ar": "المخصصات والالتزامات والأصول المحتملة",
        "rules": [
            "المخصص: التزام حالي + خروج موارد محتمل + تقدير موثوق",
            "الالتزام المحتمل: إفصاح فقط ولا يُقيَّد",
            "المخصصات طويلة الأجل تُخصم لقيمتها الحالية",
        ],
        "erpnext_checks": [
            "التزامات معروفة (ضمانات، مطالبات، دعاوى) بدون مخصص أو إفصاح",
        ],
    },
    "IAS 38": {
        "name_en": "Intangible Assets",
        "name_ar": "الأصول غير الملموسة",
        "rules": [
            "مصروفات البحث تُمصرف؛ التطوير يُرسمل بشروط صارمة",
            "محددة العمر: إهلاك منهجي — غير محددة: بلا إهلاك + اختبار هبوط سنوي",
            "الشهرة الداخلية لا تُعترف بها أبدًا",
        ],
    },
    "IAS 40": {
        "name_en": "Investment Property",
        "name_ar": "العقارات الاستثمارية",
        "rules": [
            "عقارات محتفظ بها للإيجار أو للارتفاع الرأسمالي وليست للاستخدام أو البيع العادي",
            "نموذج القيمة العادلة (الفروق في الدخل) أو التكلفة",
            "العقارات المعدة للبيع في النشاط العادي = مخزون (IAS 2) وليست استثمارية",
        ],
    },
    "IAS 41": {
        "name_en": "Agriculture",
        "name_ar": "الزراعة",
        "rules": [
            "الأصول البيولوجية بالقيمة العادلة ناقص تكاليف البيع",
        ],
    },
}

BASELINE_STANDARDS = [
    "IAS 1", "IAS 7", "IAS 8", "IAS 10", "IAS 12", "IAS 37", "IFRS 13",
]

ACTIVITY_TO_STANDARDS = {
    "sells_goods":            ["IFRS 15", "IAS 2"],
    "provides_services":      ["IFRS 15"],
    "real_estate":            ["IFRS 15", "IAS 2", "IAS 40", "IAS 23", "IFRS 16"],
    "construction_contracts": ["IFRS 15", "IAS 23", "IAS 37"],
    "has_inventory":          ["IAS 2"],
    "has_fixed_assets":       ["IAS 16", "IAS 36", "IFRS 5"],
    "has_leases":             ["IFRS 16"],
    "foreign_currency":       ["IAS 21"],
    "has_loans_receivables":  ["IFRS 9", "IFRS 7", "IAS 32"],
    "has_employees":          ["IAS 19"],
    "has_subsidiaries":       ["IFRS 10", "IFRS 12", "IFRS 3", "IAS 27"],
    "has_investments":        ["IFRS 9", "IFRS 13", "IAS 28"],
    "government_grants":      ["IAS 20"],
    "agriculture":            ["IAS 41"],
    "intangible_assets":      ["IAS 38", "IAS 36"],
    "investment_property":    ["IAS 40"],
    "borrowing_costs":        ["IAS 23"],
    "related_parties":        ["IAS 24"],
    "business_combinations":  ["IFRS 3", "IFRS 10"],
    "insurance_contracts":    ["IFRS 17"],
    "share_based_payments":   ["IFRS 2"],
}

ACTIVITY_FIELDS = list(ACTIVITY_TO_STANDARDS.keys())


def _sort_key(code):
    family, _, num = code.partition(" ")
    try:
        n = int(num)
    except ValueError:
        n = 0
    return (0 if family == "IFRS" else 1, n)


def get_applicable_standards(flags=None):
    """يرجع قائمة أكواد المعايير المطبقة = الأساسية + معايير الأنشطة المختارة"""
    flags = flags or {}
    codes = set(BASELINE_STANDARDS)
    for field, standards in ACTIVITY_TO_STANDARDS.items():
        if flags.get(field):
            codes.update(standards)
    return sorted(codes, key=_sort_key)


def build_ifrs_prompt(codes=None):
    """نص مضغوط يتحقن في System Prompt. لو codes=None يرجع كل المعايير"""
    if codes is None:
        codes = sorted(IFRS_STANDARDS.keys(), key=_sort_key)
    lines = ["معايير IFRS/IAS الواجب تطبيقها عند الفحص:"]
    for code in codes:
        std = IFRS_STANDARDS.get(code)
        if not std:
            continue
        lines.append(f"\n■ {code} — {std['name_ar']} ({std['name_en']})")
        for rule in std.get("rules", []):
            lines.append(f"  • {rule}")
        for check in std.get("erpnext_checks", []):
            lines.append(f"  ✔ فحص ERPNext: {check}")
    return "\n".join(lines)


def get_applicable_codes_from_db():
    """يقرأ المعايير المخزنة في ملف البيزنس"""
    try:
        doc = frappe.get_single("AI Business Context")
        if doc.get("applicable_standards"):
            return [line.strip() for line in doc.applicable_standards.splitlines() if line.strip()]
    except Exception:
        pass
    return []


def get_business_context_text():
    """يرجع ملخص البيزنس كنص للـ System Prompt"""
    try:
        doc = frappe.get_single("AI Business Context")
    except Exception:
        return ""
    parts = []
    if doc.get("business_description"):
        parts.append("وصف نشاط الشركة:\n" + doc.business_description)
    if doc.get("industry"):
        parts.append("القطاع: " + doc.industry)
    if doc.get("applicable_standards"):
        parts.append("المعايير المطبقة على هذا النشاط:\n" + doc.applicable_standards)
    return "\n\n".join(parts)
