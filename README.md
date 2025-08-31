# Arbitrage Scanner

Arbitrage opportunity detection and backtesting framework.  
Designed to identify mispricings between dual-listed securities (e.g., **INFY ADR vs INFY NSE**) using statistical methods like Z-Score and Kalman Mean Reversion.

---

> 🚧 **Work in Progress**  
> This project is under active development as I experiment with strategies and improve the pipeline.  
> Current features: backtesting with Z-Score and Kalman strategies on INFY ADR vs NSE, with trade logs and equity curves.  
> Next steps: refining parameter tuning, expanding monitoring mode, and documenting results.

---

## ✨ Features
- **Data Sources**: Yahoo Finance (yfinance), Alpha Vantage (optional)
- **Strategies**:
  - Z-Score % Spread
  - Kalman Mean Reversion
- **Backtester**:
  - Vectorized, no-lookahead
  - Outputs trades, equity curve, spread series
- **Configurable** via `config.yaml`
- **Artifacts**:
  - `trades.csv`, `equity.csv`, `spread.csv`
  - `equity.png`, `spread.png`

---

## 🛠 Installation

Clone and set up a virtual environment:

```bash
git clone https://github.com/whynimisha/arbitrage-scanner.git
cd arbitrage-scanner
python -m venv .venv
.venv\Scripts\activate   # Windows
source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt

## Usage
python app.py backtest --config config.yaml --pair "INFY ADR vs NSE" --strategy zscore --outdir ./out
