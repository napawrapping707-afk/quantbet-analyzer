import streamlit as st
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

st.title("📊 QuantBet: Analizador de Riesgo y +EV")
st.caption("Sube una captura de tu boleto (Underdog, PrizePicks, casas tradicionales) para auditar líneas en vivo y calcular tu stake óptimo.")

# --- CONFIGURACIÓN EN BARRA LATERAL ---
with st.sidebar:
    st.header("⚙️ Configuración")
    # Intenta leer la clave desde los secretos de la nube; si no existe, la pide en pantalla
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
    bankroll_main = st.number_input("Bankroll actual ($)", min_value=10.0, value=bankroll, step=50.0, label_visibility="visible")
with col2:
    unidad_base = round(bankroll_main * 0.02, 2)
    st.metric("Unidad Estándar (2%)", f"${unidad_base:,.2f}")

# --- SUBIDA DE IMAGEN ---
uploaded_file = st.file_uploader("📸 Sube o toma captura del boleto", type=["png", "jpg", "jpeg", "webp"])

if uploaded_file is not None:
    image = Image.open(uploaded_file)
    st.image(image, caption="Boleto listo para auditar", use_container_width=True)

    if st.button("🔍 Auditar Líneas en Vivo y Calcular Stake", type="primary", use_container_width=True):
        if not api_key:
            st.error("⚠️ Ingresa tu Gemini API Key en el menú lateral (icono `>` arriba a la izquierda) o configúrala en Secrets.")
        else:
            with st.spinner("Consultando contexto en vivo, lesiones, estadísticas y calculando +EV..."):
                try:
                    client = genai.Client(api_key=api_key)

                    prompt = f"""
                    Actúa como un analista cuantitativo profesional de apuestas deportivas. Analiza la imagen de este boleto (apuesta derecha, parlay o pick'em) y usa la búsqueda de Google en tiempo real para verificar estadísticas recientes, lesiones de última hora y líneas del mercado actuales.

                    Parámetros del usuario:
                    - Bankroll total: ${bankroll_main:,.2f} USD
                    - Multiplicador de Kelly seleccionado: {kelly_fraction} (Kelly fraccional)

                    Responde en español con formato limpio y estructurado:

                    ### 1. 📋 Desglose y Verificación en Vivo
                    - Lista cada selección (*leg*): jugador/equipo, mercado, línea del boleto y momio/multiplicador.
                    - **Contexto real (Búsqueda en vivo):** Contrasta cada línea con el promedio reciente del jugador/equipo (últimos 5-10 partidos), estatus de lesiones hoy y si la línea del boleto está inflada o tiene valor frente al consenso del mercado.

                    ### 2. 📐 Probabilidad Real vs. Pago Ofrecido
                    - Estima la probabilidad real (%) de cada selección individual basándote en estadísticas y momios sin margen (*no-vig*).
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

                    # Activamos Google Search Grounding para estadísticas y líneas en vivo
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=[image, prompt],
                        config=types.GenerateContentConfig(
                            temperature=0.2,
                            tools=[{"google_search": {}}]
                        )
                    )

                    st.divider()
                    st.markdown(response.text)

                except Exception as e:
                    st.error(f"Error durante el análisis: {e}")
