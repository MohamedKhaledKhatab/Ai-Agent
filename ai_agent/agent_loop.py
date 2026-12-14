# -*- coding: utf-8 -*-
"""
وكيل أسئلة البيانات — النسخة النهائية v2
========================================
1) أسئلة العدد والقوائم والإجماليات → SQL مباشر
2) أسئلة المشاكل → فحوصات تشخيصية حقيقية على قاعدة البيانات
لو السؤال مش من دول → بيرجع None ويكمل المسار القديم.
"""

import frappe

DOCTYPE_ALIASES = {
    "Customer": ["عملاء", "العملاء", "عميل", "الزبائن", "زبون", "زباين"],
    "Supplier": ["موردين", "الموردين", "مورد"],
    "Item": ["أصناف", "الأصناف", "صنف", "منتجات", "المنتجات", "منتج"],
    "Sales Invoice": ["فواتير المبيعات", "فاتورة مبيعات", "فواتير مبيعات"],
    "Purchase Invoice": ["فواتير المشتريات", "فاتورة مشتريات", "فواتير مشتريات"],
    "Sales Order": ["أوامر البيع", "أمر بيع", "طلبات البيع"],
    "Purchase Order": ["أوامر الشراء", "أمر شراء", "طلبات الشراء"],
    "Quotation": ["عروض الأسعار", "عرض سعر"],
    "Payment Entry": ["سندات القبض", "سندات الدفع", "المدفوعات", "سند قبض", "سند دفع", "مدفوعات"],
    "Journal Entry": ["القيود اليومية", "قيود اليومية", "قيد يومية", "القيود"],
    "Employee": ["الموظفين", "موظفين", "موظف"],
    "User": ["المستخدمين", "مستخدمين", "مستخدم"],
    "Company": ["الشركات"],
    "Warehouse": ["المخازن", "مخزن", "مخازن"],
    "Account": ["شجرة الحسابات", "الحسابات"],
    "Project": ["المشاريع", "مشاريع", "مشروع"],
    "Task": ["المهام", "مهام", "مهمة"],
    "Lead": ["العملاء المحتملين", "عميل محتمل"],
    "Stock Entry": ["حركات المخزون", "سندات المخزون"],
    "Delivery Note": ["سندات التسليم", "إذن تسليم"],
    "Purchase Receipt": ["سندات الاستلام", "إذن استلام"],
}

SUM_FIELDS = {
    "Sales Invoice": "grand_total",
    "Purchase Invoice": "grand_total",
    "Sales Order": "grand_total",
    "Purchase Order": "grand_total",
    "Quotation": "grand_total",
    "Payment Entry": "paid_amount",
}

LIST_KEYWORDS = ["اعرض", "عرض", "قائمة", "أسماء", "اسماء", "مين", "من هم", "منهم"]
SUM_KEYWORDS = ["إجمالي", "اجمالي", "مجموع", "قيمة", "قيمه", "مبيعاتنا", "مشترياتنا"]

PROBLEM_KEYWORDS = ["مشكلة", "مشاكل", "خطأ", "غلط", "ناقص", "سالب", "سالبة",
                    "متأخر", "متأخرة", "مسودة", "مسودات", "غير معتمد", "مش معتمد"]

