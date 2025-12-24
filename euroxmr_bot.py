"""
EuroXMR Bot - Bot Discord Unifié
=================================
Bot complet pour la communauté EuroXMR avec:
- Initialisation automatique du serveur (salons, rôles, contenu)
- Commandes slash pour les mineurs
- Liaison wallet/Discord avec base de données SQLite
- Gestion automatique des rôles selon l'activité mining
- Système de tickets et FAQ
- Alertes automatiques (offline, loterie, stats)

© 2025 EuroXMR
"""

import discord
from discord import app_commands
from discord.ext import commands, tasks
import sqlite3
import aiohttp
import asyncio
import os
from datetime import datetime
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ==================== CONFIGURATION ====================

# Bot Configuration
BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN") or os.getenv("COMMUNITY_BOT_TOKEN")
EUROXMR_API = os.getenv("EUROXMR_API_URL", "https://euroxmr.eu")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", Path(__file__).parent / "euroxmr.db"))

# Role Configuration
ROLES = {
    "admin": {"name": "👑 Admin", "color": 0xE74C3C, "hoist": True},
    "mod": {"name": "🛡️ Modérateur", "color": 0x3498DB, "hoist": True},
    "whale": {"name": "💎 Whale", "color": 0x9B59B6, "hoist": True},
    "verified": {"name": "⛏️ Mineur Vérifié", "color": 0x2ECC71, "hoist": True},
    "vip_lottery": {"name": "🎰 VIP Loterie", "color": 0xF1C40F, "hoist": True},
    "active": {"name": "🔥 Actif", "color": 0xE67E22, "hoist": True},
    "new": {"name": "🆕 Nouveau", "color": 0x95A5A6, "hoist": False},
}

# Channel Configuration
CHANNELS = {
    "annonces": {
        "name": "📢┃ANNONCES",
        "channels": [
            {"name": "📜┃règles", "read_only": True, "content": "rules"},
            {"name": "📣┃annonces", "read_only": True},
            {"name": "👋┃bienvenue", "slowmode": 10},
        ]
    },
    "communaute": {
        "name": "💬┃COMMUNAUTÉ",
        "channels": [
            {"name": "🗣️┃discussion"},
            {"name": "❓┃aide-mining"},
        ]
    },
    "mining": {
        "name": "⛏️┃MINING",
        "channels": [
            {"name": "📊┃stats-pool"},
            {"name": "🔔┃alertes"},
        ]
    },
    "lottery": {
        "name": "🎰┃LOTERIE",
        "channels": [
            {"name": "🎟️┃tirages", "read_only": True},
            {"name": "🏆┃gagnants", "read_only": True},
        ]
    },
    "support": {
        "name": "🎫┃SUPPORT",
        "channels": [
            {"name": "📚┃faq", "read_only": True, "content": "faq"},
            {"name": "🆘┃tickets"},
        ]
    },
    "vocal": {
        "name": "🔊┃VOCAL",
        "channels": [
            {"name": "🎙️ Général", "type": "voice"},
            {"name": "⛏️ Mining Talk", "type": "voice"},
        ]
    },
}

# Role thresholds
THRESHOLDS = {
    "whale": 50000,     # 50 KH/s
    "verified": 100,    # 100 H/s
}

# Server Rules
RULES_CONTENT = """
# 📜 Règles du Serveur EuroXMR

Bienvenue sur le serveur officiel de la pool Monero EuroXMR ! 
Pour maintenir une communauté saine, merci de respecter ces règles.

## 1️⃣ Respect Mutuel
• Soyez courtois et respectueux envers tous les membres
• Pas d'insultes, harcèlement ou discrimination
• Les débats sont acceptés, pas les conflits

## 2️⃣ Pas de Spam
• Évitez les messages répétitifs
• Pas de publicité pour d'autres pools/projets
• Pas de liens suspects ou de phishing

## 3️⃣ Canaux Appropriés
• Utilisez les canaux pour leur usage prévu
• Questions mining → #aide-mining
• Support → `/ticket` pour créer un ticket

## 4️⃣ Sécurité
• Ne partagez JAMAIS vos clés privées
• Méfiez-vous des DM non sollicités
• L'équipe ne vous demandera jamais votre seed

## 5️⃣ Contenu Légal
• Pas de contenu illégal ou NSFW
• Respectez les lois de votre juridiction
• Le mining doit être fait légalement

---
✅ En utilisant ce serveur, vous acceptez ces règles.
🔗 Site: https://euroxmr.eu
📧 Contact: contact@euroxmr.eu
"""

