import os
import json
import time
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
    
    for intento in range(3):
        try:
            req = urllib.request.Request(url, data=data)
            with urllib.request.urlopen(req, timeout=15) as resp:
                print("Enviado OK, status:", resp.status)
                return True
        except Exception as e:
            print(f"Intento {intento + 1} fallido: {e}")
            time.sleep(3)
    return False

def main():
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "SIGMET-Argentina-Monitor/1.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        if response.status == 204:
            print("HTTP 204: No hay SIGMETs activos.")
            return
        contenido = response.read().decode("utf-8").strip()

    if not contenido:
        print("Respuesta vacía.")
        return

    sigmets = json.loads(contenido)
    enviados = cargar_enviados()

    for s in sigmets:
        texto_completo = json.dumps(s).upper()
        fir_detectada = next((fir for fir in FIR_ARGENTINA if fir in texto_completo), None)

        if fir_detectada:
            raw_text = s.get("rawSigmet") or s.get("rawText") or str(s)
            uid = f"{fir_detectada}_{s.get('validTimeFrom', '')}_{raw_text[:35]}"

            if uid not in enviados:
                print(f"Enviando SIGMET de {fir_detectada}...")
                mensaje = f"🚨 <b>NUEVO SIGMET ARGENTINA ({fir_detectada})</b>\n\n<code>{raw_text}</code>"
                
                if enviar_telegram(mensaje):
                    enviados.add(uid)
                    guardar_enviados(enviados)
                    time.sleep(1)

if __name__ == "__main__":
    main()
