import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

import streamlit as st

from backend.aws_service import (
    BEDROCK_MODEL_ID,
    get_analyses_index,
    get_asset,
    get_reviews_grouped_by_asset,
    insert_review,
    is_aws_enabled,
    list_assets,
    load_fictitious_demo_dataset,
    run_license_analysis,
    store_private_file,
    upsert_asset,
)
from backend.governance import (
    AI_CONTENT_MODES,
    AI_FIELDS,
    AI_TOOL_TERMS_STATUSES,
    AI_USES,
    ASSET_REVIEW_STATUSES,
    ASSET_TYPES,
    CONSENT_STATUSES,
    DEFAULT_PROJECT_ID,
    FIELD_ALLOWED_ENUMS,
    INTENDED_USES,
    LICENSE_REQUIRED,
    PLANNED_MODIFICATIONS,
    PROMPT_VERSION,
    RULES_VERSION,
    SOURCE_TYPES,
    compute_dashboard_metrics,
    compute_edit_invalidation,
    evaluate_asset_governance,
    utc_now_iso,
    validate_asset_form,
    validate_review_submission,
)

# ==============================================================================
# CONFIGURACIÓN DE PÁGINA Y DESIGN SYSTEM v1.0 (Retro Gaming × Responsible Tech)
# ==============================================================================
st.set_page_config(
    page_title="IndieTrust · Responsible AI & IP Management",
    page_icon="🎮",
    layout="wide",
    initial_sidebar_state="expanded",
)

DESIGN_SYSTEM_CSS = """
<style>
@import url('[https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Orbitron:wght@600;700;800&display=swap](https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Orbitron:wght@600;700;800&display=swap)');

:root {
  --background: #090A13;
  --sidebar: #111322;
  --surface: #191B2C;
  --primary: #35E7EE;
  --secondary: #A855F7;
  --accent: #E946D5;
  --text-primary: #F1ECFF;
  --text-secondary: #A6A5BF;
  --border: #34374F;
  --success: #2EE6A6;
  --warning: #FFCA65;
  --danger: #FF5470;
  --info: #60A5FA;
}

.stApp {
  background-color: var(--background);
  color: var(--text-primary);
  font-family: 'Inter', sans-serif;
}

section[data-testid="stSidebar"] {
  background-color: var(--sidebar);
  border-right: 1px solid var(--border);
}

h1, .it-brand-title {
  font-family: 'Orbitron', sans-serif !important;
  color: var(--text-primary) !important;
  letter-spacing: 0.04em;
}

h2, h3 {
  font-family: 'Inter', sans-serif !important;
  color: var(--text-primary) !important;
}

.it-hero {
  background: linear-gradient(135deg, #111322 0%, #191B2C 60%, #241638 100%);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 20px 24px;
  margin-bottom: 20px;
  box-shadow: 0 0 18px rgba(53, 231, 238, 0.12);
}

.it-hero-badge {
  display: inline-block;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: var(--secondary);
  border: 1px solid var(--secondary);
  background: rgba(168, 85, 247, 0.14);
  padding: 2px 10px;
  border-radius: 999px;
  margin-left: 10px;
  vertical-align: middle;
}

.it-subtitle {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: var(--primary);
  letter-spacing: 0.08em;
  margin-top: 6px;
}

.it-kpi-card {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 20px;
  margin-bottom: 12px;
}

.it-kpi-cyan { border-color: #35E7EE; box-shadow: 0 0 12px rgba(53, 231, 238, 0.15); }
.it-kpi-danger { border-color: #FF5470; box-shadow: 0 0 12px rgba(255, 84, 112, 0.15); }
.it-kpi-warning { border-color: #FFCA65; box-shadow: 0 0 12px rgba(255, 202, 101, 0.15); }
.it-kpi-success { border-color: #2EE6A6; box-shadow: 0 0 12px rgba(46, 230, 166, 0.15); }

.it-kpi-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 6px;
}

.it-kpi-value {
  font-size: 30px;
  font-weight: 700;
  line-height: 1.1;
}

.it-badge {
  display: inline-block;
  font-family: 'Inter', sans-serif;
  font-size: 12px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 999px;
  margin-right: 6px;
  border: 1px solid transparent;
}

.it-mono {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: var(--text-secondary);
}

.it-progress-wrap {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 20px;
  margin-bottom: 18px;
}

.it-progress-bar-bg {
  width: 100%;
  height: 12px;
  background-color: #262942;
  border-radius: 999px;
  overflow: hidden;
  margin: 10px 0 6px 0;
}

.it-progress-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #35E7EE 0%, #A855F7 100%);
  border-radius: 999px;
}

div[data-testid="stForm"] {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 20px;
}

.stTabs [data-baseweb="tab-list"] {
  gap: 8px;
}

.stTabs [data-baseweb="tab"] {
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text-secondary);
  padding: 8px 16px;
}

.stTabs [aria-selected="true"] {
  border-color: var(--primary) !important;
  color: var(--primary) !important;
  box-shadow: 0 0 12px rgba(53, 231, 238, 0.20);
}
</style>
"""
st.markdown(DESIGN_SYSTEM_CSS, unsafe_allow_html=True)


