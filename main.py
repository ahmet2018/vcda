import discord
from discord import app_commands
from discord.ext import commands
import random
import os
import requests
import asyncio
from flask import Flask
from threading import Thread
import io
import re

# --- ULTIMATE CHECKER MANTIĞI ---

def luhn_check(card_number):
    try:
        total = 0
        digits = card_number[::-1]
        for i in range(len(digits)):
            digit = int(digits[i])
            if i % 2 == 1:
                digit *= 2
                if digit > 9:
                    digit -= 9
            total += digit
        return total % 10 == 0
    except:
        return False

_bin_cache = {}
_session = requests.Session()
_session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"})

async def get_bin_info_async(card_number):
    bin6 = card_number[:6]
    if bin6 in _bin_cache:
        return _bin_cache[bin6]

    try:
        url = f"https://lookup.binlist.net/{bin6}"
        loop = asyncio.get_event_loop()
        resp = await loop.run_in_executor(None, lambda: _session.get(url, timeout=3))
        
        if resp.status_code == 200:
            data = resp.json()
            country = data.get("country", {}).get("name", "Unknown")
            emoji = data.get("country", {}).get("emoji", "🌐")
            bank = data.get("bank", {}).get("name", "Unknown Bank")
            scheme = data.get("scheme", "Unknown").upper()
            type_ = data.get("type", "Unknown").upper()
            brand = data.get("brand", "Standard").upper()
            result = f"{emoji} {country} | {bank} | {scheme}-{type_} ({brand})"
        else:
            result = "❓ Bilinmeyen Banka / Ülke"
    except:
        result = "❓ Bilinmeyen Banka / Ülke"

    _bin_cache[bin6] = result
    return result

# --- DISCORD MODAL (FORM) ---

class CheckerModal(discord.ui.Modal, title='Zadrex Ultimate Checker'):
    cc_input = discord.ui.TextInput(
        label='CC Listesi Girin',
        style=discord.TextStyle.paragraph,
        placeholder='4585...|05|26|123\n4585...|05|26|123',
        required=True,
        min_length=15,
    )

    async def on_submit(self, interaction: discord.Interaction):
        # Kartları ayıkla
        cards = self.cc_input.value
        card_list = re.findall(r'(\d{15,16})[|/: ](\d{2})[|/: ](\d{2,4})[|/: ](\d{3,4})', cards)
        
        if not card_list:
            await interaction.response.send_message("❌ Geçerli bir kart formatı bulunamadı!", ephemeral=True)
            return

        await interaction.response.send_message(f"🔍 **{len(card_list)}** kart kontrol ediliyor, sonuçlar DM kutunuza gönderilecek!", ephemeral=True)
        
        # DM Gönderimi Başlat
        try:
            user = interaction.user
            await user.send(f"⏳ **{len(card_list)}** kart için Ultimate Checker başlatıldı...")
            
            results_list = []
            valid_count = 0
            
            ad_text = "MADE BY ZADREX | Discord: https://discord.gg/ty2w9dUd3K"
            header = f"========================================\n{ad_text}\n========================================\n\n"
            footer = f"\n========================================\n{ad_text}\n========================================\n"

            for card in card_list:
                c_num, c_mon, c_year, c_cvv = card
                full_card = f"{c_num}|{c_mon}|{c_year}|{c_cvv}"
                
                is_valid = luhn_check(c_num)
                bin_info = await get_bin_info_async(c_num)
                
                status = "✅ GEÇERLİ" if is_valid else "❌ GEÇERSİZ"
                if is_valid: valid_count += 1
                
                results_list.append(f"{full_card} -> {status} | {bin_info}")
                if len(card_list) <= 10: await asyncio.sleep(0.1)

            # TXT Dosyası
            file_content = header + "\n".join(results_list) + footer
            file_buffer = io.BytesIO(file_content.encode('utf-8'))
            discord_file = discord.File(fp=file_buffer, filename=f"zadrex_ultimate_results.txt")

            embed = discord.Embed(title="🔍 Zadrex Ultimate Checker Sonuçları", color=discord.Color.green())
            embed.add_field(name="İstatistik", value=f"Toplam: {len(card_list)}\nGeçerli: {valid_count}\nGeçersiz: {len(card_list)-valid_count}")
            embed.set_footer(text=ad_text)
            
            await user.send(embed=embed, file=discord_file)
            
        except discord.Forbidden:
            pass # DM kapalıysa yapıcak bir şey yok

# --- DISCORD BOT KURULUMU ---

class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        # Slash komutlarını senkronize et
        await self.tree.sync()
        print(f"Slash komutları senkronize edildi.")

bot = MyBot()

@bot.event
async def on_ready():
    print(f'Bot aktif: {bot.user.name}')
    await bot.change_presence(activity=discord.Game(name="/checker | zadrex"))

@bot.tree.command(name="checker", description="Ultimate CC Checker Formunu Açar")
async def checker(interaction: discord.Interaction):
    await interaction.response.send_modal(CheckerModal())

# --- WEB SUNUCUSU (Render Ping İçin) ---

app = Flask('')

@app.route('/')
def home():
    return "Bot aktif"

def run_web():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run_web)
    t.start()

# --- ÇALIŞTIRMA ---

if __name__ == "__main__":
    keep_alive()
    token = os.environ.get("DISCORD_TOKEN")
    if token:
        bot.run(token)
    else:
        print("HATA: DISCORD_TOKEN bulunamadı!")
