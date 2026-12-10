# Agente de reservas con IA: Studio Navaja

Agente de IA para una barbería que responde preguntas con la información real del negocio y agenda horas por sí solo.

## Qué demuestra

- **Tool calling (llamada a funciones):** el agente decide cuándo revisar horas disponibles y cuándo reservar.
- **RAG básico:** antes de responder, busca precios, horario y dirección en la base de conocimiento del negocio, para no inventar datos.
- **Ciclo de agente:** la IA pide una herramienta, el programa la ejecuta y le devuelve el resultado, hasta que la tarea queda resuelta.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="tu-clave"   # Windows PowerShell: $env:ANTHROPIC_API_KEY="tu-clave"
python agente_barberia.py
```

Ejemplo: *"¿Cuánto sale corte + barba? Quiero hora el sábado en la tarde, soy Cristian."*

## Próximos pasos

- Herramienta para cancelar horas.
- Agenda guardada en un archivo o en Google Calendar.
- Chat integrado en la página web de la barbería.

Hecho por Cristian R.
