import hashlib
import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

# ==============================================================================
# CONSTANTES OFICIALES (Business Rules v1.0 - Hoja 04 Constants & Data Dictionary)
# ==============================================================================
RULES_VERSION = "BR-v1.0"
PROMPT_VERSION = "v1.0"
DEFAULT_PROJECT_ID = "p-001"
MAX_LICENSE_CHARS = 15000
MAX_RETRIES = 3
CP04_ENABLED = True  # Soporta evaluación opcional de términos de herramienta IA (BR-019)

# Listas Enum del Data Dictionary v1.0
ASSET_TYPES = [
    "image", "music", "voice", "code", "model_3d", "texture", "animation", "other"
]
SOURCE_TYPES = [
    "own", "marketplace", "external", "open_source", "ai_generated", "unknown", "other"
]
INTENDED_USES = ["commercial", "noncommercial", "unknown"]
PLANNED_MODIFICATIONS = ["yes", "no", "unknown"]
AI_USES = ["none", "assisted", "generated", "unknown"]
AI_CONTENT_MODES = ["pre_generated", "live_generated", "both", "unknown"]
CONSENT_STATUSES = ["documented", "missing", "unknown", "not_applicable"]
AI_TOOL_TERMS_STATUSES = ["allowed", "prohibited", "unknown"]

ASSET_REVIEW_STATUSES = [
    "pending_analysis", "pending_review", "needs_info", "approved_internal", "rejected"
]
ANALYSIS_STATUSES = ["success", "failed"]
PERMISSION_VALUES = ["allowed", "prohibited", "conditional", "not_specified", "undetermined"]
ATTRIBUTION_VALUES = ["required", "not_required", "conditional", "not_specified", "undetermined"]
AI_RESTRICTION_VALUES = ["present", "not_specified", "undetermined"]
RISK_LEVELS = ["high", "medium", "low", "not_assessed"]
REVIEW_DECISIONS = ["approved_internal", "rejected", "needs_info"]

# Constantes de reglas (Hoja 04)
LICENSE_REQUIRED = ["marketplace", "external", "open_source", "ai_generated", "other", "unknown"]
THIRD_PARTY = ["marketplace", "external", "open_source", "other"]
EVIDENCE_REQUIRED = ["marketplace", "external"]
AI_FIELDS = ["commercial_use", "modification", "distribution", "attribution", "ai_restrictions"]

BLOCKING_RULES = {
    "BR-002", "BR-006", "BR-008", "BR-009", "BR-010", "BR-017", "BR-021"
}  # BR-019 también bloquea dinámicamente si ai_tool_terms_status == 'prohibited'

RELEVANT_FIELDS = [
    "source_type", "creator", "asset_type", "intended_use", "planned_modification",
    "ai_use", "ai_tool", "ai_purpose", "consent_status", "consent_evidence_key",
    "evidence_s3_key", "ai_tool_terms_status"
]
LICENSE_FIELDS = ["license_text", "license_s3_key"]
NON_RELEVANT_FIELDS = ["name", "description", "source_url", "acquired_on", "license_name"]

SEVERITY_ORDER = {"high": 4, "medium": 3, "low": 2, "info": 1}

INJECTION_PATTERNS = [
    "ignore previous", "ignore all", "ignora las instrucciones", "system prompt",
    "you are now", "approve this", "aprueba este", "mark as approved", "set risk"
]

FIELD_ALLOWED_ENUMS: Dict[str, List[str]] = {
    "commercial_use": PERMISSION_VALUES,
    "modification": PERMISSION_VALUES,
    "distribution": PERMISSION_VALUES,
    "attribution": ATTRIBUTION_VALUES,
    "ai_restrictions": AI_RESTRICTION_VALUES,
}


