# -*- coding: utf-8 -*-
"""مولّد القوائم المالية المتوافقة مع IFRS — بنماذج عرض حسب نوع النشاط"""
import frappe
from frappe.utils import nowdate, flt
import json, re
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
HEAD_FONT = Font(bold=True, color="FFFFFF")
SUB_FILL = PatternFill("solid", fgColor="D9E2F3")
RIGHT = Alignment(horizontal="right")
NUMFMT = '#,##0.00'

# ─── نماذج الأنشطة: أقسام قائمة الدخل ───
# كل قسم: title / side (Income|Expense) / account_type / name_contains
# القسم الفارغ من account_type و name_contains = يلتقط كل الباقي من نفس الجانب
FS_PROFILES = {
    "تجارية": {
        "title": "شركة تجارية",
        "sections": [
            {"title": "إيرادات المبيعات", "side": "Income", "account_type": ["Income Account"]},
            {"title": "تكلفة المبيعات", "side": "Expense", "account_type": ["Cost of Goods Sold"]},
            "GROSS",
            {"title": "المصروفات التشغيلية والإدارية", "side": "Expense"},
        ],
    },
    "خدمية": {
        "title": "شركة خدمية",
        "sections": [
            {"title": "إيرادات الخدمات", "side": "Income"},
            {"title": "التكاليف المباشرة للخدمات", "side": "Expense", "account_type": ["Cost of Goods Sold"], "name_contains": ["تكلفة", "cost"]},
            "GROSS",
            {"title": "المصروفات الإدارية والعمومية", "side": "Expense"},
        ],
    },
    "استثمار عقاري": {
        "title": "شركة استثمار عقاري",
        "sections": [
            {"title": "إيرادات بيع الوحدات العقارية", "side": "Income", "name_contains": ["بيع", "وحدات", "عقار", "sales"]},
            {"title": "إيرادات الإيجارات", "side": "Income", "name_contains": ["إيجار", "rent"]},
            {"title": "فروق إعادة تقييم العقارات الاستثمارية", "side": "Income", "name_contains": ["تقييم", "إعادة", "valuation", "fair value"]},
            {"title": "إيرادات أخرى", "side": "Income"},
            {"title": "تكلفة الوحدات المباعة", "side": "Expense", "account_type": ["Cost of Goods Sold"], "name_contains": ["تكلفة", "cost"]},
            "GROSS",
            {"title": "مصروفات التشغيل والإدارة", "side": "Expense"},
        ],
    },
    "مقاولات": {
        "title": "شركة مقاولات",
        "sections": [
            {"title": "إيرادات العقود والمستخلصات", "side": "Income"},
            {"title": "تكاليف العقود المباشرة", "side": "Expense", "account_type": ["Cost of Goods Sold"], "name_contains": ["تكلفة", "مشروع", "cost", "project"]},
            "GROSS",
            {"title": "المصروفات الإدارية والعمومية", "side": "Expense"},
        ],
    },
    "عام": {
        "title": "نموذج عام",
        "sections": [
            {"title": "الإيرادات", "side": "Income"},
            {"title": "المصروفات", "side": "Expense"},
        ],
    },
}


def generate_financial_statements(from_date=None, to_date=None, company=None):
    """ينشئ ملف Excel بالقوائم المالية + الملاحظات والمعالجات — يُستدعى من أداة الـ Agent"""
    if not company:
        try:
            from erpnext import get_default_company
            company = get_default_company()
        except Exception:
            company = frappe.db.get_default("company")
    to_date = to_date or nowdate()
    if not from_date:
        from_date = str(to_date)[:4] + "-01-01"

    tb = _trial_balance(company, from_date, to_date)
    if not tb:
        return {"error": "لا توجد قيود GL في الفترة المحددة", "company": company, "period": f"{from_date} → {to_date}"}

    profile, ctx = _resolve_profile()
    totals = _totals(tb)
    issues = _rule_checks(tb)
    issues += _standard_checks(tb, ctx)
    issues += _profile_checks(tb, profile, ctx)

    file_url, file_name = _build_excel(tb, issues, totals, company, from_date, to_date, profile, ctx)
    ai_analysis = _ai_analysis(issues, totals, profile, ctx)

    return {
        "file_url": file_url,
        "file_name": file_name,
        "company": company,
        "period": f"{from_date} → {to_date}",
        "profile": profile,
        "accounts_count": len(tb),
        "issues_count": len(issues),
        "totals": totals,
        "ai_analysis": ai_analysis,
    }


