# src/config/settings.py

# --- XMPP Config ---
PLANNER_JID = "planner@localhost"
PLANNER_PWD = "planner"
CONTROLLER_JID = "controller@localhost"
CONTROLLER_PWD = "controller"

# --- LLM Config ---
OLLAMA_MODEL = "llama3.2"
OLLAMA_BASE_URL = "http://localhost:11434/v1"
LLM_TEMPERATURE = 0.0

# --- Hardware / TCA Config ---
DISTANCIA_CRITICA_CM = 15
DISTANCIA_SEGURA_CM = 40
PERIODO_MONITOR_SEGURIDAD = 1.0  # Segundos