# FAQ Content
FAQ_CONTENT = [
    {
        "q": "Comment commencer à miner ?",
        "a": "1. Télécharge le [wallet Monero](https://getmonero.org/downloads/)\n"
             "2. Télécharge [XMRig](https://github.com/xmrig/xmrig/releases)\n"
             "3. Configure: `xmrig -o euroxmr.eu:4242 -u TON_WALLET -p x`"
    },
    {
        "q": "Quels sont les ports de connexion ?",
        "a": "**Standard:** `stratum+tcp://euroxmr.eu:4242`\n**SSL/TLS:** `stratum+ssl://euroxmr.eu:4343`"
    },
    {
        "q": "Quel est le seuil de paiement ?",
        "a": "Le seuil minimum est de **0.005 XMR**. Paiements automatiques une fois atteint."
    },
    {
        "q": "Comment fonctionne PPLNS ?",
        "a": "**PPLNS** (Pay Per Last N Shares) récompense les mineurs fidèles. Plus tu restes, plus tu gagnes !"
    },
    {
        "q": "Pourquoi choisir EuroXMR ?",
        "a": "• 0% de frais\n• Décentralisation du réseau\n• Support humain\n• Loterie hebdomadaire\n• Serveurs EU low-latency"
    },
    {
        "q": "Comment fonctionne la loterie ?",
        "a": "1 share = 1 ticket. Tirage chaque dimanche 20h CET. Le gagnant remporte la cagnotte !"
    },
    {
        "q": "Comment voir mes statistiques ?",
        "a": "Discord: `/stats` après `/link <wallet>`\nSite: [euroxmr.eu](https://euroxmr.eu)"
    },
]


# ==================== DATABASE ====================

class Database:
    def __init__(self, path: Path):
        self.path = path
        self._init_db()
    
    def _init_db(self):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        
        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                discord_id INTEGER PRIMARY KEY,
                wallet TEXT NOT NULL,
                linked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                hashrate REAL DEFAULT 0,
                balance REAL DEFAULT 0,
                alerts_enabled BOOLEAN DEFAULT 1,
                lottery_wins INTEGER DEFAULT 0
            )
        """)
        
        c.execute("""
            CREATE TABLE IF NOT EXISTS lottery_draws (
                id INTEGER PRIMARY KEY,
                timestamp INTEGER UNIQUE,
                winner_wallet TEXT,
                prize REAL,
                announced BOOLEAN DEFAULT 0
            )
        """)
        
        c.execute("""
            CREATE TABLE IF NOT EXISTS server_setup (
                guild_id INTEGER PRIMARY KEY,
                setup_complete BOOLEAN DEFAULT 0,
                setup_at TIMESTAMP
            )
        """)
        
        conn.commit()
        conn.close()
    
    def link_wallet(self, discord_id: int, wallet: str):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO users (discord_id, wallet) VALUES (?, ?)", 
                  (discord_id, wallet))
        conn.commit()
        conn.close()
    
    def unlink_wallet(self, discord_id: int):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("DELETE FROM users WHERE discord_id = ?", (discord_id,))
        conn.commit()
        conn.close()
    
    def get_user(self, discord_id: int) -> Optional[dict]:
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE discord_id = ?", (discord_id,))
        row = c.fetchone()
        conn.close()
        if row:
            return {"discord_id": row[0], "wallet": row[1], "hashrate": row[3], 
                    "balance": row[4], "alerts": row[5], "wins": row[6]}
        return None
    
    def get_all_users(self) -> list:
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("SELECT discord_id, wallet, hashrate FROM users")
        rows = c.fetchall()
        conn.close()
        return [{"discord_id": r[0], "wallet": r[1], "hashrate": r[2]} for r in rows]
    
    def update_stats(self, discord_id: int, hashrate: float, balance: float):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("UPDATE users SET hashrate = ?, balance = ? WHERE discord_id = ?",
                  (hashrate, balance, discord_id))
        conn.commit()
        conn.close()
    
    def get_user_by_wallet(self, wallet: str) -> Optional[int]:
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("SELECT discord_id FROM users WHERE wallet = ?", (wallet,))
        row = c.fetchone()
        conn.close()
        return row[0] if row else None
    
    def set_alerts(self, discord_id: int, enabled: bool):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("UPDATE users SET alerts_enabled = ? WHERE discord_id = ?", (enabled, discord_id))
        conn.commit()
        conn.close()
    
    def get_alerts(self, discord_id: int) -> bool:
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("SELECT alerts_enabled FROM users WHERE discord_id = ?", (discord_id,))
        row = c.fetchone()
        conn.close()
        return row[0] if row else True
    
    def is_setup_complete(self, guild_id: int) -> bool:
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("SELECT setup_complete FROM server_setup WHERE guild_id = ?", (guild_id,))
        row = c.fetchone()
        conn.close()
        return row[0] if row else False
    
    def mark_setup_complete(self, guild_id: int):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO server_setup (guild_id, setup_complete, setup_at) VALUES (?, 1, ?)",
                  (guild_id, datetime.now().isoformat()))
        conn.commit()
        conn.close()
    
    def get_last_draw(self) -> int:
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("SELECT MAX(timestamp) FROM lottery_draws")
        row = c.fetchone()
        conn.close()
        return row[0] or 0
    
    def record_draw(self, timestamp: int, wallet: str, prize: float):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO lottery_draws (timestamp, winner_wallet, prize) VALUES (?, ?, ?)",
                      (timestamp, wallet, prize))
            conn.commit()
        except sqlite3.IntegrityError:
            pass
        conn.close()
    
    def increment_wins(self, discord_id: int):
        conn = sqlite3.connect(self.path)
        c = conn.cursor()
        c.execute("UPDATE users SET lottery_wins = lottery_wins + 1 WHERE discord_id = ?", (discord_id,))
        conn.commit()
        conn.close()


# ==================== API FUNCTIONS ====================

async def fetch_miner_stats(wallet: str) -> Optional[dict]:
    """Fetch miner stats from EuroXMR API"""
    try:
        cookies = {"wa": wallet}
        async with aiohttp.ClientSession(cookies=cookies) as session:
            async with session.get(f"{EUROXMR_API}/stats", timeout=15) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {
                        "hashrate": data.get("miner_hashrate", 0) or 0,
                        "balance": data.get("miner_balance", 0) or 0,
                        "workers": data.get("worker_count", 0) or 0,
                    }
    except Exception as e:
        print(f"API Error: {e}")
    return None


async def fetch_pool_stats() -> dict:
    """Fetch pool stats from EuroXMR API"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{EUROXMR_API}/stats", timeout=15) as resp:
                if resp.status == 200:
                    return await resp.json()
    except Exception as e:
        print(f"Pool API Error: {e}")
    return {}


