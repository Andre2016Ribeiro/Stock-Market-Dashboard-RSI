from flask import Flask, request, jsonify
import pandas as pd
from ta.momentum import RSIIndicator
from datetime import datetime
import pytz
import threading
import time

app = Flask(__name__)

PORTUGAL_TZ = pytz.timezone("Europe/Lisbon")

# ✅ INICIALIZA COMO LISTAS VAZIAS
RSI_DATA = {
    "XAUUSD": {"prices": [], "rsi": None},
    "XAGUSD": {"prices": [], "rsi": None},
    "UKOIL": {"prices": [], "rsi": None},
    "NGAS": {"prices": [], "rsi": None},
    "EURUSD": {"prices": [], "rsi": None}
}

@app.route('/webhook', methods=['POST'])
def webhook():
    """Recebe alertas TradingView"""
    try:
        data = request.json
        print(f"📨 Webhook: {data}")
        
        symbol = data.get('ticker', 'UNKNOWN').upper()
        price_str = data.get('close', '0')
        
        # ✅ CONVERTE PRICE COM SECURITY CHECK
        try:
            price = float(price_str) if price_str else 0.0
        except (ValueError, TypeError):
            print(f"❌ Preço inválido: {price_str}")
            return jsonify({"status": "error", "price": price_str}), 400
        
        if symbol in RSI_DATA:
            RSI_DATA[symbol]["prices"].append(price)
            if len(RSI_DATA[symbol]["prices"]) > 50:
                RSI_DATA[symbol]["prices"] = RSI_DATA[symbol]["prices"][-50:]
            
            # RSI 14
            prices = pd.Series(RSI_DATA[symbol]["prices"])
            if len(prices) >= 14:
                rsi = RSIIndicator(close=prices, window=14).rsi().iloc[-1]
                RSI_DATA[symbol]["rsi"] = float(rsi)
                print(f"✅ {symbol}: €{price:.2f} | RSI {rsi:.1f}")
            else:
                print(f"⏳ {symbol}: €{price:.2f} | {len(prices)}/14 pontos")
        
        return jsonify({"status": "ok", "symbol": symbol, "price": price}), 200
        
    except Exception as e:
        print(f"❌ Erro webhook: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/dashboard')
def dashboard():
    """Dashboard HTML"""
    html = """
    <html><head><title>RSI LIVE TradingView</title>
    <meta http-equiv="refresh" content="10">
    <style>
    body{font-family:Arial;background:#1a1a1a;color:white;padding:20px;margin:0}
    .card{border:2px solid #444;border-radius:10px;padding:15px;margin:10px;display:inline-block;width:220px;background:#2a2a2a;text-align:center;box-shadow:0 4px 8px rgba(0,0,0,0.3)}
    .rsi70{color:#ff4444;font-weight:bold}.rsi30{color:#44ff44;font-weight:bold}.rsi50{color:#4444ff;font-weight:bold}
    .header{font-size:28px;margin-bottom:20px;text-align:center;color:#ffaa00}
    .time{font-size:14px;color:#aaa;text-align:center;margin-top:20px}
    </style></head><body>
    """
    
    html += "<div class='header'>🔴 RSI 14 LIVE - TradingView Webhook</div>"
    
    for symbol, data in RSI_DATA.items():
        prices = data["prices"]
        rsi = data["rsi"]
        
        # ✅ TRATA NONE SAFELY
        last_price = prices[-1] if prices else 0.0
        rsi_display = f"{rsi:.1f}" if rsi is not None else "N/D"
        
        rsi_class = "rsi70" if rsi and rsi >= 70 else "rsi30" if rsi and rsi <= 30 else "rsi50"
        
        html += f"""
        <div class="card">
            <div style="font-size:22px;font-weight:bold">{symbol}</div>
            <div style="font-size:26px;margin:10px 0;color:#4ade80">€{last_price:.2f}</div>
            <div class="{rsi_class}" style="font-size:24px">RSI: {rsi_display}</div>
            <div style="font-size:12px;color:#aaa;margin-top:8px">{len(prices)} pts</div>
        </div>
        """
    
    html += f"""
    <div class="time">
        🕐 {datetime.now(PORTUGAL_TZ).strftime('%Y-%m-%d %H:%M:%S')} PT<br>
        <a href="/dashboard" style="color:#4a90e2">🔄 Refresh</a> | 
        <a href="/status" style="color:#aaa">Status</a>
    </div></body></html>
    """
    return html

@app.route('/status')
def status():
    """Status API"""
    return jsonify({
        "ativos": RSI_DATA,
        "timestamp": datetime.now(PORTUGAL_TZ).isoformat()
    })

def print_dashboard():
    """Consola live"""
    while True:
        try:
            print(f"\n📊 DASHBOARD {datetime.now(PORTUGAL_TZ).strftime('%H:%M:%S')} PT")
            print("-" * 60)
            for symbol, data in RSI_DATA.items():
                prices = data["prices"]
                rsi = data["rsi"]
                
                if prices:
                    price = prices[-1]
                    rsi_str = f"{rsi:.1f}" if rsi is not None else "N/D"
                    status = "🔴" if rsi and rsi >= 70 else "🟢" if rsi and rsi <= 30 else "⚪"
                    print(f"{status} {symbol:6}: €{price:7.2f} | RSI {rsi_str:>5}")
                else:
                    print(f"⏳ {symbol:6}: aguardando...")
            time.sleep(10)
        except KeyboardInterrupt:
            break

if __name__ == "__main__":
    print("🚀 TradingView Webhook RSI LIVE")
    print("📡 Webhook: http://localhost:5000/webhook")
    print("🌐 Dashboard: http://localhost:5000/dashboard")
    print("📊 Consola + Status: http://localhost:5000/status")
    print("="*60)
    
    # Thread consola
    thread_dash = threading.Thread(target=print_dashboard, daemon=True)
    thread_dash.start()
    
    app.run(host='0.0.0.0', port=5000, debug=True)
