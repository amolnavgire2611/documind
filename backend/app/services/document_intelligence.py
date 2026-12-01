# Author: Amol Navgire
import re
from datetime import datetime, timezone


class DocumentIntelligence:
    @staticmethod
    def analyze(text: str, analysis_type: str = "summary") -> dict:
        clean = " ".join(text.split())
        sentences = [item.strip() for item in re.split(r"(?<=[.!?])\s+", clean) if item.strip()]
        words = re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,}", clean.lower())

        frequency: dict[str, int] = {}
        stop = {"the", "and", "for", "with", "from", "this", "that", "are", "was", "will", "has", "have", "been", "its", "their", "all", "but", "was", "were"}
        for word in words:
            if word not in stop:
                frequency[word] = frequency.get(word, 0) + 1
        keywords = [word for word, _ in sorted(frequency.items(), key=lambda item: (-item[1], item[0]))[:12]]

        dates = re.findall(r"\b(?:\d{1,2}\s+[A-Za-z]+\s+\d{4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2})\b", text)
        amounts = re.findall(r"(?:[$€£]\s?\d+(?:[,.]\d+)*|\b\d+(?:[,.]\d+)*\s+(?:USD|EUR|GBP)\b)", text)
        organizations = re.findall(r"\b(?:[A-Z][A-Za-z0-9&.-]+\s)+(?:Inc|LLC|Ltd|Corp|Corporation|Company|Agency|Team|Department)\b", text)

        action_items = [sentence for sentence in sentences if re.search(r"\b(must|should|need to|recommend|action|deadline|scheduled|required|monitor|deploy)\b", sentence, re.I)]

        summary = " ".join(sentences[:3]) if sentences else clean[:500]
        document_type = "Financial report" if re.search(r"\bbudget|revenue|expense|amount|financial\b", clean, re.I) else "Policy or operations document" if re.search(r"\bpolicy|deadline|operations|compliance|procedure\b", clean, re.I) else "General document"

        return {
            "analysis_type": analysis_type,
            "summary": summary,
            "detailed_summary": " ".join(sentences[:8]) if sentences else summary,
            "important_points": sentences[:10],
            "keywords": keywords,
            "entities": {"dates": list(dict.fromkeys(dates)), "amounts": list(dict.fromkeys(amounts)), "organizations": list(dict.fromkeys(organizations))},
            "action_items": action_items,
            "document_type": document_type,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def classify(text: str, filename: str = "") -> dict:
        clean = " ".join(text.split())
        lower = clean.lower()
        name = filename.lower()
        rules = [
            ("Invoice", "Invoice", ["invoice", "bill to", "invoice number", "subtotal", "tax", "total due"], "Finance", "Accounts payable"),
            ("Purchase order", "Purchase order", ["purchase order", "po number", "vendor", "ship to"], "Procurement", "Purchasing"),
            ("Contract", "Contract", ["agreement", "party", "whereas", "term and termination", "governed by"], "Legal", "Contract management"),
            ("Non-disclosure agreement", "NDA", ["non-disclosure", "confidential information", "recipient", "disclosing party"], "Legal", "Privacy"),
            ("Resume", "Resume", ["resume", "experience", "education", "skills", "employment"], "Human Resources", "Recruiting"),
            ("Policy", "Policy", ["policy", "policy owner", "effective date", "must comply", "scope"], "Compliance", "Governance"),
            ("Audit report", "Audit report", ["audit report", "internal audit", "findings", "auditor", "control"], "Compliance", "Internal audit"),
            ("Financial statement", "Financial statement", ["balance sheet", "income statement", "cash flow", "assets", "liabilities"], "Finance", "Financial reporting"),
            ("Delivery note", "Delivery note", ["delivery note", "packing slip", "consignment", "delivered"], "Operations", "Logistics"),
            ("Insurance claim", "Insurance claim", ["insurance claim", "claim number", "insured", "policyholder", "loss"], "Insurance", "Claims"),
            ("Research paper", "Research paper", ["abstract", "methodology", "results", "references", "hypothesis"], "Research", "Research"),
            ("Work order", "Work order", ["work order", "worksite", "job number", "technician", "completion"], "Operations", "Field service"),
        ]
        scores: list[tuple[int, str, str, str, str, list[str]]] = []
        for category, subtype, keywords, industry, department in rules:
            matched = [keyword for keyword in keywords if keyword in lower or keyword in name]
            scores.append((len(matched), category, subtype, industry, department, matched))
        scores.sort(key=lambda item: item[0], reverse=True)
        count, category, subtype, industry, department, matched = scores[0]
        if count == 0:
            category = "General"
            subtype = "General document"
            industry = "Cross-industry"
            department = "General"
            matched = []
        confidence = min(0.99, 0.35 + (count * 0.16))
        if count < 2:
            confidence = min(confidence, 0.49)

        sensitive_terms = ["passport", "social security", "date of birth", "medical record", "bank account", "salary", "confidential"]
        sensitivity = "restricted" if any(term in lower for term in sensitive_terms) else "confidential" if category in {"Contract", "NDA", "Resume", "Policy", "Insurance claim"} else "internal"
        language = "en"
        evidence = []
        for keyword in matched[:5]:
            index = lower.find(keyword)
            if index >= 0:
                evidence.append({"term": keyword, "quote": clean[max(0, index - 60):index + 160].strip()[:220]})

        return {
            "category": category,
            "subtype": subtype,
            "industry": industry,
            "department": department,
            "business_function": "Document processing",
            "sensitivity": sensitivity,
            "language": language,
            "confidence": round(confidence, 3),
            "source": "deterministic",
            "status": "review_required" if confidence < 0.55 else "classified",
            "evidence": {"matched_terms": matched, "snippets": evidence},
        }

    @staticmethod
    def extract(text: str, fields: list[dict]) -> dict:
        clean = " ".join(text.split())
        extracted: dict[str, object] = {}
        evidence: dict[str, dict] = {}
        confidence_values: list[float] = []

        for field in fields:
            if not isinstance(field, dict):
                continue
            key = str(field.get("key", "")).strip()
            if not key:
                continue
            field_type = str(field.get("type", "text")).lower()
            aliases = field.get("aliases")
            if not isinstance(aliases, list):
                aliases = [str(field.get("label", key))]

            value: str | None = None
            quote: str | None = None
            pattern = field.get("pattern")
            if isinstance(pattern, str) and pattern:
                try:
                    match = re.search(pattern, text, re.I | re.M)
                    if match:
                        value = match.group(1) if match.lastindex else match.group(0)
                        value = value.strip()
                        quote = clean[max(0, match.start() - 50):match.end() + 100].strip()
                except re.error:
                    value = None
            if value is None:
                labels = [str(alias) for alias in aliases if str(alias).strip()]
                for label in labels:
                    match = re.search(
                        rf"(?im)\b{re.escape(label)}\b\s*(?:[:=-]\s*|\n+\s*)([^\n\r]{{1,300}})",
                        text,
                    )
                    if match:
                        value = match.group(1).strip()
                        quote = clean[max(0, match.start() - 30):match.end() + 30].strip()
                        break
            if value is None and field_type == "email":
                match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text)
                if match:
                    value = match.group(0)
                    quote = clean[max(0, match.start() - 30):match.end() + 30].strip()
            if value is None and field_type == "date":
                match = re.search(r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|(?:[A-Za-z]+\s+\d{1,2},?\s+\d{4})|\d{4}-\d{2}-\d{2})\b", text)
                if match:
                    value = match.group(0)
                    quote = clean[max(0, match.start() - 30):match.end() + 30].strip()
            if value is None and field_type in {"amount", "number"}:
                match = re.search(r"(?:[$€£]\s?\d[\d,.]*(?:\.\d+)?|\b\d[\d,.]*\s+(?:USD|EUR|GBP)\b)", text)
                if match:
                    value = match.group(0)
                    quote = clean[max(0, match.start() - 30):match.end() + 30].strip()

            extracted[key] = value
            if value is not None:
                evidence[key] = {"quote": quote or value, "method": "deterministic"}
                confidence_values.append(0.95)
            elif bool(field.get("required")):
                evidence[key] = {"quote": None, "method": "not_found", "required": True}
                confidence_values.append(0.0)
            else:
                confidence_values.append(0.5)

        confidence = round(sum(confidence_values) / len(confidence_values), 3) if confidence_values else 0.0
        return {"fields": extracted, "source_evidence": evidence, "confidence": confidence}
