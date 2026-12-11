import streamlit as st
import requests
from datetime import datetime
from PIL import Image
from google import genai
from google.genai import types

st.set_page_config(
    page_title="QuantBet Analyzer",
    page_icon="📊",
    layout="centered",
    initial_sidebar_state="collapsed"
)

@st.cache_data(ttl=120)
def obtener_partidos_espn(deporte_sel, solo_en_vivo=False):
    base = "https://site.api.espn.com/apis/site/v2/sports"
    endpoints = {
        "NBA": [("NBA", f"{base}/basketball/nba/scoreboard")],
        "NFL": [("NFL", f"{base}/football/nfl/scoreboard")],
        "MLB": [("MLB", f"{base}/baseball/mlb/scoreboard")],
        "NHL": [("NHL", f"{base}/hockey/nhl/scoreboard")],
        "Fútbol": [
            ("Champions", f"{base}/soccer/uefa.champions/scoreboard"),
            ("Liga MX", f"{base}/soccer/mex.1/scoreboard"),
            ("Premier", f"{base}/soccer/eng.1/scoreboard"),
            ("LaLiga", f"{base}/soccer/esp.1/scoreboard"),
        ],
    }

    if deporte_sel == "Mixto":
        urls = []
        for lista in endpoints.values():
            urls.extend(lista)
    else:
        urls = endpoints.get(deporte_sel, [])

    partidos = []

    for liga, url in urls:
        try:
            resp = requests.get(url, timeout=6)
            if resp.status_code != 200:
                continue
            data = resp.json()
            for event in data.get("events", []):
                st_type = event.get("status", {}).get("type", {})
                estado = st_type.get("state", "")
                tiempo = st_type.get("shortDetail", "")

                if solo_en_vivo and estado != "in":
                    continue
                if estado == "post":
                    continue

                comp = event.get("competitions", [{}])[0]
                teams = comp.get("competitors", [])
                if len(teams) < 2:
                    continue

                loc = next((c for c in teams if c.get("homeAway") == "home"), teams[0])
                vis = next((c for c in teams if c.get("homeAway") == "away"), teams[1])

                n_loc = loc.get("team", {}).get("shortDisplayName", "Local")
                n_vis = vis.get("team", {}).get("shortDisplayName", "Visita")
                s_loc = loc.get("score", "0")
                s_vis = vis.get("score", "0")

                odds = comp.get("odds", [])
                linea = ""
                if odds:
                    det = odds[0].get("details", "")
                    ou = odds[0].get("overUnder", "")
                    if det or ou:
                        linea = f" | Línea: {det} O/U {ou}"

                tag = "🔴 EN VIVO" if estado == "in" else "🕒 Próximo"
                marcador = f"({s_vis}-{s_loc})" if estado == "in" else ""

                item = f"- [{liga}] {tag} | {n_vis} @ {n_loc} {marcador} — {tiempo}{linea}"
                partidos.append(item)
        except Exception:
            continue

    return partidos

st.title("📊 QuantBet: Analizador +EV")
st.caption("Audita boletos o arma parlays de 1, 2, 4 y 6 legs.")

with st.sidebar:
    st.header("⚙️ Configuración")
    has_secret = "GEMINI_API_KEY" in st.secrets
    def_key = st.secrets.get("GEMINI_API_KEY", "") if has_secret else ""
    api_key = st.text_input("Gemini API Key", value=def_key, type="password")

    st.divider()
    st.header("💰 Bankroll")
    bankroll = st.number_input("Bankroll ($)", min_value=10.0, value=1000.0, step=50.0)
    kelly_frac = st.select_slider(
        "Fracción Kelly",
        options=[0.10, 0.25, 0.50, 1.0],
        value=0.25,
        format_func=lambda x: f"{int(x*100)}% Kelly"
    )

col1, col2 = st.columns(2)
with col1:
    bk_main = st.number_input("Bankroll actual ($)", min_value=10.0, value=bankroll, step=50.0)
with col2:
    u_base = round(bk_main * 0.02, 2)
    st.metric("Unidad (2%)", f"${u_base:,.2f}")

st.divider()

tab1, tab2 = st.tabs(["📸 Auditar Boleto", "⚡ Generador 1-2-4-6 Legs"])

