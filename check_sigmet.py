import os
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone

TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

FIR_ARGENTINA = ("SAEF", "SACF", "SAMF", "SARR", "SAVF")
STATE_FILE = "enviados.json"

AWC_HOST = "https://aviationweather.gov"
API_URL = AWC_HOST + "/api/data/isigmet?format=json"
TG_HOST = "https://" + "api.telegram.org"

# Mapeo de códigos a nombres legibles como en GFA
NOMBRES_FENOMENO = {
    "MTW": "Mountain Wave Turb",
    "TURB": "Turbulence",
    "ICE": "Icing",
    "TS": "Thunderstorm",
    "CONV": "Convective",
    "VA": "Volcanic Ash",
    "TC": "Tropical Cyclone",
    "DS": "Duststorm",
    "SS": "Sandstorm",
    "RDOACT": "Radioactive Cloud"
}

NOMBRES_FIR = {
    "SAEF": "EZEIZA",
    "SACF": "CORDOBA",
    "SAMF": "MENDOZA",
    "SARR": "RESISTENCIA",
    "SAVF": "COMODORO RIVADAVIA"
}

DIRECCIONES = {
    "N": "North", "NNE": "NNE", "NE": "Northeast", "ENE": "ENE",
    "E": "East", "ESE": "ESE", "SE": "Southeast", "SSE": "SSE",
    "S": "South", "SSW": "SSW", "SW": "Southwest", "WSW": "WSW",
    "W": "West", "WNW": "WNW", "NW": "Northwest", "NNW": "NNW"
}

def cargar_enviados():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def guardar_enviados(enviados):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(enviados), f, indent=2)

def formatear_fecha(valor):
    if not valor:
        return "N/A"
    try:
        # Si viene en timestamp Unix (segundos)
        if isinstance(valor, (int, float)):
            dt = datetime.fromtimestamp(valor, tz=timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%MZ")
        # Si viene en formato ISO (ej: 2026-12-30T14:07:00.000Z)
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%MZ")
    except Exception:
        return str(valor)

def formatear_altitud(valor):
    if valor is None or valor == "":
        return "N/A"
    try:
        pies = int(float(valor))
        return f"{pies:,} ft"
    except Exception:
        return str(valor)

def armar_mensaje(s, fir_id):
    raw_text = s.get("rawSigmet") or s.get("rawText") or ""
    hazard = str(s.get("hazard") or "").upper()
    qualifier = str(s.get("qualifier") or "").upper()

    # Título legible
    titulo = NOMBRES_FENOMENO.get(hazard, hazard or "SIGMET")

    # FIR
    fir_nombre = s.get("firName") or f"{fir_id} {NOMBRES_FIR.get(fir_id, '')}".strip()
    if fir_id and fir_id not in fir_nombre:
        fir_linea = f"{fir_id} - {fir_nombre}"
    else:
        fir_linea = fir_nombre.replace(f"{fir_id} ", f"{fir_id} - ", 1)

    # Hazard
    hazard_linea = f"{hazard} - {qualifier}".strip(" -") if (hazard or qualifier) else "N/A"

    # Fechas
    begins = formatear_fecha(s.get("validTimeFrom"))
    ends = formatear_fecha(s.get("validTimeTo"))

    # Top / Base
    top = formatear_altitud(s.get("top"))
    base = formatear_altitud(s.get("base"))
    altitud_linea = f"<b>Top:</b> {top}" if base == "N/A" else f"<b>Base / Top:</b> {base} / {top}"

    # Movement
    dir_raw = str(s.get("dir") or "").upper()
    spd = s.get("spd")
    if dir_raw in ("STNR", "STATIONARY") or spd == 0:
        movimiento = "stationary"
    elif dir_raw or spd:
        dir_texto = DIRECCIONES.get(dir_raw, dir_raw)
        movimiento = f"{dir_texto} {spd} kt".strip() if spd else dir_texto
    else:
        movimiento = "stationary" if "STNR" in raw_text else "N/A"

    # Change
    cambio = str(s.get("chng") or "").upper()
    if not cambio:
        for c in ("NC", "INTSF", "WKN"):
            if f" {c}" in raw_text or f"{c}=" in raw_text:
                cambio = c
                break
    cambio = cambio or "N/A"

    mensaje = (
        f"🚨 <b>SIGMET: {titulo}</b>\n\n"
        f"<b>FIR:</b> {fir_linea}\n"
        f"<b>Hazard:</b> {hazard_linea}\n"
        f"<b>Begins:</b> {begins}\n"
        f"<b>Ends:</b> {ends}\n"
        f"{altitud_linea}\n"
        f"<b>Movement:</b> {movimiento}\n"
        f"<b>Change:</b> {cambio}\n\n"
        f"<code>{raw_text}</code>"
    )
    return mensaje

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
                mensaje = armar_mensaje(s, fir_detectada)

                if enviar_telegram(mensaje):
                    enviados.add(uid)
                    guardar_enviados(enviados)
                    time.sleep(1)

if __name__ == "__main__":
    main()
