"""pAAPi · Portada original y recuerdos cifrados."""
from pathlib import Path
import base64
import hashlib
import json
import random
import re
import threading
import time

import streamlit as st
import streamlit.components.v1 as components
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

st.set_page_config(page_title="pAAPi", page_icon="🎀", layout="centered")
ROOT = Path(__file__).resolve().parent
MEDIA = ROOT / "album"
# Los enlaces antiguos conducen a la entrada principal.
components.declare_component("paapi", path=str(MEDIA))
state = st.session_state

@st.cache_resource
def intentos():
    return threading.Lock(), []

def abrir(palabra):
    """Validar en el servidor y conservar el material abierto solo en esta sesión."""
    control, fallos = intentos()
    ahora = time.monotonic()
    with control:
        fallos[:] = [t for t in fallos if ahora-t < 60]
        if len(fallos) >= 8:
            return "Espera un minuto antes de volver a intentarlo."
        fallos.append(ahora)
    try:
        indice = (MEDIA / "memoria.bin").read_bytes()
        paquete = base64.b64decode(st.secrets["PAAPI_ACCESS"].strip(), validate=True)
        derivada = hashlib.scrypt(palabra.strip().encode(), salt=paquete[:16],
                                  n=32768, r=8, p=1, maxmem=67108864, dklen=32)
        clave = AESGCM(derivada).decrypt(paquete[16:28], paquete[28:], b"pAAPi-base-v2")
        libro = json.loads(AESGCM(clave).decrypt(indice[:12], indice[12:], b"pAAPi-azar-v1"))
    except InvalidTag:
        return "La clave no coincide. Vuelve a intentarlo."
    except (KeyError, FileNotFoundError, ValueError, OSError):
        return "No se pudo abrir el álbum. Inténtalo de nuevo en unos instantes."
    with control:
        if ahora in fallos:
            fallos.remove(ahora)
    state.version_indice = hashlib.sha256(indice).digest()
    state.acceso_actual = True
    state.clave = clave
    state.libro = libro
    state.saludo_nombre = 'señora ' + random.choice(libro['names'])
    state.pop("orden", None)
    state.pop("recuerdo", None)
    return None

def cerrar():
    for k in list(state):
        del state[k]

def mover(paso):
    state.paso = paso
    state.posicion = (state.posicion + paso) % len(state.orden)


if "libro" in state and not state.get("acceso_actual"):
    cerrar()

if not state.get("entrado"):
    logo = base64.b64encode((MEDIA / "marca.png").read_bytes()).decode()
    # El toque en cualquier punto de la portada abre el acceso familiar.
    st.html("""
<style>
        .stApp { background-color: black; }
        .portada-contenedor {
            position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            background: black; z-index: 1000; overflow: hidden;
        }
        .logo-pappi {
            position: absolute; top: 15%; width: 75%; max-width: 480px;
            z-index: 1002; animation: aparecer 2.5s ease-out;
        }
        @keyframes aparecer {
            from { opacity: 0; transform: scale(0.9); }
            to { opacity: 1; transform: scale(1); }
        }
        .video-gif { width: 100%; height: 100%; object-fit: cover; z-index: 1001; }
        .stButton > button {
            position: fixed !important; top: 0 !important; left: 0 !important;
            width: 100vw !important; height: 100vh !important;
            background: transparent !important; border: none !important;
            color: transparent !important; z-index: 99999 !important;
        }
    </style>
    <div class="portada-contenedor">
        <img src="data:image/png;base64,LOGO_LOCAL" class="logo-pappi" alt="pAAPi">
        <img src="https://i.postimg.cc/Y2R6XNTN/portada-pappi.gif" class="video-gif" alt="" referrerpolicy="no-referrer">
    </div>
    """.replace("LOGO_LOCAL", logo))
    if st.button("ENTRAR", key="entrar_total"):
        state.entrado = True
        st.rerun()
    st.stop()

