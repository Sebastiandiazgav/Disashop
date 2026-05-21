# Arquitectura DisaAgent

## Diagrama de Flujo Multi-Agente

```
                         ┌─────────────────────┐
                         │    Usuario/Tendero   │
                         │  (Smart POS / Chat)  │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │   INPUT GUARDRAILS   │
                         │  • Prompt injection  │
                         │  • Length validation  │
                         │  • Sanitization      │
                         └──────────┬──────────┘
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │      SUPERVISOR (Router)       │
                    │                               │
                    │  Analiza intención del mensaje │
                    │  Decide agente especializado  │
                    │  Confidence score             │
                    └───────────────┬───────────────┘
                                    │
                 ┌──────────────────┼──────────────────┐
                 │                  │                   │
                 ▼                  ▼                   ▼
    ┌────────────────┐  ┌────────────────┐  ┌────────────────┐
    │ AGENTE ENERGÍA │  │AGENTE LOGÍSTICA│  │ AGENTE SOPORTE │
    │                │  │                │  │                │
    │ Tools:         │  │ Tools:         │  │ Tools:         │
    │ • calcular_    │  │ • registrar_   │  │ • procesar_    │
    │   ahorro       │  │   paquetes     │  │   recarga      │
    │ • preparar_    │  │ • confirmar_   │  │ • activar_pin  │
    │   contrato     │  │   entrega      │  │ • buscar_en_   │
    │ • consultar_   │  │ • gestionar_   │  │   manuales     │
    │   tarifas      │  │   devolucion   │  │ • consultar_   │
    │                │  │ • listar_      │  │   catalogo     │
    │                │  │   pendientes   │  │                │
    └───────┬────────┘  └───────┬────────┘  └───────┬────────┘
            │                   │                    │
            └───────────────────┼────────────────────┘
                                │
                                ▼
                    ┌───────────────────────────────┐
                    │     OUTPUT GUARDRAILS          │
                    │  • DNI masking                 │
                    │  • Sensitive data redaction    │
                    │  • Response validation         │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │   Respuesta Final    │
                         │  + Workflow Events   │
                         └─────────────────────┘
```

## Tecnologías por Capa

### Capa de Presentación
- **Next.js 14**: SSR, App Router
- **Tailwind CSS**: Diseño responsive
- **Web Speech API**: Entrada por voz
- **SSE (Server-Sent Events)**: Streaming de workflow

### Capa de Orquestación
- **LangGraph**: Grafo de estados multi-agente
- **MCP (Model Context Protocol)**: Estandarización de herramientas

### Capa de Inteligencia
- **AWS Bedrock**: LLM (Qwen/Nova) + Embeddings (Titan v2)
- **Pinecone**: Base de datos vectorial para RAG
- **LangSmith**: Observabilidad y trazas

### Capa de Seguridad
- **Input Validator**: Detección de inyección, validación
- **Output Sanitizer**: Enmascaramiento de datos sensibles
- **Transaction Validator**: Reglas de negocio

### Capa de Infraestructura
- **Docker + Docker Compose**: Containerización
- **Kubernetes**: Manifiestos para producción (EKS-ready)
- **CI/CD**: GitHub Actions (preparado)