# ─── البيانات ───

def _trial_balance(company, from_date, to_date):
    rows = frappe.db.sql("""
        SELECT gle.account, a.root_type, a.account_type,
            SUM(CASE WHEN gle.posting_date < %(from_date)s THEN gle.debit - gle.credit ELSE 0 END) AS opening,
            SUM(CASE WHEN gle.posting_date BETWEEN %(from_date)s AND %(to_date)s THEN gle.debit ELSE 0 END) AS period_debit,
            SUM(CASE WHEN gle.posting_date BETWEEN %(from_date)s AND %(to_date)s THEN gle.credit ELSE 0 END) AS period_credit,
            SUM(gle.debit - gle.credit) AS closing
        FROM `tabGL Entry` gle
        JOIN `tabAccount` a ON a.name = gle.account
        WHERE gle.company = %(company)s AND gle.posting_date <= %(to_date)s AND gle.is_cancelled = 0
        GROUP BY gle.account, a.root_type, a.account_type
        ORDER BY gle.account
    """, {"company": company, "from_date": from_date, "to_date": to_date}, as_dict=True)
    for r in rows:
        for k in ("opening", "period_debit", "period_credit", "closing"):
            r[k] = flt(r[k], 2)
    return rows


def _totals(tb):
    t = {"assets": 0, "liabilities": 0, "equity": 0, "income": 0, "expenses": 0}
    m = {"Asset": "assets", "Liability": "liabilities", "Equity": "equity", "Income": "income", "Expense": "expenses"}
    for r in tb:
        k = m.get(r["root_type"])
        if k:
            t[k] = flt(t[k] + r["closing"], 2)
    return t


# ─── نموذج النشاط ───

def _get_ctx():
    try:
        return frappe.get_single("AI Business Context")
    except Exception:
        return None


def _resolve_profile():
    """نموذج القوائم: من خانة الاختيار، أو استنتاج تلقائي من خانات النشاط"""
    ctx = _get_ctx()
    if ctx:
        p = (ctx.get("statement_profile") or "تلقائي").strip()
        if p and p != "تلقائي" and p in FS_PROFILES:
            return p, ctx
        if ctx.get("real_estate") or ctx.get("investment_property"):
            return "استثمار عقاري", ctx
        if ctx.get("construction_contracts"):
            return "مقاولات", ctx
        if ctx.get("sells_goods"):
            return "تجارية", ctx
        if ctx.get("provides_services"):
            return "خدمية", ctx
    return "عام", ctx


# ─── الفحوصات ───

def _issue(severity, standard, issue, treatment):
    return {"severity": severity, "standard": standard, "issue": issue, "treatment": treatment}


def _rule_checks(tb):
    """فحوصات قواعدية عامة على ميزان المراجعة"""
    out = []
    for r in tb:
        acc = r["account"]
        if r["root_type"] == "Asset" and r["closing"] < -0.01:
            out.append(_issue("عالي", "IAS 1", f"حساب أصل «{acc}» برصيد دائن ({r['closing']:,.2f})", "راجع القيود المرتبطة: غالبًا قيد معكوس أو تسوية ناقصة"))
        if r["root_type"] == "Liability" and r["closing"] > 0.01:
            out.append(_issue("عالي", "IAS 1", f"حساب التزام «{acc}» برصيد مدين ({r['closing']:,.2f})", "راجع سندات السداد والمطابقة مع المورد"))
        if r["root_type"] == "Income" and r["period_debit"] > r["period_credit"] + 0.01:
            out.append(_issue("متوسط", "IFRS 15", f"حساب إيراد «{acc}» حركته المدينة أعلى من الدائنة في الفترة", "تأكد من مردودات/تخفيضات الإيراد واعترافها في الفترة الصحيحة"))
        if r["root_type"] == "Expense" and r["period_credit"] > r["period_debit"] + 0.01:
            out.append(_issue("متوسط", "IAS 1", f"حساب مصروف «{acc}» حركته الدائنة أعلى من المدينة في الفترة", "راجع القيود العكسية: ربما استرداد سُجّل بالخطأ كتخفيض مصروف"))
        low = (acc or "").lower()
        if r.get("account_type") == "Temporary" or "suspense" in low or "مؤقت" in low or "temporary" in low:
            if abs(r["closing"]) > 0.01:
                out.append(_issue("عالي", "IAS 8", f"حساب مؤقت «{acc}» عليه رصيد ({r['closing']:,.2f})", "الحسابات المؤقتة يجب أن تقفل: حدد القيد الصحيح ورحّل الرصيد"))
    return out