# ==============================================================================
# HELPERS VISUALES (Design System Sec. 02, 04, 06 & BR-039)
# ==============================================================================
RISK_BADGE_MAP = {
    "high": ("🔴 Riesgo Alto", "#FF5470", "rgba(255, 84, 112, 0.15)"),
    "medium": ("🟠 Riesgo Medio", "#FFCA65", "rgba(255, 202, 101, 0.15)"),
    "low": ("🟢 Riesgo Bajo", "#2EE6A6", "rgba(46, 230, 166, 0.15)"),
    "not_assessed": ("⚪ Sin evaluar", "#A6A5BF", "rgba(166, 165, 191, 0.15)"),
}

STATUS_BADGE_MAP = {
    "pending_analysis": ("⏳ Pendiente de análisis", "#A6A5BF", "rgba(166, 165, 191, 0.15)"),
    "pending_review": ("🟡 Pendiente de revisión humana", "#FFCA65", "rgba(255, 202, 101, 0.15)"),
    "needs_info": ("🔵 Requiere información adicional", "#60A5FA", "rgba(96, 165, 250, 0.15)"),
    "approved_internal": ("✅ Aprobado internamente", "#2EE6A6", "rgba(46, 230, 166, 0.15)"),
    "rejected": ("⛔ Rechazado", "#FF5470", "rgba(255, 84, 112, 0.15)"),
}


def render_risk_badge(risk_level: str) -> str:
    label, color, bg = RISK_BADGE_MAP.get(risk_level, RISK_BADGE_MAP["not_assessed"])
    return f'<span class="it-badge" style="color:{color}; border-color:{color}; background:{bg};">{label}</span>'


def render_status_badge(review_status: str) -> str:
    label, color, bg = STATUS_BADGE_MAP.get(review_status, STATUS_BADGE_MAP["pending_analysis"])
    return f'<span class="it-badge" style="color:{color}; border-color:{color}; background:{bg};">{label}</span>'


def render_ai_analyzed_badge() -> str:
    return (
        '<span class="it-badge" style="color:#A855F7; border-color:#A855F7; '
        'background:rgba(168,85,247,0.15);">🧠 Analizado por IA</span>'
    )


