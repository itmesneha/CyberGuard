flowchart LR
  S[Data Streamer<br/>CICIDS2017 replay] -->|windowed events| CG[CyberGuard<br/>LangGraph Agent + State Manager]
  CG -->|action| DT[Digital Twin Simulator<br/>host state + effects]
  DT -->|mutated future traffic| S

  CG -->|CSV window snapshot| DC[DriftCatcher API<br/>(FastAPI :8000)]
  DC -->|trust + drift + decision| CG

  DC --> ML[MLflow Tracking<br/>(:5001)]
  DC --> DVC[DVC Baseline Versioning]

  UI1[CyberGuard UI<br/>Streamlit :8501] --- CG
  UI2[DriftCatcher UI<br/>Streamlit :8501] --- DC

  ┌──────────────────────┐
│   Background Plane   │
│  (Runner Thread)     │
│                      │
│  stream → graph → DT │
└─────────▲────────────┘
          │
          │ shared state
          │
┌─────────┴────────────┐
│   UI Plane           │
│  (Streamlit)         │
│                      │
│  read-only render    │
└──────────────────────┘