def _standard_checks(tb, ctx):
    """فحوصات مرتبطة بالمعايير المطبقة حسب سياق البيزنس"""
    out = []
    if not ctx:
        return out
    names = " ".join((r["account"] or "").lower() for r in tb)
    if ctx.get("has_fixed_assets"):
        dep = any(r.get("account_type") == "Depreciation" and abs(r["period_debit"]) > 0 for r in tb)
        fa = any(r.get("account_type") == "Fixed Asset" and abs(r["closing"]) > 0.01 for r in tb)
        if fa and not dep:
            out.append(_issue("عالي", "IAS 16", "توجد أصول ثابتة بدون أي مصروف إهلاك في الفترة", "شغّل ترحيل الإهلاك الدوري أو سجّل قيد إهلاك يدوي بالمجمع الصحيح"))
    if ctx.get("foreign_currency"):
        if not any(k in names for k in ["صرف", "exchange", "عملة", "تحويل"]):
            out.append(_issue("متوسط", "IAS 21", "نشاط بعملات أجنبية بدون حساب فروق تقويم عملة", "أنشئ حساب فروق تقويم عملات وفعّل إعادة التقييم في نهاية الفترة"))
    return out


def _profile_checks(tb, profile, ctx):
    """فحوصات خاصة بنموذج النشاط المختار"""
    out = []
    names = " ".join((r["account"] or "").lower() for r in tb)
    if profile == "استثمار عقاري":
        if not any(k in names for k in ["عقار استثماري", "investment prop", "استثمارية"]):
            out.append(_issue("متوسط", "IAS 40", "نشاط استثمار عقاري بدون حساب «عقارات استثمارية» في شجرة الحسابات", "أنشئ حساب أصول للعقارات الاستثمارية وحدد نموذج القياس (قيمة عادلة أو تكلفة) مع الإفصاح المطلوب"))
        if ctx and ctx.get("borrowing_costs") and not any(k in names for k in ["فوائد", "interest", "تمويل"]):
            out.append(_issue("متوسط", "IAS 23", "تكاليف اقتراض مفعّلة بدون حساب مصروف فوائد/تمويل واضح", "راجع رسملة تكاليف الاقتراض على الأصول المؤهلة قيد الإنشاء"))
    elif profile == "تجارية":
        has_stock = any(r.get("account_type") == "Stock" and abs(r["closing"]) > 0.01 for r in tb)
        has_cogs = any(r.get("account_type") == "Cost of Goods Sold" and abs(r["period_debit"] - r["period_credit"]) > 0.01 for r in tb)
        if has_stock and not has_cogs:
            out.append(_issue("عالي", "IAS 2", "يوجد رصيد مخزون لكن لا توجد حركة تكلفة مبيعات في الفترة", "راجع ترحيل تكلفة البضاعة المباعة وتقييم المخزون بالتكلفة أو صافي القيمة البيعية أيهما أقل"))
    elif profile == "مقاولات":
        if not any(k in names for k in ["عقود", "contract", "مستخلص", "تحت التنفيذ", "wip"]):
            out.append(_issue("متوسط", "IFRS 15", "نشاط مقاولات بدون حسابات أصول/التزامات عقود", "أنشئ حسابات «أصول عقود» و«التزامات عقود» وطابق الإيراد مع نسبة الإنجاز"))
    return out



