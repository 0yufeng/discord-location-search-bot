import discord
import requests
import json
import os
import re
import sqlite3
import pandas as pd
import io
 
# --- 你的金鑰填這裡 ---
GOOGLE_MAPS_API_KEY = ""
DISCORD_BOT_TOKEN = ""

# --- 初始化資料庫 ---
def init_db():
    conn = sqlite3.connect("locations.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_locations (
            user_id TEXT PRIMARY KEY,
            lat REAL,
            lng REAL,
            address TEXT
        )
    """)
    conn.commit()
    conn.close()

# --- Google Maps 位置相關函式 ---
def geocode_location(query):
    query = query.strip()
    coord_match = re.match(r'^\s*(-?\d+(\.\d+)?),\s*(-?\d+(\.\d+)?)\s*$', query)
    if coord_match:
        lat = float(coord_match.group(1))
        lng = float(coord_match.group(3))
        url = "https://maps.googleapis.com/maps/api/geocode/json"
        params = {
            "latlng": f"{lat},{lng}",
            "key": GOOGLE_MAPS_API_KEY,
            "language": "zh-TW"
        }
        response = requests.get(url, params=params).json()
        address = response["results"][0]["formatted_address"] if response["status"] == "OK" else "未知座標"
        return lat, lng, address

    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {
        "address": query,
        "key": GOOGLE_MAPS_API_KEY,
        "language": "zh-TW"
    }
    response = requests.get(url, params=params).json()

    if response["status"] == "OK":
        loc = response["results"][0]["geometry"]["location"]
        address = response["results"][0]["formatted_address"]
        return loc["lat"], loc["lng"], address
    else:
        return None, None, None

def find_places(lat, lng, keyword, radius=5000):
    url = f"https://maps.googleapis.com/maps/api/place/nearbysearch/json"
    params = {
        "location": f"{lat},{lng}",
        "radius": radius,
        "keyword": keyword,
        "key": GOOGLE_MAPS_API_KEY,
        "language": "zh-TW"
    }
    response = requests.get(url, params=params).json()
    return response.get("results", [])

def save_user_location(user_id, lat, lng, address):
    conn = sqlite3.connect("locations.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO user_locations (user_id, lat, lng, address)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            lat=excluded.lat,
            lng=excluded.lng,
            address=excluded.address
    """, (user_id, lat, lng, address))
    conn.commit()
    conn.close()

def get_user_location(user_id):
    conn = sqlite3.connect("locations.db")
    cursor = conn.cursor()
    cursor.execute("SELECT lat, lng, address FROM user_locations WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result


# --- Discord Client ---
intents = discord.Intents.default()
intents.message_content = True 
client = discord.Client(intents=intents)

@client.event
async def on_ready():
    init_db()
    print(f"Logged in as {client.user} (ID: {client.user.id})")

@client.event
async def on_message(message):
    print(f"收到訊息：{message.content}")  # 用來除錯看有沒有收到

    if message.author.bot:
        return

    # ^help
    if message.content.startswith("^help"):
        help_text = (
            "**可用指令列表：**\n"
            "`^help` - 顯示所有可用指令\n"
            "`^location_set 地址` - 設定你的位置\n"
            "`^location_check` - 顯示你目前的位置\n"
            "`^find 關鍵字 距離(m)` - 根據你的位置查詢範圍內地點\n"
            "`^find 關鍵字 評價` - 根據你的位置查詢範圍內地點\n"
            "`^find 關鍵字 距離(m) 評價` - 根據你的位置查詢範圍內分數以上的地點"

        )
        await message.channel.send(help_text)
    
    # --- 第一個機器人功能：位置設定與查詢 ---
    elif message.content.startswith("^location_set"):
        args = message.content.split(" ", 1)
        if len(args) < 2:
            await message.channel.send("請輸入地址或座標，例如：`^location_set 台北101` 或 `^location_set 25.033,121.565`")
            return

        query = args[1]
        lat, lng, address = geocode_location(query)
        if lat is None or lng is None:
            await message.channel.send("找不到該位置，請確認輸入是否正確。")
            return

        save_user_location(str(message.author.id), lat, lng, address)
        await message.channel.send(f"位置已設定為：{address}")

    elif message.content.startswith("^location_check"):
        loc = get_user_location(str(message.author.id))
        if loc is None:
            await message.channel.send("你還沒設定位置，請使用 ^location_set 指令。")
            return

        lat, lng, address = loc
        await message.channel.send(f"你的設定位置是：{address}（{lat},{lng}）")

    elif message.content.startswith("^find"):
        args = message.content.strip().split()
        
        if len(args) < 2:
            await message.channel.send("用法錯誤，請輸入：`^find 關鍵字 [距離] [最低評分]`")
            return

        keyword = args[1]
        radius = 5000  # 預設距離為 5000 公尺
        min_rating = 0  # 預設不限制評分

        # 處理可選參數
        try:
            if len(args) == 3:
                # 判斷是距離還是評分
                if "." in args[2] or float(args[2]) <= 5:
                    min_rating = float(args[2])
                else:
                    radius = int(args[2])
            elif len(args) == 4:
                radius = int(args[2])
                min_rating = float(args[3])
        except ValueError:
            await message.channel.send("距離或評分格式錯誤，請確認輸入為數字")
            return

        # 取得使用者位置
        user_loc = get_user_location(str(message.author.id))
        if user_loc is None:
            await message.channel.send("你還沒設定位置，請使用 `^location_set` 指令。")
            return

        lat, lng, _ = user_loc
        places = find_places(lat, lng, keyword, radius)

        if not places:
            await message.channel.send("找不到相關地點。")
            return

        # 篩選符合評分的地點
        filtered = [p for p in places if float(p.get("rating", 0)) >= min_rating]
        if not filtered:
            await message.channel.send("沒有符合評分條件的地點。")
            return

        # 整理輸出訊息
        reply = f"🔎 關鍵字「**{keyword}**」搜尋結果（半徑 {radius} 公尺內，評分 ≥ {min_rating}）：\n"
        for i, place in enumerate(filtered[:10]):
            name = place.get("name", "未知地點")
            rating = place.get("rating", "N/A")
            addr = place.get("vicinity", "地址不明")
            reply += f"{i+1}. **{name}**\n　📍 地址：{addr}\n　⭐ 評分：{rating}\n"

        await message.channel.send(reply)


client.run(DISCORD_BOT_TOKEN)
