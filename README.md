# TradeX — Advanced Paper Trading App

## What's new in this version

### 7 major features added:

1. **Beginner / Advanced Mode Toggle**
   - Navbar toggle switches instantly between modes
   - Beginner: plain English labels, hover tooltips, Greeks hidden
   - Advanced: Delta, IV, OI change, full metrics visible
   - Mode saved per user to DB, persists across sessions
   - Guided onboarding flow on first login

2. **Risk Management**
   - `/risk-settings` page with daily loss limit, max trade loss, daily trade count limit
   - All limits enforced on every `/api/place_trade` call
   - Real-time P&L bar on dashboard showing % of daily limit used
   - Auto stop-loss set on every order at max_trade_loss level
   - Alerts panel (bell icon) shows real-time warnings

3. **Visual Strategy Builder** (`/strategy/builder`)
   - Quick-load templates: Straddle, Strangle, Iron Condor, Bull Call Spread, Bear Put, Covered Call
   - Plain English explanation card per template
   - Live payoff chart updates 500ms after any input change
   - Max Profit / Max Loss / Breakeven metrics shown
   - Margin estimate shown before save (calls `/api/margin_estimate`)

4. **Margin Calculator**
   - Pre-order margin estimate in strategy builder and trade_options
   - Breakdown by leg (BUY legs: premium × qty × 100; SELL legs: strike × 10% + premium)
   - Standalone tool in Risk Settings page
   - Estimate flag shown with "check with broker" disclaimer

5. **Enhanced Option Chain** (`/options`)
   - Colour-coded OI (green=high, amber=medium, grey=low)
   - OI change with ▲/▼ arrows
   - ATM strike highlighted with gold star
   - Heatmap view toggle (call OI vs put OI visual bars)
   - Greeks (Delta, IV) shown in Advanced mode only
   - Auto-refreshes every 5 seconds

6. **Backtesting Engine** (`/backtest`)
   - Simulate: Straddle, Strangle, Iron Condor, Bull Call Spread, Covered Call
   - Filter by symbol and date range
   - Stats: win rate, total P&L, max drawdown, avg win/loss, profit factor, max consecutive losses
   - Equity curve chart
   - Last 20 trades table

7. **Discipline Tools**
   - Daily loss limit lock (trading blocked when hit)
   - Daily trade count limit
   - Cooldown timer: 15 min pause after 3 losses >₹500 in 30 min
   - No streaks, no push nudges, no gamification
   - Discipline status bar on every dashboard page load
   - All checks enforced server-side (not just UI)

## File structure

```
tradex/
├── app.py                  # Flask backend — all routes & APIs
├── requirements.txt
├── README.md
└── templates/
    ├── onboarding.html     # NEW — guided first-login tour
    ├── dashboard.html      # Updated — mode toggle, alerts, discipline bar
    ├── risk_settings.html  # NEW — limits form, margin calc, discipline info
    ├── backtest.html       # NEW — strategy simulator
    ├── options.html        # Updated — OI heatmap, colour coding, Greeks
    ├── strategy_builder.html # Updated — templates, margin, plain English
    ├── trade_options.html  # Updated — margin preview, stop loss, discipline check
    ├── portfolio.html      # Updated — trade history, P&L summary
    ├── login.html          # (unchanged)
    ├── register.html       # (unchanged)
    ├── questionnaire.html  # (unchanged)
    ├── strategy.html       # (unchanged)
    ├── strategy_detail.html # (unchanged)
    └── stock.html          # (unchanged)
```

## Running locally

```bash
pip install -r requirements.txt
python app.py
# Visit http://localhost:10000
```

## Deploying on Render

1. Push to GitHub
2. Create new Web Service on render.com
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Set env var: `SECRET_KEY=your-secret-key`

## New API endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/set_mode` | POST | Switch beginner/advanced mode |
| `/api/place_trade` | POST | Place order with discipline checks |
| `/api/alerts` | GET | Get unread alerts |
| `/api/alerts/clear` | POST | Mark alerts as seen |
| `/api/discipline_status` | GET | Real-time limits status |
| `/api/margin_estimate` | POST | Pre-order margin by leg |
| `/api/option_chain/<symbol>` | GET | Full chain with Greeks |
| `/api/backtest` | POST | Run historical simulation |
| `/api/calculate_strategy` | POST | Payoff + metrics + margin |
| `/api/save_strategy` | POST | Save to DB |
