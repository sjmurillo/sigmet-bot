import os
import json
import urllib.request
import urllib.parse

# Configuración desde GitHub Secrets
TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Las 5 FIR de Argentina
FIR_ARGENTINA = ("SAEF", "SACF", "SAMF", "SARR", "SAVF")
STATE_FILE = "enviados.json"

# Construcción segura de endpoints para evitar recortes
AWC_HOST = "https://aviationweather.gov"
API_URL = AWC_HOST + "/api/data/isigmet?format=json"
TG_HOST = "https://telegram.org"

def cargar_enviados():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def guardar_enviados(enviados):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(enviados), f, indent=2)

def enviar_telegram(texto):
    url = f"{TG_HOST}/bot{TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": texto,
        "parse_mode": "HTML"
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data)
    urllib.request.urlopen(req)

def main():
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "SIGMET-Argentina-Monitor/1.0"}
    )
    with urllib.request.urlopen(req) as response:
        if response.status == 204:
            print("No hay SIGMETs activos en este momento.")
            return
        contenido = response.read().decode("utf-8").strip()

    if not contenido:
        print("Respuesta vacía de la API.")
        return

    sigmets = json.loads(contenido)
    enviados = cargar_enviados()
    nuevos_enviados = set(enviados)
    hubo_cambios = False

    for s in sigmets:
        raw_text = s.get("rawSigmet", "")
        fir_id = s.get("firId", "")
        
        # Verifica si pertenece a alguna FIR de Argentina
        es_argentina = (fir_id in FIR_ARGENTINA) or any(
            f" {fir} " in f" {raw_text} " for fir in FIR_ARGENTINA
        )
        
        if es_argentina:
            uid = f"{s.get('icaoId')}_{s.get('validTimeFrom')}_{raw_text[:30]}"
            
            if uid not in enviados:
                mensaje = f"🚨 <b>NUEVO SIGMET ARGENTINA ({fir_id})</b>\n\n<code>{raw_text}</code>"
                enviar_telegram(mensaje)
                nuevos_enviados.add(uid)
                hubo_cambios = True

    if hubo_cambios:
        guardar_enviados(nuevos_enviados)

if __name__ == "__main__":
    main()
