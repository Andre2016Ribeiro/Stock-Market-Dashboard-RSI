import yfinance as yf
import pandas as pd

TICKER_OURO = "GC=F"

df = yf.download(
    tickers=TICKER_OURO,
    period="2d",
    interval="1m",
    progress=False,
)

print("shape:", df.shape)
print(df.tail())
