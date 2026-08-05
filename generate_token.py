"""
generate_token.py — One-time Zerodha Kite login to generate access token.
Run this ONCE before starting the bot each trading day.

Usage:
    python generate_token.py
"""

import webbrowser
from kiteconnect import KiteConnect
import config as cfg

kite      = KiteConnect(api_key=cfg.API_KEY)
login_url = kite.login_url()

print("\n" + "=" * 60)
print("Opening Zerodha login page in your browser...")
print("After login, copy the 'request_token' from the redirect URL.")
print("=" * 60 + "\n")
webbrowser.open(login_url)

request_token = input("Paste your request_token here: ").strip()
data          = kite.generate_session(request_token, api_secret=cfg.API_SECRET)
access_token  = data["access_token"]

# Auto-write it to config
with open("config.py", "r") as f:
    content = f.read()

content = content.replace(
    'ACCESS_TOKEN = ""',
    f'ACCESS_TOKEN = "{access_token}"'
)

with open("config.py", "w") as f:
    f.write(content)

print(f"\n✅ Access token saved to config.py: {access_token[:8]}...")
print("You can now run:  python bot.py\n")
