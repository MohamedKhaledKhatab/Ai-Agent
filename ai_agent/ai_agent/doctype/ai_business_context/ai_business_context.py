# -*- coding: utf-8 -*-
import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

from ai_agent.ifrs_knowledge import ACTIVITY_FIELDS, get_applicable_standards


class AIBusinessContext(Document):
    def validate(self):
        # احسب المعايير المطبقة تلقائيًا من الأنشطة المختارة
        flags = {field: 1 for field in ACTIVITY_FIELDS if self.get(field)}
        standards = get_applicable_standards(flags)
        self.applicable_standards = "\n".join(standards)
        self.standards_count = len(standards)

    def analyze_business(self):
        """تحليل وصف البيزنس بالـ AI واقتراح المعايير ونقاط الفحص"""
        if not (self.business_description or "").strip():
            frappe.throw("اكتب وصف نشاط الشركة الأول في خانة «وصف نشاط الشركة بالتفصيل».")

        from ai_agent.agent_engine import AIAgentEngine
        from ai_agent.ifrs_knowledge import build_ifrs_prompt

        engine = AIAgentEngine()
        codes = self.applicable_standards.splitlines() if self.applicable_standards else None
        system_prompt = (
            "أنت مستشار معايير IFRS خبير. حلّل نشاط الشركة وحدد كل معايير IFRS/IAS "
            "المطبقة عليه مع سبب التطبيق. أجب بالعربية الواضحة وبالنقاط.\n\n"
            + build_ifrs_prompt(codes)
        )
        user_message = (
            "وصف نشاط الشركة:\n" + self.business_description
            + "\n\nالقطاع: " + (self.industry or "غير محدد")
            + "\n\nالمعايير المحددة آليًا من الأنشطة المختارة:\n" + (self.applicable_standards or "لا يوجد")
            + "\n\nالمطلوب بالترتيب:"
            + "\n1) هل هناك معايير ناقصة يجب إضافتها؟ اذكرها بالكود والسبب."
            + "\n2) هل هناك معايير في القائمة غير مطبقة فعلًا؟"
            + "\n3) أهم 10 نقاط فحص دورية لهذا النشاط تحديدًا داخل ERPNext."
        )
        result = engine.call_ai(system_prompt, user_message)
        self.ai_analysis = result
        self.last_analyzed = now_datetime()
        self.save()
        return result


@frappe.whitelist()
def run_business_analysis():
    doc = frappe.get_single("AI Business Context")
    return doc.analyze_business()