def _ai_sections(tb, profile, ctx):
    """يسأل الـ AI عن التقسيم الأنسب لحسابات قائمة الدخل — يرجع None عند أي فشل فيشتغل القالب الاحتياطي"""
    accounts = [
        {"account": r["account"], "root_type": r["root_type"], "account_type": r.get("account_type") or ""}
        for r in tb if r["root_type"] in ("Income", "Expense") and abs(r["closing"]) > 0.005
    ]
    if not accounts:
        return None
    req = (ctx.get("fs_requirements") or "").strip() if ctx else ""
    prompt = (
        f"أنت مدير حسابات خبير في IFRS. قسّم حسابات قائمة الدخل التالية إلى أقسام عرض احترافية مناسبة لنشاط «{profile}».\n"
        'أعد JSON فقط بدون أي نص آخر بالشكل: {"sections":[{"title":"اسم القسم بالعربية","accounts":["اسم الحساب كما هو حرفيًا"]}]}\n'
        "قواعد صارمة: كل حساب يظهر مرة واحدة فقط، لا تحذف أي حساب، لا تخترع حسابات، أقسام الإيرادات أولًا ثم التكاليف المباشرة ثم المصروفات.\n"
        + (f"متطلبات المراجع الإلزامية: {req}\n" if req else "")
        + "الحسابات:\n" + json.dumps(accounts, ensure_ascii=False)
    )
    try:
        from ai_agent.agent_core import run_agent
        result = run_agent(prompt)
        text = result.get("reply") if isinstance(result, dict) else (result or "")
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        data = json.loads(m.group(0))
        valid = []
        seen = set()
        all_names = {a["account"] for a in accounts}
        for s in (data.get("sections") or []):
            names = [a for a in (s.get("accounts") or []) if a in all_names and a not in seen]
            if names:
                seen.update(names)
                valid.append({"title": str(s.get("title") or "قسم"), "accounts": names})
        missing = [a for a in all_names if a not in seen]
        if missing:
            inc = [a for a in missing if next(x for x in accounts if x["account"] == a)["root_type"] == "Income"]
            exp = [a for a in missing if a not in inc]
            if inc:
                valid.append({"title": "إيرادات أخرى", "accounts": inc})
            if exp:
                valid.append({"title": "مصروفات أخرى", "accounts": exp})
        return valid or None
    except Exception:
        return None


def _render_ai_sections(ws, tb, ai_secs):
    """عرض الأقسام اللي اقترحها الـ AI — يعيد صافي الربح"""
    by_name = {r["account"]: r for r in tb}
    running = 0.0
    gross_done = False
    for sec in ai_secs:
        rows = [by_name[a] for a in sec["accounts"] if a in by_name]
        rows = [r for r in rows if abs(r["closing"]) > 0.005]
        if not rows:
            continue
        side = "Income" if sum(1 for r in rows if r["root_type"] == "Income") * 2 >= len(rows) else "Expense"
        if side == "Expense" and not gross_done:
            _put(ws, "مجمل الربح / (الخسارة)", flt(running, 2), bold=True)
            gross_done = True
        ws.append([sec["title"]])
        for c in ws[ws.max_row]:
            c.font = BOLD
        subtotal = 0.0
        for r in rows:
            amt = -r["closing"] if r["root_type"] == "Income" else r["closing"]
            subtotal += amt
            _put(ws, r["account"], amt)
        running += subtotal if side == "Income" else -subtotal
        _put(ws, f"إجمالي {sec['title']}", flt(subtotal, 2), bold=True)
    return running


# ─── بناء ملف Excel ───

def _sheet(wb, title):
    ws = wb.create_sheet(title)
    ws.sheet_view.rightToLeft = True
    return ws


def _header_row(ws, cols):
    ws.append(cols)
    for c in ws[ws.max_row]:
        c.font = HEAD_FONT
        c.fill = HEAD_FILL
        c.alignment = RIGHT


def _put(ws, label, value, bold=False, is_num=True):
    ws.append([label, value])
    row = ws[ws.max_row]
    if bold:
        for c in row:
            c.font = BOLD
            c.fill = SUB_FILL
    if is_num and isinstance(value, (int, float)):
        row[1].number_format = NUMFMT
    for c in row:
        c.alignment = RIGHT


def _match(row, sec):
    if not sec.get("account_type") and not sec.get("name_contains"):
        return True
    if sec.get("account_type") and row.get("account_type") in sec["account_type"]:
        return True
    name = (row.get("account") or "").lower()
    if sec.get("name_contains") and any(k.lower() in name for k in sec["name_contains"]):
        return True
    return False


