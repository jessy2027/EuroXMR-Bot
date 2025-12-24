# 🤖 EuroXMR Discord Bot

Bot Discord complet pour la communauté EuroXMR Mining Pool.

## ✨ Fonctionnalités

### 🔧 Setup Automatique
- Création des rôles et salons au premier lancement
- Publication automatique des règles et FAQ
- Messages de bienvenue

### ⛏️ Mining
- `/link <wallet>` - Lier son wallet Monero
- `/stats` - Statistiques personnelles
- `/pool` - Stats du pool
- `/leaderboard` - Top 10 mineurs

### 🎰 Loterie
- `/lottery` - Infos loterie et chances
- Annonce automatique des gagnants
- Attribution du rôle VIP Loterie

### 🎫 Support
- `/faq` - FAQ complète
- `/ticket` - Créer un ticket support
- `/alerts` - Alertes minage on/off

### 👥 Rôles Automatiques
| Rôle | Condition |
|------|-----------|
| 💎 Whale | Hashrate > 50 KH/s |
| ⛏️ Mineur Vérifié | Hashrate > 100 H/s |
| 🔥 Actif | En train de miner |
| 🎰 VIP Loterie | Gagnant loterie |

## 🚀 Installation

### 1. Prérequis
- Python 3.10+
- Token bot Discord

### 2. Installation
```bash
pip install -r requirements.txt
```

### 3. Configuration
```bash
cp .env.example .env
# Édite .env avec ton token
```

### 4. Lancement
```bash
python euroxmr_bot.py
```

## 📁 Structure

```
discord-bots/
├── euroxmr_bot.py     # Bot principal
├── euroxmr.db         # Base de données SQLite (auto-créée)
├── .env               # Configuration (à créer)
├── .env.example       # Template
├── requirements.txt   # Dépendances
└── README.md
```

## ⚙️ Commandes Admin

| Commande | Description |
|----------|-------------|
| `/setup` | Initialise le serveur (si pas fait automatiquement) |
| `/announce` | Poster une annonce |

## 📞 Support

- 📧 contact@euroxmr.eu
- 🌐 https://euroxmr.eu
- 💻 https://github.com/jessy2027/monero-pool
