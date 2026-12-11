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

# --- FEED GRATUITO 1: ESPN (PARTIDOS Y LÍNEAS EN VIVO) ---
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
                        linea = f" | Línea ref: {det} O/U {ou}"

                tag = "🔴 EN VIVO" if estado == "in" else "🕒 Próximo"
                marcador = f"({s_vis}-{s_loc})" if estado == "in" else ""

                item = f"- [{liga}] {tag} | {n_vis} @ {n_loc} {marcador} — {tiempo}{linea}"
                partidos.append(item)
        except Exception:
            continue

    return partidos

# --- FEED GRATUITO 2: KALSHI API PÚBLICA (MERCADOS DE PREDICCIÓN) ---
@st.cache_data(ttl=180)
def obtener_mercados_kalshi():
    url = "https://api.elections.kalshi.com/trade-api/v2/markets"
    params = {"status": "open", "limit": 100}
    mercados_deportes = []
    keywords = [
        "NBA", "NFL", "MLB", "NHL", "SOCCER", "CHAMPIONS",
        "PREMIER", "LALIGA", "LIGA MX", "UFC", "TENNIS", "GAME", "MATCH"
    ]

    try:
        resp = requests.get(url, params=params, timeout=6)
        if resp.status_code != 200:
            return []
        markets = resp.json().get("markets", [])
        for m in markets:
            ticker = m.get("ticker", "").upper()
            titulo = m.get("title", "")
            subtitulo = m.get("yes_sub_title", "")
            yes_ask = m.get("yes_ask", 0)
            no_ask = m.get("no_ask", 0)

            texto_busqueda = f"{ticker} {titulo}".upper()
            if any(k in texto_busqueda for k in keywords) and yes_ask > 0:
                linea_k = f"- [Kalshi] {titulo} ({subtitulo}) | Sí: {yes_ask}¢ / No: {no_ask}¢"
                mercados_deportes.append(linea_k)
                if len(mercados_deportes) >= 25:
                    break
    except Exception:
        return []

    return mercados_deportes

st.title("📊 QuantBet: Analizador +EV")
st.caption("Soporte para Kalshi, Underdog, PrizePicks y casas tradicionales.")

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

