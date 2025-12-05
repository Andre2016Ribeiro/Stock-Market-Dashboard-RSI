@echo off
echo 🚀 Testando Webhook RSI - Flask localhost:5000
echo ==============================================
echo.

echo [1/14] Teste XAUUSD - Primeiro preco...
curl -X POST http://localhost:5000/webhook ^
  -H "Content-Type: application/json" ^
  -d "{\"ticker\":\"XAUUSD\",\"close\":\"2652.34\",\"time\":\"2025-12-04T09:55:00\"}"
echo.
timeout /t 2 /nobreak >nul

echo [2/14] XAUUSD - Segundo preco...
curl -X POST http://localhost:5000/webhook ^
  -H "Content-Type: application/json" ^
  -d "{\"ticker\":\"XAUUSD\",\"close\":\"2653.12\",\"time\":\"2025-12-04T09:55:30\"}"
echo.
timeout /t 2 /nobreak >nul

echo [3/14] EURUSD...
curl -X POST http://localhost:5000/webhook ^
  -H "Content-Type: application/json" ^
  -d "{\"ticker\":\"EURUSD\",\"close\":\"1.0850\",\"time\":\"2025-12-04T09:56:00\"}"
echo.
timeout /t 1 /nobreak >nul

echo [4/14] XAUUSD - Continua historico...
curl -X POST http://localhost:5000/webhook ^
  -H "Content-Type: application/json" ^
  -d "{\"ticker\":\"XAUUSD\",\"close\":\"2652.80\",\"time\":\"2025-12-04T09:56:30\"}"
echo.

echo ==============================================
echo ✅ Teste completo! Verifica:
echo 📊 Consola Flask (mensagens webhook recebidas)
echo 🌐 Browser: http://localhost:5000/dashboard
echo 📋 Status JSON: http://localhost:5000/status
echo.
echo PRONTO para TradingView! Copia o JSON acima para Alert.
pause