def _build_excel(tb, issues, totals, company, from_date, to_date, profile, ctx):
    wb = Workbook()
    wb.remove(wb.active)
    meta = FS_PROFILES.get(profile, FS_PROFILES["عام"])
    req = (ctx.get("fs_requirements") or "").strip() if ctx else ""

    # 1) ميزان المراجعة
    ws = _sheet(wb, "ميزان المراجعة")
    _header_row(ws, ["الحساب", "النوع", "رصيد أول المدة", "مدين الفترة", "دائن الفترة", "الرصيد الختامي"])
    for r in tb:
        ws.append([r["account"], r["root_type"], r["opening"], r["period_debit"], r["period_credit"], r["closing"]])
        for c in ws[ws.max_row][2:]:
            c.number_format = NUMFMT

    # 2) قائمة الدخل — بأقسام نموذج النشاط
    ws = _sheet(wb, "قائمة الدخل")
    ws.append(["قائمة الدخل", meta["title"], f"{from_date} → {to_date}"])
    for c in ws[ws.max_row]:
        c.font = TITLE
    incomes = [r for r in tb if r["root_type"] == "Income"]
    expenses = [r for r in tb if r["root_type"] == "Expense"]
    assigned = set()
    running = 0.0

    def render_section(sec):
        nonlocal running
        side = sec["side"]
        pool = incomes if side == "Income" else expenses
        matched = [r for r in pool if id(r) not in assigned and _match(r, sec)]
        matched = [r for r in matched if abs(r["closing"]) > 0.005 or abs(r["period_debit"] - r["period_credit"]) > 0.005]
        if not matched:
            return
        for r in matched:
            assigned.add(id(r))
        ws.append([sec["title"]])
        for c in ws[ws.max_row]:
            c.font = BOLD
        subtotal = 0.0
        for r in matched:
            amt = -r["closing"] if side == "Income" else r["closing"]
            subtotal += amt
            _put(ws, r["account"], amt)
        running += subtotal if side == "Income" else -subtotal
        _put(ws, f"إجمالي {sec['title']}", flt(subtotal, 2), bold=True)

    ai_secs = _ai_sections(tb, profile, ctx)
    if ai_secs:
        running = _render_ai_sections(ws, tb, ai_secs)
    else:
        for sec in meta["sections"]:
            if sec == "GROSS":
                _put(ws, "مجمل الربح / (الخسارة)", flt(running, 2), bold=True)
            else:
                render_section(sec)
        # أي حسابات لم تلتقطها الأقسام — لا يضيع أي رقم
        for side, pool, label in (("Income", incomes, "إيرادات أخرى"), ("Expense", expenses, "مصروفات أخرى")):
            rest = [r for r in pool if id(r) not in assigned and abs(r["closing"]) > 0.005]
            if rest:
                render_section({"title": label, "side": side})
    _put(ws, "صافي الربح / (الخسارة) للفترة", flt(running, 2), bold=True)

    # 3) المركز المالي
    ws = _sheet(wb, "المركز المالي")
    ws.append(["قائمة المركز المالي", meta["title"], f"في {to_date}"])
    for c in ws[ws.max_row]:
        c.font = TITLE
    for root, title, sign in (("Asset", "الأصول", 1), ("Liability", "الالتزامات", -1), ("Equity", "حقوق الملكية", -1)):
        group = [r for r in tb if r["root_type"] == root and abs(r["closing"]) > 0.005]
        if not group:
            continue
        ws.append([title])
        for c in ws[ws.max_row]:
            c.font = BOLD
        subtotal = 0.0
        for r in group:
            amt = r["closing"] * sign
            subtotal += amt
            _put(ws, r["account"], amt)
        _put(ws, f"إجمالي {title}", flt(subtotal, 2), bold=True)
    assets = totals["assets"]
    liab_eq = -totals["liabilities"] - totals["equity"] - totals["income"] + totals["expenses"]
    diff = flt(assets - liab_eq, 2)
    _put(ws, "فحص معادلة المركز المالي (الأصول = التزامات + حقوق ملكية + نتيجة الفترة)", diff)
    ws.append(["✓ متوازنة" if abs(diff) < 0.01 else "✗ فرق يحتاج مراجعة"])

    # 4) ملاحظات ومعالجات
    ws = _sheet(wb, "ملاحظات ومعالجات")
    _header_row(ws, ["الخطورة", "المعيار", "الملاحظة", "المعالجة المقترحة"])
    for i in issues:
        ws.append([i["severity"], i["standard"], i["issue"], i["treatment"]])
    if not issues:
        ws.append(["—", "—", "لا توجد ملاحظات", "—"])

    # 5) بيفوت - نوع الحساب
    ws = _sheet(wb, "بيفوت - نوع الحساب")
    _header_row(ws, ["نوع الحساب", "رصيد أول المدة", "مدين الفترة", "دائن الفترة", "الرصيد الختامي"])
    pivot = {}
    for r in tb:
        p = pivot.setdefault(r["root_type"], [0, 0, 0, 0])
        p[0] += r["opening"]; p[1] += r["period_debit"]; p[2] += r["period_credit"]; p[3] += r["closing"]
    for k, v in pivot.items():
        ws.append([k] + [flt(x, 2) for x in v])
        for c in ws[ws.max_row][1:]:
            c.number_format = NUMFMT

    # 6) بيفوت - شهري
    ws = _sheet(wb, "بيفوت - شهري")
    _header_row(ws, ["الشهر", "نوع الحساب", "مدين", "دائن", "صافي الحركة"])
    monthly = frappe.db.sql("""
        SELECT CONCAT(YEAR(gle.posting_date), '-', LPAD(MONTH(gle.posting_date), 2, '0')) AS ym,
            a.root_type, SUM(gle.debit) AS d, SUM(gle.credit) AS c
        FROM `tabGL Entry` gle
        JOIN `tabAccount` a ON a.name = gle.account
        WHERE gle.company = %(company)s AND gle.posting_date BETWEEN %(from_date)s AND %(to_date)s AND gle.is_cancelled = 0
        GROUP BY ym, a.root_type ORDER BY ym, a.root_type
    """, {"company": company, "from_date": from_date, "to_date": to_date}, as_dict=True)
    for m in monthly:
        ws.append([m["ym"], m["root_type"], flt(m["d"], 2), flt(m["c"], 2), flt(m["d"] - m["c"], 2)])
        for c in ws[ws.max_row][2:]:
            c.number_format = NUMFMT

    # 7) بيانات خام GL
    ws = _sheet(wb, "بيانات خام GL")
    _header_row(ws, ["التاريخ", "الحساب", "نوع المستند", "رقم المستند", "مدين", "دائن"])
    raw = frappe.db.sql("""
        SELECT posting_date, account, voucher_type, voucher_no, debit, credit
        FROM `tabGL Entry`
        WHERE company = %(company)s AND posting_date BETWEEN %(from_date)s AND %(to_date)s AND is_cancelled = 0
        ORDER BY posting_date LIMIT 5000
    """, {"company": company, "from_date": from_date, "to_date": to_date}, as_dict=True)
    for g in raw:
        ws.append([str(g["posting_date"]), g["account"], g["voucher_type"], g["voucher_no"], flt(g["debit"], 2), flt(g["credit"], 2)])

    # 8) متطلبات المراجع
    ws = _sheet(wb, "متطلبات المراجع")
    ws.append(["نموذج القوائم المستخدم", meta["title"]])
    ws.append([])
    ws.append(["متطلبات شكل القوائم (من AI Business Context):"])
    ws[ws.max_row][0].font = BOLD
    if req:
        for line in req.split("\n"):
            ws.append([line])
    else:
        ws.append(["لم تُحدد متطلبات خاصة — اتبعنا العرض القياسي لنموذج النشاط"])

    for sheet in wb.worksheets:
        sheet.column_dimensions["A"].width = 45
        sheet.column_dimensions["B"].width = 30
        for col in ("C", "D", "E", "F"):
            sheet.column_dimensions[col].width = 18

    output = BytesIO()
    wb.save(output)
    file_name = f"القوائم_المالية_{company}_{to_date}.xlsx"
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": file_name,
        "is_private": 1,
        "content": output.getvalue(),
    })
    file_doc.save(ignore_permissions=True)
    frappe.db.commit()
    return file_doc.file_url, file_name


