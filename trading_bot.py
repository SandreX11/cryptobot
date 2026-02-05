"""
🤖 Crypto Trading Bot - Signal Generator
Profitable trading with risk management
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import time
import logging
from typing import Dict, List, Tuple, Optional
import requests

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TechnicalIndicators:
    """Technical analysis indicators for signal generation"""
    
    @staticmethod
    def rsi(prices: pd.Series, period: int = 14) -> pd.Series:
        """Relative Strength Index"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    @staticmethod
    def macd(prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """MACD indicator"""
        ema_fast = prices.ewm(span=fast).mean()
        ema_slow = prices.ewm(span=slow).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal).mean()
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram
    
    @staticmethod
    def bollinger_bands(prices: pd.Series, period: int = 20, std_dev: int = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Bollinger Bands"""
        sma = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        return upper, sma, lower
    
    @staticmethod
    def ema(prices: pd.Series, period: int) -> pd.Series:
        """Exponential Moving Average"""
        return prices.ewm(span=period, adjust=False).mean()
    
    @staticmethod
    def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Average True Range for volatility"""
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period).mean()
    
    @staticmethod
    def stochastic(high: pd.Series, low: pd.Series, close: pd.Series, k_period: int = 14, d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
        """Stochastic Oscillator"""
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        k = 100 * (close - lowest_low) / (highest_high - lowest_low)
        d = k.rolling(window=d_period).mean()
        return k, d


class SignalGenerator:
    """Generate trading signals based on multiple indicators"""
    
    def __init__(self):
        self.indicators = TechnicalIndicators()
    
    def analyze(self, df: pd.DataFrame) -> Dict:
        """
        Analyze price data and generate trading signal
        Returns: {
            'signal': 'BUY'/'SELL'/'HOLD',
            'confidence': 0-100,
            'indicators': {...},
            'reasons': [...],
            'entry_price': float,
            'stop_loss': float,
            'take_profit': float
        }
        """
        close = df['close']
        high = df['high']
        low = df['low']
        
        # Calculate indicators
        rsi = self.indicators.rsi(close)
        macd_line, signal_line, histogram = self.indicators.macd(close)
        bb_upper, bb_middle, bb_lower = self.indicators.bollinger_bands(close)
        ema_20 = self.indicators.ema(close, 20)
        ema_50 = self.indicators.ema(close, 50)
        atr = self.indicators.atr(high, low, close)
        stoch_k, stoch_d = self.indicators.stochastic(high, low, close)
        
        # Get current values
        current_price = close.iloc[-1]
        current_rsi = rsi.iloc[-1]
        current_macd = macd_line.iloc[-1]
        current_signal = signal_line.iloc[-1]
        current_histogram = histogram.iloc[-1]
        prev_histogram = histogram.iloc[-2]
        current_bb_upper = bb_upper.iloc[-1]
        current_bb_lower = bb_lower.iloc[-1]
        current_ema_20 = ema_20.iloc[-1]
        current_ema_50 = ema_50.iloc[-1]
        current_atr = atr.iloc[-1]
        current_stoch_k = stoch_k.iloc[-1]
        current_stoch_d = stoch_d.iloc[-1]
        
        # Score each indicator
        buy_score = 0
        sell_score = 0
        reasons = []
        
        # 1. RSI Analysis
        if current_rsi < 30:
            buy_score += 20
            reasons.append(f"RSI oversold ({current_rsi:.1f})")
        elif current_rsi > 70:
            sell_score += 20
            reasons.append(f"RSI overbought ({current_rsi:.1f})")
        
        # 2. MACD Analysis
        if current_histogram > 0 and prev_histogram <= 0:
            buy_score += 25
            reasons.append("MACD bullish crossover")
        elif current_histogram < 0 and prev_histogram >= 0:
            sell_score += 25
            reasons.append("MACD bearish crossover")
        
        # 3. Bollinger Bands
        if current_price <= current_bb_lower:
            buy_score += 15
            reasons.append("Price at lower Bollinger Band")
        elif current_price >= current_bb_upper:
            sell_score += 15
            reasons.append("Price at upper Bollinger Band")
        
        # 4. EMA Crossover
        if current_ema_20 > current_ema_50:
            if close.iloc[-2] < ema_20.iloc[-2] and current_price > current_ema_20:
                buy_score += 20
                reasons.append("Bullish EMA trend")
        else:
            if close.iloc[-2] > ema_20.iloc[-2] and current_price < current_ema_20:
                sell_score += 20
                reasons.append("Bearish EMA trend")
        
        # 5. Stochastic
        if current_stoch_k < 20 and current_stoch_d < 20:
            buy_score += 10
            reasons.append("Stochastic oversold")
        elif current_stoch_k > 80 and current_stoch_d > 80:
            sell_score += 10
            reasons.append("Stochastic overbought")
        
        # Determine signal
        if buy_score >= 40 and buy_score > sell_score:
            signal = 'BUY'
            confidence = min(buy_score, 100)
            # Risk management
            stop_loss = current_price - (current_atr * 2)
            take_profit = current_price + (current_atr * 3)
        elif sell_score >= 40 and sell_score > buy_score:
            signal = 'SELL'
            confidence = min(sell_score, 100)
            stop_loss = current_price + (current_atr * 2)
            take_profit = current_price - (current_atr * 3)
        else:
            signal = 'HOLD'
            confidence = max(buy_score, sell_score)
            stop_loss = None
            take_profit = None
        
        return {
            'signal': signal,
            'confidence': confidence,
            'buy_score': buy_score,
            'sell_score': sell_score,
            'indicators': {
                'rsi': current_rsi,
                'macd': current_macd,
                'macd_signal': current_signal,
                'bb_upper': current_bb_upper,
                'bb_lower': current_bb_lower,
                'ema_20': current_ema_20,
                'ema_50': current_ema_50,
                'atr': current_atr,
                'stoch_k': current_stoch_k
            },
            'reasons': reasons,
            'entry_price': current_price if signal != 'HOLD' else None,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'timestamp': datetime.now().isoformat()
        }


class BinanceDataFetcher:
    """Fetch crypto data from Binance API"""
    
    BASE_URL = 'https://api.binance.com'
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_klines(self, symbol: str, interval: str = '1h', limit: int = 100) -> pd.DataFrame:
        """
        Fetch candlestick data
        intervals: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d, 1w, 1M
        """
        endpoint = f'{self.BASE_URL}/api/v3/klines'
        params = {
            'symbol': symbol.upper(),
            'interval': interval,
            'limit': limit
        }
        
        try:
            response = self.session.get(endpoint, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            df = pd.DataFrame(data, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base',
                'taker_buy_quote', 'ignore'
            ])
            
            # Convert to numeric
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = pd.to_numeric(df[col])
            
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")
            return pd.DataFrame()
    
    def get_all_symbols(self, quote_asset: str = 'USDT') -> List[str]:
        """Get all trading pairs for a quote asset"""
        try:
            response = self.session.get(f'{self.BASE_URL}/api/v3/exchangeInfo', timeout=10)
            data = response.json()
            
            symbols = []
            for symbol_info in data['symbols']:
                if (symbol_info['quoteAsset'] == quote_asset and 
                    symbol_info['status'] == 'TRADING'):
                    symbols.append(symbol_info['symbol'])
            
            return symbols
            
        except Exception as e:
            logger.error(f"Error fetching symbols: {e}")
            return ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT']


class TradingBot:
    """Main trading bot with signal generation and risk management"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.data_fetcher = BinanceDataFetcher()
        self.signal_generator = SignalGenerator()
        self.positions = {}  # Track open positions
        self.trade_history = []
        
        # Load saved state
        self.load_state()
    
    def load_state(self):
        """Load bot state from file"""
        try:
            with open('bot_state.json', 'r') as f:
                state = json.load(f)
                self.positions = state.get('positions', {})
                self.trade_history = state.get('trade_history', [])
        except FileNotFoundError:
            pass
    
    def save_state(self):
        """Save bot state to file"""
        state = {
            'positions': self.positions,
            'trade_history': self.trade_history,
            'last_update': datetime.now().isoformat()
        }
        with open('bot_state.json', 'w') as f:
            json.dump(state, f, indent=2)
    
    def analyze_symbol(self, symbol: str, interval: str = '1h') -> Optional[Dict]:
        """Analyze a single trading pair"""
        df = self.data_fetcher.get_klines(symbol, interval)
        
        if df.empty or len(df) < 50:
            return None
        
        analysis = self.signal_generator.analyze(df)
        analysis['symbol'] = symbol
        analysis['interval'] = interval
        
        return analysis
    
    def scan_market(self, symbols: List[str] = None, interval: str = '1h') -> List[Dict]:
        """Scan multiple symbols for trading signals"""
        if symbols is None:
            # Default top coins
            symbols = self.config.get('watchlist', ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'ADAUSDT'])
        
        signals = []
        
        for symbol in symbols:
            try:
                analysis = self.analyze_symbol(symbol, interval)
                if analysis and analysis['signal'] != 'HOLD':
                    signals.append(analysis)
                    logger.info(f"🎯 {symbol}: {analysis['signal']} (confidence: {analysis['confidence']}%)")
            except Exception as e:
                logger.error(f"Error analyzing {symbol}: {e}")
            
            # Rate limiting
            time.sleep(0.5)
        
        return signals
    
    def calculate_position_size(self, signal: Dict) -> float:
        """Calculate position size based on risk management"""
        account_balance = self.config.get('account_balance', 1000)
        risk_per_trade = self.config.get('risk_per_trade', 0.02)  # 2% risk
        
        entry = signal['entry_price']
        stop_loss = signal['stop_loss']
        
        risk_amount = account_balance * risk_per_trade
        price_risk = abs(entry - stop_loss)
        
        if price_risk == 0:
            return 0
        
        position_size = risk_amount / price_risk
        return position_size
    
    def check_existing_positions(self, signal: Dict) -> bool:
        """Check if we already have a position for this symbol"""
        symbol = signal['symbol']
        return symbol in self.positions
    
    def run(self, interval_minutes: int = 15):
        """Main bot loop"""
        logger.info("🚀 Trading Bot Started")
        logger.info(f"Monitoring: {self.config.get('watchlist', ['BTCUSDT', 'ETHUSDT'])}")
        logger.info(f"Scanning every {interval_minutes} minutes")
        
        while True:
            try:
                logger.info("🔍 Scanning market...")
                signals = self.scan_market()
                
                # Sort by confidence
                signals.sort(key=lambda x: x['confidence'], reverse=True)
                
                # Process signals
                for signal in signals:
                    if not self.check_existing_positions(signal):
                        position_size = self.calculate_position_size(signal)
                        
                        logger.info(f"\n{'='*50}")
                        logger.info(f"🎯 SIGNAL: {signal['signal']} {signal['symbol']}")
                        logger.info(f"Confidence: {signal['confidence']}%")
                        logger.info(f"Entry: ${signal['entry_price']:.2f}")
                        logger.info(f"Stop Loss: ${signal['stop_loss']:.2f}")
                        logger.info(f"Take Profit: ${signal['take_profit']:.2f}")
                        logger.info(f"Position Size: {position_size:.4f}")
                        logger.info(f"Reasons: {', '.join(signal['reasons'])}")
                        logger.info(f"{'='*50}\n")
                        
                        # Here you would execute the trade
                        # For now, just log the signal
                        
                        # Save to trade history
                        self.trade_history.append({
                            'timestamp': datetime.now().isoformat(),
                            'signal': signal
                        })
                
                self.save_state()
                
                logger.info(f"💤 Sleeping for {interval_minutes} minutes...")
                time.sleep(interval_minutes * 60)
                
            except KeyboardInterrupt:
                logger.info("🛑 Bot stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                time.sleep(60)  # Wait 1 minute on error


if __name__ == '__main__':
    # Configuration
    config = {
        'watchlist': ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'ADAUSDT', 
                      'DOTUSDT', 'LINKUSDT', 'MATICUSDT', 'AVAXUSDT', 'UNIUSDT'],
        'account_balance': 1000,  # Your trading capital
        'risk_per_trade': 0.02,   # Risk 2% per trade
        'min_confidence': 60      # Only take signals with 60%+ confidence
    }
    
    # Create and run bot
    bot = TradingBot(config)
    bot.run(interval_minutes=15)  # Scan every 15 minutes
