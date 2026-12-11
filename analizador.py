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
def obtener_partidos_espn(deporte_seleccionado, solo_en_vivo=False):
    endpoints = {
        "NBA": [("NBA", "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard")],
        "NFL": [("NFL", "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard")],
        "MLB": [("MLB", "https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard")],
        "NHL": [("NHL", "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard")],
        "Fútbol": [
            ("Champions", "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard"),
            ("Liga MX", "https://site.api.espn.com/apis/site/v2/sports/soccer/mex.1/scoreboard"),
            ("Premier", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"),
            ("LaLiga", "https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/scoreboard"),
        ],
    }

    if "Mixto" in deporte_seleccionado:
        urls = []
        for lista in endpoints.values():
            urls.extend(lista)
    else:
        urls = endpoints.get(deporte_seleccionado, [])

    partidos = []

    for liga, url in urls:
        try:
            resp = requests.get(url, timeout=6)
            if resp.status_code != 200:
                continue
            data = resp.json()
            for event in data.get("events", []):
                status_obj = event.get("status", {}).get("type", {})
                estado = status_obj.get("state", "")
                detalle_tiempo = status_obj.get("shortDetail", "")

                if solo_en_vivo and estado != "in":
                    continue
                if estado == "post":
                    continue

                comp = event.get("competitions", [{}])[0]
                competitors = comp.get("competitors", [])
                if len(competitors) < 2:
                    continue

                local = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
                visita = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

                n_local = local.get("team", {}).get("shortDisplayName", "Local")
                n_visita = visita.get("team", {}).get("shortDisplayName", "Visita")
                s_local = local.get("score", "0")
                s_visita = visita.get("score", "0")

                odds_list = comp.get("odds", [])
                linea_info = ""
                if odds_list:
                    details = odds_list[0].get("details", "")
                    over_under = odds_list[0].get("overUnder", "")
                    if details or over_under:
                        linea_info = f" | Línea: {details} O/U {over_under}"

                tag = "🔴 EN VIVO" if estado == "in" else "🕒 Próximo"
                marcador = f"({s_visita}-{s_local})" if estado == "in" else ""

                partidos.append(
                    f"- [{liga}] {tag} | {n_visita} @ {n_local} {marcador} — {detalle_tiempo}{linea_info}"
                )
        except Exception:
            continue

    return partidos

st.title("📊 QuantBet: Analizador +EV")
st.caption("Audita boletos o arma parlays de 1, 2, 4 y 6 legs con datos en vivo.")

with st.sidebar:
    st.header("⚙️ Configuración")
    default_key = st.secrets.get("GEMINI_API_KEY", "") if "GEMINI_API_KEY" in st.secrets else ""
    api_key = st.text_input("Gemini API Key", value=default_key, type="password")
    
    st.divider()
    st.header("💰 Gestión de Bankroll")
    bankroll = st.number_input("Tu Bankroll Total ($)", min_value=10.0, value=1000.0, step=50.0)
    kelly_fraction = st.select_slider(
        "Perfil de Riesgo (Kelly)",
        options=[0.10, 0.25, 0.50, 1.0],
        value=0.25,
        format_func=lambda x: f"{int(x*100)}% Kelly"
    )

col1, col2 = st.columns(2)
with col1:
    bankroll_main = st.number_input("Bankroll actual ($)", min_value=10.0, value=bankroll, step=50.0)
with col2:
    unidad_base = round(bankroll_main * 0.02, 2)
    st.metric("Unidad (2%)", f"${unidad_base:,.2f}")

st.divider()

tab1, tab2 = st.tabs(["📸 Auditar Boleto", "⚡ Generador (1, 2, 4, 6 Legs)"])

with tab1:
    uploaded_file = st.file_uploader("Sube captura del boleto", type=["png", "jpg", "jpeg", "webp"])

    if uploaded_file is not None:
        image = Image.open(uploaded_file)
        st.image(image, caption="Boleto cargado", use_container_width=True)

        if st.button("🔍 Auditar Líneas y Calcular Stake", type="primary", use_container_width=True):
            if not api_key:
                st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral (`>`) o en Secrets.")
            else:
                with st.spinner("Analizando boleto y probabilidades..."):
                    try:
                        client = genai.Client(api_key=api_key)

                        prompt = (
                            f"Actúa como analista cuantitativo de apuestas deportivas. Analiza la imagen de este boleto. "
                            f"Bankroll: ${bankroll_main:,.2f} USD. Fracción de Kelly: {kelly_fraction}. "
                            "Responde en español con este formato:\n"
                            "### 1. 📋 Desglose del Boleto\n"
                            "- Lista cada selección (jugador/equipo, mercado, línea y momio/multiplicador) y evalúa si está inflada.\n"
                            "### 2. 📐 Probabilidad Real vs. Pago\n"
                            "- Probabilidad real (%) individual y combinada frente a la probabilidad implícita del pago. Indica si es +EV o -EV.\n"
                            "### 3. 🚦 Auditoría de Riesgo y Kelly\n"
                            "- Nivel de riesgo (Bajo/Medio/Alto/Extremo) y cálculo de stake con Kelly fraccional (máximo 5% bankroll; si es -EV recomienda $0.00).\n"
                            "### 4. 🛡️ Alternativa Optimizada\n"
                            "- Qué picks quitar y cómo reestructurar el boleto en una opción de menor varianza."
                        )

                        response = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[image, prompt],
                            config=types.GenerateContentConfig(temperature=0.2)
                        )

                        st.divider()
                        st.markdown(response.text)

                    except Exception as e:
                        st.error(f"Error durante el análisis: {e}")

with tab2:
    st.subheader("Jugadas Escaladas (Datos Reales ESPN)")
    
    c1, c2 = st.columns(2)
    with c1:
        deporte = st.selectbox(
            "Deporte / Liga",
            ["Mixto (Mejores
