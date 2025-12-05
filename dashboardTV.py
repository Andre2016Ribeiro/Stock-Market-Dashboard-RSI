import yfinance as yf
import pandas as pd
from ta.momentum import RSIIndicator
from datetime import datetime
import pytz
import numpy as np

from dash import Dash, html, dcc
from dash.dependencies import Input, Output
import plotly.graph_objs as go
from flask import Flask, request, jsonify

PORTUGAL_TZ = pytz.timezone("Europe/Lisbon")

ASSETS = {
    "GC=F": "Ouro",
    "SI=F": "Prata",
    "BZ=F": "Brent",
    "NG=F": "Gás Natural",
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "SPX": "S&P 500",
    "EURUSD=X": "EUR/USD",
    "USDJPY=X": "USD/JPY"
}

WINDOW_RSI = 14
REFRESH_SECONDS = 15

DATA_CACHE = {}
LIVE_PRICES = {}  # armazenar preços live do webhook

def fetch_live_data(ticker: str) -> tuple[pd.DataFrame, float, datetime]:
    try:
        df = yf.download(
            tickers=ticker,
            period="1d",
            interval="1m",
            prepost=True,
            progress=False,
            auto_adjust=False,
        )

        if df.empty:
            return pd.DataFrame(), np.nan, None

        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        df.index = df.index.tz_convert(PORTUGAL_TZ)

        close = df["Close"].squeeze()
        close = pd.Series(close.values, index=df.index, name="Close")

        rsi = RSIIndicator(close=close, window=WINDOW_RSI).rsi()
        df["RSI"] = rsi

        stock = yf.Ticker(ticker)
        live_price = stock.fast_info.get("lastPrice", np.nan)
        price_time = df.index[-1]  # usar timestamp do último preço

        return df.tail(100), live_price, price_time

    except Exception as e:
        print(f"[ERRO] {ticker}: {e}")
        return pd.DataFrame(), np.nan, None

def update_cache():
    global DATA_CACHE
    novo = {}
    for ticker in ASSETS.keys():
        df, live_price, price_time = fetch_live_data(ticker)
        # Substitui preço e hora pelo live do webhook se existir
        if ticker in LIVE_PRICES:
            live_price = LIVE_PRICES[ticker]["price"]
            price_time_str = LIVE_PRICES[ticker].get("time")
            if price_time_str:
                price_time = datetime.fromisoformat(price_time_str).astimezone(PORTUGAL_TZ)
        novo[ticker] = {"df": df, "live_price": live_price, "price_time": price_time}
    DATA_CACHE = novo
    print(f"[INFO] Cache LIVE atualizada: {len(ASSETS)} ativos")

# Cálculo taxa USD/EUR para converter
def get_usd_to_eur():
    try:
        eur_usd = yf.Ticker("EURUSD=X").history(period="1d", interval="5m")
        if not eur_usd.empty:
            last = eur_usd["Close"].iloc[-1]
            return 1 / last
    except:
        return 0.92  # fallback
    return 0.92

USD_TO_EUR = get_usd_to_eur()

server = Flask(__name__)

@server.route('/webhook', methods=['POST'])
def webhook():
    data = request.json
    ticker = data.get('ticker')
    price = data.get('close')
    time_str = data.get('time')
    if ticker and price:
        try:
            price_float = float(price)
        except:
            price_float = np.nan
        LIVE_PRICES[ticker] = {
            'price': price_float,
            'time': time_str
        }
        print(f"[WEBHOOK] {ticker} preço {price_float} horas {time_str}")
        return jsonify({"status": "ok"}), 200  
    return jsonify({"status": "error", "message": "ticker or price missing"}), 400

app = Dash(__name__, server=server)
app.title = "RSI 14 LIVE com Webhook e YFinance"

