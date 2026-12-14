# -*- coding: utf-8 -*-
"""
صندوق عدّة الوكيل — agent_tools
================================
تعريف الأدوات اللي الـ AI يقدر يناديها بنفسه + تنفيذها.
كل الأدوات هنا قراءة فقط (آمنة) — أدوات الإنشاء/التعديل مرحلة جاية.
"""

import json

import frappe

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "count_documents",
            "description": "عدّ عدد السجلات من نوع مستند معين في النظام",
            "parameters": {
                "type": "object",
                "properties": {
                    "doctype": {
                        "type": "string",
                        "description": "اسم نوع المستند بالإنجليزية، مثل: Customer, Supplier, Item, Sales Invoice, Purchase Invoice, Payment Entry, Journal Entry, Stock Entry, Employee",
                    }
                },
                "required": ["doctype"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_documents",
            "description": "اعرض أحدث السجلات من نوع مستند معين",
            "parameters": {
                "type": "object",
                "properties": {
                    "doctype": {"type": "string", "description": "اسم نوع المستند بالإنجليزية"},
                    "limit": {"type": "integer", "description": "عدد السجلات المطلوب، افتراضي 10"},
                },
                "required": ["doctype"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "ابحث عن مستندات بالاسم أو جزء منه — مثلا ابحث عن عميل باسم معين",
            "parameters": {
                "type": "object",
                "properties": {
                    "doctype": {"type": "string", "description": "اسم نوع المستند بالإنجليزية"},
                    "keyword": {"type": "string", "description": "كلمة البحث"},
                },
                "required": ["doctype", "keyword"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sum_documents",
            "description": "اجمع إجمالي قيمة مستندات معتمدة: فواتير مبيعات/مشتريات، أوامر بيع/شراء، عروض أسعار، سندات قبض ودفع",
            "parameters": {
                "type": "object",
                "properties": {
                    "doctype": {
                        "type": "string",
                        "description": "Sales Invoice أو Purchase Invoice أو Sales Order أو Purchase Order أو Quotation أو Payment Entry",
                    }
                },
                "required": ["doctype"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_diagnostics",
            "description": "فحص تشخيصي حقيقي لقاعدة البيانات: أرصدة مخزون سالبة، حركات مخزون سالبة، فواتير متأخرة السداد، مستندات مسودة متروكة. يرجع المشاكل بأماكنها وأرقام مستنداتها",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_document",
            "description": "اجلب تفاصيل مستند محدد برقمه — لفحص مستند بعينه",
            "parameters": {
                "type": "object",
                "properties": {
                    "doctype": {"type": "string", "description": "اسم نوع المستند بالإنجليزية"},
                    "name": {"type": "string", "description": "رقم/اسم المستند"},
                },
                "required": ["doctype", "name"],
            },
        },
    },
]


def execute_tool(name, args):
    """ينفذ الأداة ويرجع النتيجة كنص JSON للموديل"""
    args = args or {}
    try:
        if name == "count_documents":
            return _count(args)
        if name == "list_documents":
            return _list(args)
        if name == "search_documents":
            return _search(args)
        if name == "sum_documents":
            return _sum(args)
        if name == "run_diagnostics":
            return _diagnostics()
        if name == "get_document":
            return _get_doc(args)
        return json.dumps({"error": f"أداة غير معروفة: {name}"}, ensure_ascii=False)
    except Exception as e:
        frappe.log_error(f"AI Tool Error ({name}): {e}")
        return json.dumps({"error": str(e)}, ensure_ascii=False)


def _valid_doctype(doctype):
    if not doctype or str(doctype).startswith("__"):
        return False
    return bool(frappe.db.exists("DocType", doctype))


def _count(args):
    dt = (args.get("doctype") or "").strip()
    if not _valid_doctype(dt):
        return json.dumps({"error": f"نوع المستند '{dt}' غير موجود"}, ensure_ascii=False)
    return json.dumps({"doctype": dt, "count": frappe.db.count(dt)}, ensure_ascii=False)


def _list(args):
    dt = (args.get("doctype") or "").strip()
    if not _valid_doctype(dt):
        return json.dumps({"error": f"نوع المستند '{dt}' غير موجود"}, ensure_ascii=False)
    limit = min(int(args.get("limit") or 10), 25)
    names = frappe.get_all(dt, pluck="name", limit=limit, order_by="creation desc")
    return json.dumps({"doctype": dt, "total": frappe.db.count(dt), "latest": names},
                      ensure_ascii=False)


def _search(args):
    dt = (args.get("doctype") or "").strip()
    keyword = (args.get("keyword") or "").strip()
    if not _valid_doctype(dt):
        return json.dumps({"error": f"نوع المستند '{dt}' غير موجود"}, ensure_ascii=False)
    if not keyword:
        return json.dumps({"error": "كلمة البحث فارغة"}, ensure_ascii=False)
    names = frappe.get_all(dt, filters=[["name", "like", f"%{keyword}%"]],
                           pluck="name", limit=15)
    return json.dumps({"doctype": dt, "keyword": keyword, "matches": names},
                      ensure_ascii=False)


def _sum(args):
    from ai_agent.agent_loop import SUM_FIELDS
    dt = (args.get("doctype") or "").strip()
    field = SUM_FIELDS.get(dt)
    if not field:
        return json.dumps(
            {"error": f"الجمع غير مدعوم لـ '{dt}'. المدعوم: {', '.join(SUM_FIELDS)}"},
            ensure_ascii=False)
    total = frappe.db.sql(
        f"SELECT COALESCE(SUM({field}), 0) FROM `tab{dt}` WHERE docstatus = 1")[0][0]
    return json.dumps({"doctype": dt, "field": field,
                       "total": round(float(total), 2)}, ensure_ascii=False)


def _diagnostics():
    from ai_agent.agent_loop import DIAGNOSTICS
    report = {}
    total = 0
    for diag in DIAGNOSTICS:
        try:
            rows = frappe.db.sql(diag["sql"])
        except Exception as e:
            report[diag["title"]] = {"error": str(e)}
            continue
        if rows:
            total += len(rows)
            report[diag["title"]] = {
                "columns": diag["columns"],
                "count": len(rows),
                "rows": [[str(c) for c in row] for row in rows],
            }
        else:
            report[diag["title"]] = {"count": 0, "rows": []}
    return json.dumps({"problems_found": total, "details": report}, ensure_ascii=False)


def _get_doc(args):
    dt = (args.get("doctype") or "").strip()
    name = (args.get("name") or "").strip()
    if not _valid_doctype(dt):
        return json.dumps({"error": f"نوع المستند '{dt}' غير موجود"}, ensure_ascii=False)
    if not frappe.db.exists(dt, name):
        return json.dumps({"error": f"المستند '{name}' غير موجود في {dt}"}, ensure_ascii=False)
    doc = frappe.get_doc(dt, name)
    data = {}
    for key, value in doc.as_dict().items():
        if isinstance(value, (str, int, float)) and value not in (None, ""):
            data[key] = value
        if len(data) >= 40:
            break
    return json.dumps(data, ensure_ascii=False, default=str)
