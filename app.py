"""pAAPi. El álbum se abre en el navegador y la clave nunca pasa por Python."""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="pAAPi", page_icon="🎀", layout="centered", initial_sidebar_state="collapsed")
st.markdown("""<style>
.stApp { background: #fff9f3; }
[data-testid="stHeader"] { background:transparent; pointer-events:none; }
[data-testid="stHeader"] button { pointer-events:auto; }
[data-testid="stMainBlockContainer"],.block-container { max-width: 45rem; padding: 3rem .65rem 1.5rem; }
iframe[title$="paapi"] { border: none; width: 100%; }
</style>""", unsafe_allow_html=True)
folder = Path(__file__).resolve().parent / "album"
if (folder / "index.html").is_file():
    galeria = components.declare_component("paapi", path=str(folder))
    galeria(key="album_familiar")
else:
    st.warning("El álbum aún se está preparando. Vuelve a cargar la página en unos minutos.")