app.layout = html.Div(
    style={"fontFamily": "Arial", "margin": "10px"},
    children=[
        html.H2("🔴 RSI 14 LIVE - Ouro, Commodities, SP500 e Forex", style={"color": "#ff4d4f"}),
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
    global USD_TO_EUR
    USD_TO_EUR = get_usd_to_eur()
    update_cache()
    
    cards = []
    now_pt = datetime.now(PORTUGAL_TZ).strftime("%H:%M:%S")
    
    for ticker, nome in ASSETS.items():
        data = DATA_CACHE.get(ticker, {"df": pd.DataFrame(), "live_price": np.nan, "price_time": None})
        df, live_price, price_time = data["df"], data["live_price"], data["price_time"]

        # Tempo do preço ao vivo
        if price_time:
            price_time_str = price_time.strftime("%H:%M:%S")
        else:
            price_time_str = "-"
        
        # Preço em USD e em EUR (converte se não EURUSD)
        price_usd = live_price if not pd.isna(live_price) else np.nan
        
        if ticker == "EURUSD=X":
            price_eur = 1.0  # EUR/USD é sempre 1 EUR
        elif pd.isna(price_usd):
            price_eur = np.nan
        else:
            price_eur = price_usd * USD_TO_EUR
        
        if df.empty or pd.isna(price_usd):
            rsi_str, price_str, color = "N/D", "-", "gray"
        else:
            rsi_val = float(df["RSI"].iloc[-1]) if not df["RSI"].isna().all() else np.nan
            rsi_str = f"{rsi_val:.1f}" if not pd.isna(rsi_val) else "N/D"
            price_str = f"{price_usd:.2f}"
            
            color = "#ff4d4f" if rsi_val >= 70 else "#40a9ff" if rsi_val <= 30 else "#73d13d"
        
        cards.append(html.Div([
            html.Div(nome, style={"fontWeight": "bold"}),
            html.Div(ticker, style={"fontSize": "11px", "color": "#666"}),
            html.Div(f"USD ${price_str} / EUR €{price_eur:.2f}", style={"fontSize": "18px", "marginTop": "5px"}),
            html.Div(f"RSI: {rsi_str}", style={
                "fontWeight": "bold", "color": color, "fontSize": "16px"
            }),
            html.Div(f"Hora do preço: {price_time_str} PT", style={"fontSize": "12px", "color": "#999", "marginTop": "4px"})
        ], style={
            "border": "2px solid #eee", "borderRadius": "10px", "padding": "15px",
            "minWidth": "180px", "background": "#f8f9fa", "textAlign": "center"
        }))
    
    return cards, f"🕐 {now_pt} PT | Atualização: {REFRESH_SECONDS}s"

@app.callback(
    Output("price-chart", "figure"),
    Output("rsi-chart", "figure"),
    Input("asset-dropdown", "value"),
    Input("interval-component", "n_intervals"),
)
def update_charts(ticker, n):
    data = DATA_CACHE.get(ticker, {"df": pd.DataFrame(), "live_price": np.nan, "price_time": None})
    df, live_price = data["df"], data["live_price"]
    nome = ASSETS.get(ticker, ticker)
    
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="Sem dados")
        return fig, fig
    
    price_fig = go.Figure()
    price_fig.add_trace(go.Scatter(x=df.index, y=df["Close"], mode="lines", name="Preço"))
    if not pd.isna(live_price):
        price_fig.add_trace(go.Scatter(
            x=[df.index[-1]], y=[live_price], mode="markers+text",
            name="LIVE", marker=dict(size=12, color="red"), text=["LIVE"], textposition="top center"
        ))
    price_fig.update_layout(title=f"🪙 {nome} - 1m LIVE", xaxis_title="Hora PT", yaxis_title="Preço")
    
    rsi_fig = go.Figure()
    if not df["RSI"].isna().all():
        rsi_fig.add_trace(go.Scatter(x=df.index, y=df["RSI"], mode="lines", name="RSI 14"))
    rsi_fig.add_hline(70, line_dash="dash", line_color="red")
    rsi_fig.add_hline(30, line_dash="dash", line_color="blue")
    rsi_fig.update_layout(
        title="RSI 14 (1m)", xaxis_title="Hora PT", yaxis=dict(range=[0, 100]), height=300
    )
    
    return price_fig, rsi_fig

if __name__ == "__main__":
    print("🚀 Dashboard RSI LIVE com webhook TradingView para live price + yfinance para histórico e RSI")
    print("http://127.0.0.1:8050")
    app.run(debug=True)
