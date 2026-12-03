# Kode Dot // Telemetry & Control Station OS (800x480)

Sistema operativo base estilo aviónica / Kode Dot para pantalla táctil de **800x480 px** (sin barras de desplazamiento), construido con **FastAPI + WebSockets** y frontend puro (**HTML/CSS/JS**).

## Ejecución

```powershell
uv run uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Abrir en el navegador: `http://localhost:8000`

## Controles del Simulador de Hardware (Teclado)

| Tecla | Hardware Simulado | Acción |
| :--- | :--- | :--- |
| `←` / `→` | Encoder rotativo (`-1` / `+1`) | Mueve el foco entre los 4 slots del Launcher |
| `Enter` | Clic del Encoder | Abre el slot seleccionado |
| `1`, `2`, `3`, `4` | Softkeys físicos inferiores | Ejecutan las acciones de la barra inferior |
| `Escape` | Botón dedicado `HOME` | Vuelve siempre al Launcher |
| `Q` | Switch físico `SW1` (cubierta de seguridad) | Alterna ON/OFF en la barra superior |
| `W` | Switch físico `SW2` (estándar) | Alterna ON/OFF en la barra superior |

## Arquitectura Modular

- `backend/apps/base.py`: Define `AppManifest`, `SoftkeyConfig` y `AppRegistry`.
- `backend/apps/slots.py`: Registra los 4 slots iniciales (`SYSTEM / DEMO` + 3 `[ EMPTY SLOT ]`).
- `frontend/js/app_registry.js`: Registro de vistas frontend por `app.id` con fallback automático (`Módulo no instalado / Listo para montar`).
