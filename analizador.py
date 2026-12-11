import streamlit as st
from datetime import datetime
from PIL import Image
from google import genai
from google.genai import types

# Configuración optimizada para pantalla de celular y escritorio
st.set_page_config(
    page_title="QuantBet Analyzer",
    page_icon="📊",
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.title("📊 QuantBet: Analizador y Generador +EV")
st.caption("Audita tus boletos o arma derechas y parlays optimizados (1, 2, 4 y 6 legs) con gestión de bankroll.")

# --- CONFIGURACIÓN EN BARRA LATERAL ---
with st.sidebar:
    st.header("⚙️ Configuración")
    default_api_key = st.secrets.get("GEMINI_API_KEY", "") if "GEMINI_API_KEY" in st.secrets else ""
    api_key = st.text_input("Gemini API Key", value=default_api_key, type="password")
    
    st.divider()
    st.header("💰 Gestión de Bankroll")
    bankroll = st.number_input("Tu Bankroll Total ($)", min_value=10.0, value=1000.0, step=50.0)
    kelly_fraction = st.select_slider(
        "Perfil de Riesgo (Fracción de Kelly)",
        options=[0.10, 0.25, 0.50, 1.0],
        value=0.25,
        format_func=lambda x: f"{int(x*100)}% Kelly ({'Conservador' if x<=0.25 else 'Agresivo'})"
    )

# --- PANEL RÁPIDO DE BANKROLL EN PANTALLA PRINCIPAL ---
col1, col2 = st.columns(2)
with col1:
    bankroll_main = st.number_input("Bankroll actual ($)", min_value=10.0, value=bankroll, step=50.0)
with col2:
    unidad_base = round(bankroll_main * 0.02, 2)
    st.metric("Unidad Estándar (2%)", f"${unidad_base:,.2f}")

st.divider()

# --- PESTAÑAS PRINCIPALES ---
tab1, tab2 = st.tabs(["📸 Auditar Boleto", "⚡ Generador En Vivo (1, 2, 4, 6 Legs)"])

# ==========================================
# PESTAÑA 1: AUDITORÍA DE IMAGEN
# ==========================================
with tab1:
    uploaded_file = st.file_uploader("Sube o toma captura del boleto", type=["png", "jpg", "jpeg", "webp"])

    if uploaded_file is not None:
        image = Image.open(uploaded_file)
        st.image(image, caption="Boleto listo para auditar", use_container_width=True)

        if st.button("🔍 Auditar Líneas y Calcular Stake", type="primary", use_container_width=True):
            if not api_key:
                st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral (`>` arriba a la izquierda) o en Secrets.")
            else:
                with st.spinner("Analizando el boleto y calculando probabilidades..."):
                    try:
                        client = genai.Client(api_key=api_key)

                        prompt = f"""
                        Actúa como un analista cuantitativo profesional de apuestas deportivas. Analiza la imagen de este boleto (apuesta derecha, parlay o pick'em).

                        Parámetros del usuario:
                        - Bankroll total: ${bankroll_main:,.2f} USD
                        - Multiplicador de Kelly seleccionado: {kelly_fraction} (Kelly fraccional)

                        Responde en español con formato limpio y estructurado:

                        ### 1. 📋 Desglose del Boleto
                        - Lista cada selección (*leg*): jugador/equipo, mercado, línea del boleto y momio/multiplicador.
                        - Evalúa si las líneas parecen estándar, infladas o de alto riesgo según el tipo de mercado.

                        ### 2. 📐 Probabilidad Real vs. Pago Ofrecido
                        - Estima la probabilidad real (%) de cada selección individual basándote en los momios o el formato del boleto (sin margen de la casa / *no-vig*).
                        - Calcula la **probabilidad combinada real** del boleto completo frente a la **probabilidad implícita del pago** que ofrece la casa.
                        - Indica claramente si el boleto tiene Valor Esperado Positivo (**+EV**) o Negativo (**-EV**).

                        ### 3. 🚦 Auditoría de Riesgo y Gestión de Bankroll (Criterio de Kelly)
                        - **Nivel de Riesgo:** [Bajo / Medio / Alto / Extremo] con justificación técnica (correlaciones, dependencia de guion de partido o exceso de *legs*).
                        - **Cálculo de Stake Recomendado:**
                          Usa la fórmula de Kelly: $f^* = \\frac{{bp - q}}{{b}}$ multiplicada por {kelly_fraction}, donde $b$ es la ganancia neta decimal (ej. para +200, $b=2.0$), $p$ es tu probabilidad real estimada y $q = 1 - p$.
                          - Si el boleto es **-EV** ($f^* \\le 0$), indica explícitamente **$0.00 (No apostar / Pasar)** y explica por qué.
                          - Si es **+EV**, indica el porcentaje exacto y el monto en dólares a arriesgar de los ${bankroll_main:,.2f}, aplicando un tope máximo de seguridad del 5% del bankroll.

                        ### 4. 🛡️ Alternativa Optimizada (Menor Varianza)
                        - Propón una versión corregida del boleto con mayor tasa de acierto:
                          - Qué *picks* eliminar por alto riesgo o línea trampa.
                          - Cómo reestructurarlo (por ejemplo, bajar de un parlay largo a una derecha o un parlay de 2 *legs* sólidos) y qué líneas alternativas buscar.
                        """

                        response = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[image, prompt],
                            config=types.GenerateContentConfig(temperature=0.2)
                        )

                        st.divider()
                        st.markdown(response.text)

                    except Exception as e:
                        st.error(f"Error durante el análisis: {e}")

