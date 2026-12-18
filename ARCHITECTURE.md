# Architecture

```mermaid
flowchart LR
    A[Simulated telemetry + frame descriptions] --> B[Ingestion API]
    B --> C[Frame Analyzer]
    C --> D[Object and activity extraction]
    C --> E[Rule engine]
    D --> F[(SQLite frame index)]
    D --> G[Event log]
    E --> H[Alert queue]
    F --> I[Time/object query API]
    G --> J[Dashboard]
    H --> J
    F --> K[Context summary]
    K --> L[Follow-up question agent]
```

## Components
- **Ingestion:** Flask REST endpoint accepts frame plus telemetry payloads.
- **Analyzer:** Extracts object labels, vehicle attributes, activity labels, and location context.
- **Rule engine:** Loitering requires repeated person observations at one location; night activity covers 22:00–06:00; low-altitude/person proximity requires altitude below 15 m.
- **Storage:** SQLite stores frames and normalized event/alert records.
- **Query layer:** SQL filter supports timestamp ranges and object/text search.
- **Presentation:** Responsive dashboard, indexed table, event timeline, alert queue, summary, and follow-up chat.

## Scaling
The prototype is intentionally simple; production would replace SQLite with a time-series/object metadata store, use a stream bus and worker pool, and use a vision model or detector for frames. The current interface boundary is API-shaped so frame/video adapters can replace deterministic text analysis without redesigning storage or dashboard contracts.