async def fetch_lottery_stats() -> Optional[dict]:
    """Fetch lottery stats"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{EUROXMR_API}/lottery_stats.json", timeout=15) as resp:
                if resp.status == 200:
                    return await resp.json()
    except:
        pass
    return None


def format_hashrate(h: float) -> str:
    """Format hashrate for display"""
    if h >= 1_000_000:
        return f"{h/1_000_000:.2f} MH/s"
    elif h >= 1_000:
        return f"{h/1_000:.2f} KH/s"
    return f"{h:.0f} H/s"


# ==================== BOT SETUP ====================

intents = discord.Intents.default()
# NOTE: Active ces intents dans Discord Developer Portal > Bot > Privileged Gateway Intents
# pour bénéficier de toutes les fonctionnalités (welcome messages, role sync)
# intents.members = True
# intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
db = Database(DATABASE_PATH)


# ==================== HELPER FUNCTIONS ====================

def get_channel(guild: discord.Guild, name: str) -> Optional[discord.TextChannel]:
    """Find channel by partial name match"""
    for ch in guild.text_channels:
        if name in ch.name:
            return ch
    return None


def get_role(guild: discord.Guild, role_key: str) -> Optional[discord.Role]:
    """Get role by key"""
    role_name = ROLES.get(role_key, {}).get("name")
    if role_name:
        return discord.utils.get(guild.roles, name=role_name)
    return None


# ==================== SERVER SETUP ====================

async def setup_server(guild: discord.Guild) -> dict:
    """Initialize server with channels, roles, and content"""
    results = {"roles": 0, "categories": 0, "channels": 0, "errors": []}
    
    # Create roles
    for key, config in ROLES.items():
        if not discord.utils.get(guild.roles, name=config["name"]):
            try:
                await guild.create_role(
                    name=config["name"],
                    color=discord.Color(config["color"]),
                    hoist=config["hoist"],
                    mentionable=True
                )
                results["roles"] += 1
            except Exception as e:
                results["errors"].append(f"Role {config['name']}: {e}")
    
    # Create categories and channels
    for cat_key, cat_config in CHANNELS.items():
        # Create category
        category = discord.utils.get(guild.categories, name=cat_config["name"])
        if not category:
            try:
                category = await guild.create_category(cat_config["name"])
                results["categories"] += 1
            except Exception as e:
                results["errors"].append(f"Category {cat_config['name']}: {e}")
                continue
        
        # Create channels
        for ch_config in cat_config["channels"]:
            ch_name = ch_config["name"]
            existing = discord.utils.get(guild.channels, name=ch_name)
            
            if not existing:
                try:
                    ch_type = ch_config.get("type", "text")
                    
                    if ch_type == "voice":
                        await category.create_voice_channel(ch_name)
                    else:
                        overwrites = {}
                        if ch_config.get("read_only"):
                            overwrites = {
                                guild.default_role: discord.PermissionOverwrite(send_messages=False),
                                guild.me: discord.PermissionOverwrite(send_messages=True)
                            }
                        
                        channel = await category.create_text_channel(
                            ch_name,
                            overwrites=overwrites,
                            slowmode_delay=ch_config.get("slowmode", 0)
                        )
                        
                        # Post content if specified
                        if ch_config.get("content") == "rules":
                            await post_rules(channel)
                        elif ch_config.get("content") == "faq":
                            await post_faq(channel)
                    
                    results["channels"] += 1
                except Exception as e:
                    results["errors"].append(f"Channel {ch_name}: {e}")
    
    db.mark_setup_complete(guild.id)
    return results


async def post_rules(channel: discord.TextChannel):
    """Post server rules to channel"""
    # Clear existing messages
    try:
        await channel.purge(limit=10)
    except:
        pass
    
    embed = discord.Embed(
        title="📜 Règles du Serveur",
        description=RULES_CONTENT,
        color=discord.Color.blue()
    )
    embed.set_footer(text="EuroXMR • euroxmr.eu")
    await channel.send(embed=embed)


async def post_faq(channel: discord.TextChannel):
    """Post FAQ to channel"""
    try:
        await channel.purge(limit=20)
    except:
        pass
    
    # Header
    header = discord.Embed(
        title="📚 Foire Aux Questions",
        description="Tout ce que tu dois savoir sur EuroXMR",
        color=discord.Color.blue()
    )
    await channel.send(embed=header)
    
    # FAQ items
    for i, faq in enumerate(FAQ_CONTENT, 1):
        embed = discord.Embed(
            title=f"❓ {faq['q']}",
            description=faq['a'],
            color=discord.Color.blurple()
        )
        embed.set_footer(text=f"FAQ #{i}")
        await channel.send(embed=embed)
        await asyncio.sleep(0.3)
    
    # Footer
    footer = discord.Embed(
        title="💡 Besoin d'aide ?",
        description="Utilise `/ticket` pour contacter le support",
        color=discord.Color.green()
    )
    await channel.send(embed=footer)


async def update_roles(guild: discord.Guild, member: discord.Member) -> bool:
    """Update member roles based on mining stats"""
    user = db.get_user(member.id)
    if not user:
        return False
    
    stats = await fetch_miner_stats(user["wallet"])
    if not stats:
        return False
    
    hashrate = stats["hashrate"]
    db.update_stats(member.id, hashrate, stats["balance"])
    
    # Determine roles
    to_add, to_remove = [], []
    
    # Whale role
    whale = get_role(guild, "whale")
    if whale:
        if hashrate >= THRESHOLDS["whale"]:
            if whale not in member.roles:
                to_add.append(whale)
        elif whale in member.roles:
            to_remove.append(whale)
    
    # Verified role
    verified = get_role(guild, "verified")
    if verified:
        if hashrate >= THRESHOLDS["verified"]:
            if verified not in member.roles:
                to_add.append(verified)
        elif verified in member.roles:
            to_remove.append(verified)
    
    # Active role
    active = get_role(guild, "active")
    if active:
        if hashrate > 0 or stats["workers"] > 0:
            if active not in member.roles:
                to_add.append(active)
        elif active in member.roles:
            to_remove.append(active)
    
    # New role (remove if verified)
    new_role = get_role(guild, "new")
    if new_role and verified in to_add and new_role in member.roles:
        to_remove.append(new_role)
    
    # Apply changes
    if to_add:
        await member.add_roles(*to_add)
    if to_remove:
        await member.remove_roles(*to_remove)
    
    return bool(to_add or to_remove)


# ==================== SLASH COMMANDS ====================

@bot.tree.command(name="link", description="🔗 Lie ton wallet Monero à Discord")
@app_commands.describe(wallet="Ton adresse Monero (commence par 4)")
async def link(interaction: discord.Interaction, wallet: str):
    if not wallet.startswith("4") or len(wallet) < 90:
        await interaction.response.send_message("❌ Adresse Monero invalide !", ephemeral=True)
        return
    
    await interaction.response.defer(ephemeral=True)
    
    # Verify wallet exists on pool
    stats = await fetch_miner_stats(wallet)
    
    db.link_wallet(interaction.user.id, wallet)
    
    # Update roles
    await update_roles(interaction.guild, interaction.user)
    
    embed = discord.Embed(
        title="✅ Wallet Lié !",
        description=f"`{wallet[:16]}...{wallet[-8:]}`",
        color=discord.Color.green()
    )
    
    if stats:
        embed.add_field(name="⚡ Hashrate", value=format_hashrate(stats["hashrate"]), inline=True)
        embed.add_field(name="💰 Balance", value=f"{stats['balance']:.6f} XMR", inline=True)
    
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.command(name="unlink", description="🔓 Supprime la liaison wallet")
async def unlink(interaction: discord.Interaction):
    user = db.get_user(interaction.user.id)
    if not user:
        await interaction.response.send_message("❌ Aucun wallet lié !", ephemeral=True)
        return
    
    db.unlink_wallet(interaction.user.id)
    await interaction.response.send_message("✅ Wallet supprimé !", ephemeral=True)


@bot.tree.command(name="stats", description="📊 Tes statistiques de minage")
async def stats(interaction: discord.Interaction):
    user = db.get_user(interaction.user.id)
    if not user:
        await interaction.response.send_message("❌ Utilise `/link` d'abord !", ephemeral=True)
        return
    
    await interaction.response.defer()
    
    data = await fetch_miner_stats(user["wallet"])
    if not data:
        await interaction.followup.send("⚠️ API indisponible")
        return
    
    embed = discord.Embed(title="📊 Tes Stats Mining", color=discord.Color.orange())
    embed.add_field(name="⚡ Hashrate", value=format_hashrate(data["hashrate"]), inline=True)
    embed.add_field(name="💰 Balance", value=f"{data['balance']:.6f} XMR", inline=True)
    embed.add_field(name="👷 Workers", value=str(data["workers"]), inline=True)
    embed.set_footer(text="EuroXMR • Rafraîchi en temps réel")
    
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="pool", description="🏊 Statistiques du pool")
async def pool(interaction: discord.Interaction):
    await interaction.response.defer()
    
    data = await fetch_pool_stats()
    
    embed = discord.Embed(title="🏊 Stats Pool EuroXMR", color=discord.Color.blue())
    embed.add_field(name="⚡ Pool Hashrate", value=format_hashrate(data.get("pool_hashrate", 0)), inline=True)
    embed.add_field(name="👥 Mineurs", value=str(data.get("connected_miners", 0)), inline=True)
    embed.add_field(name="🧱 Blocs", value=str(data.get("pool_blocks_found", 0)), inline=True)
    embed.add_field(name="💸 Frais", value=f"{data.get('pool_fee', 0)}%", inline=True)
    embed.add_field(name="📤 Seuil", value=f"{data.get('payment_threshold', 0.005)} XMR", inline=True)
    embed.set_footer(text="euroxmr.eu")
    
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="lottery", description="🎰 Infos loterie")
async def lottery(interaction: discord.Interaction):
    await interaction.response.defer()
    
    data = await fetch_lottery_stats()
    if not data:
        await interaction.followup.send("⚠️ Loterie indisponible")
        return
    
    prize = data.get("prize_xmr", 0)
    next_draw = data.get("next_draw", {}).get("timestamp", 0)
    stats = data.get("stats", {})
    
    embed = discord.Embed(title="🎰 Loterie EuroXMR", color=discord.Color.gold())
    embed.add_field(name="💎 Cagnotte", value=f"**{prize:.4f} XMR**", inline=True)
    embed.add_field(name="👥 Participants", value=str(stats.get("total_participants", 0)), inline=True)
    embed.add_field(name="🎟️ Tickets", value=str(stats.get("total_tickets", 0)), inline=True)
    
    if next_draw:
        embed.add_field(name="⏰ Prochain tirage", value=f"<t:{next_draw}:R>", inline=False)
    
    # User's chances
    user = db.get_user(interaction.user.id)
    if user:
        participants = data.get("participants", [])
        for p in participants:
            if p.get("wallet") == user["wallet"]:
                embed.add_field(name="🎯 Tes chances", value=f"{p.get('probability', 0):.2%}", inline=True)
                embed.add_field(name="🎫 Tes tickets", value=str(p.get("shares", 0)), inline=True)
                break
    
    embed.set_footer(text="1 share = 1 ticket • Tirage dimanche 20h CET")
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="leaderboard", description="🏆 Top 10 mineurs")
async def leaderboard(interaction: discord.Interaction):
    await interaction.response.defer()
    
    users = db.get_all_users()
    
    # Fetch fresh stats for all
    stats_list = []
    for u in users:
        stats = await fetch_miner_stats(u["wallet"])
        if stats and stats["hashrate"] > 0:
            stats_list.append({"id": u["discord_id"], "hashrate": stats["hashrate"]})
        await asyncio.sleep(0.2)
    
    # Sort and take top 10
    stats_list.sort(key=lambda x: x["hashrate"], reverse=True)
    top10 = stats_list[:10]
    
    embed = discord.Embed(title="🏆 Leaderboard EuroXMR", color=discord.Color.gold())
    
    medals = ["🥇", "🥈", "🥉"]
    lines = []
    for i, entry in enumerate(top10):
        member = interaction.guild.get_member(entry["id"])
        name = member.display_name if member else f"User {entry['id']}"
        medal = medals[i] if i < 3 else f"#{i+1}"
        lines.append(f"{medal} **{name}** - {format_hashrate(entry['hashrate'])}")
    
    embed.description = "\n".join(lines) if lines else "Aucun mineur actif"
    embed.set_footer(text="Basé sur le hashrate actuel")
    
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="faq", description="📚 Affiche la FAQ")
@app_commands.describe(numero="Numéro de la question (1-7)")
async def faq(interaction: discord.Interaction, numero: int = None):
    if numero and 1 <= numero <= len(FAQ_CONTENT):
        faq_item = FAQ_CONTENT[numero - 1]
        embed = discord.Embed(title=f"❓ {faq_item['q']}", description=faq_item['a'], color=discord.Color.blue())
        embed.set_footer(text=f"FAQ #{numero}/{len(FAQ_CONTENT)}")
    else:
        embed = discord.Embed(title="📚 FAQ EuroXMR", color=discord.Color.blue())
        for i, f in enumerate(FAQ_CONTENT, 1):
            embed.add_field(name=f"{i}. {f['q']}", value=f['a'][:80]+"...", inline=False)
        embed.set_footer(text="Utilise /faq 1-7 pour les détails")
    
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="ticket", description="🎫 Créer un ticket support")
@app_commands.describe(sujet="Type de problème", message="Décris ton problème")
@app_commands.choices(sujet=[
    app_commands.Choice(name="💰 Paiement", value="paiement"),
    app_commands.Choice(name="⚙️ Configuration", value="config"),
    app_commands.Choice(name="🐛 Bug", value="bug"),
    app_commands.Choice(name="❓ Autre", value="autre"),
])
async def ticket(interaction: discord.Interaction, sujet: str, message: str):
    ch = get_channel(interaction.guild, "tickets")
    if not ch:
        await interaction.response.send_message("❌ Salon support non trouvé", ephemeral=True)
        return
    
    user = db.get_user(interaction.user.id)
    wallet = f"`{user['wallet'][:12]}...`" if user else "Non lié"
    
    labels = {"paiement": "💰 Paiement", "config": "⚙️ Config", "bug": "🐛 Bug", "autre": "❓ Autre"}
    
    embed = discord.Embed(title=f"🎫 {labels.get(sujet, sujet)}", color=discord.Color.orange(), timestamp=datetime.now())
    embed.add_field(name="👤 Membre", value=interaction.user.mention, inline=True)
    embed.add_field(name="💳 Wallet", value=wallet, inline=True)
    embed.add_field(name="📋 Message", value=message, inline=False)
    
    mod = get_role(interaction.guild, "mod")
    mention = mod.mention if mod else ""
    
    msg = await ch.send(f"{mention} Nouveau ticket !", embed=embed)
    await msg.add_reaction("✅")
    
    await interaction.response.send_message(f"✅ Ticket créé dans {ch.mention}", ephemeral=True)


@bot.tree.command(name="alerts", description="🔔 Active/désactive les alertes")
@app_commands.choices(status=[
    app_commands.Choice(name="🔔 Activées", value="on"),
    app_commands.Choice(name="🔕 Désactivées", value="off"),
])
async def alerts(interaction: discord.Interaction, status: str):
    user = db.get_user(interaction.user.id)
    if not user:
        await interaction.response.send_message("❌ Utilise `/link` d'abord", ephemeral=True)
        return
    
    enabled = status == "on"
    db.set_alerts(interaction.user.id, enabled)
    
    msg = "🔔 Alertes **activées**" if enabled else "🔕 Alertes **désactivées**"
    await interaction.response.send_message(msg, ephemeral=True)


@bot.tree.command(name="help", description="❓ Aide du bot")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="❓ Aide EuroXMR Bot", color=discord.Color.blue())
    
    cmds = [
        ("/link", "🔗 Lier wallet"),
        ("/stats", "📊 Tes stats"),
        ("/pool", "🏊 Stats pool"),
        ("/lottery", "🎰 Loterie"),
        ("/leaderboard", "🏆 Top 10"),
        ("/faq", "📚 FAQ"),
        ("/ticket", "🎫 Support"),
        ("/alerts", "🔔 Alertes"),
    ]
    
    for cmd, desc in cmds:
        embed.add_field(name=cmd, value=desc, inline=True)
    
    embed.add_field(name="🔗 Site", value="[euroxmr.eu](https://euroxmr.eu)", inline=False)
    await interaction.response.send_message(embed=embed)


# ==================== ADMIN COMMANDS ====================

@bot.tree.command(name="setup", description="⚙️ Initialise le serveur (Admin)")
@app_commands.checks.has_permissions(administrator=True)
async def setup_cmd(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    
    results = await setup_server(interaction.guild)
    
    embed = discord.Embed(title="⚙️ Setup Terminé", color=discord.Color.green())
    embed.add_field(name="👥 Rôles", value=str(results["roles"]), inline=True)
    embed.add_field(name="📁 Catégories", value=str(results["categories"]), inline=True)
    embed.add_field(name="💬 Salons", value=str(results["channels"]), inline=True)
    
    if results["errors"]:
        embed.add_field(name="⚠️ Erreurs", value="\n".join(results["errors"][:5]), inline=False)
    
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.command(name="announce", description="📢 Faire une annonce (Admin)")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(message="Le message à annoncer")
async def announce(interaction: discord.Interaction, message: str):
    ch = get_channel(interaction.guild, "annonces")
    if not ch:
        await interaction.response.send_message("❌ Salon annonces non trouvé", ephemeral=True)
        return
    
    embed = discord.Embed(title="📢 Annonce", description=message, color=discord.Color.gold(), timestamp=datetime.now())
    embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
    
    await ch.send("@everyone", embed=embed)
    await interaction.response.send_message(f"✅ Annonce postée dans {ch.mention}", ephemeral=True)


@bot.tree.command(name="refresh", description="🔄 Republier règles et FAQ (Admin)")
@app_commands.checks.has_permissions(administrator=True)
async def refresh(interaction: discord.Interaction):
    """Republish rules and FAQ in existing channels"""
    await interaction.response.defer(ephemeral=True)
    
    results = {"rules": False, "faq": False}
    
    # Find and refresh rules channel
    rules_ch = get_channel(interaction.guild, "règles")
    if rules_ch:
        await post_rules(rules_ch)
        results["rules"] = True
    
    # Find and refresh FAQ channel
    faq_ch = get_channel(interaction.guild, "faq")
    if faq_ch:
        await post_faq(faq_ch)
        results["faq"] = True
    
    embed = discord.Embed(title="🔄 Contenu Republié", color=discord.Color.green())
    embed.add_field(name="📜 Règles", value="✅ OK" if results["rules"] else "❌ Salon non trouvé", inline=True)
    embed.add_field(name="📚 FAQ", value="✅ OK" if results["faq"] else "❌ Salon non trouvé", inline=True)
    
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.command(name="cleanup", description="🗑️ Supprimer tous les salons/rôles du bot (Admin)")
@app_commands.checks.has_permissions(administrator=True)
async def cleanup(interaction: discord.Interaction):
    """Delete all bot-created channels and roles"""
    await interaction.response.defer(ephemeral=True)
    
    results = {"categories": 0, "channels": 0, "roles": 0, "errors": []}
    guild = interaction.guild
    
    # Delete categories and their channels
    for cat_config in CHANNELS.values():
        category = discord.utils.get(guild.categories, name=cat_config["name"])
        if category:
            # Delete all channels in category
            for channel in category.channels:
                try:
                    await channel.delete(reason="EuroXMR Cleanup")
                    results["channels"] += 1
                except Exception as e:
                    results["errors"].append(f"Channel: {e}")
            
            # Delete category
            try:
                await category.delete(reason="EuroXMR Cleanup")
                results["categories"] += 1
            except Exception as e:
                results["errors"].append(f"Category: {e}")
    
    # Delete roles
    for role_config in ROLES.values():
        role = discord.utils.get(guild.roles, name=role_config["name"])
        if role:
            try:
                await role.delete(reason="EuroXMR Cleanup")
                results["roles"] += 1
            except Exception as e:
                results["errors"].append(f"Role: {e}")
    
    # Reset database
    conn = sqlite3.connect(db.path)
    c = conn.cursor()
    c.execute("DELETE FROM server_setup WHERE guild_id = ?", (guild.id,))
    conn.commit()
    conn.close()
    
    embed = discord.Embed(title="🗑️ Cleanup Terminé", color=discord.Color.red())
    embed.add_field(name="📁 Catégories", value=str(results["categories"]), inline=True)
    embed.add_field(name="💬 Salons", value=str(results["channels"]), inline=True)
    embed.add_field(name="👥 Rôles", value=str(results["roles"]), inline=True)
    
    if results["errors"]:
        embed.add_field(name="⚠️ Erreurs", value="\n".join(results["errors"][:3]), inline=False)
    
    embed.set_footer(text="Utilise /setup pour recréer")
    
    await interaction.followup.send(embed=embed, ephemeral=True)


# ==================== BACKGROUND TASKS ====================

@tasks.loop(minutes=30)
async def sync_roles():
    """Sync roles for all users"""
    print("🔄 Syncing roles...")
    users = db.get_all_users()
    
    for guild in bot.guilds:
        for user in users:
            member = guild.get_member(user["discord_id"])
            if member:
                try:
                    await update_roles(guild, member)
                except:
                    pass
                await asyncio.sleep(0.5)


@tasks.loop(hours=12)
async def post_stats():
    """Post pool stats"""
    data = await fetch_pool_stats()
    
    for guild in bot.guilds:
        ch = get_channel(guild, "stats-pool")
        if ch:
            embed = discord.Embed(title="📊 Stats Pool", color=discord.Color.blue(), timestamp=datetime.now())
            embed.add_field(name="⚡ Hashrate", value=format_hashrate(data.get("pool_hashrate", 0)), inline=True)
            embed.add_field(name="👥 Mineurs", value=str(data.get("connected_miners", 0)), inline=True)
            embed.add_field(name="🧱 Blocs", value=str(data.get("pool_blocks_found", 0)), inline=True)
            
            try:
                await ch.send(embed=embed)
            except:
                pass


@tasks.loop(minutes=10)
async def check_offline():
    """Check for offline miners and alert them"""
    users = db.get_all_users()
    
    for user in users:
        if not db.get_alerts(user["discord_id"]):
            continue
        
        prev_hashrate = user["hashrate"]
        stats = await fetch_miner_stats(user["wallet"])
        
        if stats and prev_hashrate > 0 and stats["hashrate"] == 0:
            # Miner went offline
            for guild in bot.guilds:
                member = guild.get_member(user["discord_id"])
                if member:
                    try:
                        embed = discord.Embed(
                            title="⚠️ Mineur Offline !",
                            description="Ton minage semble arrêté.",
                            color=discord.Color.red()
                        )
                        embed.add_field(name="📉 Avant", value=format_hashrate(prev_hashrate))
                        embed.set_footer(text="/alerts off pour désactiver")
                        await member.send(embed=embed)
                    except:
                        ch = get_channel(guild, "alertes")
                        if ch:
                            await ch.send(f"⚠️ {member.mention} - Minage offline !")
                    break
        
        if stats:
            db.update_stats(user["discord_id"], stats["hashrate"], stats["balance"])
        
        await asyncio.sleep(1)


@tasks.loop(minutes=5)
async def check_lottery():
    """Check for lottery winners"""
    data = await fetch_lottery_stats()
    if not data:
        return
    
    winner = data.get("last_winner")
    if not winner:
        return
    
    timestamp = winner.get("timestamp", 0)
    if timestamp <= db.get_last_draw():
        return
    
    wallet = winner.get("wallet", "")
    prize = winner.get("prize", 0)
    
    db.record_draw(timestamp, wallet, prize)
    discord_id = db.get_user_by_wallet(wallet)
    
    for guild in bot.guilds:
        ch = get_channel(guild, "gagnants")
        if not ch:
            continue
        
        member = guild.get_member(discord_id) if discord_id else None
        
        embed = discord.Embed(title="🎉 GAGNANT LOTERIE !", color=discord.Color.gold(), timestamp=datetime.fromtimestamp(timestamp))
        
        if member:
            embed.description = f"Félicitations {member.mention} !"
            embed.set_thumbnail(url=member.display_avatar.url)
            
            # Give VIP role
            vip = get_role(guild, "vip_lottery")
            if vip:
                try:
                    await member.add_roles(vip)
                except:
                    pass
            db.increment_wins(discord_id)
        else:
            embed.description = f"Wallet: `{wallet[:12]}...`"
        
        embed.add_field(name="💎 Gain", value=f"**{prize:.4f} XMR**")
        
        await ch.send("@here 🏆", embed=embed)


# ==================== EVENTS ====================

@bot.event
async def on_ready():
    print(f"{'='*50}")
    print(f"🤖 EuroXMR Bot Ready!")
    print(f"📛 {bot.user.name}")
    print(f"📡 {len(bot.guilds)} serveurs")
    print(f"👥 {len(db.get_all_users())} utilisateurs liés")
    print(f"{'='*50}")
    
    # Sync commands
    await bot.tree.sync()
    
    # Start tasks
    if not sync_roles.is_running():
        sync_roles.start()
    if not post_stats.is_running():
        post_stats.start()
    if not check_offline.is_running():
        check_offline.start()
    if not check_lottery.is_running():
        check_lottery.start()
    
    print("✅ Tâches automatiques démarrées")
    
    # Auto-setup new servers
    for guild in bot.guilds:
        if not db.is_setup_complete(guild.id):
            print(f"🔧 Auto-setup: {guild.name}")
            await setup_server(guild)
    
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="EuroXMR ⛏️"))


@bot.event
async def on_guild_join(guild: discord.Guild):
    """Auto-setup when joining a new server"""
    print(f"📥 Joined: {guild.name}")
    await setup_server(guild)


@bot.event
async def on_member_join(member: discord.Member):
    """Welcome new members"""
    # Give new role
    new_role = get_role(member.guild, "new")
    if new_role:
        try:
            await member.add_roles(new_role)
        except:
            pass
    
    # Welcome message
    ch = get_channel(member.guild, "bienvenue")
    if ch:
        embed = discord.Embed(
            title="🎉 Bienvenue !",
            description=f"Salut {member.mention} ! Bienvenue sur EuroXMR.",
            color=discord.Color.orange()
        )
        embed.add_field(name="🚀 Pour commencer", value="1. Lis les règles\n2. Lie ton wallet: `/link`\n3. Consulte `/help`")
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Membre #{member.guild.member_count}")
        
        await ch.send(embed=embed)


# ==================== RUN ====================

if __name__ == "__main__":
    if not BOT_TOKEN:
        print("❌ Token manquant ! Ajoute DISCORD_BOT_TOKEN dans .env")
        exit(1)
    
    print("🚀 Démarrage EuroXMR Bot...")
    bot.run(BOT_TOKEN)
