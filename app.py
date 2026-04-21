from flask import Flask, render_template, redirect, url_for, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
import random
import json
from datetime import datetime, timedelta



app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SECRET_KEY'] = 'supersecretkey'

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@app.template_filter('from_json')
def from_json_filter(s):
    import json
    try:
        return json.loads(s)
    except Exception:
        return []

# ==========================
# MODELS
# ==========================

class User(UserMixin, db.Model):
    id                = db.Column(db.Integer, primary_key=True)
    username          = db.Column(db.String(150), unique=True, nullable=False)
    password          = db.Column(db.String(150), nullable=False)
    risk_level        = db.Column(db.String(50))
    income            = db.Column(db.String(50))
    purpose           = db.Column(db.String(100))
    experience        = db.Column(db.String(50))
    ui_mode           = db.Column(db.String(20), default='beginner')
    daily_loss_limit  = db.Column(db.Float, default=5000.0)
    max_trade_loss    = db.Column(db.Float, default=2000.0)
    daily_trade_limit = db.Column(db.Integer, default=10)
    cooldown_enabled  = db.Column(db.Boolean, default=True)


class Strategy(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(100))
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'))
    legs_data  = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Trade(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'))
    symbol     = db.Column(db.String(20))
    action     = db.Column(db.String(10))
    quantity   = db.Column(db.Integer)
    price      = db.Column(db.Float)
    pnl        = db.Column(db.Float, default=0.0)
    stop_loss  = db.Column(db.Float)
    timestamp  = db.Column(db.DateTime, default=datetime.utcnow)
    closed     = db.Column(db.Boolean, default=False)


class Alert(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'))
    message    = db.Column(db.String(300))
    alert_type = db.Column(db.String(30))
    seen       = db.Column(db.Boolean, default=False)
    timestamp  = db.Column(db.DateTime, default=datetime.utcnow)


with app.app_context():
    db.create_all()


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ==========================
# SIMULATED MARKET DATA
# ==========================

prices = {
    "AAPL": 150.0, "TSLA": 700.0, "NIFTY50": 18000.0,
    "RELIANCE": 2400.0, "GOOGLE": 2800.0
}


def generate_historical(base, days=365, volatility=0.015):
    data = []
    price = base
    start = datetime.now() - timedelta(days=days)
    for i in range(days):
        change = price * volatility * random.gauss(0, 1)
        price = round(max(price + change, 1), 2)
        date = (start + timedelta(days=i)).strftime('%Y-%m-%d')
        data.append({'date': date, 'close': price})
    return data


historical_data = {sym: generate_historical(p) for sym, p in prices.items()}


def simulate_prices():
    for stock in prices:
        prices[stock] += random.uniform(-1, 1) + random.uniform(-0.5, 0.5)
        prices[stock] = round(prices[stock], 2)


# ==========================
# HELPERS
# ==========================

def get_daily_pnl(user_id):
    today = datetime.utcnow().date()
    trades = Trade.query.filter_by(user_id=user_id).filter(
        Trade.timestamp >= datetime(today.year, today.month, today.day)
    ).all()
    return sum(t.pnl for t in trades)


def get_daily_trade_count(user_id):
    today = datetime.utcnow().date()
    return Trade.query.filter_by(user_id=user_id).filter(
        Trade.timestamp >= datetime(today.year, today.month, today.day)
    ).count()


def check_cooldown(user_id):
    recent_bad = Trade.query.filter_by(user_id=user_id, closed=True).filter(
        Trade.timestamp >= datetime.utcnow() - timedelta(minutes=30),
        Trade.pnl < -500
    ).count()
    if recent_bad >= 3:
        last = Trade.query.filter_by(user_id=user_id).order_by(Trade.timestamp.desc()).first()
        if last:
            elapsed = (datetime.utcnow() - last.timestamp).total_seconds()
            return int(max(0, 900 - elapsed))
    return 0


def create_alert(user_id, message, alert_type='warning'):
    alert = Alert(user_id=user_id, message=message, alert_type=alert_type)
    db.session.add(alert)
    db.session.commit()


def calc_margin(legs):
    total = 0
    for leg in legs:
        try:
            premium = float(leg.get('premium', 0))
            qty = int(leg.get('quantity', 1))
            strike = float(leg.get('strike', 0))
            pos = leg.get('position', 'BUY')
            if pos == 'SELL':
                total += (strike * 0.1 + premium) * qty * 100
            else:
                total += premium * qty * 100
        except Exception:
            pass
    return round(total * 1.2, 2)


# ==========================
# AUTH ROUTES
# ==========================

@app.route('/')
def index():
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            return render_template('register.html', error="Username already taken")
        user = User(username=username, password=password)
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            login_user(user)
            return redirect(url_for('questionnaire') if not user.risk_level else url_for('dashboard'))
        return render_template('login.html', error="Invalid credentials")
    return render_template('login.html')


@app.route('/questionnaire', methods=['GET', 'POST'])
@login_required
def questionnaire():
    if request.method == 'POST':
        current_user.income = request.form.get('income')
        current_user.purpose = request.form.get('purpose')
        current_user.experience = request.form.get('experience')
        current_user.risk_level = request.form.get('risk')
        current_user.ui_mode = 'advanced' if request.form.get('experience') == 'expert' else 'beginner'
        db.session.commit()
        return redirect(url_for('onboarding'))
    return render_template('questionnaire.html')


@app.route('/onboarding')
@login_required
def onboarding():
    return render_template('onboarding.html', user=current_user)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# ==========================
# CORE PAGE ROUTES
# ==========================

@app.route('/dashboard')
@login_required
def dashboard():
    simulate_prices()
    alerts = Alert.query.filter_by(user_id=current_user.id, seen=False).order_by(Alert.timestamp.desc()).limit(5).all()
    daily_pnl = get_daily_pnl(current_user.id)
    trade_count = get_daily_trade_count(current_user.id)
    cooldown_secs = check_cooldown(current_user.id) if current_user.cooldown_enabled else 0
    return render_template('dashboard.html', prices=prices, user=current_user,
                           alerts=alerts, daily_pnl=round(daily_pnl, 2),
                           trade_count=trade_count, cooldown_secs=cooldown_secs)


@app.route('/api/prices')
@login_required
def api_prices():
    simulate_prices()
    daily_pnl = get_daily_pnl(current_user.id)
    if daily_pnl < -current_user.daily_loss_limit:
        create_alert(current_user.id, f"Daily loss limit hit: ₹{abs(daily_pnl):.0f} lost today.", 'danger')
    return jsonify(prices)


@app.route('/stock/<symbol>')
@login_required
def stock_page(symbol):
    simulate_prices()
    price = prices.get(symbol)
    if price is None:
        return "Stock not found", 404
    return render_template('stock.html', symbol=symbol, price=price, user=current_user)


@app.route('/options')
@login_required
def options():
    return render_template('options.html', user=current_user)


@app.route('/strategy')
@login_required
def strategy():
    return render_template('strategy.html')


@app.route('/strategy/builder')
@login_required
def strategy_builder():
    return render_template('strategy_builder.html', user=current_user)


@app.route('/strategy/<name>')
@login_required
def strategy_detail(name):
    return render_template('strategy_detail.html', name=name)


@app.route('/portfolio')
@login_required
def portfolio():
    strategies = Strategy.query.filter_by(user_id=current_user.id).all()
    trades = Trade.query.filter_by(user_id=current_user.id).order_by(Trade.timestamp.desc()).all()

    closed_trades = [t for t in trades if t.closed]
    open_trades   = [t for t in trades if not t.closed]
    total_pnl     = round(sum(t.pnl for t in closed_trades), 2)

    wins   = len([t for t in closed_trades if t.pnl > 0])
    losses = len([t for t in closed_trades if t.pnl <= 0])
    total  = wins + losses
    win_rate = round(wins / total * 100, 1) if total else 0

    # JSON-serialisable version for the JS live update
    trades_json = json.dumps([{
        'id':        t.id,
        'symbol':    t.symbol,
        'action':    t.action,
        'quantity':  t.quantity,
        'price':     t.price,
        'pnl':       t.pnl,
        'stop_loss': t.stop_loss,
        'closed':    t.closed,
        'date':      t.timestamp.strftime('%d %b')
    } for t in trades])

    return render_template(
        'portfolio.html',
        strategies  = strategies,
        trades      = trades[:30],   # pass ORM objects for Jinja
        total_pnl   = total_pnl,
        trades_json = trades_json,   # pass serialised JSON for JS
        win_rate    = win_rate,
        wins        = wins,
        losses      = losses
    )


@app.route("/trade-options/<symbol>")
@login_required
def trade_options(symbol):
    return render_template("trade_options.html", symbol=symbol, user=current_user)


# ==========================
# NEW FEATURE ROUTES
# ==========================

@app.route('/backtest')
@login_required
def backtest():
    return render_template('backtest.html', symbols=list(prices.keys()), user=current_user)


@app.route('/risk-settings', methods=['GET', 'POST'])
@login_required
def risk_settings():
    if request.method == 'POST':
        current_user.daily_loss_limit = float(request.form.get('daily_loss_limit', 5000))
        current_user.max_trade_loss   = float(request.form.get('max_trade_loss', 2000))
        current_user.daily_trade_limit = int(request.form.get('daily_trade_limit', 10))
        current_user.cooldown_enabled = 'cooldown_enabled' in request.form
        db.session.commit()
        return redirect(url_for('risk_settings'))
    return render_template('risk_settings.html', user=current_user,
                           daily_pnl=round(get_daily_pnl(current_user.id), 2),
                           trade_count=get_daily_trade_count(current_user.id),
                           cooldown_secs=check_cooldown(current_user.id))


# ==========================
# API ROUTES
# ==========================

@app.route('/api/set_mode', methods=['POST'])
@login_required
def set_mode():
    data = request.get_json()
    current_user.ui_mode = data.get('mode', 'beginner')
    db.session.commit()
    return jsonify({'mode': current_user.ui_mode})


@app.route('/api/place_trade', methods=['POST'])
@login_required
def place_trade():
    data = request.get_json()
    symbol    = data.get('symbol')
    action    = data.get('action', 'BUY')
    quantity  = int(data.get('quantity', 1))
    stop_loss = data.get('stop_loss')
    price     = prices.get(symbol, 0)

    daily_pnl   = get_daily_pnl(current_user.id)
    trade_count = get_daily_trade_count(current_user.id)

    if daily_pnl < -current_user.daily_loss_limit:
        return jsonify({'error': 'Daily loss limit reached. Trading locked for today.', 'blocked': True}), 403
    if trade_count >= current_user.daily_trade_limit:
        return jsonify({'error': f'Daily trade limit ({current_user.daily_trade_limit}) reached.', 'blocked': True}), 403
    cooldown = check_cooldown(current_user.id)
    if cooldown > 0 and current_user.cooldown_enabled:
        return jsonify({'error': f'Cooldown active. {cooldown}s remaining.', 'blocked': True, 'cooldown': cooldown}), 403

    trade = Trade(user_id=current_user.id, symbol=symbol, action=action,
                  quantity=quantity, price=price,
                  stop_loss=float(stop_loss) if stop_loss else price * 0.97)
    db.session.add(trade)
    db.session.commit()
    return jsonify({'message': f'{action} order placed for {symbol} at ₹{price}', 'trade_id': trade.id})


@app.route('/api/alerts')
@login_required
def get_alerts():
    alerts = Alert.query.filter_by(user_id=current_user.id, seen=False).order_by(Alert.timestamp.desc()).limit(10).all()
    return jsonify([{'id': a.id, 'message': a.message, 'type': a.alert_type,
                     'time': a.timestamp.strftime('%H:%M')} for a in alerts])


@app.route('/api/alerts/clear', methods=['POST'])
@login_required
def clear_alerts():
    Alert.query.filter_by(user_id=current_user.id, seen=False).update({'seen': True})
    db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/close_trade', methods=['POST'])
@login_required
def close_trade():
    data     = request.get_json()
    trade_id = data.get('trade_id')
    realised = float(data.get('pnl', 0))

    trade = Trade.query.filter_by(id=trade_id, user_id=current_user.id).first()
    if not trade:
        return jsonify({'error': 'Trade not found'}), 404
    if trade.closed:
        return jsonify({'error': 'Trade already closed'}), 400

    trade.pnl    = round(realised, 2)
    trade.closed = True
    db.session.commit()

    if realised < 0:
        create_alert(current_user.id,
                     f'Position closed with loss: ₹{abs(realised):.2f} on {trade.symbol}',
                     'danger')
    else:
        create_alert(current_user.id,
                     f'Position closed with profit: ₹{realised:.2f} on {trade.symbol}',
                     'info')

    return jsonify({'message': f'Trade closed. P&L: ₹{realised:.2f}', 'ok': True})


@app.route('/api/discipline_status')
@login_required
def discipline_status():
    daily_pnl   = get_daily_pnl(current_user.id)
    trade_count = get_daily_trade_count(current_user.id)
    cooldown    = check_cooldown(current_user.id) if current_user.cooldown_enabled else 0
    locked = (daily_pnl < -current_user.daily_loss_limit or
              trade_count >= current_user.daily_trade_limit)
    return jsonify({
        'daily_pnl': round(daily_pnl, 2),
        'trade_count': trade_count,
        'daily_loss_limit': current_user.daily_loss_limit,
        'daily_trade_limit': current_user.daily_trade_limit,
        'cooldown_secs': cooldown,
        'locked': locked,
        'pnl_pct': round(abs(daily_pnl) / current_user.daily_loss_limit * 100, 1) if current_user.daily_loss_limit else 0
    })


@app.route('/api/calculate_strategy', methods=['POST'])
@login_required
def calculate_strategy():
    data  = request.get_json()
    legs  = data.get("legs", [])
    base  = float(data.get("base_price", prices.get("NIFTY50", 18000)))
    spots = [round(base * (0.8 + i * 0.004), 2) for i in range(101)]
    pnl_values = []
    for spot in spots:
        total = 0
        for leg in legs:
            try:
                K = float(leg["strike"]); p = float(leg["premium"])
                q = int(leg["quantity"])
                intrinsic = max(0, spot - K) if leg["type"] == "CALL" else max(0, K - spot)
                v = (intrinsic - p) * (-1 if leg["position"] == "SELL" else 1)
                total += v * q
            except Exception:
                pass
        pnl_values.append(round(total, 2))

    max_p = max(pnl_values); max_l = min(pnl_values)
    bes = [round(spots[i], 2) for i in range(1, len(pnl_values))
           if (pnl_values[i-1] < 0 <= pnl_values[i]) or (pnl_values[i-1] > 0 >= pnl_values[i])]

    return jsonify({"spot": spots, "pnl": pnl_values,
                    "max_profit": max_p, "max_loss": max_l,
                    "breakevens": bes, "margin_required": calc_margin(legs)})


@app.route('/api/save_strategy', methods=['POST'])
@login_required
def save_strategy():
    data = request.get_json()
    name = data.get("name"); legs = data.get("legs")
    if not name or not legs:
        return jsonify({"error": "Invalid data"}), 400
    s = Strategy(name=name, user_id=current_user.id, legs_data=json.dumps(legs))
    db.session.add(s); db.session.commit()
    return jsonify({"message": "Strategy saved successfully"})


@app.route('/api/margin_estimate', methods=['POST'])
@login_required
def margin_estimate():
    legs = request.get_json().get('legs', [])
    breakdown = []
    for i, leg in enumerate(legs):
        try:
            p = float(leg.get('premium', 0)); q = int(leg.get('quantity', 1))
            k = float(leg.get('strike', 0)); pos = leg.get('position', 'BUY')
            m = ((k * 0.1 + p) * q * 100 if pos == 'SELL' else p * q * 100) * 1.2
            breakdown.append({'leg': i+1, 'type': leg.get('type','CALL'),
                               'position': pos, 'strike': k, 'margin': round(m, 2)})
        except Exception:
            pass
    return jsonify({'total_margin': calc_margin(legs), 'breakdown': breakdown})


@app.route('/api/option_chain/<symbol>')
@login_required
def option_chain(symbol):
    spot = prices.get(symbol, 18000)
    atm  = round(spot / 50) * 50
    strikes = [atm + (i - 5) * 50 for i in range(11)]
    chain = []
    for strike in strikes:
        dist = abs(strike - spot)
        civ = round(15 + dist / spot * 100 + random.uniform(-1,1), 2)
        piv = round(16 + dist / spot * 100 + random.uniform(-1,1), 2)
        coi = int(random.uniform(500,5000)*(1-min(dist/spot,0.9)))
        poi = int(random.uniform(500,5000)*(1-min(dist/spot,0.9)))
        chain.append({
            'strike': strike, 'is_atm': strike == atm,
            'call': {'premium': round(max(0,spot-strike)+civ*0.5*random.uniform(0.9,1.1),2),
                     'iv': civ, 'oi': coi, 'oi_change': int(random.uniform(-200,400)),
                     'delta': round(min(1,max(0, 0.5-(strike-spot)/spot)),3),
                     'volume': int(coi*random.uniform(0.1,0.3))},
            'put':  {'premium': round(max(0,strike-spot)+piv*0.5*random.uniform(0.9,1.1),2),
                     'iv': piv, 'oi': poi, 'oi_change': int(random.uniform(-200,400)),
                     'delta': round(max(-1,min(0,-0.5+(strike-spot)/spot)),3),
                     'volume': int(poi*random.uniform(0.1,0.3))}
        })
    return jsonify({'spot': spot, 'chain': chain, 'atm': atm})


@app.route('/api/backtest', methods=['POST'])
@login_required
def run_backtest():
    data          = request.get_json()
    symbol        = data.get('symbol', 'NIFTY50')
    strategy_type = data.get('strategy', 'straddle')
    start_date    = data.get('start_date', '')
    end_date      = data.get('end_date', '')
    premium       = float(data.get('premium', 50))

    hist = historical_data.get(symbol, historical_data['NIFTY50'])
    if start_date and end_date:
        hist = [d for d in hist if start_date <= d['date'] <= end_date]
    if len(hist) < 30:
        return jsonify({'error': 'Not enough data for range'}), 400

    equity = 0; wins = 0; losses = 0; peak = 0; max_dd = 0
    max_cl = 0; cl = 0; equity_curve = []; results = []

    for i in range(0, len(hist) - 21, 21):
        entry = hist[i]['close']; expiry = hist[i+21]['close']
        strike = round(entry / 50) * 50

        if strategy_type == 'straddle':
            pnl = abs(expiry - strike) - 2 * premium
        elif strategy_type == 'strangle':
            pnl = max(0, expiry-(strike+50))-premium + max(0,(strike-50)-expiry)-premium
        elif strategy_type == 'iron_condor':
            pnl = (premium - max(0, expiry-(strike+50)) - max(0,(strike-50)-expiry))
        elif strategy_type == 'bull_call':
            pnl = min(max(0, expiry-strike), 50) - premium
        else:
            pnl = (expiry - entry) + max(0, premium - max(0, expiry-strike))

        pnl = round(pnl, 2); equity += pnl
        if pnl > 0: wins += 1; cl = 0
        else: losses += 1; cl += 1; max_cl = max(max_cl, cl)
        if equity > peak: peak = equity
        max_dd = max(max_dd, peak - equity)
        equity_curve.append({'date': hist[i]['date'], 'equity': round(equity,2), 'pnl': pnl})
        results.append({'date': hist[i]['date'], 'entry': entry, 'expiry': expiry, 'pnl': pnl})

    tt = wins + losses
    win_pnl  = sum(r['pnl'] for r in results if r['pnl'] > 0)
    loss_pnl = sum(r['pnl'] for r in results if r['pnl'] < 0)
    return jsonify({
        'equity_curve': equity_curve,
        'trades': results[-20:],
        'stats': {
            'total_trades': tt, 'wins': wins, 'losses': losses,
            'win_rate': round(wins/tt*100,1) if tt else 0,
            'total_pnl': round(equity,2),
            'max_drawdown': round(max_dd,2),
            'avg_win': round(win_pnl/max(wins,1),2),
            'avg_loss': round(loss_pnl/max(losses,1),2),
            'profit_factor': round(abs(win_pnl/loss_pnl),2) if loss_pnl else 999,
            'max_consec_losses': max_cl
        }
    })


import os
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)), debug=True)









