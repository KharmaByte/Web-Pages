"""
Agente de IA para "Studio Navaja" (barbería de ejemplo)
=======================================================

Qué hace:
  - Responde preguntas con la información REAL del negocio (RAG simple).
  - Revisa horas disponibles y reserva horas usando HERRAMIENTAS (tool calling).
  - Decide solo qué herramienta usar y en qué orden: eso lo convierte en un AGENTE.

Cómo usarlo:
  1. pip install anthropic
  2. Crea tu API key en la Claude Console y guárdala como variable de entorno:
       Windows (PowerShell):  $env:ANTHROPIC_API_KEY="tu-clave"
       Mac / Linux:           export ANTHROPIC_API_KEY="tu-clave"
  3. python agente_barberia.py
"""

import json
import anthropic

MODELO = "claude-haiku-5-5"  # modelo rápido y barato, ideal para chatbots

# ---------------------------------------------------------------------------
# PARTE 1: LA INFORMACIÓN DEL NEGOCIO (la "base de conocimiento" del RAG)
# ---------------------------------------------------------------------------
# En un proyecto real esto vendría de un archivo, una planilla o una base de
# datos. Cada elemento es un "trozo" (chunk) de información.

BASE_DE_CONOCIMIENTO = [
    "Precios: corte clásico $9.000, corte + barba $14.000, perfilado de barba $7.000, "
    "corte niño (hasta 12 años) $7.000, corte dama $15.000, color o visos desde $25.000.",
    "Horario: lunes a viernes de 10:00 a 20:00, sábado de 10:00 a 18:00, domingo cerrado.",
    "Dirección: Av. Ejemplo 1234, Providencia. A dos cuadras del metro.",
    "Medios de pago: efectivo, débito, crédito y transferencia.",
    "Todos los servicios incluyen lavado y asesoría de estilo. Cada cita dura 1 hora.",
    "Estacionamiento: no tenemos estacionamiento propio, pero hay estacionamiento pagado en la esquina.",
]


def buscar_informacion(pregunta: str) -> str:
    """RAG básico: busca los trozos que comparten más palabras con la pregunta.

    Los sistemas RAG profesionales usan "embeddings" (vectores que representan
    el significado del texto). Aquí usamos coincidencia de palabras para que
    se entienda la idea sin instalar nada más.
    """
    palabras = {p.strip("¿?.,!¡").lower() for p in pregunta.split() if len(p) > 3}
    puntajes = []
    for trozo in BASE_DE_CONOCIMIENTO:
        texto = trozo.lower()
        puntaje = sum(1 for p in palabras if p in texto)
        puntajes.append((puntaje, trozo))
    puntajes.sort(reverse=True)
    mejores = [trozo for puntaje, trozo in puntajes[:2] if puntaje > 0]
    return "\n".join(mejores) if mejores else "No encontré esa información en los datos del negocio."


# ---------------------------------------------------------------------------
# PARTE 2: LAS HERRAMIENTAS (funciones que el agente puede ejecutar)
# ---------------------------------------------------------------------------
# En un proyecto real estas funciones hablarían con Google Calendar, una base
# de datos o una API de reservas. Aquí la agenda vive en memoria.

AGENDA = {
    # fecha -> horas ya ocupadas
    "2026-12-12": ["10:00", "11:00", "15:00"],
    "2026-12-13": ["12:00"],
}
HORAS_DEL_DIA = [f"{h}:00" for h in range(10, 20)]  # de 10:00 a 19:00


def ver_horas_disponibles(fecha: str) -> str:
    ocupadas = AGENDA.get(fecha, [])
    libres = [h for h in HORAS_DEL_DIA if h not in ocupadas]
    return json.dumps({"fecha": fecha, "horas_libres": libres})


def reservar_hora(fecha: str, hora: str, nombre: str, servicio: str) -> str:
    ocupadas = AGENDA.setdefault(fecha, [])
    if hora in ocupadas:
        return json.dumps({"ok": False, "error": f"La hora {hora} del {fecha} ya está ocupada."})
    ocupadas.append(hora)
    return json.dumps({"ok": True, "mensaje": f"Reserva confirmada: {nombre}, {servicio}, {fecha} a las {hora}."})


