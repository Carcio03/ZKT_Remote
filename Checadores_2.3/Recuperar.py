import json
import requests
import datetime
import time
from zk import ZK, const
from pytz import timezone
import sys
import os

# ============================
# ARCHIVOS DE CONFIGURACIÓN
# ============================
CONFIG_LOCAL = "config.json"
CONFIG_UPDATE = "config_update.json"

# ============================
# CARGAR CONFIGURACIONES
# ============================
def cargar_config():
    """Carga ambas configuraciones (local y actualizable)."""
    try:
        with open(CONFIG_LOCAL, "r", encoding="utf-8") as f:
            cfg_local = json.load(f)
        with open(CONFIG_UPDATE, "r", encoding="utf-8") as f:
            cfg_update = json.load(f)

        # Combinar configuraciones (prioridad a config_update)
        config = {**cfg_local, **cfg_update}

        required_keys = [
            "id_checador",
            "ip_checador",
            "server_status_url",
            "server_post_url"
        ]
        for key in required_keys:
            if key not in config:
                raise KeyError(f"Falta la clave '{key}' en configuración combinada.")

        print("📘 Configuraciones cargadas correctamente.")
        return config

    except Exception as e:
        print(f"❌ Error al cargar configuraciones: {e}")
        sys.exit(1)


# ============================
# INICIALIZAR VARIABLES
# ============================
config = cargar_config()

CHECADOR_ID = config["id_checador"]
ZK_IP = config["ip_checador"]
SERVER_STATUS_URL = config["server_status_url"]
SERVER_POST_URL = config["server_post_url"]
TIMEOUT = config.get("timeout", 180)

# 📁 Carpeta de logs
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, config.get("log_file", "sincronizacion_log.txt"))

# 📁 Carpeta para envíos
ENVIOS_DIR = "envio"
os.makedirs(ENVIOS_DIR, exist_ok=True)

print(f"   ID Checador: {CHECADOR_ID}")
print(f"   IP Checador: {ZK_IP}")
print(f"   Servidor Status: {SERVER_STATUS_URL}")
print(f"   Servidor Post: {SERVER_POST_URL}")
print(f"   Log guardado en: {LOG_FILE}")
print(f"   Carpeta de envío: {ENVIOS_DIR}")

# ============================
# FUNCIONES
# ============================
def log(msg):
    timestamp = datetime.datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
    line = f"{timestamp} {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def obtener_configuracion_servidor():
    try:
        payload = {"id_checador": CHECADOR_ID}
        log(f"📤 Enviando ID del checador al servidor: {CHECADOR_ID}")

        response = requests.post(SERVER_STATUS_URL, data=payload, timeout=10)

        if response.status_code == 200:
            data = response.json()
            log(f"📥 Respuesta del servidor: {data}")

            if data.get("id_checador") == CHECADOR_ID and data.get("conexion") == "1":
                dias = int(data.get("dias", 15))
                log(f"✅ Servidor activo. Días a recuperar: {dias}")
                return dias
            else:
                log("⚠️ ID no coincide o servidor no disponible.")
        else:
            log(f"⚠️ Error al contactar al servidor: Código {response.status_code}")
    except Exception as e:
        log(f"⚠️ Error al obtener configuración del servidor: {e}")
    return None


def obtener_registros_zkteco(dias):
    zk = ZK(ZK_IP, port=4370, timeout=TIMEOUT, password=0, force_udp=False)
    tz = timezone("America/Mexico_City")
    try:
        log(f"Intentando conectar a {ZK_IP}")
        conn = zk.connect()
        conn.disable_device()
        users = conn.get_users()
        log(f"Usuarios en el dispositivo: {len(users)}")

        asistencia = conn.get_attendance()
        fecha_limite = datetime.datetime.now(tz) - datetime.timedelta(days=dias)
        registros = []

        for att in asistencia:
            ts = att.timestamp.replace(tzinfo=tz)
            if fecha_limite <= ts <= datetime.datetime.now(tz):
                registros.append({
                    "user_id": att.user_id,
                    "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "punch": att.punch,
                    "status": att.status,
                    "id_checador": CHECADOR_ID
                })

        conn.enable_device()
        conn.disconnect()
        log(f"✅ Se extrajeron {len(registros)} registros de los últimos {dias} días.")
        return registros

    except Exception as e:
        log(f"❌ Error al conectar o leer datos: {e}")
        return []


def enviar_al_servidor(registros):
    try:
        if not registros:
            log("⚠️ No hay registros para enviar.")
            return

        # 📁 Guardar copia local dentro de carpeta "envio/"
        nombre_archivo = os.path.join(ENVIOS_DIR, "ultimo_envio.json")
        respaldo = {"id_checador": CHECADOR_ID, "registros": registros}

        with open(nombre_archivo, "w", encoding="utf-8") as f:
            json.dump(respaldo, f, ensure_ascii=False, indent=2)
        log(f"💾 Copia local guardada en {nombre_archivo}")

        payload_enviar = {
            "id_checador": CHECADOR_ID,
            "registros": json.dumps(registros, ensure_ascii=False)
        }

        response = requests.post(SERVER_POST_URL, data=payload_enviar, timeout=30)

        if response.status_code == 200:
            log("✅ Registros enviados correctamente al servidor.")
            log("Respuesta del servidor: " + response.text)
        else:
            log(f"⚠️ Error al enviar: Código {response.status_code}")
            log("Respuesta del servidor: " + response.text)

    except Exception as e:
        log(f"❌ Error al enviar los registros: {e}")


def sincronizar():
    log("🚀 Iniciando sincronización...")
    dias = obtener_configuracion_servidor()
    if dias is not None:
        registros = obtener_registros_zkteco(dias)
        enviar_al_servidor(registros)
    else:
        log("❌ No se pudo obtener configuración del servidor. Abortando.")
    log("✅ Sincronización completada.\n")


# ============================
# EJECUCIÓN PRINCIPAL
# ============================
MODO_BUCLE = False
INTERVALO_MINUTOS = 3

if __name__ == "__main__":
    try:
        while True:
            log("🚀 Iniciando ciclo de sincronización...")
            sincronizar()
            if not MODO_BUCLE:
                log("🟢 Ejecución única completada (MODO_BUCLE=False).")
                break
            log(f"⏳ Esperando {INTERVALO_MINUTOS} minutos antes del siguiente ciclo...")
            time.sleep(INTERVALO_MINUTOS * 60)
    except KeyboardInterrupt:
        log("🛑 Sincronización detenida manualmente por el usuario.")
    except Exception as e:
        log(f"❌ Error en el bucle principal: {e}")