# ==========================================
# PESTAÑA 1: AUDITORÍA DE BOLETOS (SCREENSHOTS)
# ==========================================
with tab1:
    plat_audit = st.selectbox(
        "Plataforma del boleto (opcional)",
        ["Auto-detectar", "Underdog Fantasy", "PrizePicks", "Kalshi", "Casa Tradicional (BetOnline/DraftKings)"]
    )
    up_file = st.file_uploader("Sube captura del boleto", type=["png", "jpg", "jpeg", "webp"])

    if up_file is not None:
        img = Image.open(up_file)
        st.image(img, caption="Boleto cargado", use_container_width=True)

        if st.button("🔍 Auditar Boleto", type="primary", use_container_width=True):
            if not api_key:
                st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral.")
            else:
                with st.spinner("Auditando líneas y multiplicadores..."):
                    try:
                        client = genai.Client(api_key=api_key)
                        p1 = (
                            f"Analista cuantitativo deportivo. Plataforma: {plat_audit}. "
                            f"Analiza este boleto. Bankroll: ${bk_main:,.2f}. Kelly: {kelly_frac}. "
                            "Si es Underdog o PrizePicks, evalúa los multiplicadores fijos (ej. 3x en 2-pick, 10x en 4-pick, 25x en 6-pick) "
                            "contra la probabilidad implícita necesaria por leg (~57.7% en 2-pick, ~56.2% en 4-pick, ~54.3% en 6-pick). "
                            "Si es Kalshi, evalúa el precio en centavos (¢) vs probabilidad real. "
                            "Responde en español:\n"
                            "### 1. 📋 Desglose del Boleto\n"
                            "- Cada selección, línea, momio/multiplicador y si está inflada.\n"
                            "### 2. 📐 Probabilidad Real vs Pago\n"
                            "- Probabilidad individual y combinada vs pago ofrecido. Indica +EV o -EV.\n"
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

# ==========================================
# PESTAÑA 2: GENERADOR KALSHI / UNDERDOG / PRIZEPICKS
# ==========================================
with tab2:
    st.subheader("Jugadas Escaladas por Plataforma")

    plataforma = st.selectbox(
        "Plataforma objetivo",
        [
            "Underdog Fantasy (Higher/Lower Pick'em)",
            "PrizePicks (More/Less Pick'em)",
            "Kalshi (Contratos Sí/No en Centavos)",
            "Mixto (Kalshi + Props + Líneas)"
        ]
    )

    c1, c2 = st.columns(2)
    with c1:
        deporte = st.selectbox("Deporte", ["Mixto", "NBA", "NFL", "Fútbol", "MLB", "NHL"])
    with c2:
        momento = st.selectbox("Ventana", ["Todos hoy", "Solo En Vivo"])

    extra = st.text_area(
        "Líneas específicas o jugadores (opcional)",
        placeholder="Ej: LeBron 24.5 pts, Jokic 11.5 reb, o partidos específicos...",
        height=75
    )

    if st.button("🚀 Generar 1, 2, 4 y 6 Legs", type="primary", use_container_width=True):
        if not api_key:
            st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral.")
        else:
            solo_vivo = (momento == "Solo En Vivo")
            with st.spinner("Consultando ESPN y contratos abiertos en Kalshi..."):
                lista_espn = obtener_partidos_espn(deporte, solo_en_vivo=solo_vivo)
                lista_kalshi = obtener_mercados_kalshi()

            if lista_espn or lista_kalshi:
                total_ev = len(lista_espn) + len(lista_kalshi)
                with st.expander(f"📡 {total_ev} eventos/mercados detectados en vivo", expanded=False):
                    if lista_kalshi:
                        st.markdown("**Contratos Kalshi:**")
                        st.markdown("\n".join(lista_kalshi[:10]))
                    if lista_espn:
                        st.markdown("**Partidos ESPN:**")
                        st.markdown("\n".join(lista_espn))
                txt_espn = "\n".join(lista_espn) if lista_espn else "Sin partidos en ESPN."
                txt_kalshi = "\n".join(lista_kalshi) if lista_kalshi else "Sin contratos deportivos abiertos en Kalshi ahora."
            else:
                st.warning("No se detectaron partidos activos en ESPN/Kalshi para este filtro. Se usarán tus notas.")
                txt_espn = "Sin partidos en feed."
                txt_kalshi = "Sin contratos en feed."

            with st.spinner(f"Armando escalera para {plataforma}..."):
                try:
                    client = genai.Client(api_key=api_key)
                    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")

                    p2 = (
                        f"Analista cuantitativo deportivo. Fecha: {ahora}.\n"
                        f"PLATAFORMA OBJETIVO: {plataforma}\n"
                        f"PARTIDOS REALES (ESPN):\n{txt_espn}\n\n"
                        f"CONTRATOS REALES (KALSHI):\n{txt_kalshi}\n\n"
                        f"Filtros: Deporte={deporte} | Ventana={momento} | "
                        f"Notas/Líneas del usuario={extra if extra else 'Ninguna'} | "
                        f"Bankroll=${bk_main:,.2f} (Unidad=${u_base:,.2f}).\n\n"
                        "Reglas estrictas por plataforma:\n"
                        "- Si es Underdog o PrizePicks: enfócate en Player Props (Higher/Lower o More/Less) sobre los partidos reales listados. "
                        "Nota: en Underdog/PrizePicks el mínimo suele ser 2 picks, así que en la opción de 1 Leg indica la mejor derecha equivalente o el pick ancla base para combinar.\n"
                        "- Si es Kalshi: usa contratos Sí/No en centavos (¢) y compara el precio implícito contra la línea real de ESPN para detectar valor (+EV).\n"
                        "- Usa SOLO los partidos/mercados reales listados arriba (y notas del usuario). Si un juego está EN VIVO, ajusta al marcador actual.\n\n"
                        "Entrega 4 opciones escaladas en español:\n"
                        "### 1. 🎯 Derecha / Pick Ancla (1 Leg)\n"
                        "- Selección, probabilidad (%), stake ($) y razón.\n"
                        "### 2. 🛡️ Entrada Conservadora (2 Legs)\n"
                        "- 2 picks sólidos, probabilidad combinada (%), stake ($) y razón.\n"
                        "### 3. ⚖️ Entrada Balanceada (4 Legs)\n"
                        "- 4 picks equilibrados, probabilidad combinada (%), stake ($) y riesgo.\n"
                        "### 4. 🔥 Entrada Alto Pago (6 Legs)\n"
                        "- 6 picks optimizados (sin correlación negativa), probabilidad combinada (%), stake ($) y advertencia."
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