# ==========================================
# PESTAÑA 2: GENERADOR EN VIVO (1, 2, 4, 6 LEGS)
# ==========================================
with tab2:
    st.subheader("Construir Jugadas Escaladas")
    
    c1, c2 = st.columns(2)
    with c1:
        deporte = st.selectbox(
            "Deporte / Liga",
            ["Mixto (Mejores oportunidades)", "Fútbol (Champions, Liga MX, Premier, LaLiga)", "NFL", "NBA", "MLB", "NHL", "UFC / Boxeo", "Tenis"]
        )
    with c2:
        momento = st.selectbox(
            "Ventana de juegos",
            ["En Vivo (Partidos jugándose ahora mismo)", "Cartelera de Hoy (Próximos partidos)"]
        )

    enfoque = st.selectbox(
        "Tipo de mercados preferidos",
        [
            "Balanceado (Moneyline, Hándicap/Spread, Altas/Bajas)",
            "Player Props (Puntos, Yardas, Tiros al arco, Rebotes)",
            "Conservador (Doble oportunidad, Over 1.5 goles, Líneas alternativas seguras)"
        ]
    )

    contexto_extra = st.text_input(
        "Partidos específicos o notas (opcional)",
        placeholder="Ej: Lakers vs Spurs, Real Madrid, o dejar vacío para buscar los mejores..."
    )

    usar_busqueda = st.checkbox(
        "🌐 Buscar marcadores y partidos en vivo en Google (Desmarca si da error 429 de cuota)",
        value=True
    )

    if st.button("🚀 Generar Opciones de 1, 2, 4 y 6 Legs", type="primary", use_container_width=True):
        if not api_key:
            st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral (`>` arriba a la izquierda) o en Secrets.")
        else:
            with st.spinner("Escaneando partidos, ritmo de juego y armando escalera de parlays..."):
                try:
                    client = genai.Client(api_key=api_key)
                    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M")

                    prompt_gen = f"""
                    Actúa como un analista cuantitativo de apuestas deportivas. Fecha y hora de referencia: {fecha_actual}.
                    
                    Parámetros solicitados por el usuario:
                    - Deporte/Liga: {deporte}
                    - Ventana: {momento}
                    - Enfoque de mercados: {enfoque}
                    - Partidos o notas específicas: {contexto_extra if contexto_extra else "Selecciona los mejores encuentros disponibles"}
                    - Bankroll del usuario: ${bankroll_main:,.2f} USD (Unidad estándar 2% = ${unidad_base:,.2f})

                    Instrucciones:
                    Si la búsqueda está activa, verifica qué partidos están en vivo en este momento (marcadores actuales, minuto/cuarto, momentum, tarjetas/lesiones) o qué partidos se juegan hoy.
                    Construye exactamente 4 propuestas escaladas de menor a mayor riesgo, explicando brevemente el porqué estadístico o de ritmo de juego de cada selección:

                    ### 1. 🎯 Apuesta Derecha (1 Leg — Máxima Solidez)
                    - **Selección:** [Partido + Mercado + Línea estimada]
                    - **Probabilidad estimada:** [%] | **Riesgo:** Bajo
                    - **Stake recomendado:** [Monto en $ basado en bankroll]
                    - **Justificación:** Por qué es la jugada más limpia del tablero.

                    ### 2. 🛡️ Parlay Conservador (2 Legs)
                    - Lista los 2 *legs* con menor varianza y buena correlación/lógica.
                    - **Probabilidad combinada:** [%] | **Stake recomendado:** [Monto en $]
                    - **Justificación rápida** de cada pick.

                    ### 3. ⚖️ Parlay Balanceado (4 Legs)
                    - Lista los 4 *legs* combinando líneas principales y mercados alternativos seguros.
                    - **Probabilidad combinada:** [%] | **Stake recomendado:** [Monto en $]
                    - **Análisis de riesgo:** Qué leg tiene mayor varianza y cómo cubrirlo.

                    ### 4. 🔥 Parlay Alto Pago (6 Legs — Lotería Controlada)
                    - Lista los 6 *legs* optimizados para maximizar pago sin incluir picks absurdos.
                    - **Probabilidad combinada:** [%] | **Stake recomendado:** [Monto pequeño tipo 0.25u - 0.5u en $]
                    - **Advertencia de varianza:** Principal punto de quiebre del boleto.
                    """

                    config_params = {"temperature": 0.3}
                    if usar_busqueda:
                        config_params["tools"] = [{"google_search": {}}]

                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt_gen,
                        config=types.GenerateContentConfig(**config_params)
                    )

                    st.divider()
                    st.markdown(response.text)

                except Exception as e:
                    st.error(f"Error al generar jugadas: {e}")