DIAGNOSTICS = [
    {
        "title": "أصناف برصيد مخزون سالب",
        "keywords": ["مخزون سالب", "رصيد سالب", "أرصدة سالبة", "ارصدة سالبة"],
        "sql": """
            SELECT item_code, warehouse, actual_qty
            FROM `tabBin`
            WHERE actual_qty < 0
            ORDER BY actual_qty
            LIMIT 20
        """,
        "columns": "الصنف | المخزن | الرصيد",
    },
    {
        "title": "حركات مخزون سالبة (صرف/خروج)",
        "keywords": ["حركات سالبة", "الحركات السالبة", "حركة سالبة", "حركات بالسالب", "الحركات"],
        "sql": """
            SELECT name, item_code, warehouse, actual_qty, voucher_no, posting_date
            FROM `tabStock Ledger Entry`
            WHERE actual_qty < 0 AND docstatus = 1
            ORDER BY posting_date DESC
            LIMIT 20
        """,
        "columns": "رقم الحركة | الصنف | المخزن | الكمية | المستند | التاريخ",
    },
    {
        "title": "فواتير مبيعات متأخرة السداد",
        "keywords": ["متأخر", "متأخرة", "متأخرات", "مستحقات", "مش بيدفع"],
        "sql": """
            SELECT name, customer, outstanding_amount, due_date
            FROM `tabSales Invoice`
            WHERE docstatus = 1 AND outstanding_amount > 0 AND due_date < CURDATE()
            ORDER BY due_date
            LIMIT 20
        """,
        "columns": "الفاتورة | العميل | المتبقي | تاريخ الاستحقاق",
    },
    {
        "title": "مستندات مسودة متروكة أكثر من 7 أيام",
        "keywords": ["مسودة", "مسودات", "غير معتمد", "مش معتمد"],
        "sql": """
            SELECT 'فاتورة مبيعات', name, DATE(creation) FROM `tabSales Invoice`
            WHERE docstatus = 0 AND creation < DATE_SUB(NOW(), INTERVAL 7 DAY)
            UNION ALL
            SELECT 'فاتورة مشتريات', name, DATE(creation) FROM `tabPurchase Invoice`
            WHERE docstatus = 0 AND creation < DATE_SUB(NOW(), INTERVAL 7 DAY)
            UNION ALL
            SELECT 'سند قبض/دفع', name, DATE(creation) FROM `tabPayment Entry`
            WHERE docstatus = 0 AND creation < DATE_SUB(NOW(), INTERVAL 7 DAY)
            UNION ALL
            SELECT 'قيد يومية', name, DATE(creation) FROM `tabJournal Entry`
            WHERE docstatus = 0 AND creation < DATE_SUB(NOW(), INTERVAL 7 DAY)
            LIMIT 25
        """,
        "columns": "نوع المستند | الرقم | تاريخ الإنشاء",
    },
    {
        "title": "أخطاء النظام المسجلة (آخر 24 ساعة)",
        "keywords": ["بقز", "باجز", "أخطاء", "اخطاء"],
        "sql": """
            SELECT creation, method, LEFT(error, 250), seen
            FROM `tabError Log`
            WHERE creation > DATE_SUB(NOW(), INTERVAL 1 DAY)
            ORDER BY creation DESC
            LIMIT 15
        """,
        "columns": "التاريخ | المصدر | بداية الخطأ | متكرر؟",
    },
]

DEFAULT_DIAGNOSTICS = ["أصناف برصيد مخزون سالب",
                       "فواتير مبيعات متأخرة السداد",
                       "مستندات مسودة متروكة أكثر من 7 أيام",
                       "أخطاء النظام المسجلة (آخر 24 ساعة)"]


def _find_doctype(text):
    for doctype, words in DOCTYPE_ALIASES.items():
        for word in words:
            if word in text:
                return doctype
    return None


def try_agent_answer(message):
    """
    لو السؤال عن بيانات أو مشاكل النظام → يرجع إجابة نصية جاهزة
    لو لأ → يرجع None عشان يكمل المسار القديم بتاع الشات
    """
    text = (message or "").strip()
    if not text:
        return None

    inspect_words = ["فحص شامل", "افحص السيستم", "فحص السيستم", "بقز", "باجز",
                     "ضريبة", "زاتكا", "معايير", "تقرير شامل", "افحص الحسابات",
                     "فحص الحسابات"]
    if any(w in text for w in inspect_words):
        return None

    if any(w in text for w in PROBLEM_KEYWORDS):
        return _run_diagnostics(text)

    doctype = _find_doctype(text)
    if not doctype:
        return None

    try:
        return _answer_with_data(text, doctype)
    except Exception as e:
        frappe.log_error(f"AI Agent Loop Error: {e}")
        return None


