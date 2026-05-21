# 🤖 DisaAgent — Copiloto Agéntico Multivertical para Smart POS

> Sistema multi-agéntico de IA para terminales Smart POS de Disashop. Unifica energía, logística y catálogo en un solo copiloto inteligente que entiende, razona y ejecuta.

![Architecture](https://img.shields.io/badge/Architecture-Multi--Agent-blue)
![LLM](https://img.shields.io/badge/LLM-AWS%20Bedrock-orange)
![Orchestration](https://img.shields.io/badge/Orchestration-LangGraph-green)
![Protocol](https://img.shields.io/badge/Protocol-MCP-purple)
![Vectors](https://img.shields.io/badge/Vectors-Pinecone-teal)
![Tests](https://img.shields.io/badge/Tests-114%20passing-brightgreen)

---

## 🎯 El Problema

Disashop gestiona una red de **+32,000 puntos de venta** con un catálogo de **+500 productos digitales**. Los tenderos enfrentan:
- Curva de aprendizaje pronunciada para nuevos servicios
- Múltiples interfaces para diferentes verticales (energía, paquetería, recargas)
- Procesos manuales que consumen tiempo con clientes esperando
- Dificultad para maximizar comisiones por desconocimiento del catálogo

## 💡 La Solución

**DisaAgent** es un copiloto de IA agéntica que:
1. **Entiende** lenguaje natural (texto o voz) del tendero
2. **Razona** sobre la intención y la ruta al agente especializado correcto
3. **Ejecuta** acciones transaccionales de forma autónoma (function calling)
4. **Recuerda** el contexto de la conversación (memoria por sesión)
5. **Protege** contra ataques y contenido inapropiado (doble capa de guardrails)

---

## 🏗️ Arquitectura

```
┌─────────────────────────────────────────────────────────┐
│              FRONTEND (Next.js 14 + Tailwind)            │
│  Smart POS UI + Chat + Voz + Workflow Visual (SSE)      │
└───────────────────────────┬─────────────────────────────┘
                            │ SSE Streaming
┌───────────────────────────▼─────────────────────────────┐
│           BACKEND (FastAPI + LangGraph)                  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │     GUARDRAILS (Custom + AWS Bedrock)            │   │
│  └─────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────┐   │
│  │  SUPERVISOR (Qwen 3 32B) → Router inteligente   │   │
│  │       │          │           │                  │   │
│  │  [Energía]  [Logística]  [Soporte/RAG]         │   │
│  │  (Nova Lite) (Nova Lite)  (Nova Lite)          │   │
│  └─────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────┐   │
│  │       MCP SERVERS (3 servers, 12 tools)         │   │
│  └─────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────┐   │
│  │       OBSERVABILITY (LangSmith)                 │   │
│  └─────────────────────────────────────────────────┘   │
└───────────────────────────┬─────────────────────────────┘
                            │
         ┌──────────────────┼──────────────────┐
         ▼                  ▼                  ▼
   [AWS Bedrock]      [Pinecone]         [LangSmith]
   Qwen 3 + Nova      Vector DB         Observability
   + Titan Embed       (77 chunks)       (Tracing)
```

---

## 🛠️ Stack Tecnológico

| Capa | Tecnología | Propósito |
|------|-----------|-----------|
| Frontend | Next.js 14 + Tailwind CSS | UI Smart POS simulada |
| Backend | FastAPI (Python 3.11+) | API + Orquestación |
| Multi-Agent | LangGraph | Grafo de estados multi-agente |
| Supervisor LLM | AWS Bedrock — Qwen 3 32B | Routing inteligente (sin tools) |
| Agent LLM | AWS Bedrock — Nova Lite | Function calling (con tools) |
| Embeddings | AWS Bedrock — Titan v2 (1024d) | Vectorización de documentos |
| Vector DB | Pinecone (Serverless) | RAG — 77 chunks indexados |
| Protocol | MCP (Model Context Protocol) | 3 servers, 12 tools estandarizados |
| Security | Custom Guardrails + AWS Bedrock Guardrails | Doble capa de protección |
| Testing Backend | Pytest + DeepEval | 73 tests (unitarios + E2E) |
| Testing Frontend | Vitest + Testing Library + Playwright | 33 + 8 tests |
| Observability | LangSmith | Trazas completas de ejecución |
| Infra | Docker + Docker Compose + K8s manifests | Containerización |

---

## 🚀 Quick Start

### Prerrequisitos
- Python 3.11+ (3.13 compatible)
- Node.js 20+
- Docker (opcional)
- Credenciales AWS con acceso a Bedrock
- API Key de Pinecone

### 1. Clonar y configurar

```bash
git clone https://github.com/tu-usuario/disashop-copilot.git
cd disashop-copilot
cp .env.example .env
# Editar .env con tus credenciales
```

### 2. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
python run_ingest.py   # Indexar documentos en Pinecone (solo primera vez)
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install --legacy-peer-deps
npm run dev
```

### 4. Docker (alternativa)

```bash
docker compose up --build
```

### 5. Acceder
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Health check: http://localhost:8000/health
- API Docs: http://localhost:8000/docs

---

## 🤖 Sistema Multi-Agente

### Supervisor (Qwen 3 32B)
- Clasifica intención del mensaje
- Routing contextual (usa historial de conversación)
- Detección de idioma automática
- Responde en el idioma del usuario

### ⚡ Agente Energía (Nova Lite + Function Calling)
- `calcular_ahorro_energetico` — Compara tarifas del mercado
- `preparar_contrato_energia` — Genera borrador de cambio
- `consultar_tarifas_disponibles` — Lista catálogo de tarifas

### 📦 Agente Logística (Nova Lite + Function Calling)
- `registrar_paquetes` — Recepción de Amazon Hub, GLS, SEUR
- `confirmar_entrega_paquete` — Verificación PIN/DNI
- `consultar_estado_paquete` — Tracking
- `gestionar_devolucion` — Devoluciones
- `listar_paquetes_pendientes` — Inventario

### 💬 Agente Soporte (Nova Lite + Function Calling + RAG)
- `procesar_recarga` — Recargas nacionales/internacionales
- `activar_pin_digital` — Netflix, PlayStation, Spotify, etc.
- `buscar_en_manuales` — RAG con Pinecone (77 chunks)
- `consultar_catalogo_productos` — 500+ productos

---

## 📡 MCP (Model Context Protocol)

DisaAgent expone sus herramientas via MCP estándar:

```bash
# Descubrir servidores
GET /api/mcp/servers

# Listar herramientas (12 tools)
GET /api/mcp/tools

# Invocar herramienta
POST /api/mcp/tools/call
{"tool_name": "calcular_ahorro_energetico", "arguments": {"consumo_kwh": 350, "tarifa_actual": "plana"}}
```

Servidores MCP:
- `disaagent-energia` — 3 tools
- `disaagent-logistica` — 5 tools
- `disaagent-catalogo` — 4 tools

Cada servidor es ejecutable como proceso independiente via stdio:
```bash
python -m mcp_servers.energia_server
```

---

## 🛡️ Seguridad (Doble Capa de Guardrails)

### Capa 1: Custom Guardrails (Python)
- Detección de prompt injection (regex patterns)
- Validación de longitud y formato
- Sanitización de HTML/scripts
- Enmascaramiento de DNI y teléfonos en output
- Límites de transacción configurables

### Capa 2: AWS Bedrock Guardrails (ML-based)
- Content filtering (hate, violence, sexual, misconduct)
- Prompt attack detection (ML)
- Word/phrase blocking
- PII detection
- Topic denial (off-topic conversations)

---

## 🧪 Testing

### Backend (73 tests)
```bash
cd backend
python -m pytest tests/ -v -k "not TestRAGQuality"
```

### Frontend — Componentes (33 tests)
```bash
cd frontend
npx vitest run
```

### Frontend — E2E Browser (8 tests)
```bash
cd frontend
npx playwright test
```

### Total: 114 tests passing

---

## 📊 Observability (LangSmith)

Trazas completas de cada ejecución:
- Token usage por agente
- Latencia de cada nodo del grafo
- Tool calls con argumentos y resultados
- Routing decisions del supervisor

Dashboard: https://smith.langchain.com → Proyecto `disashop-copilot`

---

## 🐳 Docker

```bash
# Build
docker compose build

# Run
docker compose up -d

# Status
docker ps

# Stop
docker compose down
```

Imágenes:
- `disashop-copilot-backend` — 312MB (Python 3.11 slim)
- `disashop-copilot-frontend` — 337MB (Node 20 alpine)

---

## ☸️ Kubernetes (Preparado)

Manifiestos en `/k8s/`:
- `namespace.yaml`
- `deployment-backend.yaml` (2 replicas, health checks)
- `deployment-frontend.yaml` (2 replicas, LoadBalancer)
- `configmap.yaml`
- `secrets.yaml` (template)

---

## 📁 Estructura del Proyecto

```
disashop-copilot/
├── backend/
│   ├── agents/              # Sistema multi-agéntico (LangGraph)
│   │   ├── prompts/         # Prompts estructurados (========= format)
│   │   ├── skills/          # Agent skills (YAML definitions)
│   │   ├── graph.py         # LangGraph orchestration
│   │   ├── supervisor.py    # Qwen 3 router
│   │   ├── energia_agent.py # Nova Lite + tools
│   │   ├── logistica_agent.py
│   │   ├── soporte_agent.py
│   │   └── memory.py        # Conversational memory store
│   ├── mcp_servers/         # MCP Protocol (3 servers, 12 tools)
│   ├── guardrails/          # Security (custom + Bedrock)
│   ├── rag/                 # RAG pipeline (Pinecone + Titan)
│   ├── observability/       # LangSmith config
│   ├── data/manuales/       # 5 documentos para knowledge base
│   ├── tests/               # Pytest (73 tests)
│   └── main.py              # FastAPI entry point
├── frontend/
│   ├── app/                 # Next.js pages
│   ├── components/          # React components (5)
│   ├── lib/                 # SSE client
│   ├── tests/               # Vitest (33) + Playwright (8)
│   └── package.json
├── k8s/                     # Kubernetes manifests
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.frontend
└── .env.example
```

---

## 📈 Métricas de Impacto Estimado

| Métrica | Sin DisaAgent | Con DisaAgent |
|---------|--------------|---------------|
| Tiempo formación nuevo tendero | 2-3 semanas | 2-3 días |
| Tiempo por transacción energía | 8-10 min | 2-3 min |
| Errores en registro paquetes | 5-8% | <1% |
| Productos del catálogo utilizados | 15-20% | 40-60% |
| Comisiones perdidas por desconocimiento | ~30% | <5% |

---

## 👤 Autor

**Sebastián Díaz G.**  
AI Software Engineer | Full-Stack Developer

---

## 📄 Licencia

Demostración técnica para el proceso de selección de Disashop AI Lab.
