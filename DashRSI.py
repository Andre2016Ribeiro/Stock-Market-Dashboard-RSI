import yfinance as yf
import pandas as pd
from ta.momentum import RSIIndicator
from datetime import datetime
import pytz
import numpy as np

from dash import Dash, html, dcc
from dash.dependencies import Input, Output
import plotly.graph_objs as go

PORTUGAL_TZ = pytz.timezone("Europe/Lisbon")

ASSETS = {
    "GC=F": "Ouro",
    "SI=F": "Prata", 
    "BZ=F": "Brent",
    "NG=F": "Gás Natural",
    "AAPL": "Apple",
    "MSFT": "Microsoft",
}

WINDOW_RSI = 14
REFRESH_SECONDS = 15  # mais rápido: 15s

DATA_CACHE = {}

def fetch_live_data(ticker: str) -> tuple[pd.DataFrame, float]:
    """Histórico 1d 1m + preço LIVE atual"""
    try:
        # 1. Histórico para RSI (1d 1m)
        df = yf.download(
            tickers=ticker,
            period="1d",           # ✅ MENOS delay
            interval="1m",
            prepost=True,          # ✅ inclui pré/pós mercado
            progress=False,
            auto_adjust=False,     # ✅ mata warning
        )
        
        if df.empty:
            return pd.DataFrame(), np.nan

        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        df.index = df.index.tz_convert(PORTUGAL_TZ)

        # ✅ CORREÇÃO: close sempre Series 1D
        close = df["Close"].squeeze()  # achata qualquer shape (n,1)
        close = pd.Series(close.values, index=df.index, name="Close")
        
        rsi = RSIIndicator(close=close, window=WINDOW_RSI).rsi()
        df["RSI"] = rsi
        
        # 2. Preço LIVE atual (mais recente possível)
        stock = yf.Ticker(ticker)
        live_price = stock.fast_info["lastPrice"]  # ✅ LIVE
        
        return df.tail(100), live_price  # últimos 100 pontos
        
    except Exception as e:
        print(f"[ERRO] {ticker}: {e}")
        return pd.DataFrame(), np.nan

def update_cache():
    global DATA_CACHE
    novo = {}
    for ticker in ASSETS.keys():
        df, live_price = fetch_live_data(ticker)
        novo[ticker] = {"df": df, "live_price": live_price}
    DATA_CACHE = novo
    print(f"[INFO] Cache LIVE: {len(ASSETS)} ativos")

# DASH APP (igual)
app = Dash(__name__)
app.title = "RSI 14 LIVE - 1 Minuto"

app.layout = html.Div(
    style={"fontFamily": "Arial", "margin": "10px"},
    children=[
        html.H2("🔴 RSI 14 LIVE (1m) - Ouro + Ativos", style={"color": "#ff4d4f"}),
        html.Div(id="last-update"),
        
        html.Div(id="cards-container", style={
            "display": "flex", "flexWrap": "wrap", "gap": "10px", "marginBottom": "20px"
        }),
        
        html.Div([
            html.Label("Gráfico:"),
            dcc.Dropdown(
                id="asset-dropdown",
                options=[{"label": f"{nome} ({ticker})", "value": ticker} for ticker, nome in ASSETS.items()],
                value="GC=F",
                clearable=False,
                style={"width": "300px"},
            ),
        ], style={"marginBottom": "20px"}),
        
        dcc.Graph(id="price-chart", style={"height": "400px"}),
        dcc.Graph(id="rsi-chart", style={"height": "300px"}),
        
        dcc.Interval(id="interval-component", interval=REFRESH_SECONDS*1000, n_intervals=0),
    ],
)

@app.callback(
    Output("cards-container", "children"),
    Output("last-update", "children"),
    Input("interval-component", "n_intervals"),
)
def update_cards(n):
    update_cache()
    
    cards = []
    now_pt = datetime.now(PORTUGAL_TZ).strftime("%H:%M:%S")
    
    for ticker, nome in ASSETS.items():
        data = DATA_CACHE.get(ticker, {"df": pd.DataFrame(), "live_price": np.nan})
        df, live_price = data["df"], data["live_price"]
        
        if df.empty or pd.isna(live_price):
            rsi_str, price_str, color = "N/D", "-", "gray"
        else:
            rsi_val = float(df["RSI"].iloc[-1]) if not df["RSI"].isna().all() else np.nan
            rsi_str = f"{rsi_val:.1f}" if not pd.isna(rsi_val) else "N/D"
            price_str = f"{live_price:.2f}"
            
            color = "#ff4d4f" if rsi_val >= 70 else "#40a9ff" if rsi_val <= 30 else "#73d13d"
        
        cards.append(html.Div([
            html.Div(nome, style={"fontWeight": "bold"}),
            html.Div(ticker, style={"fontSize": "11px", "color": "#666"}),
            html.Div(f"€{price_str}", style={"fontSize": "18px", "marginTop": "5px"}),
            html.Div(f"RSI: {rsi_str}", style={
                "fontWeight": "bold", "color": color, "fontSize": "16px"
            }),
        ], style={
            "border": "2px solid #eee", "borderRadius": "10px", "padding": "15px",
            "minWidth": "160px", "background": "#f8f9fa", "textAlign": "center"
        }))
    
    return cards, f"🕐 {now_pt} PT | Refresh: {REFRESH_SECONDS}s"

@app.callback(
    Output("price-chart", "figure"),
    Output("rsi-chart", "figure"),
    Input("asset-dropdown", "value"),
    Input("interval-component", "n_intervals"),
)
def update_charts(ticker, n):
    data = DATA_CACHE.get(ticker, {"df": pd.DataFrame(), "live_price": np.nan})
    df, live_price = data["df"], data["live_price"]
    nome = ASSETS.get(ticker, ticker)
    
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="Sem dados")
        return fig, fig
    
    # Preço
    price_fig = go.Figure()
    price_fig.add_trace(go.Scatter(x=df.index, y=df["Close"], mode="lines", name="Preço"))
    if not pd.isna(live_price):
        price_fig.add_trace(go.Scatter(
            x=[df.index[-1]], y=[live_price], mode="markers+text",
            name="LIVE", marker=dict(size=12, color="red"), text=["LIVE"], textposition="top center"
        ))
    price_fig.update_layout(title=f"🪙 {nome} - 1m LIVE", xaxis_title="Hora PT", yaxis_title="Preço")
    
    # RSI
    rsi_fig = go.Figure()
    if not df["RSI"].isna().all():
        rsi_fig.add_trace(go.Scatter(x=df.index, y=df["RSI"], mode="lines", name="RSI 14"))
    rsi_fig.add_hline(70, line_dash="dash", line_color="red")
    rsi_fig.add_hline(30, line_dash="dash", line_color="blue")
    rsi_fig.update_layout(
        title="RSI 14 (1m)", xaxis_title="Hora PT", yaxis=dict(range=[0,100]), height=300
    )
    
    return price_fig, rsi_fig

if __name__ == "__main__":
    print("🚀 RSI 14 LIVE - 1m (Ouro + Ativos)")
    print("http://127.0.0.1:8050")
    app.run(debug=True)
