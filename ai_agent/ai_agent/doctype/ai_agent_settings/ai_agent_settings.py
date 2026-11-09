# Copyright (c) 2026, MohamedKhaledKhatab and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class AIAgentSettings(Document):
    def validate(self):
        # لو المزود اتغيّر من Ollama لأي مزود تاني — امسح بيانات Ollama
        if self.api_provider and self.api_provider != "Ollama":
            self.ollama_base_url = ""
        # لو المزود Ollama — مفيش API Key، امسحه
        if self.api_provider == "Ollama":
            self.api_key = ""