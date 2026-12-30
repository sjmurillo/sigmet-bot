import os
import json
import urllib.request
import urllib.parse

TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

FIR_ARGENTINA = ("SAEF", "SACF", "SAMF", "SARR", "SAVF")
STATE_FILE = "enviados.json"

AWC_HOST = "https://aviationweather.gov"
API_URL = AWC_HOST + "/api/data/isigmet?format=json"
TG_HOST = "https://" + "api.telegram.org"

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
    with urllib.request.urlopen(req) as resp:
        print("Respuesta Telegram:", resp.status)

def main():
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "SIGMET-Argentina-Monitor/1.0"}
    )
    with urllib.request.urlopen(req) as response:
        if response.status == 204:
            print("HTTP 204: No hay SIGMETs activos.")
            return
        contenido = response.read().decode("utf-8").strip()

    if not contenido:
        print("Respuesta vacía.")
        return

    sigmets = json.loads(contenido)
    print(f"Total SIGMETs globales recibidos: {len(sigmets)}")

    enviados = cargar_enviados()
    nuevos_enviados = set(enviados)
    hubo_cambios = False
    encontrados_ar = 0

    for s in sigmets:
        texto_completo = json.dumps(s).upper()
        fir_detectada = next((fir for fir in FIR_ARGENTINA if fir in texto_completo), None)

        if fir_detectada:
            encontrados_ar += 1
            raw_text = s.get("rawSigmet") or s.get("rawText") or str(s)
            uid = f"{fir_detectada}_{s.get('validTimeFrom', '')}_{raw_text[:35]}"

            if uid not in enviados:
                print(f"Enviando nuevo SIGMET de {fir_detectada}...")
                mensaje = f"🚨 <b>NUEVO SIGMET ARGENTINA ({fir_detectada})</b>\n\n<code>{raw_text}</code>"
                enviar_telegram(mensaje)
                nuevos_enviados.add(uid)
                hubo_cambios = True
            else:
                print(f"SIGMET ya enviado previamente: {uid}")

    print(f"Total SIGMETs de Argentina detectados: {encontrados_ar}")

    if hubo_cambios:
        guardar_enviados(nuevos_enviados)

if __name__ == "__main__":
    main()
