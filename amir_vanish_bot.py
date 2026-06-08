import os
import re
import asyncio
import logging
from telethon import TelegramClient, events
from telethon.tl.types import PeerChannel
import sqlite3
import subprocess
import time
from datetime import datetime

# ============= CONFIG =============
API_ID = 38801819
API_HASH = '20c2db45c25a16696e8bdfb5fa75d2fa3'
BOT_TOKEN = '7629476439:AAFM3nv_eUsQ8P06V2-IatHkgyPXOMlE0Sw'  # Not used for userbot but kept
ADMIN_ID = 6375652703
CHANNEL_USERNAME = 'VanishNode'  # or full @VanishNode

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database
conn = sqlite3.connect('configs.db')
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS configs 
             (id INTEGER PRIMARY KEY, config TEXT UNIQUE, latency REAL, timestamp TEXT)''')
conn.commit()

client = TelegramClient('vanish_bot', API_ID, API_HASH)

def extract_configs(text):
    """Extract VLESS and VMESS configs from VanishNode format"""
    configs = []
    # VLESS pattern
    vless_pattern = r'(vless://[^
]+?@VanishNode)'
    vless_matches = re.findall(vless_pattern, text, re.IGNORECASE)
    configs.extend(vless_matches)
    
    # VMESS pattern
    vmess_pattern = r'(vmess://[^
]+?@VanishNode)'
    vmess_matches = re.findall(vmess_pattern, text, re.IGNORECASE)
    configs.extend(vmess_matches)
    
    # Broader pattern
    broad_pattern = r'(vless://[a-zA-Z0-9@:.?&=/%-]+|vmess://[a-zA-Z0-9=]+)'
    broad_matches = re.findall(broad_pattern, text)
    for m in broad_matches:
        if '@VanishNode' in text or 'VanishNode' in text:
            configs.append(m)
    
    return list(set(configs))  # remove duplicates

async def test_latency(config):
    """Simple ping test"""
    try:
        # Extract IP or host
        host_match = re.search(r'@([\d\.]+|[a-zA-Z0-9\.-]+)', config)
        if not host_match:
            return 999
        host = host_match.group(1)
        
        result = subprocess.run(['ping', '-c', '2', '-W', '2', host], 
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            latency = float(re.search(r'time=([\d\.]+)', result.stdout).group(1))
            return latency
        return 999
    except:
        return 999

@client.on(events.NewMessage(chats=CHANNEL_USERNAME))
async def handler(event):
    text = event.message.text
    if not text or len(text) < 50:
        return
    
    configs = extract_configs(text)
    if not configs:
        return
    
    logger.info(f"Found {len(configs)} new configs")
    
    for cfg in configs:
        latency = await test_latency(cfg)
        timestamp = datetime.now().isoformat()
        
        c.execute("INSERT OR IGNORE INTO configs (config, latency, timestamp) VALUES (?, ?, ?)", 
                 (cfg, latency, timestamp))
        conn.commit()
    
    await client.send_message(ADMIN_ID, f"✅ {len(configs)} کانفیگ جدید از VanishNode استخراج شد!")

@client.on(events.NewMessage(pattern=r'/start'))
async def start(event):
    if event.sender_id != ADMIN_ID:
        return
    await event.reply("**🤖 VanishConfig Bot**\n\nربات آماده است و کانال VanishNode را مانیتور می‌کند.")

@client.on(events.NewMessage(pattern=r'/healthy'))
async def healthy(event):
    if event.sender_id != ADMIN_ID:
        return
    c.execute("SELECT COUNT(*) FROM configs")
    count = c.fetchone()[0]
    await event.reply(f"📊 تعداد کانفیگ‌های سالم: **{count}**")

@client.on(events.NewMessage(pattern=r'/get (\d+|all)'))
async def get_configs(event):
    if event.sender_id != ADMIN_ID:
        return
    match = event.pattern_match.group(1)
    limit = 10 if match == 'all' else int(match)
    
    c.execute("SELECT config, latency FROM configs ORDER BY latency ASC LIMIT ?", (limit,))
    results = c.fetchall()
    
    if not results:
        await event.reply("هیچ کانفیگی پیدا نشد.")
        return
    
    message = "🔥 **بهترین کانفیگ‌های سالم:**\n\n"
    for i, (cfg, lat) in enumerate(results, 1):
        message += f"{i}. `{cfg}`\nPing: {lat:.1f}ms\n\n"
        if len(message) > 3500:
            await event.reply(message)
            message = ""
    
    if message:
        await event.reply(message)

async def main():
    await client.start()
    logger.info("VanishConfig Bot started...")
    await client.send_message(ADMIN_ID, "🚀 ربات VanishConfig شروع به کار کرد!\nکانال VanishNode تحت نظارت است.")
    await client.run_until_disconnected()

if __name__ == '__main__':
    asyncio.run(main())