# ==============================================================================
# ENCABEZADO HERO Y SIDEBAR
# ==============================================================================
st.markdown(
    """
    <div class="it-hero">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
        <div>
          <span class="it-brand-title" style="font-size:30px; font-weight:800;">🎮 IndieTrust</span>
          <span class="it-hero-badge">MVP · v1.0</span>
          <div class="it-subtitle">// CUMPLIMIENTO, LICENCIAS Y USO RESPONSABLE DE IA PARA JUEGOS INDIE //</div>
        </div>
        <div class="it-mono" style="text-align:right;">
          Build Games. Manage Risks. Create Responsibly.<br/>
          Proyecto activo: <strong>p-001 (The Lost Kingdom)</strong>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### 🎮 IndieTrust")
    st.caption("Responsible AI & IP Management")
    if is_aws_enabled():
        st.success("☁️ AWS Conectado (Bedrock · DynamoDB · S3)")
    else:
        st.info("💻 Modo Local Activo (Persistencia JSON + S3 Privado Local)")
        st.caption("Define `USE_AWS=true` para conectar servicios AWS.")

    st.markdown(f"<div class='it-mono'>Reglas: {RULES_VERSION} | Prompt: {PROMPT_VERSION}</div>", unsafe_allow_html=True)
    st.divider()

    st.markdown("#### 🧪 Dataset Ficticio (MVP)")
    if st.button("Cargar 6 recursos ficticios de prueba", use_container_width=True):
        inserted = load_fictitious_demo_dataset()
        if inserted > 0:
            st.success(f"Se cargaron {inserted} recursos ficticios.")
            st.rerun()
        else:
            st.warning("Ya existen recursos cargados en el inventario.")

    st.divider()
    st.markdown("#### 🛡️ Simulación QA / Pruebas")
    sim_bedrock_fail = st.checkbox(
        "Simular fallo Bedrock (QA09 / TS-13)",
        value=False,
        help="BR-024: Guarda análisis failed, deja riesgo 'Sin evaluar' y bloquea aprobación."
    )
    sim_invalid_json = st.checkbox(
        "Simular JSON inválido Bedrock (TS-12)",
        value=False,
        help="BR-023: Rechaza respuestas fuera del esquema del Data Dictionary."
    )
    sim_hallucinated_quote = st.checkbox(
        "Simular cita inexistente (TS-14 / BR-025)",
        value=False,
        help="BR-025: Convierte hallazgos sin cita verificable a 'undetermined'."
    )

# ==============================================================================
# CARGA DE DATOS EN MEMORIA PARA LA VISTA ACTUAL
# ==============================================================================
assets = list_assets()
analyses_by_id = get_analyses_index()
reviews_by_asset = get_reviews_grouped_by_asset()

tab_dash, tab_form, tab_inventory, tab_review, tab_report = st.tabs([
    "01 · Dashboard",
    "02 · Registrar / Editar Recurso",
    "03 · Inventario y Licencias",
    "04 · Revisión Humana",
    "05 · Reporte de Lanzamiento",
])

# ==============================================================================
# TAB 01: DASHBOARD DE INDICADORES (BR-041 & Design System Sec. 04)
# ==============================================================================
with tab_dash:
    metrics = compute_dashboard_metrics(assets, analyses_by_id, reviews_by_asset)
    total = metrics["total"]
    doc_count = metrics["documented"]
    pct_doc = metrics["pct_documented"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="it-kpi-card it-kpi-cyan">
              <div class="it-kpi-label">Recursos registrados</div>
              <div class="it-kpi-value" style="color:#35E7EE;">{total}</div>
              <div class="it-mono">Con IA: {metrics['ai_used_count']}/{total}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="it-kpi-card it-kpi-danger">
              <div class="it-kpi-label">Alertas prioritarias (Riesgo Alto)</div>
              <div class="it-kpi-value" style="color:#FF5470;">{metrics['risk_counts']['high']}</div>
              <div class="it-mono">Bloqueados: {metrics['blocking_assets_count']}/{total}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        pending_rev = (
            metrics["status_counts"]["pending_review"]
            + metrics["status_counts"]["pending_analysis"]
            + metrics["status_counts"]["needs_info"]
        )
        st.markdown(
            f"""
            <div class="it-kpi-card it-kpi-warning">
              <div class="it-kpi-label">Pendientes de revisión / análisis</div>
              <div class="it-kpi-value" style="color:#FFCA65;">{pending_rev}</div>
              <div class="it-mono">En revisión: {metrics['status_counts']['pending_review']}/{total}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="it-kpi-card it-kpi-success">
              <div class="it-kpi-label">Aprobados internamente</div>
              <div class="it-kpi-value" style="color:#2EE6A6;">{metrics['status_counts']['approved_internal']}/{total}</div>
              <div class="it-mono">Rechazados: {metrics['status_counts']['rejected']}/{total}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Barra de progreso de documentación (BR-041 + Figura 5 Design System)
    st.markdown(
        f"""
        <div class="it-progress-wrap">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span><strong>Progreso de documentación</strong> · {doc_count} de {total} recursos con licencia o evidencia</span>
            <span style="color:#35E7EE; font-weight:700; font-size:18px;">{pct_doc} %</span>
          </div>
          <div class="it-progress-bar-bg">
            <div class="it-progress-bar-fill" style="width:{pct_doc}%;"></div>
          </div>
          <div class="it-mono">
            Desglose riesgo → Alto: {metrics['risk_counts']['high']}/{total} ·
            Medio: {metrics['risk_counts']['medium']}/{total} ·
            Bajo: {metrics['risk_counts']['low']}/{total} ·
            Sin evaluar: {metrics['risk_counts']['not_assessed']}/{total}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.3, 1])
    with col_left:
        st.subheader("Alertas activas prioritarias")
        if not metrics["recent_alerts"]:
            st.info("No hay alertas de gravedad media o alta registradas.")
        else:
            for al in metrics["recent_alerts"]:
                blk_txt = "🔒 BLOQUEANTE" if al["blocking"] else "⚠️ Informativa/Revisión"
                color = "#FF5470" if al["severity"] == "high" else "#FFCA65"
                st.markdown(
                    f"""
                    <div style="background:#191B2C; border-left:4px solid {color}; border-radius:8px; padding:10px 14px; margin-bottom:8px;">
                      <div style="display:flex; justify-content:space-between;">
                        <strong>{al['asset_id']} — {al['asset_name']}</strong>
                        <span class="it-mono" style="color:{color};">{al['rule_id']} · {blk_txt}</span>
                      </div>
                      <div style="font-size:13px; color:#A6A5BF; margin-top:4px;">{al['reason']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with col_right:
        st.subheader("Registro de uso de IA")
        ai_assets = [a for a in assets if a.get("ai_use") in ("assisted", "generated", "unknown")]
        if not ai_assets:
            st.info("No hay recursos con uso de IA declarado.")
        else:
            for a in ai_assets[:6]:
                st.markdown(
                    f"""
                    <div style="background:#191B2C; border:1px solid #34374F; border-radius:8px; padding:10px 14px; margin-bottom:8px;">
                      <div><strong>{a['name']}</strong> <span class="it-mono">({a['asset_id']})</span></div>
                      <div class="it-mono">Uso: {a['ai_use']} · Herramienta: {a.get('ai_tool') or 'N/A'} · Consentimiento: {a.get('consent_status') or 'N/A'}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

# ==============================================================================
# TAB 02: REGISTRAR O EDITAR RECURSO (FR-01, FR-02, FR-06, BR-001..021, BR-033..035)
# ==============================================================================
with tab_form:
    st.subheader("Registrar nuevo recurso o editar existente")
    edit_options = {"➕ Nuevo recurso": None}
    for a in assets:
        edit_options[f"✏️ Editar {a['asset_id']} — {a['name']}"] = a

    selected_mode = st.selectbox("Modo de operación", list(edit_options.keys()))
    editing_asset = edit_options[selected_mode]
    is_edit = editing_asset is not None

    with st.form("asset_registry_form", clear_on_submit=not is_edit):
        c1, c2, c3 = st.columns(3)
        with c1:
            name = st.text_input(
                "Nombre del recurso *",
                value=editing_asset["name"] if is_edit else "",
                placeholder="Ej. Forest Environment Texture",
            )
            asset_type = st.selectbox(
                "Tipo de recurso (asset_type) *",
                ASSET_TYPES,
                index=ASSET_TYPES.index(editing_asset["asset_type"]) if is_edit else 0,
            )
            source_type = st.selectbox(
                "Procedencia (source_type) *",
                SOURCE_TYPES,
                index=SOURCE_TYPES.index(editing_asset["source_type"]) if is_edit else 1,
            )
            creator = st.text_input(
                "Autor o titular (creator)",
                value=(editing_asset.get("creator") or "") if is_edit else "",
                placeholder="Ej. Indie Artist Studio (dejar vacío si desconocido)",
            )

        with c2:
            intended_use = st.selectbox(
                "Uso previsto (intended_use) *",
                INTENDED_USES,
                index=INTENDED_USES.index(editing_asset["intended_use"]) if is_edit else 0,
            )
            planned_modification = st.selectbox(
                "¿Se modificará? (planned_modification) *",
                PLANNED_MODIFICATIONS,
                index=PLANNED_MODIFICATIONS.index(editing_asset["planned_modification"]) if is_edit else 0,
            )
            source_url = st.text_input(
                "URL de origen (HTTPS opcional)",
                value=(editing_asset.get("source_url") or "") if is_edit else "",
                placeholder="[https://example.com/asset](https://example.com/asset)",
            )
            acquired_on = st.text_input(
                "Fecha de adquisición (YYYY-MM-DD)",
                value=(editing_asset.get("acquired_on") or "") if is_edit else "",
                placeholder="2026-12-12",
            )

        with c3:
            ai_use = st.selectbox(
                "Uso de IA (ai_use) *",
                AI_USES,
                index=AI_USES.index(editing_asset["ai_use"]) if is_edit else 0,
            )
            ai_tool = st.text_input(
                "Herramienta IA (ai_tool — obligatorio si assisted/generated)",
                value=(editing_asset.get("ai_tool") or "") if is_edit else "",
                placeholder="Ej. Amazon Nova Canvas o 'unknown'",
            )
            ai_purpose = st.text_input(
                "Propósito de IA (ai_purpose — obligatorio si assisted/generated)",
                value=(editing_asset.get("ai_purpose") or "") if is_edit else "",
                placeholder="Ej. Generación de textura base",
            )
            ai_content_mode = st.selectbox(
                "Modo de generación IA (ai_content_mode)",
                AI_CONTENT_MODES,
                index=AI_CONTENT_MODES.index(editing_asset["ai_content_mode"])
                if is_edit and editing_asset.get("ai_content_mode") in AI_CONTENT_MODES
                else 0,
            )

        description = st.text_area(
            "Descripción del recurso (máx. 1000 caracteres)",
            value=(editing_asset.get("description") or "") if is_edit else "",
            height=70,
        )

        st.markdown("#### Consentimiento y derechos de personas (BR-020 / BR-021)")
        cc1, cc2, cc3 = st.columns(3)
        with cc1:
            consent_choices = ["(sin especificar)"] + CONSENT_STATUSES
            cur_consent = editing_asset.get("consent_status") if is_edit else None
            consent_idx = consent_choices.index(cur_consent) if cur_consent in consent_choices else 0
            consent_sel = st.selectbox(
                "¿Reproduce voz, imagen o identidad de una persona real? (consent_status)",
                consent_choices,
                index=consent_idx,
            )
        with cc2:
            consent_file = st.file_uploader(
                "Adjuntar evidencia de consentimiento (datos ficticios)",
                type=["txt", "pdf", "png", "jpg"],
                key="consent_uploader",
            )
        with cc3:
            terms_choices = ["(no evaluado)"] + AI_TOOL_TERMS_STATUSES
            cur_terms = editing_asset.get("ai_tool_terms_status") if is_edit else None
            terms_idx = terms_choices.index(cur_terms) if cur_terms in terms_choices else 0
            terms_sel = st.selectbox(
                "Términos comerciales herramienta IA (opcional CP-04)",
                terms_choices,
                index=terms_idx,
            )

        st.markdown("#### Licencia y evidencia de adquisición (FR-02)")
        lc1, lc2 = st.columns([1, 2])
        with lc1:
            license_name = st.text_input(
                "Nombre de la licencia (license_name)",
                value=(editing_asset.get("license_name") or "") if is_edit else "",
                placeholder="Ej. Standard Marketplace License",
            )
            license_file = st.file_uploader(
                "Adjuntar archivo de licencia (.txt)",
                type=["txt"],
                key="lic_uploader",
            )
            evidence_file = st.file_uploader(
                "Adjuntar evidencia de adquisición / autoría",
                type=["txt", "pdf", "png", "jpg"],
                key="ev_uploader",
            )
        with lc2:
            license_text = st.text_area(
                "Texto de la licencia o términos de uso (license_text)",
                value=(editing_asset.get("license_text") or "") if is_edit else "",
                height=185,
                placeholder="Pega aquí el texto de la licencia (solo datos ficticios)...",
            )

        auto_analyze = st.checkbox(
            "Ejecutar análisis de licencia con Bedrock al guardar (si aplica)",
            value=True,
        )
        submit_label = "Guardar cambios del recurso" if is_edit else "Guardar y evaluar recurso"
        submitted = st.form_submit_button(submit_label, type="primary")

    if submitted:
        asset_id = editing_asset["asset_id"] if is_edit else f"a-{uuid.uuid4().hex[:6]}"
        now = utc_now_iso()

        # Mantener claves S3 previas si no se sube archivo nuevo
        lic_s3_key = editing_asset.get("license_s3_key") if is_edit else None
        ev_s3_key = editing_asset.get("evidence_s3_key") if is_edit else None
        cons_s3_key = editing_asset.get("consent_evidence_key") if is_edit else None

        if license_file is not None:
            lic_s3_key = store_private_file(license_file.getvalue(), license_file.name, "licenses", asset_id)
        if evidence_file is not None:
            ev_s3_key = store_private_file(evidence_file.getvalue(), evidence_file.name, "evidence", asset_id)
        if consent_file is not None:
            cons_s3_key = store_private_file(consent_file.getvalue(), consent_file.name, "consent", asset_id)

        candidate = {
            "asset_id": asset_id,
            "project_id": DEFAULT_PROJECT_ID,
            "name": name,
            "asset_type": asset_type,
            "description": description,
            "source_type": source_type,
            "creator": creator.strip() or None,
            "source_url": source_url,
            "acquired_on": acquired_on,
            "intended_use": intended_use,
            "planned_modification": planned_modification,
            "license_name": license_name.strip() or None,
            "license_text": license_text.strip(),
            "license_s3_key": lic_s3_key,
            "evidence_s3_key": ev_s3_key,
            "ai_use": ai_use,
            "ai_tool": ai_tool,
            "ai_purpose": ai_purpose,
            "ai_content_mode": ai_content_mode,
            "consent_status": None if consent_sel == "(sin especificar)" else consent_sel,
            "consent_evidence_key": cons_s3_key,
            "ai_tool_terms_status": None if terms_sel == "(no evaluado)" else terms_sel,
            "created_at": editing_asset["created_at"] if is_edit else now,
            "updated_at": now,
            "review_status": editing_asset["review_status"] if is_edit else "pending_analysis",
            "current_analysis_id": editing_asset.get("current_analysis_id") if is_edit else None,
        }

        is_valid, field_errors, cleaned_asset = validate_asset_form(candidate)
        if not is_valid:
            st.error("Corrige los siguientes errores de validación antes de guardar (BR-001 / BR-015 / BR-020):")
            for fld, msg in field_errors.items():
                st.warning(f"**{fld}:** {msg}")
        else:
            if is_edit:
                cur_an = analyses_by_id.get(editing_asset.get("current_analysis_id") or "")
                cleaned_asset, inv_msg = compute_edit_invalidation(editing_asset, cleaned_asset, cur_an)
                upsert_asset(cleaned_asset)
                st.info(inv_msg)
            else:
                has_lic = bool(cleaned_asset["license_text"] or cleaned_asset["license_s3_key"])
                if cleaned_asset["source_type"] in LICENSE_REQUIRED and not has_lic:
                    # BR-006: Sin licencia requerida -> omite Bedrock y pasa a pending_review
                    cleaned_asset["review_status"] = "pending_review"
                elif cleaned_asset["source_type"] == "own" and not has_lic:
                    # BR-007: Recurso propio sin licencia externa -> pasa a pending_review
                    cleaned_asset["review_status"] = "pending_review"
                upsert_asset(cleaned_asset)

            has_lic_final = bool(cleaned_asset["license_text"] or cleaned_asset["license_s3_key"])
            if auto_analyze and has_lic_final:
                with st.spinner("Ejecutando análisis con Amazon Bedrock y motor de reglas..."):
                    ok, msg, _ = run_license_analysis(
                        cleaned_asset,
                        simulate_failure=sim_bedrock_fail,
                        simulate_invalid_json=sim_invalid_json,
                        simulate_hallucinated_quote=sim_hallucinated_quote,
                    )
                if ok:
                    st.success(f"Recurso **{asset_id}** guardado. {msg}")
                else:
                    st.error(msg)
            else:
                st.success(f"Recurso **{asset_id} — {cleaned_asset['name']}** guardado correctamente.")

            st.rerun()

# ==============================================================================
# TAB 03: INVENTARIO, LICENCIAS Y ALERTAS (FR-03, FR-04, FR-05, FR-08, BR-039)
# ==============================================================================
with tab_inventory:
    st.subheader("Inventario de recursos, hallazgos de IA y alertas")

    if not assets:
        st.info("No hay recursos registrados todavía. Usa la pestaña 02 o carga el dataset ficticio en la barra lateral.")
    else:
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            flt_status = st.selectbox("Estado de revisión", ["Todos"] + ASSET_REVIEW_STATUSES)
        with f2:
            flt_risk = st.selectbox("Nivel de riesgo", ["Todos", "high", "medium", "low", "not_assessed"])
        with f3:
            flt_ai = st.selectbox("Uso de IA", ["Todos"] + AI_USES)
        with f4:
            flt_blocking = st.checkbox("Solo con alertas bloqueantes", value=False)

        for a in assets:
            aid = a["asset_id"]
            cur_an = analyses_by_id.get(a.get("current_analysis_id") or "")
            asset_all_analyses = [x for x in analyses_by_id.values() if x["asset_id"] == aid]
            asset_all_analyses.sort(key=lambda x: x.get("analyzed_at", ""))
            latest_any_an = asset_all_analyses[-1] if asset_all_analyses else None

            revs = [r for r in reviews_by_asset.get(aid, []) if r.get("analysis_id") == a.get("current_analysis_id")]
            ev = evaluate_asset_governance(a, cur_an, revs)

            # Aplicar filtros BR-039
            if flt_status != "Todos" and a["review_status"] != flt_status:
                continue
            if flt_risk != "Todos" and ev["risk_level"] != flt_risk:
                continue
            if flt_ai != "Todos" and a["ai_use"] != flt_ai:
                continue
            if flt_blocking and ev["can_approve"]:
                continue

            open_count = len(ev["risk_flags"])
            blk_count = sum(1 for fl in ev["risk_flags"] if fl["blocking"])

            with st.expander(
                f"{aid} · {a['name']} [{a['asset_type'].upper()}] — Alertas: {open_count} (Bloqueantes: {blk_count})",
                expanded=(ev["risk_level"] == "high"),
            ):
                badges_html = (
                    render_status_badge(a["review_status"])
                    + render_risk_badge(ev["risk_level"])
                    + (render_ai_analyzed_badge() if cur_an and cur_an.get("analysis_status") == "success" else "")
                )
                st.markdown(badges_html, unsafe_allow_html=True)
                st.markdown("")

                col_info, col_lic = st.columns([1, 1.3])
                with col_info:
                    st.markdown(f"**Procedencia:** `{a['source_type']}` | **Autor:** `{a.get('creator') or 'No identificado'}`")
                    st.markdown(f"**Uso previsto:** `{a['intended_use']}` | **Modificación:** `{a['planned_modification']}`")
                    st.markdown(
                        f"**Uso de IA:** `{a['ai_use']}`"
                        + (f" (`{a.get('ai_tool')}` · {a.get('ai_purpose')})" if a["ai_use"] in ("assisted", "generated") else "")
                    )
                    st.markdown(f"**Consentimiento:** `{a.get('consent_status') or 'N/A'}`")
                    if a.get("evidence_s3_key"):
                        st.markdown(f"**Clave privada evidencia:** `{a['evidence_s3_key']}`")
                    if a.get("consent_evidence_key"):
                        st.markdown(f"**Clave privada consentimiento:** `{a['consent_evidence_key']}`")

                    # Botón de análisis / reintento (BR-022 / BR-024)
                    has_doc = bool((a.get("license_text") or "").strip() or a.get("license_s3_key"))
                    if has_doc:
                        if st.button(f"🧠 Analizar / Reevaluar licencia ({aid})", key=f"btn_an_{aid}"):
                            with st.spinner("Ejecutando Amazon Bedrock y validación de citas..."):
                                ok, msg, _ = run_license_analysis(
                                    a,
                                    force_reanalyze=True,
                                    simulate_failure=sim_bedrock_fail,
                                    simulate_invalid_json=sim_invalid_json,
                                    simulate_hallucinated_quote=sim_hallucinated_quote,
                                )
                            if ok:
                                st.success(msg)
                            else:
                                st.error(msg)
                            st.rerun()

                with col_lic:
                    if latest_any_an and latest_any_an.get("analysis_status") == "failed" and not cur_an:
                        st.error(
                            f"**Último análisis fallido ({latest_any_an['analysis_id']}):** "
                            f"{latest_any_an.get('error_message')}"
                        )
                    elif cur_an and cur_an.get("analysis_status") == "success":
                        eff = ev["effective_ai"]
                        st.markdown(
                            f"**Análisis vigente:** `{cur_an['analysis_id']}` · Modelo: `{cur_an['model_id']}` · "
                            f"Hash: `{cur_an['document_hash'][:12]}...`"
                        )
                        st.markdown(
                            f"- **Uso comercial:** `{eff.get('commercial_use')}`\n"
                            f"- **Modificación:** `{eff.get('modification')}`\n"
                            f"- **Distribución:** `{eff.get('distribution')}`\n"
                            f"- **Atribución:** `{eff.get('attribution')}`\n"
                            f"- **Restricciones IA:** `{eff.get('ai_restrictions')}`"
                        )
                        st.caption(f"Resumen IA: {cur_an.get('summary')}")
                        if cur_an.get("findings"):
                            st.markdown("**Citas verificadas en documento (BR-025):**")
                            for fn in cur_an["findings"]:
                                v_icon = "✅" if fn.get("quote_verified") else "⚠️ No verificada"
                                st.markdown(
                                    f"> `{fn['field']} = {fn['value']}` ({fn.get('location')}) {v_icon}: *\"{fn.get('quote')}\"*"
                                )
                    else:
                        st.info("Sin análisis de IA ejecutado todavía.")

                if ev["risk_flags"]:
                    st.markdown("**Alertas de reglas deterministas:**")
                    for fl in ev["risk_flags"]:
                        tag = "🔒 BLOQUEA APROBACIÓN" if fl["blocking"] else "ℹ️ No bloqueante"
                        if fl["severity"] == "high":
                            st.error(f"**[{fl['rule_id']} · HIGH · {tag}]** {fl['reason']} — *Acción:* {fl['action']}")
                        elif fl["severity"] == "medium":
                            st.warning(f"**[{fl['rule_id']} · MEDIUM · {tag}]** {fl['reason']} — *Acción:* {fl['action']}")
                        else:
                            st.info(f"**[{fl['rule_id']} · {fl['severity'].upper()} · {tag}]** {fl['reason']}")

# ==============================================================================
# TAB 04: REVISIÓN Y SUPERVISIÓN HUMANA (FR-07, FR-11, BR-028..032, BR-038)
# ==============================================================================
with tab_review:
    st.subheader("Supervisión humana obligatoria, correcciones y trazabilidad")

    if not assets:
        st.info("No hay recursos disponibles para revisión.")
    else:
        asset_map = {f"{a['asset_id']} — {a['name']} ({a['review_status']})": a for a in assets}
        sel_label = st.selectbox("Selecciona el recurso a auditar", list(asset_map.keys()))
        sel_asset = get_asset(asset_map[sel_label]["asset_id"]) or asset_map[sel_label]
        aid = sel_asset["asset_id"]
        form_loaded_at = utc_now_iso()

        cur_an = analyses_by_id.get(sel_asset.get("current_analysis_id") or "")
        all_revs = reviews_by_asset.get(aid, [])
        revs_for_cur = [r for r in all_revs if r.get("analysis_id") == sel_asset.get("current_analysis_id")]

        # Sección opcional de corrección humana con vista previa de reevaluación (BR-031)
        draft_corrections: List[Dict[str, Any]] = []
        if cur_an and cur_an.get("analysis_status") == "success":
            with st.expander("✏️ Corregir un hallazgo de IA (conserva el original · BR-031)", expanded=False):
                st.caption(
                    "El resultado original de Amazon Bedrock nunca se sobrescribe. "
                    "Si la corrección resuelve una alerta bloqueante, debes aportar evidencia."
                )
                cc1, cc2 = st.columns(2)
                with cc1:
                    corr_field = st.selectbox("Campo a corregir", ["(ninguno)"] + AI_FIELDS, key=f"cf_{aid}")
                    corr_val = st.selectbox(
                        "Nuevo valor efectivo",
                        FIELD_ALLOWED_ENUMS.get(corr_field, ["allowed"]),
                        key=f"cv_{aid}",
                    )
                with cc2:
                    corr_reason = st.text_input("Motivo de la corrección *", key=f"cr_{aid}")
                    corr_evidence = st.text_input("Evidencia documental (obligatoria si desbloquea)", key=f"ce_{aid}")

                if corr_field != "(ninguno)":
                    draft_corrections.append({
                        "field": corr_field,
                        "corrected_value": corr_val,
                        "reason": corr_reason,
                        "evidence": corr_evidence,
                    })

        # Evaluar reglas con correcciones borrador para vista previa inmediata
        preview_eval = evaluate_asset_governance(sel_asset, cur_an, revs_for_cur, draft_corrections)

        st.markdown(
            render_status_badge(sel_asset["review_status"]) + render_risk_badge(preview_eval["risk_level"]),
            unsafe_allow_html=True,
        )
        st.markdown("")

        if preview_eval["can_approve"]:
            st.success("✅ **Elegible para aprobación interna (BR-028):** No existen alertas bloqueantes activas.")
        else:
            st.error("🔒 **Aprobación interna bloqueada (BR-028 / BR-030):**")
            for reason in preview_eval["blocking_reasons"]:
                st.markdown(f"- {reason}")

        with st.expander("Ver texto completo de licencia registrado"):
            st.text((sel_asset.get("license_text") or "").strip() or "Sin texto de licencia registrado.")

        with st.form("human_oversight_form"):
            reviewer_id = st.text_input(
                "Responsable de revisión (reviewer_id) *",
                value="reviewer-demo",
            )
            st.caption("⚠️ Identidad no verificada (prototipo sin autenticación) — BR-038")

            decision = st.radio(
                "Decisión humana *",
                ["approved_internal", "needs_info", "rejected"],
                format_func=lambda x: {
                    "approved_internal": "✅ Aprobar internamente (approved_internal)",
                    "needs_info": "🔵 Solicitar más información (needs_info)",
                    "rejected": "⛔ Rechazar recurso (rejected)",
                }[x],
            )
            escalate = st.checkbox(
                "Marcar como caso escalado para revisión especializada (BR-032 -> needs_info + [ESCALADO])",
                value=False,
            )
            review_notes = st.text_area(
                "Justificación y observaciones obligatorias (review_notes) *",
                placeholder="Documenta tu criterio, verificación de citas o motivo de rechazo...",
            )
            save_decision = st.form_submit_button("Registrar decisión humana", type="primary")

        if save_decision:
            if (
                sel_asset["review_status"] == "approved_internal"
                and decision == "approved_internal"
                and not draft_corrections
                and not escalate
            ):
                st.warning(
                    "Este recurso ya tiene aprobación interna vigente. Cambia la decisión o añade una corrección (BR-031) para registrar una nueva revisión."
                )
            else:
                ok, err_msg, final_dec, final_notes = validate_review_submission(
                    asset=sel_asset,
                    current_analysis=cur_an,
                    reviews_for_analysis=revs_for_cur,
                    reviewer_id=reviewer_id,
                    decision=decision,
                    review_notes=review_notes,
                    corrections=draft_corrections,
                    escalate=escalate,
                    form_loaded_at=form_loaded_at,
                )
                if not ok:
                    st.error(err_msg)
                else:
                    review_record = {
                        "review_id": f"rv-{uuid.uuid4().hex[:8]}",
                        "asset_id": aid,
                        "analysis_id": sel_asset.get("current_analysis_id"),
                        "reviewer_id": reviewer_id.strip(),
                        "decision": final_dec,
                        "corrections": draft_corrections,
                        "review_notes": final_notes,
                        "reviewed_at": utc_now_iso(),
                    }
                    insert_review(review_record)
                    sel_asset["review_status"] = final_dec
                    sel_asset["updated_at"] = utc_now_iso()
                    upsert_asset(sel_asset)
                    st.success(f"Revisión `{review_record['review_id']}` registrada con decisión `{final_dec}`.")
                    st.rerun()
            

        # Historial append-only de revisiones (FR-11 / BR-036)
        st.divider()
        st.subheader(f"Historial inmutable de revisiones ({len(all_revs)})")
        if not all_revs:
            st.caption("Aún no existen revisiones humanas registradas para este recurso.")
        else:
            for rev in reversed(all_revs):
                st.markdown(
                    f"- **{rev['reviewed_at']}** | `{rev['review_id']}` | Decisión: **`{rev['decision']}`** | "
                    f"Revisor: `{rev['reviewer_id']}` *(Identidad no verificada)* — {rev['review_notes']}"
                )
                if rev.get("corrections"):
                    st.caption(f"Correcciones aplicadas: {rev['corrections']}")

# ==============================================================================
# TAB 05: REPORTE DE LANZAMIENTO Y TRANSPARENCIA IA (FR-10, BR-038, BR-040)
# ==============================================================================
with tab_report:
    st.subheader("Informe interno de preparación para el lanzamiento")
    DISCLAIMER = (
        "Informe interno. No certifica cumplimiento legal. "
        "La ausencia de alertas no garantiza seguridad jurídica."
    )
    st.warning(f"⚠️ **{DISCLAIMER}**")

    if not assets:
        st.info("Registra recursos para generar el informe de lanzamiento.")
    else:
        # BR-040: Reejecutar reglas para cada recurso al generar el informe
        evaluated_rows: List[Dict[str, Any]] = []
        for a in assets:
            aid = a["asset_id"]
            cur_an = analyses_by_id.get(a.get("current_analysis_id") or "")
            revs = [r for r in reviews_by_asset.get(aid, []) if r.get("analysis_id") == a.get("current_analysis_id")]
            ev = evaluate_asset_governance(a, cur_an, revs)
            evaluated_rows.append({"asset": a, "analysis": cur_an, "eval": ev, "reviews": revs})

        approved_grp = [r for r in evaluated_rows if r["asset"]["review_status"] == "approved_internal"]
        pending_grp = [
            r for r in evaluated_rows
            if r["asset"]["review_status"] in ("pending_analysis", "pending_review", "needs_info")
        ]
        rejected_grp = [r for r in evaluated_rows if r["asset"]["review_status"] == "rejected"]
        ai_grp = [
            r for r in evaluated_rows
            if r["asset"]["ai_use"] in ("assisted", "generated", "unknown")
        ]

        gen_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        lines = [
            "# IndieTrust — Informe Preliminar de Preparación para el Lanzamiento",
            f"- **Proyecto:** `{DEFAULT_PROJECT_ID}` (The Lost Kingdom)",
            f"- **Fecha de generación:** {gen_time}",
            f"- **Versión de reglas:** `{RULES_VERSION}` | **Modelo Bedrock:** `{BEDROCK_MODEL_ID}`",
            f"- **Nota de identidad:** Identidad no verificada (prototipo sin autenticación) (BR-038).",
            "",
            f"> **Aviso obligatorio (BR-040):** {DISCLAIMER}",
            "",
            f"## 1. Recursos Aprobados Internamente ({len(approved_grp)})",
        ]
        if not approved_grp:
            lines.append("- Ningún recurso aprobado internamente todavía.")
        for r in approved_grp:
            a = r["asset"]
            ev = r["eval"]
            last_rev = r["reviews"][-1]["reviewer_id"] if r["reviews"] else "N/A"
            open_obligations = [f"{fl['rule_id']}: {fl['reason']}" for fl in ev["risk_flags"]]
            ob_str = "; ".join(open_obligations) if open_obligations else "Sin obligaciones abiertas"
            lines.append(
                f"- **{a['asset_id']} — {a['name']}** (`{a['asset_type']}`) | Riesgo: `{ev['risk_level']}` | "
                f"Revisor: `{last_rev}` *(Identidad no verificada)* | Obligaciones: {ob_str}"
            )

        lines.append("")
        lines.append(f"## 2. Recursos Pendientes ({len(pending_grp)})")
        if not pending_grp:
            lines.append("- No hay recursos pendientes.")
        for r in pending_grp:
            a = r["asset"]
            ev = r["eval"]
            blockers = ", ".join(ev["blocking_reasons"]) if ev["blocking_reasons"] else "En espera de decisión humana"
            lines.append(
                f"- **{a['asset_id']} — {a['name']}** | Estado: `{a['review_status']}` | "
                f"Riesgo: `{ev['risk_level']}` | Pendiente: {blockers}"
            )

        lines.append("")
        lines.append(f"## 3. Recursos Rechazados ({len(rejected_grp)})")
        if not rejected_grp:
            lines.append("- No hay recursos rechazados.")
        for r in rejected_grp:
            a = r["asset"]
            last_note = r["reviews"][-1]["review_notes"] if r["reviews"] else "Sin justificación"
            lines.append(f"- **{a['asset_id']} — {a['name']}** | Motivo: {last_note}")

        lines.append("")
        lines.append(f"## 4. Sección de Transparencia de Uso de IA ({len(ai_grp)})")
        if not ai_grp:
            lines.append("- No se declararon recursos con uso de IA o uso desconocido.")
        for r in ai_grp:
            a = r["asset"]
            lines.append(
                f"- **{a['asset_id']} — {a['name']}** | Uso IA: `{a['ai_use']}` | "
                f"Herramienta: `{a.get('ai_tool') or 'unknown'}` | Propósito: {a.get('ai_purpose') or 'No especificado'} | "
                f"Consentimiento: `{a.get('consent_status') or 'N/A'}`"
            )

        report_md = "\n".join(lines)
        st.markdown(report_md)

        st.download_button(
            label="📥 Descargar Informe de Lanzamiento (.md)",
            data=report_md,
            file_name="IndieTrust_Launch_Readiness_Report.md",
            mime="text/markdown",
            type="primary",
        )