def _run_diagnostics(text):
    """ينفذ الفحوصات التشخيصية ويرجع تقرير بالمشاكل وأماكنها"""
    selected = [d for d in DIAGNOSTICS if any(k in text for k in d["keywords"])]
    if not selected:
        selected = [d for d in DIAGNOSTICS if d["title"] in DEFAULT_DIAGNOSTICS]

    sections = []
    problems_found = 0
    for diag in selected:
        try:
            rows = frappe.db.sql(diag["sql"])
        except Exception as e:
            frappe.log_error(f"AI Diagnostic Error ({diag['title']}): {e}")
            continue
        if rows:
            problems_found += len(rows)
            lines = [f"■ {diag['title']} ({len(rows)} مشكلة):"]
            lines.append(diag["columns"])
            for row in rows:
                lines.append("- " + " | ".join(str(c) for c in row))
            sections.append("\n".join(lines))
        else:
            sections.append(f"■ {diag['title']}: لا توجد مشاكل ✅")

    report = "🔍 نتائج الفحص التشخيصي:\n\n" + "\n\n".join(sections)

    if problems_found:
        try:
            from ai_agent.agent_engine import AIAgentEngine
            engine = AIAgentEngine()
            reply = engine.call_ai(
                "أنت محلل نظم داخل ERPNext. أمامك نتائج فحص حقيقية من قاعدة البيانات. "
                "لخّص المشاكل وحدد خطورة كل واحدة واقترح إجراء التصحيح. "
                "قواعد صارمة: العربية فقط — ممنوع أي كلمة إنجليزية في الرد — اختصر.",
                f"سؤال المستخدم: {text}\n\nنتائج الفحص الحقيقية:\n{report}\n\n"
                "لخّص في 3 نقاط كحد أقصى: أخطر مشكلة، سببها المحتمل، والإجراء المقترح لكل واحدة.",
            )
            if reply and not reply.startswith(("⚠️", "❌")):
                return f"{report}\n\n💡 التحليل والتوصيات:\n{reply}"
        except Exception:
            pass
    return report


def _answer_with_data(question, doctype):
    if any(k in question for k in SUM_KEYWORDS) and doctype in SUM_FIELDS:
        qtype = "sum"
    elif any(k in question for k in LIST_KEYWORDS):
        qtype = "list"
    else:
        qtype = "count"

    if qtype == "sum":
        field = SUM_FIELDS[doctype]
        total = frappe.db.sql(
            f"SELECT COALESCE(SUM({field}), 0) FROM `tab{doctype}` WHERE docstatus = 1"
        )[0][0]
        total = round(float(total), 2)
        data_text = f"إجمالي قيمة {doctype} (مستندات معتمدة): {total:,.2f}"
        brief = f"📊 {data_text}"

    elif qtype == "list":
        names = frappe.get_all(doctype, pluck="name", limit=10, order_by="creation desc")
        count = frappe.db.count(doctype)
        data_text = f"العدد الكلي: {count}\nأحدث {len(names)} سجلات:\n" + "\n".join(f"- {n}" for n in names)
        brief = f"📋 عندك **{count}** سجل في {doctype} — دي أحدث 10:\n" + "\n".join(f"- {n}" for n in names)

    else:
        count = frappe.db.count(doctype)
        data_text = f"عدد السجلات في {doctype}: {count}"
        brief = f"📊 عدد السجلات المسجلة في {doctype}: **{count}**"

    try:
        from ai_agent.agent_engine import AIAgentEngine
        engine = AIAgentEngine()
        reply = engine.call_ai(
            "أنت مساعد داخل نظام ERPNext. أجب على سؤال المستخدم اعتمادًا على البيانات "
            "الحقيقية المرفقة فقط. قواعد صارمة: العربية فقط — ممنوع أي كلمة إنجليزية "
            "في الرد نهائيًا — اذكر الأرقام بوضوح — اختصر في سطرين أو ثلاثة.",
            f"سؤال المستخدم: {question}\n\nالبيانات الحقيقية من النظام:\n{data_text}\n\n"
            "أجب في سطرين أو ثلاثة بالعربية.",
        )
        if reply and not reply.startswith(("⚠️", "❌")):
            return f"{brief}\n\n{reply}"
    except Exception:
        pass
    return brief
