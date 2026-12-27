from __future__ import annotations

import re
from typing import Any

# Dates (YYYY-MM-DD, DD/MM/YYYY, etc.), versions (v1 / v2.0), markdown headings/list markers, and article/extract numbers
_DATE_RE = re.compile(r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b")
_VERSION_RE = re.compile(r"\bv\d+(?:\.\d+)*\b", re.IGNORECASE)
_SECTION_REF_RE = re.compile(
    r"(?:\b(?:article|art\.?|extrait|section|étape|etape|القاعدة|المادة|قسم)\s*#?\s*\d+\b)",
    re.IGNORECASE,
)
_HEADING_NUM_RE = re.compile(r"(?m)^#{1,6}\s*\d+[.)]\s+")
_LIST_PREFIX_RE = re.compile(r"(?m)^\s*\d+[.)](?:\s+|(?=[a-zA-Z0-9]))")
_STAR_OFFER_RE = re.compile(r"(?<!\*)\*(3|5|6)\b")
_NUMBER_RE = re.compile(
    r"(?<![A-Za-zÀ-ÿ0-9])(?:\d{1,3}(?:[\s\u00a0.,]\d{3})+|\d+(?:[.,]\d+)?)(?=(?:\s*(?:%|dh|go)\b|[^A-Za-zÀ-ÿ0-9]|$))",
    re.IGNORECASE,
)

_CITATION_WORDS = (
    "source",
    "المصدر",
    "مصدر",
    "article",
    "orange maroc",
    "assistance orange money",
    "conditions générales",
    "grille tarifaire",
    "orange_money_",
)

# Concept groups for multilingual expected_facts verification (FR / Arabic / Arabizi)
_CONCEPT_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "gratuit",
        (
            "gratuit",
            "gratuite",
            "gratuitement",
            "مجان",
            "فابور",
            "fabor",
            "majjan",
            "ma kaynch l'frais",
            "sans frais",
            "بلا رسوم",
            "بلا مصاريف",
        ),
    ),
    ("sms", ("sms", "رسالة نصية")),
    (
        "piece_identite",
        (
            "pièce d'identité",
            "piece d'identite",
            "cni",
            "cin",
            "carte",
            "لاكارط",
            "بطاقة",
            "هوية",
            "passeport",
            "جواز",
            "titre de séjour",
            "إقامة",
        ),
    ),
    (
        "domicile",
        (
            "justificatif de domicile",
            "certificat de résidence",
            "شهادة السكنى",
            "إثبات السكن",
            "فاتورة",
            "facture",
            "contrat de bail",
            "عقد الكراء",
        ),
    ),
    (
        "temps_reel",
        (
            "temps réel",
            "temps reel",
            "فالحين",
            "في الحين",
            "فورا",
            "فوري",
            "مباشرة",
            "en direct",
            "f l hin",
            "f lhin",
            "flhin",
        ),
    ),
    (
        "automatique",
        (
            "automatique",
            "automatiquement",
            "otomatikia",
            "automatikia",
            "تلقائي",
            "تلقائيا",
            "أوتوماتيك",
        ),
    ),
    ("url_site", ("orange.ma/orangemoney", "www.orange.ma")),
    ("menu_plafond", ("augmenter mon plafond", "paramètres", "parametres")),
    ("menu_code", ("changer mon code secret", "code secret oublié", "code secret oublie")),
    (
        "bank_card_moroccan",
        (
            "cartes émises par un établissement bancaire marocain",
            "carte bancaire marocaine",
            "بطاقة بنكية مغربية",
            "بطاقة صادرة عن بنك مغربي",
        ),
    ),
    ("cash_plus", ("cash plus", "cashplus", "كاش بلس")),
    ("damane_cash", ("damane cash", "ضمان كاش")),
    (
        "approved_point_of_sale",
        ("point de vente agréé", "points de vente agréés", "نقطة بيع معتمدة"),
    ),
    (
        "transfer_both_wallets",
        (
            "l'expéditeur et le bénéficiaire doivent tous deux disposer d'un compte orange money",
            "les deux doivent avoir un compte orange money",
            "both parties must have an orange money account",
            "المرسل والمستفيد خاصهم يكون عندهم حساب orange money",
            "خاص يكون عند المرسل والمستفيد حساب",
            "خاص المرسل والمستفيد بجوج يكونو عندهم حساب orange money",
            "l'expéditeur w l bénéficiaire",
            "l'expéditeur w l'bénéficiaire",
        ),
    ),
    (
        "wallet_phone_number",
        (
            "numéro de téléphone du bénéficiaire",
            "numéro du bénéficiaire",
            "numéro associé au compte à débiter",
            "numéro à alimenter",
            "رقم هاتف المستفيد",
            "رقم المستفيد",
            "رقم الحساب",
            "رقم الهاتف المرتبط بالحساب",
            "الرقم المرتبط بالحساب",
        ),
    ),
    (
        "transaction_amount",
        (
            "montant souhaité",
            "montant voulu",
            "المبلغ المطلوب",
            "المبلغ المراد سحبه",
            "المبلغ المرغوب فيه",
            "القيمة المطلوبة",
            "المبلغ اللي بغيتي تسحب",
            "saisir le numéro du bénéficiaire et le montant",
        ),
    ),
    (
        "secret_code_confirmation",
        (
            "valider l'opération avec le code secret",
            "confirmer la transaction avec le code secret",
            "تأكيد العملية بالكود السري",
            "التأكيد بالكود السري",
            "أكد العملية بالكود السري",
            "أكّد العملية بالكود السري",
            "تأكيد العملية باستخدام الرمز السري",
            "أكد العملية باستخدام الرمز السري",
            "أكد العملية بالرمز السري",
            "تأكيد العملية برمز السر",
            "أكد العملية برمز السر",
            "تؤكد العملية بالرمز السري",
            "konfirmi l'transaction b code secret",
        ),
    ),
    (
        "bill_payment_menu",
        (
            "paiement de factures",
            "payer une facture",
            "أداء الفواتير",
            "أداء فاتورة",
        ),
    ),
    (
        "bill_provider",
        ("onee", "ctm", "amendis", "adm", "radeej", "radeec", "tgr", "radem", "rak", "redal", "radeema", "radeef"),
    ),
)

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def extract_normalized_numbers(text: str) -> set[str]:
    """Extrait les nombres significatifs en ignorant dates, versions et puces numérotées."""
    normalized = (text or "").translate(_AR_DIGITS)
    cleaned = _DATE_RE.sub(" ", normalized)
    cleaned = _VERSION_RE.sub(" ", cleaned)
    cleaned = _SECTION_REF_RE.sub(" ", cleaned)
    cleaned = _HEADING_NUM_RE.sub(" ", cleaned)
    cleaned = _LIST_PREFIX_RE.sub(" ", cleaned)
    # Transforme *3 / *5 / *6 en nombres simples comparables entre sources et réponses
    cleaned = _STAR_OFFER_RE.sub(r"\1", cleaned)

    numbers: set[str] = set()
    for match in _NUMBER_RE.finditer(cleaned):
        raw = match.group(0).strip()
        # Normalise espaces et séparateurs de milliers (ex: "1 000" -> "1000")
        compact = re.sub(r"[\s\u00a0]+", "", raw)
        if re.fullmatch(r"\d+(?:[.,]\d{3})+", compact):
            compact = compact.replace(".", "").replace(",", "")
        else:
            compact = compact.replace(",", ".")
            if compact.endswith(".0"):
                compact = compact[:-2]
        if compact:
            numbers.add(compact)
    return numbers


