"""
📱 Telegram Signal Notifier
Send buy/sell signals to your Telegram
"""

import requests
import json
from datetime import datetime
from typing import Dict
import logging

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Send trading signals to Telegram"""
    
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
    
    def send_message(self, message: str, parse_mode: str = 'HTML') -> bool:
        """Send message to Telegram"""
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': parse_mode,
                'disable_web_page_preview': True
            }
            
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False
    
    def format_signal_message(self, signal: Dict) -> str:
        """Format trading signal for Telegram"""
        emoji = {
            'BUY': '🟢',
            'SELL': '🔴',
            'HOLD': '⚪'
        }
        
        symbol = signal['symbol'].replace('USDT', '')
        direction = signal['signal']
        confidence = signal['confidence']
        entry = signal['entry_price']
        stop_loss = signal['stop_loss']
        take_profit = signal['take_profit']
        
        # Calculate risk/reward
        risk = abs(entry - stop_loss)
        reward = abs(take_profit - entry)
        rr_ratio = reward / risk if risk > 0 else 0
        
        message = f"""
{emoji[direction]} <b>{direction} SIGNAL: {symbol}</b>

📊 <b>Confidence:</b> {confidence}%
💰 <b>Entry:</b> ${entry:.4f}
🛑 <b>Stop Loss:</b> ${stop_loss:.4f}
🎯 <b>Take Profit:</b> ${take_profit:.4f}
📈 <b>Risk/Reward:</b> 1:{rr_ratio:.1f}

<b>Indicators:</b>
• RSI: {signal['indicators']['rsi']:.1f}
• MACD: {signal['indicators']['macd']:.4f}
• Stoch: {signal['indicators']['stoch_k']:.1f}

<b>Reasons:</b>
"""
        
        for reason in signal['reasons']:
            message += f"• {reason}\n"
        
        message += f"""
⏰ <i>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>

⚠️ <b>Risk Management:</b>
• Risk only 2% per trade
• Use stop loss always
• Diversify your portfolio
"""
        
        return message
    
    def send_signal(self, signal: Dict) -> bool:
        """Send formatted signal to Telegram"""
        message = self.format_signal_message(signal)
        return self.send_message(message)
    
    def send_daily_summary(self, signals_sent: int, profit_loss: float) -> bool:
        """Send daily trading summary"""
        emoji = '✅' if profit_loss >= 0 else '❌'
        
        message = f"""
📊 <b>DAILY TRADING SUMMARY</b>

📈 Signals Generated: {signals_sent}
{emoji} P/L: ${profit_loss:+.2f}

⏰ <i>{datetime.now().strftime('%Y-%m-%d')}</i>

Keep trading smart! 💪
"""
        return self.send_message(message)
    
    def send_startup_message(self, watchlist: list) -> bool:
        """Send bot startup notification"""
        coins = ', '.join([s.replace('USDT', '') for s in watchlist[:5]])
        
        message = f"""
🚀 <b>TRADING BOT ACTIVATED</b>

📊 Monitoring: {coins}...
⏱️ Scanning every 15 minutes
📱 You'll receive signals here!

Good luck! 🍀
"""
        return self.send_message(message)


# Example usage:
if __name__ == '__main__':
    # Replace with your actual bot token and chat ID
    BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
    CHAT_ID = "YOUR_CHAT_ID_HERE"
    
    notifier = TelegramNotifier(BOT_TOKEN, CHAT_ID)
    
    # Test message
    test_signal = {
        'symbol': 'BTCUSDT',
        'signal': 'BUY',
        'confidence': 75,
        'entry_price': 45000,
        'stop_loss': 44000,
        'take_profit': 47000,
        'indicators': {
            'rsi': 32.5,
            'macd': 150.3,
            'stoch_k': 25.0
        },
        'reasons': ['RSI oversold', 'MACD bullish crossover']
    }
    
    notifier.send_signal(test_signal)
