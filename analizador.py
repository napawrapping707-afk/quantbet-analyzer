import streamlit as st
import requests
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

# --- FUNCIÓN GRATUITA: OBTENER PARTIDOS Y MARCADORES EN VIVO DESDE ESPN ---
@st.cache_data(ttl=120)  # Guarda caché 2 minutos para no saturar peticiones
def obtener_partidos_espn(deporte_seleccionado, solo_en_vivo=False):
    endpoints = {
        "NBA": [("NBA", "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard")],
        "NFL": [("NFL", "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard")],
        "MLB": [("MLB", "https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard")],
        "NHL": [("NHL", "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard")],
        "Fútbol (Champions, Liga MX, Premier, LaLiga)": [
            ("Champions League", "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard"),
            ("Liga MX", "https://site.api.espn.com/apis/site/v2/sports/soccer/mex.1/scoreboard"),
            ("Premier League", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"),
            ("LaLiga", "https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/scoreboard"),
        ],
    }

    if "Mixto" in deporte_seleccionado:
        urls_a_consultar = []
        for lista in endpoints.values():
            urls_a_consultar.extend(lista)
    else:
        urls_a_consultar = endpoints.get(deporte_seleccionado, [])

    partidos_encontrados = []

    for liga, url in urls_a_consultar:
        try:
            resp = requests.get(url, timeout=6)
            if resp.status_code != 200:
                continue
            data = resp.json()
            for event in data.get("events", []):
                status_obj = event.get("status", {}).get("type", {})
                estado = status_obj.get("state", "")  # 'pre', 'in', 'post'
                detalle_tiempo = status_obj.get("shortDetail", "")

                # Filtrar si el usuario pidió solo partidos jugándose ahora mismo
                if solo_en_vivo and estado != "in":
                    continue
                # Omitir partidos ya finalizados
                if estado == "post":
                    continue

                competitions = event.get("competitions", [{}])[0]
                competitors = competitions.get("competitors", [])
                if len(competitors) < 2:
                    continue

                local = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
                visita = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

                nombre_local = local.get("team", {}).get("shortDisplayName", "Local")
                nombre_visita = visita.get("team", {}).get("shortDisplayName", "Visita")
                score_local = local.get("score", "0")
                score_visita = visita.get("score", "0")

                # Extraer momio/línea si ESPN lo incluye en el evento
                odds_list = competitions.get("odds", [])
                linea_info = ""
                if odds_list:
                    details = odds_list[0].get("details", "")
                    over_under = odds_list[0].get("overUnder", "")
                    if details or over_under:
                        linea_info = f" | Línea ref: {details} O/U {over_under}"

                etiqueta_estado = "🔴 EN VIVO" if estado == "in" else "🕒 Próximo"
                marcador = f"({score_visita} - {score_local})" if estado == "in" else ""

                partidos_encontrados.append(
                    f"- [{liga}] {etiqueta_estado} | {nombre_visita} @ {nombre_local} {marcador} — {detalle_tiempo}{linea_info}"
                )
        except Exception:
            continue

    return partidos_encontrados


st.title("📊 QuantBet: Analizador y Generador +EV")
st.caption("Audita tus boletos o arma derechas y parlays escalados (1