def check_citation_presence(answer_text: str, citations: list[dict[str, Any]]) -> bool:
    """Vérifie qu'une réponse non abstenue mentionne explicitement une source ou section."""
    if not citations:
        return False
    lowered = (answer_text or "").lower()
    if any(word in lowered for word in _CITATION_WORDS):
        return True
    for cite in citations:
        for field in ("source_title", "source_key", "heading", "article_label"):
            val = str(cite.get(field) or "").strip().lower()
            if val and val in lowered:
                return True
    return False


def check_numeric_grounding(
    answer_text: str,
    retrieved_chunks: list[dict[str, Any]],
    question: str = "",
    expected_facts: str = "",
) -> dict[str, Any]:
    """Vérifie que tous les nombres de la réponse proviennent des extraits, de la question ou du calcul attendu."""
    retrieved_ids = {
        str(ch["chunk_id"])
        for ch in retrieved_chunks
        if ch.get("chunk_id") is not None
    }
    cleaned_answer = answer_text or ""
    if retrieved_ids:
        cleaned_answer = re.sub(
            r"\[(?:\s*chunk_id\s*=\s*)?(\s*\d+(?:\s*,\s*\d+)*\s*)\]",
            lambda m: (
                " "
                if all(part.strip() in retrieved_ids for part in m.group(1).split(","))
                else m.group(0)
            ),
            cleaned_answer,
        )
    answer_nums = extract_normalized_numbers(cleaned_answer)

    context_parts = [question or "", expected_facts or ""]
    for ch in retrieved_chunks:
        context_parts.append(str(ch.get("content") or ""))
        meta = ch.get("metadata") or {}
        if meta.get("heading"):
            context_parts.append(str(meta["heading"]))

    grounded_nums = extract_normalized_numbers("\n".join(context_parts))
    ungrounded = sorted(answer_nums - grounded_nums)
    return {
        "answer_numbers": sorted(answer_nums),
        "ungrounded_numbers": ungrounded,
        "numeric_grounded": len(ungrounded) == 0,
    }


