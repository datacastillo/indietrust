# 🎮 IndieTrust — Responsible AI & IP Governance for Indie Game Studios

🌐 **Demo en vivo:** [http://18.118.227.87:8501](http://18.118.227.87:8501)

**IndieTrust** es una plataforma de cumplimiento de propiedad intelectual (IP), auditoría de licencias y gobernanza de inteligencia artificial diseñada para estudios independientes de videojuegos.

Combina extracción documental asistida por IA en **Amazon Bedrock** con **citas verificables (Evidence Grounding)**, un **motor determinista de reglas de negocio** y flujo obligatorio de **supervisión humana (Human-in-the-Loop)** para prevenir bloqueos legales, reclamos de derechos de autor y rechazos en tiendas (Steam, Epic Games Store, consolas) antes del lanzamiento.

---

## 🎯 El Problema que Resuelve

Los estudios indie integran cientos de activos externos (texturas, música, efectos de sonido, modelos 3D, voces y código) y herramientas de IA generativa. Un solo activo con uso comercial prohibido, atribución omitida o voz sintética sin consentimiento explícito puede detener el lanzamiento del juego o derivar en demandas por infracción de IP.

**IndieTrust** transforma contratos y licencias dispersas en un inventario auditable con trazabilidad de extremo a extremo.

---

## ✨ Características Principales

* **🧠 Extracción Estructurada con Amazon Bedrock:** Analiza textos de licencias y términos de uso identificando cláusulas críticas (`commercial_use`, `modification`, `distribution`, `attribution`, `ai_restrictions`) sin inventar información (`not_specified` por defecto).
* **🔍 Evidence Grounding Verificable (`BR-025`):** Cada cláusula extraída por la IA debe respaldarse con una cita textual exacta verificada contra el documento fuente original.
* **⚖️ Motor de Reglas Deterministas (`BR-v1.0`):** Evalúa automáticamente el nivel de riesgo (`Bajo`, `Medio`, `Alto`) y genera alertas bloqueantes ante incompatibilidades legales (ej. uso comercial previsto frente a licencia no comercial, o activos generados con IA sin consentimiento).
* **👤 Human-in-the-Loop & Corrección Auditada (`BR-031`):** Ningún activo se aprueba automáticamente. Los revisores humanos pueden aprobar, rechazar o corregir cláusulas mal interpretadas conservando siempre el registro inmutable del análisis original de la IA.
* **📋 Reporte de Lanzamiento & Transparencia de IA (`BR-040`):** Genera un informe consolidado en Markdown listo para publicación con el desglose de activos aprobados, bloqueados, divulgación de uso de IA generativa y descargo de responsabilidad legal.

---

## 🏗️ Arquitectura del Sistema

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                        Frontend: Streamlit UI                           │
│  [01 Dashboard] [02 Registro] [03 Inventario/IA] [04 Revisión] [05 Rep] │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │
                 ┌───────────────────┴───────────────────┐
                 ▼                                       ▼
┌─────────────────────────────────┐     ┌─────────────────────────────────┐
│     Capa de Inteligencia IA     │     │   Motor Determinista & Auditoría │
│  • Amazon Bedrock (Converse API)│     │  • Reglas de Negocio (BR-001+)  │
│  • Nova Lite / Claude Haiku 4.5 │     │  • Verificador de Citas (BR-025)│
│  • Fallback local determinista  │     │  • Historial Inmutable (Hash)   │
└────────────────┬────────────────┘     └────────────────┬────────────────┘
                 │                                       │
                 └───────────────────┬───────────────────┘
                                     ▼
          ┌─────────────────────────────────────────────────────┐
          │        Capa de Persistencia (3 Modos Soportados)     │
          │  1. Full AWS: Amazon DynamoDB + Amazon S3           │
          │  2. Híbrido: Amazon Bedrock + JSON/Archivos Locales │
          │  3. Offline / Demo: Motor Local + Persistencia JSON │
          └─────────────────────────────────────────────────────┘
```

---

## 🚀 Instalación y Ejecución Local

### 1. Requisitos previos
* Python 3.10 o superior
* Cuenta de AWS con acceso a **Amazon Bedrock** (opcional para modo offline)

### 2. Clonar e instalar dependencias
```bash
git clone [https://github.com/datacastillo/indietrust.git](https://github.com/datacastillo/indietrust.git)
cd indietrust

# Crear y activar entorno virtual
python -m venv .venv

# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt
```

### 3. Configurar variables de entorno (`.env`)
Crea un archivo `.env` en la raíz del proyecto según el modo en el que desees ejecutarlo:

#### Opción A: Modo Híbrido (Amazon Bedrock en la nube + Almacenamiento local) — *Recomendado para desarrollo*
```env
USE_AWS=true
USE_LOCAL_STORAGE=true
AWS_REGION=us-east-2
AWS_ACCESS_KEY_ID=TU_ACCESS_KEY
AWS_SECRET_ACCESS_KEY=TU_SECRET_KEY
BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0
```
*(También soporta `us.anthropic.claude-haiku-4-5-20251001-v1:0` si la cuenta tiene habilitado el caso de uso de Anthropic).*

#### Opción B: Modo Full Cloud AWS (Bedrock + DynamoDB + S3)
```env
USE_AWS=true
USE_LOCAL_STORAGE=false
AWS_REGION=us-east-2
AWS_ACCESS_KEY_ID=TU_ACCESS_KEY
AWS_SECRET_ACCESS_KEY=TU_SECRET_KEY
BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0
DYNAMODB_TABLE_NAME=indietrust-assets
S3_BUCKET_NAME=indietrust-evidence-bucket
```

#### Opción C: Modo Local Determinista (Sin credenciales de AWS)
```env
USE_AWS=false
USE_LOCAL_STORAGE=true
```

### 4. Ejecutar la aplicación
```bash
streamlit run app.py
```
Abre tu navegador en `http://localhost:8501`.

---

## 🧪 Guía Rápida de Prueba (Dataset MVP)

1. En la barra lateral izquierda, haz clic en **"Cargar 6 recursos ficticios de prueba"** para poblar el inventario inicial del proyecto (`The Lost Kingdom`).
2. Navega a **03 · Inventario y Licencias** y despliega activos como `a-001` (riesgo bajo con atribución) o `a-002` (bloqueado por uso comercial prohibido). Haz clic en **"Analizar / Reevaluar licencia"** para ejecutar la extracción en vivo con Amazon Bedrock.
3. Ve a **04 · Revisión Humana** para auditar hallazgos, aplicar correcciones documentales (`BR-031`) o aprobar activos listos para producción.
4. Descarga el informe final en **05 · Reporte de Lanzamiento**.

---

## ⚠️ Aviso Legal

**IndieTrust** es una herramienta de apoyo operativo y gobernanza técnica para equipos de desarrollo. Los análisis generados por IA y las alertas del motor de reglas constituyen orientación preliminar y **no sustituyen la asesoría legal profesional**.