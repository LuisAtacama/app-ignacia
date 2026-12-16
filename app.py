"""pAAPi · Experiencia móvil con acceso familiar."""
import base64
import hashlib
import os
from pathlib import Path
import re
import threading
import time

import streamlit as st
import streamlit.components.v1 as components
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

st.set_page_config(page_title="pAAPi", page_icon="🎀", layout="wide")
album = components.declare_component("paapi", path=str(Path(__file__).resolve().parent / "album"))


@st.cache_resource
def acceso():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048), threading.Lock(), []


def codificar(data):
    return base64.b64encode(data).decode("ascii")


def abrir(solicitud, cifrado):
    """Solo se devuelve la clave del álbum envuelta para este intento."""
    privada, control, fallos = acceso()
    ahora = time.monotonic()
    with control:
        fallos[:] = [t for t in fallos if ahora - t < 60]
        if len(fallos) >= 8:
            return {"error": "Espera un minuto antes de volver a intentarlo."}
        fallos.append(ahora)
    try:
        datos = privada.decrypt(
            base64.b64decode(cifrado, validate=True),
            padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
        )
        temporal, palabra = datos[:32], datos[32:]
        paquete = base64.b64decode(st.secrets["PAAPI_ACCESS"].strip(), validate=True)
        derivada = hashlib.scrypt(palabra, salt=paquete[:16], n=32768, r=8, p=1,
                                  maxmem=67108864, dklen=32)
        clave = AESGCM(derivada).decrypt(paquete[16:28], paquete[28:], b"pAAPi-base-v2")
        nonce = os.urandom(12)
        caja = nonce + AESGCM(temporal).encrypt(nonce, clave, solicitud.encode())
    except InvalidTag:
        return {"error": "La clave no coincide. Vuelve a intentarlo."}
    except (KeyError, OSError, ValueError):
        return {"error": "No se pudo abrir el álbum. Vuelve a intentarlo."}
    with control:
        if ahora in fallos:
            fallos.remove(ahora)
    return {"box": codificar(caja)}


st.markdown("""<style>
.stApp {background:black}
[data-testid="stHeader"],[data-testid="stDecoration"],[data-testid="stToolbar"] {display:none}
[data-testid="stMainBlockContainer"],.block-container {padding:0!important;max-width:none!important}
iframe[title$=".paapi"] {position:fixed!important;inset:0;width:100%!important;
height:100vh!important;height:100dvh!important;border:none;display:block;z-index:10}
</style>""", unsafe_allow_html=True)

publica = acceso()[0].public_key().public_bytes(
    serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
)
respuesta = st.session_state.get("respuesta", {})
evento = album(publicKey=codificar(publica), answer=respuesta, key="paapi_movil", default=None)
if isinstance(evento, dict):
    solicitud, cifrado = evento.get("id"), evento.get("cipher")
    if (isinstance(solicitud, str) and re.fullmatch("[0-9a-f]{32}", solicitud)
            and solicitud != respuesta.get("id") and isinstance(cifrado, str)
            and len(cifrado) == 344):
        st.session_state.respuesta = {"id": solicitud, **abrir(solicitud, cifrado)}
        st.rerun()
