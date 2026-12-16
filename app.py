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
# Conservar las invitaciones privadas que ya están en uso.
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
        larga = re.sub(r"[\s-]", "", palabra.upper())
        if len(larga) == 20:
            clave = hashlib.pbkdf2_hmac("sha256", larga.encode(), indice[:16], 600000, 32)
        else:
            paquete = base64.b64decode(st.secrets["PAAPI_ACCESS"].strip(), validate=True)
            derivada = hashlib.scrypt(palabra.strip().lower().encode(), salt=paquete[:16],
                                      n=32768, r=8, p=1, maxmem=67108864, dklen=32)
            clave = AESGCM(derivada).decrypt(paquete[16:28], paquete[28:], b"pAAPi-base-v2")
        libro = json.loads(AESGCM(clave).decrypt(indice[16:28], indice[28:], b"pAAPi-v1"))
    except InvalidTag:
        return "La clave no coincide. Vuelve a intentarlo."
    except (KeyError, FileNotFoundError, ValueError, OSError):
        return "No se pudo abrir el álbum. Intenta con la clave larga de respaldo."
    with control:
        if ahora in fallos:
            fallos.remove(ahora)
    state.clave = clave
    state.libro = libro
    state.saludo_nombre = 'señora ' + random.choice(libro['names'])
    state.recuerdo = random.randrange(len(libro['photos']) + len(libro['videos']))
    return None

def cerrar():
    for k in list(state):
        del state[k]

def cambiar(i):
    state.recuerdo = i
    state.pop("chiste", None)

if not state.get("entrado"):
    logo = base64.b64encode((MEDIA / "marca.png").read_bytes()).decode()
    # El toque en cualquier punto de la portada abre el acceso familiar.
    st.markdown("""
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
    """.replace("LOGO_LOCAL", logo), unsafe_allow_html=True)
    if st.button("ENTRAR", key="entrar_total"):
        state.entrado = True
        st.rerun()
    st.stop()

st.markdown("""<style>
.stApp {background-color:white;color:#31333f}
.stApp h1,.stApp label p,.stApp summary p {color:#31333f}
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

libro = state.libro
fotos, videos = libro['photos'], libro['videos']
total = len(fotos)+len(videos)
i = state.recuerdo
es_foto = i < len(fotos)
item = fotos[i] if es_foto else videos[i-len(fotos)]
st.title(f"❤️ ¡Hola, {state.saludo_nombre}!")

# Una sola pieza por vez. No publicar archivos descifrados en el servidor.
try:
    nombre = item['name']
    if not re.fullmatch(r'[a-f0-9]{16}\.bin', nombre):
        raise ValueError()
    blob = (MEDIA / nombre).read_bytes()
    raw = AESGCM(state.clave).decrypt(blob[:12], blob[12:], nombre.encode())
    contenido = base64.b64encode(raw).decode('ascii')
    if es_foto:
        st.html(f'<img alt="Foto {i+1}" style="display:block;width:100%;height:auto" src="data:image/jpeg;base64,{contenido}">')
    else:
        st.html(f'<video controls playsinline preload="metadata" style="display:block;width:100%;height:auto" src="data:video/mp4;base64,{contenido}"></video>')
except (OSError, InvalidTag, ValueError):
    st.warning("Este recuerdo no pudo cargarse. Puedes elegir otro más abajo.")

if re.fullmatch(r"https://wa\.me/[0-9]+", libro["contact"]):
    st.markdown('<a href="' + libro['contact'] + '" target="_blank" rel="noopener noreferrer" style="background-color:#25D366;color:white;padding:15px;border-radius:10px;text-decoration:none;display:block;text-align:center;font-weight:bold;margin-bottom:15px;">📲 HABLAR CON PAPI REAL</a>', unsafe_allow_html=True)
if st.button("🤡 ¡Papi, cuéntame un chiste!", width="stretch"):
    if libro["jokes"]:
        state.chiste = random.choice(libro["jokes"])
if state.get("chiste"):
    st.info(state.chiste)
st.divider()

with st.expander("📷 Fotos y videos"):
    a,b,c = st.columns(3)
    a.button("← Anterior", on_click=cambiar, args=((i-1)%total,), width="stretch")
    b.button("Al azar", on_click=cambiar, args=((i+random.randrange(1,total))%total,), width="stretch")
    c.button("Siguiente →", on_click=cambiar, args=((i+1)%total,), width="stretch")
    st.caption(("Foto "+str(i+1) if es_foto else "Video "+str(i-len(fotos)+1)) + (" · "+item["title"] if item["title"] else ""))
    for grupo, singular, lista, offset in [('Fotos','Foto',fotos,0),('Videos','Video',videos,len(fotos))]:
        def seleccionar(key=grupo):
            if state[key] is not None:
                cambiar(state[key])
                state[key] = None
        st.selectbox(f"{grupo} ({len(lista)})",range(offset,offset+len(lista)),
                     index=None,placeholder="Elegir "+singular.lower(),key=grupo,on_change=seleccionar,
                     format_func=lambda n, s=singular, start=offset, items=lista:
                     f"{s} {n-start+1}" + (" · "+items[n-start]['title'] if items[n-start]['title'] else ""))
    st.button("Cerrar álbum",on_click=cerrar,width="stretch")
