# -*- coding: utf-8 -*-
"""
حلقة الوكيل الحقيقي — agent_core
يدعم: OpenAI / Z.ai (OpenAI-compatible) / Ollama محلي.
الموديل يستلم سؤال المستخدم + صندوق العدّة، ويقرر بنفسه أنهي أداة
يناديها → يقرا النتيجة الحقيقية → يكمل أو يجاوب. حد أقصى 6 لفات.
"""

import json

import frappe
import requests

MAX_ITERATIONS = 6

SYSTEM_PROMPT = """أنت وكيل ذكي داخل نظام ERPNext — محاسب ومراجع نظم خبير.

قواعد الرد الصارمة:
1. الرد على قد السؤال: سؤال عن رقم = سطر واحد فيه الرقم فقط. سؤال قائمة = القائمة بس. سؤال فحص = نقاط مختصرة. ممنوع مقدمات أو خواتم أو «بناءً على البيانات المقدمة» أو إعادة صياغة السؤال.
2. ممنوع تقول للمستخدم «روح اعمل» أو «افحص بنفسك» — نفّذ بالأدوات المتاحة.
3. أي رقم أو حقيقة من النظام تجيبها بأداة — ممنوع التخمين.
4. عند وجود مشكلة: مكانها بالظبط (رقم المستند/الحساب/الصنف) + السبب المحتمل + المعيار المخالف — بدون حشو.
5. ممنوع توصيات أو «خطوات قادمة» أو أسئلة راجعة للمستخدم إلا لو طلب صراحة.
6. عند طلب فحص أو مشاكل: نادي run_diagnostics أولًا، وعند الاشتباه في مستند افحصه بـ get_document.
7. عند السؤال عن أخطاء أو بقز النظام: نادي get_error_logs.
8. العربية البسيطة فقط — ممنوع أي كلمة إنجليزية (عدا أرقام المستندات وأكواد المعايير).
"""


def run_agent(user_message):
    text = (user_message or "").strip()
    if not text:
        return None

    try:
        settings = frappe.get_single("AI Agent Settings")
        provider = (settings.get("api_provider") or "").strip()
        model = (settings.get("model_name") or "").strip()
        try:
            api_key = settings.get_password("api_key") or ""
        except Exception:
            api_key = settings.get("api_key") or ""
        ollama_url = (settings.get("ollama_base_url") or "").rstrip("/")
        custom_url = (settings.get("custom_base_url") or "").rstrip("/")
    except Exception:
        return None

    if not model:
        return None

    if provider == "Ollama":
        if not ollama_url:
            return None
        url = f"{ollama_url}/api/chat"
        headers = {"Content-Type": "application/json"}
    elif provider == "OpenAI":
        if not api_key:
            return None
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {api_key}"}
    elif provider == "OpenAI-Compatible":
        if not api_key or not custom_url:
            return None
        url = f"{custom_url}/chat/completions"
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {api_key}"}
    elif provider == "Z.ai":
        if not api_key:
            return None
        url = "https://api.z.ai/api/paas/v4/chat/completions"
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {api_key}"}
    else:
        return None

    from ai_agent.agent_tools import TOOLS, execute_tool

    system = SYSTEM_PROMPT
    try:
        from ai_agent.ifrs_knowledge import (
            build_ifrs_prompt,
            get_applicable_codes_from_db,
            get_business_context_text,
        )
        ctx = get_business_context_text()
        if ctx:
            system += "\n\nمعلومات عن نشاط الشركة:\n" + ctx
        codes = get_applicable_codes_from_db()
        if codes:
            system += "\n\n" + build_ifrs_prompt(codes)
    except Exception:
        pass

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": text},
    ]

    for _ in range(MAX_ITERATIONS):
        payload = {
            "model": model,
            "messages": messages,
            "tools": TOOLS,
            "temperature": 0.1,
        }
        if provider == "Ollama":
            payload.pop("temperature")
            payload["stream"] = False
            payload["options"] = {"temperature": 0.1}
        else:
            payload["max_tokens"] = 2048
        if provider == "OpenAI-Compatible" and "gpt-oss" in model:
            payload["reasoning_effort"] = "low"

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=120)
            result = resp.json()
        except Exception as e:
            frappe.log_error(f"AI Agent Core ({provider}): {e}")
            return None

        if "error" in result:
            err = result["error"]
            err_msg = err.get("message") if isinstance(err, dict) else str(err)
            frappe.log_error(f"AI Agent Core ({provider}): {err_msg}")
            return None

        if provider == "Ollama":
            msg = result.get("message") or {}
        else:
            choices = result.get("choices") or []
            if not choices:
                return None
            msg = choices[0].get("message") or {}

        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            content = (msg.get("content") or "").strip()
            return content or None

        messages.append({
            "role": "assistant",
            "content": msg.get("content") or "",
            "tool_calls": tool_calls,
        })
        for call in tool_calls:
            fn = call.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            output = execute_tool(fn.get("name"), args)
            tool_msg = {"role": "tool", "name": fn.get("name"), "content": output}
            if provider != "Ollama" and call.get("id"):
                tool_msg["tool_call_id"] = call["id"]
            messages.append(tool_msg)

    return None
