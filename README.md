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

## 🚀 Deploy

### AWS App Runner (Producción)

El proyecto se despliega en AWS usando Docker + ECR + App Runner:

```bash
# 1. Login a ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin 730665637264.dkr.ecr.us-east-1.amazonaws.com

# 2. Build y push backend
docker build -t 730665637264.dkr.ecr.us-east-1.amazonaws.com/disaagent-backend:latest -f Dockerfile.backend .
docker push 730665637264.dkr.ecr.us-east-1.amazonaws.com/disaagent-backend:latest

# 3. Build y push frontend
docker build -t 730665637264.dkr.ecr.us-east-1.amazonaws.com/disaagent-frontend:latest -f Dockerfile.frontend .
docker push 730665637264.dkr.ecr.us-east-1.amazonaws.com/disaagent-frontend:latest

# 4. App Runner despliega automáticamente desde ECR
```

#### Secrets Manager en App Runner (backend)

El backend ya soporta bootstrap desde AWS Secrets Manager con estas variables:

- `AWS_SECRETS_MANAGER_ENABLED=true`
- `AWS_SECRETS_MANAGER_NAME=disashop/prod/backend`

En el secreto `disashop/prod/backend` guarda un JSON con las llaves sensibles (mismo nombre que variables de entorno), por ejemplo:

```json
{
      "AWS_ACCESS_KEY_ID": "...",
      "AWS_SECRET_ACCESS_KEY": "...",
      "PINECONE_API_KEY": "...",
      "LANGCHAIN_API_KEY": "..."
}
```

Recomendación de seguridad en App Runner:

- Configura un **Instance Role ARN** para el servicio backend.
- Asigna política con permiso mínimo `secretsmanager:GetSecretValue` sobre el ARN del secreto.
- Mantén en App Runner solo variables no sensibles (`AWS_DEFAULT_REGION`, `AWS_BEDROCK_REGION`, `LANGCHAIN_PROJECT`, etc.).

Persistencia de observabilidad:

- `PERSISTENCE_BACKEND=dynamodb`
- `DYNAMODB_TABLE_NAME=disashop-observability`
- `DYNAMODB_REGION=us-east-1`

Catálogos de negocio (sin hardcode):

- `REFERENCE_DATA_TABLE_NAME=disashop-reference-data`
- `REFERENCE_DATA_REGION=us-east-1`

Seed inicial de catálogos en DynamoDB:

```bash
cd backend
python -m database.seed_reference_data
```

Tablas operativas MCP para integraciones externas:

```bash
cd backend
python -m database.create_mcp_operational_tables
python -m database.seed_mcp_operational_data
```

Variables de entorno asociadas:

- `MCP_CLIENTS_TABLE_NAME` (default: `disashop-mcp-clients`)
- `MCP_TOOL_POLICIES_TABLE_NAME` (default: `disashop-mcp-tool-policies`)
- `MCP_TOOL_AUDIT_TABLE_NAME` (default: `disashop-tool-audit`)
- `MCP_TRANSPORT_MODE` (`auto`, `stdio`, `inprocess`)

Consumo externo MCP (`/api/mcp/tools/call`):

- Header `X-MCP-Client-Id`
- Header `X-MCP-Api-Key`
- Body: `{"tool_name":"...","arguments":{...},"trace_id":"..."}`

`tool_name` se valida contra políticas y alcance de cliente; cada invocación genera auditoría en la tabla de audit.
Además, se aplica rate-limit por cliente (`rate_limit_per_minute`) y cuando se excede se responde `429 rate_limit_exceeded`.

Métricas agregadas MCP para operación interna:

- `GET /api/analytics/mcp/summary?days=7`
- `GET /api/analytics/mcp/client/{client_id}?days=7`

Incluye volumen total, estados (`ok/error/denied/throttled`), latencia p50/p95, top tools, consumo por cliente y tendencia diaria.

Verificación post-deploy (smoke operativo MCP):

```bash
cd backend
python scripts/verify_mcp_operational.py
```

Variables útiles:

- `VERIFY_API_BASE_URL` (ejemplo App Runner backend)
- `VERIFY_MCP_CLIENT_ID`
- `VERIFY_MCP_API_KEY`
- `VERIFY_RATE_LIMIT_BURST`
- `VERIFY_AWS_CHECK=true` para validar tablas Dynamo (`disashop-mcp-clients`, `disashop-mcp-tool-policies`, `disashop-tool-audit`)

Si el backend no puede acceder a DynamoDB por permisos o credenciales, usa fallback en memoria sin bloquear la API.

### Docker Compose (Local)

```bash
docker compose up --build
```

En local, el compose usa `PERSISTENCE_BACKEND=memory` para evitar depender de AWS durante desarrollo y pruebas.

### Desarrollo Local

```bash
# Backend
cd backend && python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000

# Frontend
cd frontend && npm install --legacy-peer-deps && npm run dev
```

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
# Build local
docker compose build

# Run local
docker compose up -d

# Status
docker ps

# Stop
docker compose down
```

Imágenes:
- `disaagent-backend` — Python 3.11 slim (~312MB)
- `disaagent-frontend` — Node 20 alpine (~337MB)

### ECR (Producción)
- `730665637264.dkr.ecr.us-east-1.amazonaws.com/disaagent-backend`
- `730665637264.dkr.ecr.us-east-1.amazonaws.com/disaagent-frontend`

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

GitHub: [github.com/Sebastiandiazgav/Disashop](https://github.com/Sebastiandiazgav/Disashop)

---

## 📄 Licencia

Demostración técnica para el proceso de selección de Disashop AI Lab.
