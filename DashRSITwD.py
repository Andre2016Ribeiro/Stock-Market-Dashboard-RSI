
import traceback
import requests
import pandas as pd
from ta.momentum import RSIIndicator
from datetime import datetime
import pytz
import time
import numpy as np

from dash import Dash, html, dcc
from dash.dependencies import Input, Output
import plotly.graph_objs as go

PORTUGAL_TZ = pytz.timezone("Europe/Lisbon")

# TwelveData API GRATUITA - REGISTA em twelvedata.com
TWELVEDATA_KEY = "65e66666387e4d9c9af7d8e2bc4035f5"  # ← MUDAR PELA TUA KEY GRATUITA

ASSETS = {
    "XAU/USD": "Ouro",
    "XAG/USD": "Prata",
    "UKOIL": "Brent", 
    "NG": "Gás Natural",
    "EUR/USD": "Euro/Dolar"
}

LIVE_DATA = {symbol: [] for symbol in ASSETS.keys()}  # histórico preços
RSI_VALUES = {symbol: None for symbol in ASSETS.keys()}

def fetch_live_price(symbol):
    """TwelveData LIVE - SEM DELAY"""
    try:
        url = f"https://api.twelvedata.com/quote?symbol={symbol}&apikey={TWELVEDATA_KEY}"
        r = requests.get(url, timeout=3)
        if r.status_code == 200:
            data = r.json()
            if data.get("status") == "ok":
                return float(data["close"])
    except Exception as e:
        print(f"[ERRO API {symbol}]: {e}")
    return None

def update_live_data():
    """Atualiza LIVE + RSI para todos ativos"""
    try:
        for symbol in ASSETS.keys():
            price = fetch_live_price(symbol)
            if price is not None:
                LIVE_DATA[symbol].append(price)
                if len(LIVE_DATA[symbol]) > 50:  # mantém 50 pontos
                    LIVE_DATA[symbol] = LIVE_DATA[symbol][-50:]
                
                # RSI 14
                prices = pd.Series(LIVE_DATA[symbol])
                if len(prices) >= 14:
                    rsi = RSIIndicator(close=prices, window=14).rsi().iloc[-1]
                    RSI_VALUES[symbol] = float(rsi)
    except Exception as e:
        print(f"[ERRO update_live_data]: {e}")

# DASH APP
app = Dash(__name__)
app.title = "RSI LIVE - TwelveData"

app.layout = html.Div([
    html.H1("🔴 RSI 14 LIVE - Ouro + Commodities", style={"color": "#ff4444"}),
    html.Div(id="live-status"),
    
    html.Div(id="cards-live", style={
        "display": "flex", "flexWrap": "wrap", "gap": "15px", "marginBottom": "20px"
    }),
    
    dcc.Graph(id="ouro-chart", style={"height": "400px"}),
    
    dcc.Interval(id="live-interval", interval=5000, n_intervals=0),  # 5s
], style={"fontFamily": "Arial", "padding": "20px"})

@app.callback(
    [Output("cards-live", "children"), Output("live-status", "children")],
    Input("live-interval", "n_intervals")
)
def update_live(n):
    try:
        update_live_data()
        now_pt = datetime.now(PORTUGAL_TZ).strftime("%H:%M:%S")
        
        cards = []
        ativos_ok = 0
        
        for symbol, nome in ASSETS.items():
            price = LIVE_DATA[symbol][-1] if LIVE_DATA[symbol] else None
            rsi = RSI_VALUES[symbol]
            
            if price:
                ativos_ok += 1
                rsi_str = f"{rsi:.1f}" if rsi else "calc..."
                color = "#ff4444" if rsi and rsi >= 70 else "#44ff44" if rsi and rsi <= 30 else "#4444ff"
                
                cards.append(html.Div([
                    html.Div(nome, style={"fontSize": "18px", "fontWeight": "bold"}),
                    html.Div(symbol, style={"color": "#aaa", "fontSize": "12px"}),
                    html.Div(f"€{price:.2f}", style={"fontSize": "24px", "margin": "8px 0"}),
                    html.Div(f"RSI: {rsi_str}", style={
                        "fontSize": "20px", "color": color, "fontWeight": "bold"
                    })
                ], style={
                    "border": "2px solid #333", "borderRadius": "12px", 
                    "padding": "15px", "minWidth": "180px", "background": "#1e1e1e",
                    "color": "white", "textAlign": "center"
                }))
        
        status = f"🟢 LIVE {now_pt} PT | {ativos_ok}/{len(ASSETS)} ativos | 5s refresh"
        return cards, status
        
    except Exception:
        print("❌ ERRO callback update_live:")
        traceback.print_exc()
        return [], "Erro na atualização"

@app.callback(Output("ouro-chart", "figure"), Input("live-interval", "n_intervals"))
def update_ouro_chart(n):
    try:
        fig = go.Figure()
        
        # Ouro RSI
        symbol = "XAU/USD"
        if LIVE_DATA[symbol] and RSI_VALUES[symbol]:
            times = pd.date_range(end=datetime.now(PORTUGAL_TZ), periods=len(LIVE_DATA[symbol]), freq="30S")
            fig.add_trace(go.Scatter(
                x=times, y=[RSI_VALUES[symbol]] * len(LIVE_DATA[symbol]),
                mode="lines", name="RSI Ouro LIVE", line=dict(color="#ffaa00", width=4)
            ))
            
            # Linhas referência
            fig.add_hline(70, line_dash="dash", line_color="red", annotation_text="SOBRECOMPRADO")
            fig.add_hline(30, line_dash="dash", line_color="lime", annotation_text="SOBREVENDA")
        
        fig.update_layout(
            title="🪙 Ouro XAU/USD - RSI 14 LIVE", 
            yaxis=dict(range=[0,100]), height=400,
            template="plotly_dark", showlegend=True
        )
        
        return fig
        
    except Exception:
        print("❌ ERRO callback ouro_chart:")
        traceback.print_exc()
        fig = go.Figure()
        fig.update_layout(title="Erro gráfico", template="plotly_dark")
        return fig

if __name__ == "__main__":
    print("🚀 RSI LIVE TwelveData - REGISTA em twelvedata.com")
    print("ABRE: http://127.0.0.1:8050")
    app.run(debug=True)
