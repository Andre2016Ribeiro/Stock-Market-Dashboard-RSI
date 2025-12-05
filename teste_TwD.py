import requests

API_KEY = "65e66666387e4d9c9af7d8e2bc4035f5"

for symbol in ["XAU/USD", "XAG/USD", "UKOIL", "NG", "EUR/USD"]:
    url = f"https://api.twelvedata.com/quote?symbol={symbol}&apikey={API_KEY}"
    r = requests.get(url, timeout=5)
    print(symbol, "->", r.status_code, r.text[:120])