# Esta es la "ficha técnica" de cada herramienta que le mostramos a la IA.
# La IA lee el nombre, la descripción y los parámetros para decidir cuándo usarla.
HERRAMIENTAS = [
    {
        "name": "buscar_informacion",
        "description": "Busca información del negocio: precios, horario, dirección, medios de pago, "
                       "estacionamiento. Úsala SIEMPRE antes de responder preguntas sobre el negocio.",
        "input_schema": {
            "type": "object",
            "properties": {"pregunta": {"type": "string", "description": "Lo que el cliente quiere saber"}},
            "required": ["pregunta"],
        },
    },
    {
        "name": "ver_horas_disponibles",
        "description": "Muestra las horas libres de un día. La fecha va en formato AAAA-MM-DD.",
        "input_schema": {
            "type": "object",
            "properties": {"fecha": {"type": "string", "description": "Fecha en formato AAAA-MM-DD"}},
            "required": ["fecha"],
        },
    },
    {
        "name": "reservar_hora",
        "description": "Reserva una hora. Solo úsala cuando el cliente haya confirmado fecha, hora, "
                       "nombre y servicio.",
        "input_schema": {
            "type": "object",
            "properties": {
                "fecha": {"type": "string", "description": "AAAA-MM-DD"},
                "hora": {"type": "string", "description": "HH:MM, por ejemplo 16:00"},
                "nombre": {"type": "string"},
                "servicio": {"type": "string"},
            },
            "required": ["fecha", "hora", "nombre", "servicio"],
        },
    },
]

# Une el nombre de cada herramienta con la función de Python que la ejecuta.
FUNCIONES = {
    "buscar_informacion": buscar_informacion,
    "ver_horas_disponibles": ver_horas_disponibles,
    "reservar_hora": reservar_hora,
}

INSTRUCCIONES = (
    "Eres el asistente de la barbería Studio Navaja. Respondes en español chileno, "
    "de forma breve y amable. Nunca inventes precios ni horarios: búscalos con la "
    "herramienta buscar_informacion. Para reservar, primero revisa las horas libres "
    "y pide los datos que falten. La fecha de hoy es 2026-12-10."
)


# ---------------------------------------------------------------------------
# PARTE 3: EL CICLO DEL AGENTE (el corazón de todo)
# ---------------------------------------------------------------------------
# 1. Le mandamos la conversación + las herramientas a la IA.
# 2. Si la IA pide usar una herramienta, la ejecutamos y le devolvemos el resultado.
# 3. Repetimos hasta que la IA responda con texto normal.

def ejecutar_agente(cliente, historial):
    while True:
        respuesta = cliente.messages.create(
            model=MODELO,
            max_tokens=1024,
            system=INSTRUCCIONES,
            tools=HERRAMIENTAS,
            messages=historial,
        )
        # Guardamos lo que dijo la IA en el historial
        historial.append({"role": "assistant", "content": respuesta.content})

        if respuesta.stop_reason != "tool_use":
            # La IA terminó: juntamos su texto y lo devolvemos
            return "".join(b.text for b in respuesta.content if b.type == "text")

        # La IA pidió una o más herramientas: las ejecutamos
        resultados = []
        for bloque in respuesta.content:
            if bloque.type == "tool_use":
                print(f"   [herramienta] {bloque.name}({bloque.input})")
                funcion = FUNCIONES[bloque.name]
                resultado = funcion(**bloque.input)
                resultados.append({
                    "type": "tool_result",
                    "tool_use_id": bloque.id,
                    "content": resultado,
                })
        # Le devolvemos los resultados a la IA para que siga pensando
        historial.append({"role": "user", "content": resultados})


# ---------------------------------------------------------------------------
# PARTE 4: EL CHAT EN LA TERMINAL
# ---------------------------------------------------------------------------

def main():
    cliente = anthropic.Anthropic()  # lee la clave desde ANTHROPIC_API_KEY
    historial = []
    print("Asistente de Studio Navaja (escribe 'salir' para terminar)\n")
    while True:
        texto = input("Tú: ").strip()
        if texto.lower() in {"salir", "exit"}:
            break
        if not texto:
            continue
        historial.append({"role": "user", "content": texto})
        print("Asistente:", ejecutar_agente(cliente, historial), "\n")


if __name__ == "__main__":
    main()
