# -*- coding: utf-8 -*-
"""
وكيل أسئلة البيانات — v1
========================
بيترجم سؤال المستخدم لاستعلام حقيقي على قاعدة بيانات ERPNext
(عدد / قائمة / إجمالي) وبعدين الـ AI يصيغ الإجابة بالعربية.
لو السؤال مش عن بيانات النظام → بيرجع None ويكمل المسار القديم.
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


def _find_doctype(text):
    for doctype, words in DOCTYPE_ALIASES.items():
        for word in words:
            if word in text:
                return doctype
    return None


def try_agent_answer(message):
    """
    لو السؤال عن بيانات النظام → يرجع إجابة نصية جاهزة
    لو لأ → يرجع None عشان يكمل المسار القديم بتاع الشات
    """
    text = (message or "").strip()
    if not text:
        return None

    # أوامر الفحص والتقارير لها مسارها الخاص — متخطفهاش
    inspect_words = ["فحص", "افحص", "راجع", "مراجعه", "مراجعة", "تحليل", "حلل",
                     "تقرير", "بقز", "باجز", "ضريبة", "زاتكا", "معايير", "شامل",
                     "سيستم", "النظام كله", "اخطاء", "أخطاء"]
    if any(w in text for w in inspect_words):
        return None

    doctype = _find_doctype(text)
    if not doctype:
        return None

    try:
        return _answer_with_data(text, doctype)
    except Exception as e:
        frappe.log_error(f"AI Agent Loop Error: {e}")
        return None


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

    # الـ AI يصيغ الإجابة — ولو مش متاح نرجع الأرقام الحقيقية زي ما هي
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