st.markdown("""<style>
.stApp {background-color:white;color:#31333f}
.stApp h1,.stApp label p,.stApp summary p {color:#31333f}
.st-key-navegacion [data-testid="stHorizontalBlock"] {flex-wrap:nowrap; gap:.65rem}
.st-key-navegacion [data-testid="stColumn"] {min-width:0!important;flex:1 1 0!important}
.st-key-navegacion button {min-height:44px;transition:background-color .15s}
.st-key-navegacion button:active {background-color:#fff0f0}
</style>""", unsafe_allow_html=True)
if "libro" not in state:
    with st.form("entrada", clear_on_submit=True, border=False):
        palabra = st.text_input("Clave familiar", type="password", max_chars=80)
        if st.form_submit_button("Entrar", width="stretch"):
            aviso = abrir(palabra) if palabra.strip() else "Escribe la clave familiar."
            if aviso:
                st.error(aviso)
            else:
                st.rerun()
    st.stop()

# Si cambia el catálogo, una sesión abierta deja de ofrecer archivos retirados.
try:
    indice_actual = (MEDIA / "memoria.bin").read_bytes()
except OSError:
    st.warning("El álbum se está actualizando. Vuelve a intentarlo en unos instantes.")
    st.stop()
version = hashlib.sha256(indice_actual).digest()
if state.get("version_indice") != version:
    try:
        state.libro = json.loads(AESGCM(state.clave).decrypt(
            indice_actual[:12], indice_actual[12:], b"pAAPi-azar-v1"))
    except (InvalidTag, ValueError):
        cerrar()
        st.rerun()
    state.version_indice = version
    state.pop("orden", None)

libro = state.libro
st.title(f"❤️ ¡Hola, {state.saludo_nombre}!")

# Se baraja una sola vez por sesión. La vuelta recorre los mismos recuerdos.
if "orden" not in state:
    orden = [(item["name"], tipo) for tipo in ("photos", "videos") for item in libro[tipo]]
    random.shuffle(orden)
    state.orden = orden
    previo = state.get("recuerdo")
    state.posicion = orden.index(previo) if previo in orden else 0
    state.paso = 1

for intento in range(len(state.orden)):
    pos = (state.posicion + intento * state.paso) % len(state.orden)
    nombre, tipo = state.orden[pos]
    try:
        if not re.fullmatch(r"[a-f0-9]{16}[.]bin", nombre):
            continue
        blob = (MEDIA / nombre).read_bytes()
        raw = AESGCM(state.clave).decrypt(blob[:12], blob[12:], nombre.encode())
    except (OSError, InvalidTag, ValueError):
        continue
    state.posicion = pos
    state.recuerdo = (nombre, tipo)
    contenido = base64.b64encode(raw).decode("ascii")
    if tipo == "photos":
        st.html(f'<img alt="Recuerdo familiar" style="display:block;width:100%;height:auto" src="data:image/jpeg;base64,{contenido}">')
    else:
        st.html(f'<video controls playsinline preload="metadata" style="display:block;width:100%;height:auto" src="data:video/mp4;base64,{contenido}"></video>')
    if len(state.orden) > 1:
        with st.container(key="navegacion"):
            izq, der = st.columns(2, gap="small")
            izq.button("← Anterior", on_click=mover, args=(-1,), width="stretch")
            der.button("Siguiente →", on_click=mover, args=(1,), width="stretch")
    break
else:
    st.warning("No se pudo cargar un recuerdo. Vuelve a intentarlo en unos instantes.")

if re.fullmatch(r"https://wa\.me/[0-9]+", libro["contact"]):
    st.markdown('<a href="' + libro['contact'] + '" target="_blank" rel="noopener noreferrer" style="background-color:#25D366;color:white;padding:15px;border-radius:10px;text-decoration:none;display:block;text-align:center;font-weight:bold;margin-bottom:15px;">📲 HABLAR CON PAPI REAL</a>', unsafe_allow_html=True)
if st.button("🤡 ¡Papi, cuéntame un chiste!", width="stretch"):
    if libro["jokes"]:
        state.chiste = random.choice(libro["jokes"])
if state.get("chiste"):
    st.info(state.chiste)
st.divider()
st.button("Cerrar sesión", on_click=cerrar, type="tertiary")