def check_expected_facts_coverage(answer_text: str, expected_facts: str) -> dict[str, Any]:
    """Mesure la couverture des faits clés (nombres et concepts multilingues) attendus dans expected_facts."""
    if not (expected_facts or "").strip():
        return {"facts_matched": 0, "facts_total": 0, "fact_coverage": None}

    ans_lower = (answer_text or "").translate(_AR_DIGITS).lower()
    exp_lower = expected_facts.translate(_AR_DIGITS).lower()
    ans_nums = extract_normalized_numbers(answer_text)
    exp_nums = extract_normalized_numbers(expected_facts)

    matched = 0
    total = 0

    for num in sorted(exp_nums):
        total += 1
        if num in ans_nums:
            matched += 1

    for _, aliases in _CONCEPT_GROUPS:
        if any(alias in exp_lower for alias in aliases):
            total += 1
            if any(alias in ans_lower for alias in aliases):
                matched += 1

    coverage = round(matched / total, 4) if total > 0 else None
    return {
        "facts_matched": matched,
        "facts_total": total,
        "fact_coverage": coverage,
    }


def evaluate_record_reliability(
    *,
    question: str,
    answer: str,
    answerable: bool,
    abstained: bool,
    hit_at_3: bool,
    citations: list[dict[str, Any]],
    retrieved_chunks: list[dict[str, Any]],
    expected_facts: str = "",
    structural_citations: bool = False,
) -> dict[str, Any]:
    """Calcule les indicateurs de fiabilité et d'absence d'hallucination pour une question."""
    if not answerable:
        return {
            "citation_present": None,
            "numeric_grounded": None,
            "ungrounded_numbers": [],
            "fact_coverage": None,
            "hallucination_suspected": not abstained,
            "reliable": abstained,
        }

    citation_present = False
    if not abstained:
        citation_present = (
            bool(citations) if structural_citations else check_citation_presence(answer, citations)
        )
    num_check = check_numeric_grounding(
        answer_text=answer,
        retrieved_chunks=retrieved_chunks,
        question=question,
        expected_facts=expected_facts,
    )
    fact_check = check_expected_facts_coverage(answer, expected_facts)

    hallucination_suspected = (not num_check["numeric_grounded"]) or abstained
    reliable = (
        (not abstained)
        and hit_at_3
        and citation_present
        and num_check["numeric_grounded"]
        and (fact_check["fact_coverage"] is None or fact_check["fact_coverage"] >= 0.8)
    )
    return {
        "citation_present": citation_present,
        "numeric_grounded": num_check["numeric_grounded"],
        "ungrounded_numbers": num_check["ungrounded_numbers"],
        "fact_coverage": fact_check["fact_coverage"],
        "hallucination_suspected": hallucination_suspected,
        "reliable": reliable,
    }