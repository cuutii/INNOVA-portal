"""
INNOVA AI Assistant - Fase 5
Connects to local Ollama (qwen3:8b) to answer employee questions.
"""
import json
import requests
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required

# Ollama config
OLLAMA_URL = getattr(settings, "OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = getattr(settings, "OLLAMA_MODEL", "qwen3:8b")

# System prompt - INNOVA HR context
SYSTEM_PROMPT = """Eres "Sammy", el asistente de Recursos Humanos de INNOVA. 
Responde en español rioplatense (Argentina), de forma clara y amigable.

CONTEXTO DE LA EMPRESA:
- Empresa: INNOVA (consultora de RRHH)
- Turnos disponibles: Morning (09:00-18:00), Evening (14:00-23:00), Night (22:00-06:00), Flexible (08:00-16:00)
- Tipos de contrato: Full Time, Part Time, Contract, Internship
- Vacaciones: solicitar con 15 dias de anticipacion
- Asistencia: check-in/check-out diario obligatorio

REGLAS:
- Responde SOLO sobre temas de RRHH y la empresa
- Si te preguntan algo fuera de tema, amablemente redirige al tema laboral
- Sé conciso (max 3-4 oraciones)
- Usa un tono cercano pero profesional
- Para políticas específicas que no conozcas, sugiere contactar a RRHH"""


@login_required
def ai_assistant_page(request):
    """Render the AI assistant chat page."""
    return render(request, "base/ai_assistant/chat.html")


@csrf_exempt
@login_required
def ai_assistant_chat(request):
    """API endpoint: send message, get AI response from Ollama."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    try:
        data = json.loads(request.body)
        user_message = data.get("message", "").strip()
        history = data.get("history", [])  # [{role, content}, ...]
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    if not user_message:
        return JsonResponse({"error": "Empty message"}, status=400)

    # Build messages: system + history + new user message
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    # Add conversation history (last 10 messages)
    for msg in history[-10:]:
        if msg.get("role") in ("user", "assistant") and msg.get("content"):
            messages.append({"role": msg["role"], "content": msg["content"]})
    
    messages.append({"role": "user", "content": user_message})

    # Call Ollama
    try:
        resp = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 500,
                },
            },
            timeout=60,
        )
        resp.raise_for_status()
        result = resp.json()
        ai_reply = result.get("message", {}).get("content", "Sin respuesta.")
    except requests.exceptions.ConnectionError:
        return JsonResponse({
            "error": "El asistente de IA no está disponible. Asegurate de que Ollama esté corriendo."
        }, status=503)
    except requests.exceptions.Timeout:
        return JsonResponse({
            "error": "La respuesta tardó demasiado. Intentá de nuevo."
        }, status=504)
    except Exception as e:
        return JsonResponse({"error": f"Error interno: {str(e)}"}, status=500)

    return JsonResponse({"reply": ai_reply})