with tab1:
    up_file = st.file_uploader("Sube captura del boleto", type=["png", "jpg", "jpeg", "webp"])

    if up_file is not None:
        img = Image.open(up_file)
        st.image(img, caption="Boleto cargado", use_container_width=True)

        if st.button("🔍 Auditar Boleto", type="primary", use_container_width=True):
            if not api_key:
                st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral.")
            else:
                with st.spinner("Analizando boleto..."):
                    try:
                        client = genai.Client(api_key=api_key)
                        p1 = (
                            f"Analista cuantitativo deportivo. Analiza este boleto. "
                            f"Bankroll: ${bk_main:,.2f}. Kelly: {kelly_frac}. "
                            "Responde en español:\n"
                            "### 1. 📋 Desglose del Boleto\n"
                            "- Cada selección, línea, momio y si está inflada.\n"
                            "### 2. 📐 Probabilidad Real vs Pago\n"
                            "- Probabilidad individual y combinada vs pago. Indica +EV o -EV.\n"
                            "### 3. 🚦 Riesgo y Stake (Kelly)\n"
                            "- Nivel de riesgo y stake recomendado (máx 5%; si es -EV pon $0.00).\n"
                            "### 4. 🛡️ Alternativa Segura\n"
                            "- Qué picks quitar y cómo bajar la varianza."
                        )

                        res = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[img, p1],
                            config=types.GenerateContentConfig(temperature=0.2)
                        )

                        st.divider()
                        st.markdown(res.text)

                    except Exception as e:
                        st.error(f"Error: {e}")

with tab2:
    st.subheader("Jugadas Escaladas (ESPN en Vivo)")

    opciones_deporte = [
        "Mixto",
        "NBA",
        "NFL",
        "Fútbol",
        "MLB",
        "NHL"
    ]

    opciones_ventana = [
        "Todos hoy",
        "Solo En Vivo"
    ]

    opciones_mercado = [
        "Balanceado",
        "Player Props",
        "Conservador"
    ]

    c1, c2 = st.columns(2)
    with c1:
        deporte = st.selectbox("Deporte", opciones_deporte)
    with c2:
        momento = st.selectbox("Ventana", opciones_ventana)

    enfoque = st.selectbox("Enfoque de mercados", opciones_mercado)

    extra = st.text_input(
        "Partidos o notas extra (opcional)",
        placeholder="Ej: Lakers, Real Madrid, UFC..."
    )

    if st.button("🚀 Generar 1, 2, 4 y 6 Legs", type="primary", use_container_width=True):
        if not api_key:
            st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral.")
        else:
            solo_vivo = (momento == "Solo En Vivo")
            with st.spinner("Buscando partidos en ESPN..."):
                lista_partidos = obtener_partidos_espn(deporte, solo_en_vivo=solo_vivo)

            if lista_partidos:
                titulo_exp = f"📡 {len(lista_partidos)} partidos reales detectados"
                with st.expander(titulo_exp, expanded=False):
                    st.markdown("\n".join(lista_partidos))
                txt_partidos = "\n".join(lista_partidos)
            else:
                st.warning("Sin partidos activos en ESPN para este filtro. Se usarán tus notas.")
                txt_partidos = "Sin partidos en feed automático."

            with st.spinner("Generando escalera de parlays..."):
                try:
                    client = genai.Client(api_key=api_key)
                    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")

                    p2 = (
                        f"Analista cuantitativo deportivo. Fecha: {ahora}.\n"
                        f"PARTIDOS REALES (ESPN):\n{txt_partidos}\n\n"
                        f"Filtros: Deporte={deporte} | Ventana={momento} | "
                        f"Mercados={enfoque} | Extra={extra if extra else 'Ninguno'} | "
                        f"Bankroll=${bk_main:,.2f} (Unidad=${u_base:,.2f}).\n\n"
                        "Usa SOLO los partidos reales listados (y notas extra). "
                        "Si un juego está EN VIVO, ajusta al marcador y tiempo actual. "
                        "Entrega 4 opciones en español:\n"
                        "### 1. 🎯 Derecha (1 Leg)\n"
                        "- Selección, probabilidad (%), stake ($) y razón.\n"
                        "### 2. 🛡️ Parlay Conservador (2 Legs)\n"
                        "- 2 picks sólidos, probabilidad (%), stake ($) y razón.\n"
                        "### 3. ⚖️ Parlay Balanceado (4 Legs)\n"
                        "- 4 picks equilibrados, probabilidad (%), stake ($) y riesgo.\n"
                        "### 4. 🔥 Parlay Alto Pago (6 Legs)\n"
                        "- 6 picks optimizados, probabilidad (%), stake ($) y advertencia."
                    )

                    res2 = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=p2,
                        config=types.GenerateContentConfig(temperature=0.25)
                    )

                    st.divider()
                    st.markdown(res2.text)

                except Exception as e:
                    st.error(f"Error: {e}")
