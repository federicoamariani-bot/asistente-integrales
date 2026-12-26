"""Conversación con Gemini: arma el pedido, usa el verificador y devuelve solo el mensaje final."""
from pathlib import Path

from google import genai
from google.genai import errors, types

from verificador import verificar

INSTRUCCIONES = Path(__file__).with_name("instrucciones.txt").read_text(encoding="utf-8") + """

FORMATO Y HERRAMIENTA DE ESTA PÁGINA
- Escribí toda fórmula en LaTeX entre signos $, por ejemplo $\\int x^2\\,dx$. Usá \\operatorname{sen} para el seno.
- Cuando el estudiante muestre un resultado final, usá la función verificar_resultado antes de opinar. Si hay una foto, primero esperá que confirme la transcripción.
- Escribí un solo signo de pregunta por mensaje. Si tenés dos preguntas, elegí la más útil.
- Confiá en lo que devuelva la función. No la menciones ni copies sus datos. Si no pudo leer o comprobar la expresión, reescribila una vez; si sigue fallando, revisá vos y avisá que conviene derivar para confirmar.
"""

REGLA_FOTO = """

EL ÚLTIMO MENSAJE TRAE UNA FOTO
Respondé únicamente con la transcripción de lo que se ve y una pregunta para confirmarla: "¿Es esta la integral?" o, si hay una resolución, "¿Lo leí bien?". No digas si está bien o mal, no des pistas y no pidas derivar.
"""

HERRAMIENTA = types.Tool(function_declarations=[types.FunctionDeclaration(
    name="verificar_resultado",
    description="Deriva el resultado que escribió el estudiante e informa si coincide con el integrando.",
    parameters_json_schema={
        "type": "object",
        "properties": {
            "integrando": {"type": "string", "description": "Solo la función a integrar, sin el signo integral ni dx. Ejemplo: x^2*cos(x)"},
            "resultado": {"type": "string", "description": "El resultado tal como lo escribió el estudiante, sin corregirlo. Ejemplo: -cos(3*x)+k"},
        },
        "required": ["integrando", "resultado"],
    },
)])


def crear_cliente(clave):
    return genai.Client(api_key=clave, http_options=types.HttpOptions(timeout=25_000))


def mensaje_usuario(texto, foto=None):
    partes = []
    if foto:
        partes.append(types.Part.from_bytes(data=foto, mime_type="image/jpeg"))
    partes.append(types.Part.from_text(text=texto or "Te mando la foto de una integral."))
    return types.Content(role="user", parts=partes)


def responder(cliente, modelo, razonamiento, historial):
    """Entrega el texto de a poco y agrega al historial lo que respondió el modelo."""
    con_foto = any(p.inline_data for p in historial[-1].parts)
    config = types.GenerateContentConfig(
        system_instruction=INSTRUCCIONES + (REGLA_FOTO if con_foto else ""),
        tools=None if con_foto else [HERRAMIENTA],  # sin verificador hasta que confirme la foto
        thinking_config=types.ThinkingConfig(thinking_level=razonamiento, include_thoughts=False),
        max_output_tokens=4000,
    )
    for _ in range(4):
        partes = []
        for trozo in cliente.models.generate_content_stream(model=modelo, contents=historial, config=config):
            contenido = trozo.candidates[0].content if trozo.candidates else None
            for parte in (contenido.parts if contenido and contenido.parts else []):
                partes.append(parte)
                if parte.text and not parte.thought:  # el razonamiento nunca se muestra
                    yield parte.text
        if not partes:
            return
        historial.append(types.Content(role="model", parts=partes))
        llamadas = [p.function_call for p in partes if p.function_call]
        if not llamadas:
            return
        historial.append(types.Content(role="user", parts=[
            types.Part(function_response=types.FunctionResponse(
                id=c.id, name=c.name,
                response=verificar(str((c.args or {}).get("integrando", "")), str((c.args or {}).get("resultado", "")))
                if c.name == "verificar_resultado" else {"estado": "función desconocida"}))
            for c in llamadas]))


def responder_con_respaldo(cliente, modelos, razonamiento, historial, usado=None):
    """Prueba los modelos en orden: pasa al siguiente si uno está saturado o llegó a su límite."""
    for i, modelo in enumerate(modelos):
        copia, escribio = list(historial), False
        try:
            for trozo in responder(cliente, modelo, razonamiento, copia):
                escribio = True
                yield trozo
        except Exception as error:
            tardo = "Timeout" in type(error).__name__
            saturado = isinstance(error, errors.APIError) and error.code in (404, 429, 500, 503, 504)
            if escribio or i == len(modelos) - 1 or not (tardo or saturado):
                raise
            continue
        historial[:] = copia
        if usado is not None:
            usado.append(modelo)
        return