# ─── تحليل الـ AI ───

def _ai_analysis(issues, totals, profile, ctx):
    req = (ctx.get("fs_requirements") or "").strip() if ctx else ""
    top_issues = "\n".join(f"- [{i['standard']}] {i['issue']}" for i in issues[:8]) or "لا توجد ملاحظات"
    prompt = (
        f"أنت مراجع حسابات. لخّص نتيجة فحص القوائم المالية لنشاط «{profile}» في 4 نقاط كحد أقصى بالعربية.\n"
        f"الأصول: {totals['assets']:,.2f} | الالتزامات: {totals['liabilities']:,.2f} | حقوق الملكية: {totals['equity']:,.2f} | "
        f"الإيرادات: {totals['income']:,.2f} | المصروفات: {totals['expenses']:,.2f}\n"
        f"الملاحظات ({len(issues)}):\n{top_issues}\n"
        f"متطلبات المراجع الخاصة: {req or 'لا يوجد'}\n"
        "ركّز على: أخطر ملاحظة، المعالجة، ومدى التوافق مع المعايير المذكورة. ممنوع مقدمات."
    )
    try:
        from ai_agent.agent_core import run_agent
        result = run_agent(prompt)
        if isinstance(result, dict):
            return result.get("reply") or "—"
        return result or "—"
    except Exception as e:
        return f"تعذّر التحليل الآلي: {e}"