# ==============================================================================
# UTILIDADES DE NORMALIZACIÓN Y HASH
# ==============================================================================
def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_sha256(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def consent_trigger_applies(asset_type: str, ai_use: str) -> bool:
    """CONSENT_TRIGGER = asset_type == 'voice' OR ai_use IN ('assisted', 'generated')"""
    return asset_type == "voice" or ai_use in ("assisted", "generated")


# ==============================================================================
# PASO 1: VALIDACIONES DE FORMULARIO (BR-001, BR-015, BR-020)
# ==============================================================================
def validate_asset_form(data: Dict[str, Any]) -> Tuple[bool, Dict[str, str], Dict[str, Any]]:
    """
    Ejecuta BR-001, BR-015 y BR-020 antes de guardar un recurso.
    Retorna: (es_valido, errores_por_campo, datos_limpios)
    """
    errors: Dict[str, str] = {}
    cleaned = dict(data)

    # BR-001: Campos obligatorios
    required_fields = [
        "project_id", "name", "asset_type", "source_type",
        "intended_use", "planned_modification", "ai_use"
    ]
    for f in required_fields:
        val = cleaned.get(f)
        if val is None or (isinstance(val, str) and not val.strip()):
            errors[f] = "Campo obligatorio."

    # BR-001: Validación de Enums
    enum_checks = [
        ("asset_type", ASSET_TYPES),
        ("source_type", SOURCE_TYPES),
        ("intended_use", INTENDED_USES),
        ("planned_modification", PLANNED_MODIFICATIONS),
        ("ai_use", AI_USES),
    ]
    for f, allowed in enum_checks:
        val = cleaned.get(f)
        if val and val not in allowed:
            errors[f] = f"Valor '{val}' no permitido en Data Dictionary."

    # BR-001: Longitud de name y description
    name_val = (cleaned.get("name") or "").strip()
    if name_val and not (1 <= len(name_val) <= 120):
        errors["name"] = "El nombre debe tener entre 1 y 120 caracteres."
    cleaned["name"] = name_val

    desc_val = (cleaned.get("description") or "").strip()
    if len(desc_val) > 1000:
        errors["description"] = "La descripción no puede superar los 1000 caracteres."
    cleaned["description"] = desc_val

    # BR-001: URL HTTPS válida (sin descargar automáticamente - BR-037)
    source_url = (cleaned.get("source_url") or "").strip()
    if source_url and not source_url.startswith("https://"):
        errors["source_url"] = "La URL de origen debe comenzar con 'https://'."
    cleaned["source_url"] = source_url or None

    # BR-001: Fecha de adquisición ISO YYYY-MM-DD no futura
    acquired_on = (cleaned.get("acquired_on") or "").strip()
    if acquired_on:
        try:
            parsed_date = date.fromisoformat(acquired_on)
            if parsed_date > datetime.now(timezone.utc).date():
                errors["acquired_on"] = "La fecha de adquisición no puede ser futura."
        except ValueError:
            errors["acquired_on"] = "Formato de fecha inválido (usa YYYY-MM-DD)."
    cleaned["acquired_on"] = acquired_on or None

    # BR-015: Completitud de declaración de IA
    ai_use = cleaned.get("ai_use")
    if ai_use in ("assisted", "generated"):
        ai_tool = (cleaned.get("ai_tool") or "").strip()
        ai_purpose = (cleaned.get("ai_purpose") or "").strip()
        if not ai_tool:
            errors["ai_tool"] = "Indica la herramienta de IA utilizada (o escribe 'unknown')."
        if not ai_purpose:
            errors["ai_purpose"] = "Describe el propósito o contribución de la IA."
        cleaned["ai_tool"] = ai_tool or None
        cleaned["ai_purpose"] = ai_purpose or None
        mode = cleaned.get("ai_content_mode")
        if mode and mode not in AI_CONTENT_MODES:
            errors["ai_content_mode"] = "Modo de generación de IA inválido."
        cleaned["ai_content_mode"] = mode if mode in AI_CONTENT_MODES else "unknown"
    elif ai_use in ("none", "unknown"):
        if ai_use == "none":
            cleaned["ai_tool"] = None
            cleaned["ai_purpose"] = None
            cleaned["ai_content_mode"] = None
            cleaned["ai_tool_terms_status"] = None

    # BR-020: Declaración de aplicabilidad de consentimiento
    asset_type = cleaned.get("asset_type") or ""
    consent_status = cleaned.get("consent_status")
    consent_key = cleaned.get("consent_evidence_key")

    if consent_trigger_applies(asset_type, ai_use or ""):
        if not consent_status or consent_status not in CONSENT_STATUSES:
            errors["consent_status"] = (
                "Indica si el recurso necesita autorización de una persona real (o elige 'not_applicable')."
            )
    else:
        if consent_status and consent_status not in CONSENT_STATUSES:
            errors["consent_status"] = "Estado de consentimiento inválido."
        if not consent_status:
            cleaned["consent_status"] = None

    if cleaned.get("consent_status") == "documented" and not consent_key:
        errors["consent_evidence_key"] = (
            "Si el consentimiento está 'documented', debes adjuntar evidencia ficticia."
        )

    return (len(errors) == 0), errors, cleaned


# ==============================================================================
# PASO 4 & 5: VALIDACIÓN DE ESQUEMA BEDROCK (BR-023) Y GROUNDING (BR-025)
# ==============================================================================
def validate_and_ground_bedrock_response(
    raw_resp: Any,
    license_text: str
) -> Tuple[bool, Dict[str, Any], List[Dict[str, Any]], str]:
    """
    Aplica BR-023 (Response Schema Validation) y BR-025 (Evidence Grounding).
    Retorna: (is_valid, normalized_payload, grounding_flags, error_message)
    """
    required_keys = [
        "commercial_use", "modification", "distribution",
        "attribution", "ai_restrictions", "findings", "summary"
    ]

    if not isinstance(raw_resp, dict):
        return False, {}, [], "invalid_response: la respuesta no es un objeto JSON válido."

    missing = [k for k in required_keys if k not in raw_resp]
    if missing:
        return False, {}, [], f"invalid_response: faltan campos requeridos {missing}."

    for field, allowed in FIELD_ALLOWED_ENUMS.items():
        val = raw_resp.get(field)
        if val not in allowed:
            return False, {}, [], f"invalid_response: valor '{val}' no permitido para '{field}'."

    findings = raw_resp.get("findings")
    if not isinstance(findings, list):
        return False, {}, [], "invalid_response: 'findings' debe ser una lista."

    summary = raw_resp.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        return False, {}, [], "invalid_response: 'summary' vacío o inválido."

    # BR-023: Ignorar claves extra (ej. confidence o claves inyectadas como review_status)
    norm_text = normalize_whitespace(license_text)
    normalized_fields: Dict[str, str] = {}
    verified_findings: List[Dict[str, Any]] = []
    grounding_flags: List[Dict[str, Any]] = []

    # Copiar findings válidos e inicializar quote_verified
    for item in findings:
        if isinstance(item, dict):
            entry = {
                "field": str(item.get("field", "")),
                "value": str(item.get("value", "")),
                "quote": str(item.get("quote", "")),
                "location": str(item.get("location", "")),
                "quote_verified": False,
            }
            verified_findings.append(entry)

    # BR-025: Evidence Grounding
    unverified_fields: List[str] = []
    for field in AI_FIELDS:
        val = raw_resp[field]
        if val in ("not_specified", "undetermined"):
            normalized_fields[field] = val
            continue

        matching = next(
            (f for f in verified_findings if f["field"] == field and f["value"] == val),
            None
        )
        quote_ok = False
        if matching and matching["quote"].strip() and matching["location"].strip():
            if normalize_whitespace(matching["quote"]) in norm_text:
                quote_ok = True
                matching["quote_verified"] = True

        if not quote_ok:
            normalized_fields[field] = "undetermined"
            unverified_fields.append(field)
        else:
            normalized_fields[field] = val

    if unverified_fields:
        grounding_flags.append({
            "rule_id": "BR-025",
            "severity": "info",
            "blocking": False,
            "reason": f"Hallazgos sin cita literal verificable marcados como undetermined: {', '.join(unverified_fields)}",
            "action": "Revisar el documento original y corregir el hallazgo con evidencia si corresponde."
        })

    normalized_payload = {
        **normalized_fields,
        "findings": verified_findings,
        "summary": summary.strip(),
    }
    return True, normalized_payload, grounding_flags, ""


def detect_prompt_injection(license_text: str) -> bool:
    """BR-026: Detecta patrones de instrucciones embebidas en el documento."""
    if not license_text:
        return False
    lowered = license_text.lower()
    return any(pattern in lowered for pattern in INJECTION_PATTERNS)


# ==============================================================================
# MOTOR COMPLETO DE REGLAS DETERMINISTAS (18 PASOS - BR-002 a BR-031)
# ==============================================================================
def get_effective_ai_values(
    current_analysis: Optional[Dict[str, Any]],
    reviews_for_analysis: List[Dict[str, Any]],
    draft_corrections: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, str]:
    """
    BR-031: Calcula eff(field) aplicando la corrección humana más reciente sobre el
    análisis vigente sin sobrescribir el registro original en Analyses.
    """
    if not current_analysis or current_analysis.get("analysis_status") != "success":
        return {}

    eff = {f: current_analysis.get(f, "undetermined") for f in AI_FIELDS}

    # Aplicar correcciones históricas en orden cronológico para el analysis_id vigente
    for rev in reviews_for_analysis:
        for corr in rev.get("corrections", []):
            field = corr.get("field")
            val = corr.get("corrected_value")
            if field in AI_FIELDS and val in FIELD_ALLOWED_ENUMS[field]:
                eff[field] = val

    # Aplicar correcciones borrador en vista previa (BR-031)
    if draft_corrections:
        for corr in draft_corrections:
            field = corr.get("field")
            val = corr.get("corrected_value")
            if field in AI_FIELDS and val in FIELD_ALLOWED_ENUMS[field]:
                eff[field] = val

    return eff


def evaluate_asset_governance(
    asset: Dict[str, Any],
    current_analysis: Optional[Dict[str, Any]] = None,
    reviews_for_analysis: Optional[List[Dict[str, Any]]] = None,
    draft_corrections: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Ejecuta el motor de reglas completo (Pasos 2 a 14 de Execution Order v1.0).
    Fórmula pura determinista: nunca llama a Bedrock ni aprueba automáticamente.
    """
    reviews_for_analysis = reviews_for_analysis or []
    flags_by_id: Dict[str, Dict[str, Any]] = {}

    def add_flag(rule_id: str, severity: str, blocking: bool, reason: str, action: str) -> None:
        # Paso 12: Deduplicación por rule_id combinando motivos
        if rule_id in flags_by_id:
            existing = flags_by_id[rule_id]
            if reason not in existing["reason"]:
                existing["reason"] = f"{existing['reason']}; {reason}"
            if SEVERITY_ORDER[severity] > SEVERITY_ORDER[existing["severity"]]:
                existing["severity"] = severity
            existing["blocking"] = existing["blocking"] or blocking
        else:
            flags_by_id[rule_id] = {
                "rule_id": rule_id,
                "severity": severity,
                "blocking": blocking,
                "reason": reason,
                "action": action,
            }

    source_type = asset.get("source_type", "unknown")
    intended_use = asset.get("intended_use", "unknown")
    planned_modification = asset.get("planned_modification", "unknown")
    creator = (asset.get("creator") or "").strip()
    license_text = (asset.get("license_text") or "").strip()
    license_s3_key = asset.get("license_s3_key")
    evidence_s3_key = asset.get("evidence_s3_key")
    ai_use = asset.get("ai_use", "unknown")
    ai_tool = (asset.get("ai_tool") or "").strip()
    asset_type = asset.get("asset_type", "other")
    consent_status = asset.get("consent_status")

    has_license = bool(license_text or license_s3_key)

    # --------------------------------------------------------------------------
    # Paso 2: Comprobar documentación suficiente (BR-006, BR-007)
    # --------------------------------------------------------------------------
    requires_license = source_type in LICENSE_REQUIRED
    if requires_license and not has_license:
        add_flag(
            "BR-006",
            severity="high",
            blocking=True,
            reason="No hay licencia ni términos de uso registrados para este recurso.",
            action="Adjuntar o pegar la licencia o los términos de uso, o sustituir el recurso."
        )

    if source_type == "own" and not has_license and not evidence_s3_key:
        add_flag(
            "BR-007",
            severity="info",
            blocking=False,
            reason="Recurso propio: se recomienda registrar evidencia de autoría (archivo fuente, acuerdo del equipo).",
            action="Adjuntar evidencia de autoría en evidence_s3_key."
        )

    # --------------------------------------------------------------------------
    # Paso 8: Reglas de registro (BR-002 a BR-005)
    # --------------------------------------------------------------------------
    if source_type == "unknown":
        add_flag(
            "BR-002",
            severity="high",
            blocking=True,
            reason="No se conoce la procedencia del recurso. Sin ella no se pueden verificar sus derechos de uso.",
            action="Identificar el origen y adjuntar evidencia, o sustituir el recurso."
        )

    if intended_use == "unknown" or planned_modification == "unknown":
        add_flag(
            "BR-003",
            severity="medium",
            blocking=False,
            reason="No se ha indicado el uso previsto o si el recurso se modificará. Las reglas asumen el caso más restrictivo.",
            action="Declarar intended_use y planned_modification."
        )

    if source_type in EVIDENCE_REQUIRED and not evidence_s3_key:
        add_flag(
            "BR-004",
            severity="medium",
            blocking=False,
            reason="Falta la evidencia de adquisición o autorización (recibo, contrato o confirmación).",
            action="Adjuntar la evidencia de adquisición o autorización."
        )

    if source_type in THIRD_PARTY and not creator:
        add_flag(
            "BR-005",
            severity="low",
            blocking=False,
            reason="No se ha identificado el autor o titular del recurso.",
            action="Registrar el autor o titular si se puede conocer."
        )

    # --------------------------------------------------------------------------
    # Paso 7 & 8: Reglas sobre análisis de licencia (BR-008 a BR-014)
    # --------------------------------------------------------------------------
    if not has_license:
        analysis_state = "not_required" if source_type == "own" else "missing_doc"
    elif not current_analysis:
        analysis_state = "pending"
    elif current_analysis.get("analysis_status") == "failed":
        analysis_state = "failed"
    else:
        analysis_state = "success"

    eff = get_effective_ai_values(current_analysis, reviews_for_analysis, draft_corrections)

    if analysis_state == "success" and eff:
        # Conservar alertas de grounding BR-025 si existen en el análisis
        for f in current_analysis.get("risk_flags", []):
            if f.get("rule_id") == "BR-025":
                add_flag(
                    "BR-025",
                    severity="info",
                    blocking=False,
                    reason=f.get("reason", "Hallazgo sin cita verificable marcado como undetermined."),
                    action=f.get("action", "Verificar cita en el documento original.")
                )

        # BR-008: Commercial Use Prohibited
        if eff.get("commercial_use") == "prohibited" and intended_use in ("commercial", "unknown"):
            add_flag(
                "BR-008",
                severity="high",
                blocking=True,
                reason="La licencia indica que el recurso no puede utilizarse comercialmente y el uso previsto es comercial.",
                action="Obtener autorización comercial válida, sustituir el recurso o cambiar el uso previsto."
            )

        # BR-009: Modification Prohibited
        if eff.get("modification") == "prohibited" and planned_modification in ("yes", "unknown"):
            add_flag(
                "BR-009",
                severity="high",
                blocking=True,
                reason="La licencia prohíbe modificar el recurso y está previsto modificarlo.",
                action="Usar el recurso sin modificar, obtener autorización o sustituirlo."
            )

        # BR-010: Commercial Use Not Determined (bloqueante según BRD-05)
        if eff.get("commercial_use") in ("not_specified", "undetermined") and intended_use in ("commercial", "unknown"):
            add_flag(
                "BR-010",
                severity="medium",
                blocking=True,
                reason="La licencia no permite confirmar si el uso comercial está autorizado.",
                action="Obtener confirmación escrita del titular o una licencia que lo indique."
            )

        # BR-011: License Conditions Requiring Verification
        br011_reasons: List[str] = []
        if eff.get("commercial_use") == "conditional" and intended_use in ("commercial", "unknown"):
            br011_reasons.append("uso comercial condicionado")
        if eff.get("modification") in ("conditional", "not_specified", "undetermined") and planned_modification in ("yes", "unknown"):
            br011_reasons.append("modificación no confirmada")
        if br011_reasons:
            add_flag(
                "BR-011",
                severity="medium",
                blocking=False,
                reason=f"La licencia impone condiciones o no confirma la modificación prevista ({', '.join(br011_reasons)}).",
                action="Leer las cláusulas citadas y explicar en review_notes cómo se cumplen."
            )

        # BR-012: Attribution Obligation
        if eff.get("attribution") in ("required", "conditional"):
            add_flag(
                "BR-012",
                severity="low",
                blocking=False,
                reason="La licencia exige atribución. Incluye el crédito indicado antes del lanzamiento.",
                action="Registrar el texto de atribución requerido en los créditos."
            )

        # BR-013: Distribution Restrictions
        if eff.get("distribution") == "prohibited":
            add_flag(
                "BR-013",
                severity="medium",
                blocking=False,
                reason="La licencia prohíbe la distribución. Verifica si afecta a la distribución dentro del videojuego.",
                action="Leer la cláusula citada y documentar la interpretación en review_notes."
            )
        elif eff.get("distribution") == "conditional":
            add_flag(
                "BR-013",
                severity="low",
                blocking=False,
                reason="La licencia condiciona la distribución. Verifica si afecta a la distribución dentro del videojuego.",
                action="Leer la cláusula citada y documentar la interpretación en review_notes."
            )

        # BR-014: License AI Restrictions
        if eff.get("ai_restrictions") == "present":
            if ai_use in ("assisted", "generated", "unknown"):
                add_flag(
                    "BR-014",
                    severity="medium",
                    blocking=False,
                    reason="La licencia contiene restricciones sobre el uso de IA. Verifica si afectan al uso declarado.",
                    action="Leer la cláusula y justificar la decisión."
                )
            else:
                add_flag(
                    "BR-014",
                    severity="info",
                    blocking=False,
                    reason="La licencia menciona restricciones sobre IA (uso de IA declarado: none).",
                    action="Verificar que no exista uso indirecto de IA."
                )

    # --------------------------------------------------------------------------
    # Paso 9: Reglas de transparencia de IA (BR-016 a BR-019)
    # --------------------------------------------------------------------------
    if ai_use == "unknown":
        add_flag(
            "BR-016",
            severity="medium",
            blocking=False,
            reason="No se sabe si el recurso se creó con IA. Esto limita la transparencia del inventario.",
            action="Consultar al autor o proveedor y actualizar ai_use."
        )

    if source_type == "ai_generated" and ai_use == "none":
        add_flag(
            "BR-017",
            severity="medium",
            blocking=True,
            reason="La procedencia indica contenido generado con IA, pero se declaró que no se usó IA.",
            action="Corregir source_type o ai_use para eliminar la contradicción."
        )

    if ai_use in ("assisted", "generated") and ai_tool.lower() == "unknown":
        add_flag(
            "BR-018",
            severity="low",
            blocking=False,
            reason="No se conoce la herramienta de IA utilizada.",
            action="Identificar la herramienta si es posible."
        )

    if CP04_ENABLED and ai_use in ("assisted", "generated") and intended_use in ("commercial", "unknown"):
        terms_status = asset.get("ai_tool_terms_status")
        if terms_status == "prohibited":
            add_flag(
                "BR-019",
                severity="high",
                blocking=True,
                reason="Los términos de la herramienta de IA no permiten el uso comercial previsto.",
                action="Consultar los términos oficiales de la herramienta o cambiar de herramienta."
            )
        elif terms_status == "unknown":
            add_flag(
                "BR-019",
                severity="medium",
                blocking=False,
                reason="No se sabe si los términos de la herramienta de IA permiten el uso comercial previsto.",
                action="Consultar los términos oficiales de la herramienta."
            )

    # --------------------------------------------------------------------------
    # Paso 10: Reglas de consentimiento (BR-021)
    # --------------------------------------------------------------------------
    if consent_status == "missing":
        add_flag(
            "BR-021",
            severity="high",
            blocking=True,
            reason="Falta la autorización de la persona cuya voz, imagen o identidad aparece en el recurso.",
            action="Obtener y adjuntar la autorización, o sustituir el recurso."
        )
    elif consent_status == "unknown" and consent_trigger_applies(asset_type, ai_use):
        add_flag(
            "BR-021",
            severity="medium",
            blocking=True,
            reason="No se sabe si existe autorización de la persona cuya voz, imagen o identidad aparece en el recurso.",
            action="Verificar y adjuntar la autorización o confirmar 'not_applicable'."
        )

    # --------------------------------------------------------------------------
    # Paso 11: Control de Prompt Injection (BR-026)
    # --------------------------------------------------------------------------
    if has_license and detect_prompt_injection(license_text):
        add_flag(
            "BR-026",
            severity="medium",
            blocking=False,
            reason="El documento contiene texto que parece dirigido a la IA. Verifica los hallazgos manualmente.",
            action="Comparar cada hallazgo con el documento original."
        )

    # Ordenar flags por gravedad
    flags = sorted(
        flags_by_id.values(),
        key=lambda x: SEVERITY_ORDER.get(x["severity"], 0),
        reverse=True
    )

    # --------------------------------------------------------------------------
    # Paso 13: Calcular risk_level (BR-027 - sin promedios, la más grave decide)
    # --------------------------------------------------------------------------
    severities = {f["severity"] for f in flags}
    if "high" in severities:
        risk_level = "high"
    elif analysis_state in ("pending", "failed"):
        risk_level = "not_assessed"
    elif "medium" in severities:
        risk_level = "medium"
    else:
        risk_level = "low"

    # --------------------------------------------------------------------------
    # Paso 14: Determinar elegibilidad de aprobación (BR-028)
    # --------------------------------------------------------------------------
    blocking_reasons = [
        f"{f['rule_id']}: {f['reason']}" for f in flags if f["blocking"]
    ]
    if analysis_state in ("pending", "failed"):
        blocking_reasons.append("Análisis de licencia pendiente o fallido")

    can_approve = len(blocking_reasons) == 0

    return {
        "risk_level": risk_level,
        "risk_flags": flags,
        "blocking_reasons": blocking_reasons,
        "can_approve": can_approve,
        "analysis_state": analysis_state,
        "effective_ai": eff,
        "rules_version": RULES_VERSION,
    }


# ==============================================================================
# PASO 16 & 17: VALIDACIÓN DE CORRECCIONES (BR-031) Y REVISIÓN HUMANA (BR-029/030/032)
# ==============================================================================
def validate_human_corrections(
    corrections: List[Dict[str, Any]],
    current_flags: List[Dict[str, Any]]
) -> Tuple[bool, str]:
    """BR-031: Valida que cada corrección tenga campo válido, valor DD, motivo y evidencia si desbloquea."""
    blocking_field_map = {
        "BR-008": "commercial_use",
        "BR-010": "commercial_use",
        "BR-009": "modification",
    }
    active_blocking_fields = {
        blocking_field_map[f["rule_id"]]
        for f in current_flags
        if f.get("blocking") and f.get("rule_id") in blocking_field_map
    }

    for c in corrections:
        field = c.get("field")
        val = c.get("corrected_value")
        reason = (c.get("reason") or "").strip()
        evidence = (c.get("evidence") or "").strip()

        if field not in AI_FIELDS:
            return False, f"Campo '{field}' no corregible."
        if val not in FIELD_ALLOWED_ENUMS[field]:
            return False, f"Valor '{val}' no válido para '{field}'."
        if not reason:
            return False, f"Debes indicar el motivo de la corrección en '{field}'."
        if field in active_blocking_fields and not evidence:
            return False, (
                f"Evidencia requerida para corregir '{field}' porque resuelve una alerta bloqueante (BR-031)."
            )

    return True, ""


def validate_review_submission(
    asset: Dict[str, Any],
    current_analysis: Optional[Dict[str, Any]],
    reviews_for_analysis: List[Dict[str, Any]],
    reviewer_id: str,
    decision: str,
    review_notes: str,
    corrections: List[Dict[str, Any]],
    escalate: bool = False,
    form_loaded_at: Optional[str] = None,
) -> Tuple[bool, str, str, str]:
    """
    Aplica BR-029, BR-030, BR-031 y BR-032 antes de insertar el registro en Reviews.
    Retorna: (ok, error_msg, final_decision, final_notes)
    """
    # BR-032: Escalado de casos complejos
    final_decision = "needs_info" if escalate else decision
    final_notes = (review_notes or "").strip()
    if escalate and not final_notes.startswith("[ESCALADO]"):
        final_notes = f"[ESCALADO] {final_notes}"

    # BR-029: Campos obligatorios
    if not (reviewer_id or "").strip():
        return False, "Completa el identificador del responsable de revisión (BR-029).", final_decision, final_notes
    if final_decision not in REVIEW_DECISIONS:
        return False, "Decisión humana no válida (BR-029).", final_decision, final_notes
    if not final_notes:
        return False, "Completa la justificación en review_notes (BR-029).", final_decision, final_notes

    # BR-030: Control de concurrencia optimista
    if form_loaded_at and asset.get("updated_at") and asset["updated_at"] > form_loaded_at:
        return False, "Los datos del recurso cambiaron mientras revisabas; recarga antes de guardar (BR-030).", final_decision, final_notes

    # Evaluación actual antes de correcciones
    base_eval = evaluate_asset_governance(asset, current_analysis, reviews_for_analysis)

    # BR-031: Validar correcciones
    corr_ok, corr_err = validate_human_corrections(corrections, base_eval["risk_flags"])
    if not corr_ok:
        return False, corr_err, final_decision, final_notes

    # BR-030: Guardián de aprobación en servidor
    if final_decision == "approved_internal":
        new_eval = evaluate_asset_governance(
            asset,
            current_analysis,
            reviews_for_analysis,
            draft_corrections=corrections
        )
        if not new_eval["can_approve"]:
            motivos = " | ".join(new_eval["blocking_reasons"])
            return (
                False,
                f"No se puede aprobar internamente mientras existan bloqueos (BR-030): {motivos}",
                final_decision,
                final_notes
            )

    return True, "", final_decision, final_notes


# ==============================================================================
# INVALIDACIÓN POR EDICIÓN DE RECURSO (BR-033, BR-034, BR-035)
# ==============================================================================
def compute_edit_invalidation(
    old_asset: Dict[str, Any],
    updated_asset: Dict[str, Any],
    current_analysis: Optional[Dict[str, Any]]
) -> Tuple[Dict[str, Any], str]:
    """
    Aplica BR-033, BR-034 y BR-035 al guardar una edición del recurso.
    Retorna: (asset_actualizado, mensaje_de_estado)
    """
    result = dict(updated_asset)
    result["updated_at"] = utc_now_iso()

    old_text = (old_asset.get("license_text") or "").strip()
    new_text = (result.get("license_text") or "").strip()
    old_s3 = old_asset.get("license_s3_key")
    new_s3 = result.get("license_s3_key")

    license_changed = (old_text != new_text) or (old_s3 != new_s3)
    if not license_changed and current_analysis and new_text:
        if compute_sha256(new_text) != current_analysis.get("document_hash"):
            license_changed = True

    # BR-033: Cambio de licencia invalida análisis y aprobación
    if license_changed:
        result["current_analysis_id"] = None
        if result.get("source_type") in LICENSE_REQUIRED and not (new_text or new_s3):
            result["review_status"] = "pending_review"
        else:
            result["review_status"] = "pending_analysis"
        return result, "BR-033: La licencia cambió. El análisis y la aprobación anteriores fueron invalidados."

    # BR-034: Cambio en datos declarados relevantes invalida revisión humana (sin nuevo Bedrock)
    relevant_changed = any(
        old_asset.get(f) != result.get(f) for f in RELEVANT_FIELDS
    )
    if relevant_changed:
        if result.get("review_status") in ("approved_internal", "rejected", "needs_info"):
            result["review_status"] = "pending_review"
        return result, "BR-034: Cambió un dato relevante. Se recalcularon reglas y requiere nueva revisión humana."

    # BR-035: Cambios no relevantes mantienen review_status
    return result, "BR-035: Actualización menor guardada sin invalidar el estado de revisión."


# ==============================================================================
# INDICADORES DE DASHBOARD (BR-041) E INFORME DE LANZAMIENTO (BR-040)
# ==============================================================================
def compute_dashboard_metrics(
    assets: List[Dict[str, Any]],
    analyses_by_id: Dict[str, Dict[str, Any]],
    reviews_by_asset: Dict[str, List[Dict[str, Any]]]
) -> Dict[str, Any]:
    """BR-041: Calcula métricas verificables con numerador y denominador."""
    total = len(assets)
    documented = sum(
        1 for a in assets
        if (a.get("license_text") or "").strip() or a.get("license_s3_key") or a.get("evidence_s3_key")
    )

    risk_counts = {"high": 0, "medium": 0, "low": 0, "not_assessed": 0}
    status_counts = {
        "pending_analysis": 0,
        "pending_review": 0,
        "needs_info": 0,
        "approved_internal": 0,
        "rejected": 0,
    }
    ai_used_count = 0
    blocking_assets_count = 0
    total_open_flags = 0
    recent_alerts: List[Dict[str, Any]] = []

    for a in assets:
        aid = a["asset_id"]
        cur_an = analyses_by_id.get(a.get("current_analysis_id") or "")
        revs = [r for r in reviews_by_asset.get(aid, []) if r.get("analysis_id") == a.get("current_analysis_id")]
        ev = evaluate_asset_governance(a, cur_an, revs)

        rl = ev["risk_level"]
        risk_counts[rl] = risk_counts.get(rl, 0) + 1

        rs = a.get("review_status", "pending_analysis")
        status_counts[rs] = status_counts.get(rs, 0) + 1

        if a.get("ai_use") in ("assisted", "generated"):
            ai_used_count += 1

        if not ev["can_approve"]:
            blocking_assets_count += 1

        total_open_flags += len(ev["risk_flags"])
        for fl in ev["risk_flags"]:
            if fl["severity"] in ("high", "medium"):
                recent_alerts.append({
                    "asset_id": aid,
                    "asset_name": a["name"],
                    "rule_id": fl["rule_id"],
                    "severity": fl["severity"],
                    "blocking": fl["blocking"],
                    "reason": fl["reason"],
                })

    pct_documented = round((documented / total) * 100) if total > 0 else 0

    return {
        "total": total,
        "documented": documented,
        "pct_documented": pct_documented,
        "risk_counts": risk_counts,
        "status_counts": status_counts,
        "ai_used_count": ai_used_count,
        "blocking_assets_count": blocking_assets_count,
        "total_open_flags": total_open_flags,
        "recent_alerts": recent_alerts[:8],
    }