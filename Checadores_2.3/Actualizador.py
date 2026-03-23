import os
import json
import requests
import datetime
import shutil
import base64

# ==============================
# CONFIGURACIÓN
# ==============================
CONFIG_MAIN = "config.json"
CONFIG_UPDATE = "config_update.json"
LOG_DIR = "logs"
BACKUP_DIR = "respaldo_actualizaciones"

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

# ==============================
# FUNCIONES AUXILIARES
# ==============================

def log(msg):
    """Guarda mensaje en consola y log diario."""
    fecha = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    texto = f"[{fecha}] {msg}"
    print(texto)
    log_file = os.path.join(LOG_DIR, f"actualizador_{datetime.date.today()}.txt")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(texto + "\n")


def leer_json(ruta):
    """Carga un archivo JSON."""
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        log(f"❌ Error al leer {ruta}: {e}")
        return None


def guardar_json(ruta, data):
    """Guarda un archivo JSON."""
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        log(f"💾 {ruta} actualizado correctamente.")
    except Exception as e:
        log(f"❌ Error al guardar {ruta}: {e}")


def respaldar_archivo(ruta):
    """Crea una copia de respaldo con fecha/hora."""
    if os.path.exists(ruta):
        nombre = os.path.basename(ruta)
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
        respaldo = os.path.join(BACKUP_DIR, f"{nombre}_backup_{timestamp}")
        shutil.copy(ruta, respaldo)
        log(f"💾 Respaldo creado: {respaldo}")

# ==============================
# LÓGICA DE ACTUALIZACIÓN
# ==============================

def verificar_actualizacion():
    cfg_main = leer_json(CONFIG_MAIN)
    cfg_upd = leer_json(CONFIG_UPDATE)
    if not cfg_main or not cfg_upd:
        return

    id_checador = cfg_main.get("id_checador", "SIN_ID")
    version_cnf = cfg_upd.get("version_config", "0.0")
    version_py = cfg_upd.get("version_py", "0.0")
    update_url = cfg_upd.get("server_update_url")

    if not update_url:
        log("⚠️ No se encontró 'server_update_url' en config_update.json.")
        return

    log(f"🔍 Consultando actualizaciones desde {update_url}...")
    try:
        # Enviar versiones actuales
        response = requests.post(update_url, data={
            "id_checador": id_checador,
            "v_cnf": version_cnf,
            "v_py": version_py
        }, timeout=30)

        if response.status_code != 200:
            log(f"⚠️ Error al contactar servidor (HTTP {response.status_code})")
            return

        data = response.json()
        log(f"📥 Respuesta del servidor: {data}")

        actualizar = False

        # ====== Verificar CONFIG_UPDATE ======
        if "v_cnf" in data and data["v_cnf"] != version_cnf:
            nuevo_config = data.get("cnf_val", "")
            if nuevo_config:
                try:
                    # Decodificar Base64 si aplica
                    try:
                        nuevo_config = base64.b64decode(nuevo_config).decode("utf-8")
                    except Exception:
                        pass

                    json.loads(nuevo_config)  # Validar formato JSON
                    respaldar_archivo(CONFIG_UPDATE)

                    with open(CONFIG_UPDATE, "w", encoding="utf-8") as f:
                        f.write(nuevo_config)

                    # Actualizar versión en el archivo
                    cfg_upd = json.loads(nuevo_config)
                    cfg_upd["version_config"] = data["v_cnf"]
                    guardar_json(CONFIG_UPDATE, cfg_upd)

                    log(f"⚙️ Config_update.json actualizado a versión {data['v_cnf']}")
                    actualizar = True
                except Exception as e:
                    log(f"❌ Error al actualizar config_update.json: {e}")

        # ====== Verificar RECUPERAR.PY ======
        if "v_py" in data and data["v_py"] != version_py:
            nuevo_py = data.get("py_val", "")
            if nuevo_py:
                respaldar_archivo("Recuperar.py")

                if nuevo_py.endswith(".txt"):
                    url_txt = f"http://186.96.132.100/checador/{nuevo_py}"
                    r = requests.get(url_txt, timeout=30)
                    if r.status_code == 200:
                        nuevo_contenido = r.text
                    else:
                        log(f"⚠️ No se pudo descargar {url_txt}")
                        return
                else:
                    try:
                        nuevo_contenido = base64.b64decode(nuevo_py).decode("utf-8")
                    except Exception:
                        nuevo_contenido = nuevo_py

                nuevo_contenido = nuevo_contenido.replace("$#", "'")

                with open("Recuperar.py", "w", encoding="utf-8") as f:
                    f.write(nuevo_contenido)

                cfg_upd["version_py"] = data["v_py"]
                guardar_json(CONFIG_UPDATE, cfg_upd)

                log(f"🧩 Recuperar.py actualizado a versión {data['v_py']}")
                actualizar = True

        if not actualizar:
            log("🟢 No hay actualizaciones disponibles.")
        else:
            log("✅ Actualización completada con éxito.")

    except Exception as e:
        log(f"❌ Error al verificar actualizaciones: {e}")


if __name__ == "__main__":
    log("============== INICIO ACTUALIZADOR ==============")
    verificar_actualizacion()
    log("=============== FIN ACTUALIZADOR ================\n")