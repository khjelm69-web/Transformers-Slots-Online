import os
import time
import random
import secrets
import hashlib
import hmac
import json
import urllib.parse
import urllib.request
from pathlib import Path
import html
import re

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field


# ============================================================
# TRANSFORMERS SLOTS ONLINE V2.5
# ============================================================

app = FastAPI(title="Transformers Slots Online")
security = HTTPBearer()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is missing.")

# DO NOT CHANGE THIS. It protects existing accounts and data.
RESET_KEY = "v1_2_test_account_reset"

HOURLY_REWARD = 100
HOURLY_SECONDS = 3600
SPIN_COST = 50
QUIZ_REWARD = 50
SELL_PRICES = {
    "Common": 10,
    "Rare": 25,
    "Epic": 50,
    "Legendary": 75,
    "Mythic": 100
}


# ============================================================
# TRANSFORMER DATA
# ============================================================

BOTS = {
    "Common": [
        "Hound", "Brawn", "Blaster", "Perceptor", "Kup", "Spyglass", "Spectro", "Cliffjumper"
    ],
    "Rare": [
        "Sideswipe", "Jetfire", "Springer",
        "Skywarp", "Thundercracker", "Viewfinder"
    ],
    "Epic": [
        "Wheeljack", "Arcee", "Ultra Magnus",
        "Hot Rod", "Prowl", "Red Alert", "Snarl", "Sludge"
    ],
    "Legendary": [
        "Ratchet", "Ironhide", "Shockwave",
        "Jazz", "Soundwave", "Blitzwing", "Mirage", "Rodimus Prime", "Omega Supreme", "Galvatron"
    ],
    "Mythic": [
        "Optimus Prime", "Megatron", "Bumblebee",
        "Starscream", "Grimlock", "Sixshot"
    ],
    "Godly": ["Unicron", "Metroplex"]
}

CAPSULE_ODDS = {
    "Basic": 40,
    "Rare": 25,
    "Epic": 17,
    "Legendary": 11,
    "Mythic": 5,
    "Godly": 2
}

CAPSULE_CONTENTS = {
    "Basic": {"Common": 60, "Rare": 30, "Epic": 10},
    "Rare": {"Common": 60, "Rare": 30, "Epic": 10},
    "Epic": {"Rare": 30, "Epic": 60, "Legendary": 10},
    "Legendary": {"Epic": 30, "Legendary": 60, "Mythic": 10},
    "Mythic": {"Legendary": 30, "Mythic": 60, "Godly": 10},
    "Godly": {"Legendary": 10, "Mythic": 60, "Godly": 30}
}


# ============================================================
# PROFILE DATA
# Stats: Strength, Speed, Intelligence, Durability, Firepower
# ============================================================

PROFILE_STATS = {
    "Hound": (65, 55, 60, 65, 55),
    "Brawn": (90, 35, 35, 85, 65),
    "Blaster": (65, 60, 65, 60, 75),
    "Perceptor": (35, 40, 100, 50, 70),
    "Kup": (70, 45, 75, 70, 60),
    "Spyglass": (50, 45, 70, 45, 50),
    "Spectro": (45, 50, 70, 50, 45),
    "Cliffjumper": (70, 80, 55, 65, 75),

    "Sideswipe": (75, 85, 50, 65, 70),
    "Jetfire": (85, 80, 85, 85, 90),
    "Springer": (80, 75, 65, 80, 75),
    "Skywarp": (65, 90, 65, 65, 80),
    "Thundercracker": (70, 80, 65, 70, 80),
    "Viewfinder": (70, 50, 45, 50, 70),

    "Wheeljack": (55, 55, 95, 60, 75),
    "Arcee": (65, 90, 70, 65, 75),
    "Ultra Magnus": (90, 55, 80, 95, 85),
    "Hot Rod": (75, 85, 65, 70, 80),
    "Prowl": (65, 70, 90, 65, 70),
    "Red Alert": (65, 70, 80, 60, 65),

    "Ratchet": (55, 45, 90, 65, 60),
    "Ironhide": (90, 45, 65, 90, 85),
    "Shockwave": (75, 55, 100, 85, 95),
    "Snarl": (85, 45, 60, 95, 70),
    "Sludge": (95, 40, 55, 95, 70),
    "Rodimus Prime": (75, 85, 85, 65, 95),
    "Omega Supreme": (95, 50, 75, 100, 80),
    "Galvatron": (90, 65, 85, 75, 100),
    "Mirage": (60, 95, 90, 60, 70),
    "Jazz": (65, 90, 75, 65, 75),
    "Soundwave": (70, 65, 95, 85, 90),
    "Blitzwing": (80, 80, 80, 80, 100),

    "Optimus Prime": (100, 75, 95, 100, 95),
    "Megatron": (100, 80, 90, 100, 100),
    "Bumblebee": (65, 95, 75, 65, 70),
    "Starscream": (80, 95, 85, 75, 90),
    "Grimlock": (100, 55, 55, 100, 95),
    "Sixshot": (100, 90, 80, 90, 100),

    "Unicron": (100, 70, 100, 100, 100),
    "Metroplex": (100, 80, 90, 100, 100)
}

PROFILE_DESCRIPTIONS = {
    "Hound": "An Autobot scout specialising in reconnaissance and exploration.",
    "Brawn": "A powerful Autobot known for incredible strength and toughness.",
    "Blaster": "An Autobot communications specialist with a love of music.",
    "Perceptor": "An exceptionally intelligent Autobot scientist and researcher.",
    "Kup": "An experienced Autobot veteran with extensive battlefield knowledge.",
    "Spyglass": "A not so bright decepticon camera enthusiast",
    "Spectro": "A short tempered decepticon camera enthusiast",
    "Cliffjumper": "A bold Autobot scout who favours quick attacks and close-range firepower.",

    "Sideswipe": "A fast and confident Autobot warrior.",
    "Jetfire": "A powerful flying Autobot with advanced technology.",
    "Springer": "A versatile Autobot Wrecker capable of taking multiple forms.",
    "Skywarp": "A Decepticon seeker known for teleportation.",
    "Thundercracker": "A powerful Decepticon seeker with aerial combat skills.",
    "Viewfinder": "An intelligent decepticon camera part always babysitting Spyglass and Spectro",

    "Wheeljack": "An inventive Autobot engineer and creator.",
    "Arcee": "A skilled Autobot warrior known for speed and agility.",
    "Ultra Magnus": "A powerful Autobot commander and battlefield leader.",
    "Hot Rod": "A brave young Autobot with a greater destiny.",
    "Prowl": "An intelligent Autobot strategist.",
    "Red Alert": "An Autobot medic turned soldier.",

    "Ratchet": "The Autobots' chief medic.",
    "Ironhide": "A tough and experienced Autobot warrior.",
    "Shockwave": "A logical Decepticon scientist.",
    "Snarl": "A Dinobot who puts strength and armour first.",
    "Sludge": "A Dinobot built for close combat and long battles.",
    "Rodimus Prime": "The upgraded form of Hot Rod. A fast Autobot leader.",
    "Omega Supreme": "A heavily armoured Autobot guardian.",
    "Galvatron": "A Decepticon commander with devastating firepower.",
    "Mirage": "A fast Autobot scout who relies on speed and intelligence.",
    "Jazz": "A stylish Autobot specialist known for adaptability.",
    "Soundwave": "A loyal Decepticon communications officer.",
    "Blitzwing": "An ambitious Decepticon triple changer with high strengths",

    "Optimus Prime": "The noble leader of the Autobots, dedicated to protecting freedom.",
    "Megatron": "The ruthless leader of the Decepticons.",
    "Bumblebee": "A courageous Autobot scout known for determination.",
    "Starscream": "An ambitious Decepticon seeker.",
    "Grimlock": "The mighty leader of the Dinobots.",
    "Sixshot": "The strong six form Decepticon capable of killing the likes of Optimus Prime",
    "Unicron": "A colossal cosmic entity capable of consuming entire worlds.",
    "Metroplex": "The Autobot titan that transforms into the famed Autobot city"
}

PROFILE_IMAGE_PAGES = {
    name: name + " (Transformers)"
    for names in BOTS.values()
    for name in names
}

PROFILE_IMAGE_PAGES.update({
    "Optimus Prime": "Optimus Prime",
    "Megatron": "Megatron (Transformers)",
    "Starscream": "Starscream",
    "Unicron": "Unicron",
    "Ultra Magnus": "Ultra Magnus"
})


# ============================================================
# QUIZ
# ============================================================

QUIZ = [
    {
        "question": "What is Optimus Prime's faction?",
        "options": ["Autobots", "Decepticons", "Maximals"],
        "answer": 0
    },
    {
        "question": "Who leads the Decepticons?",
        "options": ["Soundwave", "Megatron", "Starscream"],
        "answer": 1
    },
    {
        "question": "What vehicle does Bumblebee traditionally become in G1?",
        "options": ["Motorcycle", "Truck", "Volkswagen Beetle"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known as a scientist?",
        "options": ["Perceptor", "Brawn", "Hound"],
        "answer": 0
    },
    {
        "question": "Who is Megatron's ambitious second-in-command?",
        "options": ["Shockwave", "Starscream", "Thundercracker"],
        "answer": 1
    },
    {
        "question": "What is Soundwave famous for?",
        "options": ["Being a medic", "Building weapons", "Cassette minions"],
        "answer": 2
    },
    {
        "question": "Which Autobot is a medic?",
        "options": ["Ratchet", "Jazz", "Ironhide"],
        "answer": 0
    },
    {
        "question": "Which Transformer is famous for strength?",
        "options": ["Wheeljack", "Brawn", "Cliffjumper"],
        "answer": 1
    },
    {
        "question": "What is the name of the Dinobot leader?",
        "options": ["Grimlock", "Sludge", "Snarl"],
        "answer": 0
    },
    {
        "question": "What is the name of the planet-eating Transformer?",
        "options": ["Primus", "Unicron", "Omega Supreme"],
        "answer": 1
    },
    {
        "question": "Which group combines to form Devastator?",
        "options": ["Constructicons", "Combaticons", "Stunticons"],
        "answer": 0
    },
    {
        "question": "Who leads the Maximals in Beast Wars?",
        "options": ["Optimus Primal", "Cheetor", "Rhinox"],
        "answer": 0
    },
    {
        "question": "What animal does Cheetor become?",
        "options": ["Gorilla", "Cheetah", "Rhinoceros"],
        "answer": 1
    },
    {
        "question": "Which Transformer is known for teleportation?",
        "options": ["Ironhide", "Hound", "Skywarp"],
        "answer": 2
    },
    {
        "question": "Which Autobot is a skilled strategist?",
        "options": ["Brawn", "Prowl", "Cliffjumper"],
        "answer": 1
    },
    {
        "question": "What is Hot Rod's upgraded name?",
        "options": ["Rodimus Prime", "Ultra Magnus", "Galvatron"],
        "answer": 0
    },
    {
        "question": "Which Transformer is known for inventing gadgets?",
        "options": ["Hound", "Prowl", "Wheeljack"],
        "answer": 2
    },
    {
        "question": "Which Decepticon is known for logic and science?",
        "options": ["Shockwave", "Starscream", "Rumble"],
        "answer": 0
    },
    {
        "question": "Which Transformer becomes a cassette player?",
        "options": ["Soundwave", "Shockwave", "Blitzwing"],
        "answer": 0
    },
    {
        "question": "Which Transformer is a Dinobot?",
        "options": ["Grimlock", "Jazz", "Hound"],
        "answer": 0
    }
]


# ============================================================
# DATABASE
# ============================================================

def db():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row
    )


def create_tables(con):

    con.execute("""
        CREATE TABLE IF NOT EXISTS players (
            id SERIAL PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            energon INTEGER NOT NULL DEFAULT 100,
            last_hourly DOUBLE PRECISION NOT NULL DEFAULT 0,
            last_quiz DATE,
            showcase TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS collection (
            player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
            transformer TEXT NOT NULL,
            rarity TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (player_id, transformer)
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS tokens (
            token_hash TEXT PRIMARY KEY,
            player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
            expires_at DOUBLE PRECISION NOT NULL
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS quiz_sessions (
            id TEXT PRIMARY KEY,
            player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
            questions JSONB NOT NULL,
            created_at DOUBLE PRECISION NOT NULL
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS trade_listings (
            id SERIAL PRIMARY KEY,
            owner_id INTEGER NOT NULL
                REFERENCES players(id) ON DELETE CASCADE,
            transformer TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS trade_offers (
            id SERIAL PRIMARY KEY,
            listing_id INTEGER NOT NULL
                REFERENCES trade_listings(id) ON DELETE CASCADE,
            offerer_id INTEGER NOT NULL
                REFERENCES players(id) ON DELETE CASCADE,
            transformer TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    # Legacy offers keep their original transformer value; new offers
    # also store the complete reserved bundle.
    con.execute("""
        ALTER TABLE trade_offers ADD COLUMN IF NOT EXISTS transformers JSONB
    """)

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_trade_listings_status
        ON trade_listings(status)
    """)

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_trade_offers_listing
        ON trade_offers(listing_id)
    """)

    # V1.9: add a separate table without altering existing player accounts,
    # trade offers or collection rows.
    con.execute("""
        CREATE TABLE IF NOT EXISTS transformer_bounties (
            id SERIAL PRIMARY KEY,
            creator_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            requested_transformer TEXT NOT NULL,
            rewards JSONB NOT NULL,
            status TEXT NOT NULL DEFAULT 'Available'
                CHECK (status IN ('Available', 'Completed', 'Cancelled')),
            claimer_id INTEGER REFERENCES players(id) ON DELETE SET NULL,
            selected_reward TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            completed_at TIMESTAMPTZ
        )
    """)
    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_bounties_status
        ON transformer_bounties(status, created_at DESC)
    """)
    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_bounties_creator
        ON transformer_bounties(creator_id)
    """)


def setup_database():

    with db() as con:

        con.execute("""
            CREATE TABLE IF NOT EXISTS app_migrations (
                migration_key TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

        reset_done = con.execute("""
            SELECT migration_key
            FROM app_migrations
            WHERE migration_key = %s
        """, (RESET_KEY,)).fetchone()

        # Non-destructive setup: a missing migration marker must never wipe accounts.
        create_tables(con)

        if not reset_done:
            con.execute("""
                INSERT INTO app_migrations(migration_key)
                VALUES (%s)
                ON CONFLICT (migration_key) DO NOTHING
            """, (RESET_KEY,))


@app.on_event("startup")
def startup():
    setup_database()


# ============================================================
# SECURITY
# ============================================================

def hash_password(password):

    salt = secrets.token_bytes(16)

    hashed = hashlib.scrypt(
        password.encode(),
        salt=salt,
        n=16384,
        r=8,
        p=1
    )

    return salt.hex() + ":" + hashed.hex()


def verify_password(password, stored):

    try:
        salt_hex, hash_hex = stored.split(":")

        actual = hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt_hex),
            n=16384,
            r=8,
            p=1
        )

        return hmac.compare_digest(
            actual,
            bytes.fromhex(hash_hex)
        )

    except Exception:
        return False


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_player(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    with db() as con:

        player = con.execute("""
            SELECT
                p.id,
                p.username,
                p.energon,
                p.last_hourly,
                p.last_quiz,
                p.showcase
            FROM tokens t
            JOIN players p ON p.id = t.player_id
            WHERE t.token_hash = %s
            AND t.expires_at > %s
        """, (
            token_hash(credentials.credentials),
            time.time()
        )).fetchone()

    if not player:
        raise HTTPException(
            401,
            "Invalid or expired login. Please log in again."
        )

    return player


# ============================================================
# REQUEST MODELS
# ============================================================

class AccountRequest(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)


class QuizSubmit(BaseModel):
    session_id: str
    answers: list[int] = Field(min_length=5, max_length=5)


class ListingRequest(BaseModel):
    transformer: str


class OfferRequest(BaseModel):
    # Support existing single-bot clients and the new bundle request.
    transformer: str | None = None
    transformers: list[str] | None = Field(default=None, min_length=1, max_length=100)


class BountyCreateRequest(BaseModel):
    requested_transformer: str
    rewards: list[str] = Field(min_length=1)


class BountyClaimRequest(BaseModel):
    selected_reward: str


class ShowcaseRequest(BaseModel):
    transformer: str

class SellDuplicateRequest(BaseModel):
    transformer: str


class MassSpinRequest(BaseModel):
    count: int


# ============================================================
# COLLECTION HELPERS
# ============================================================

def rarity_of(transformer):

    for rarity, names in BOTS.items():
        if transformer in names:
            return rarity

    return None


def owns(con, player_id, transformer):

    row = con.execute("""
        SELECT quantity
        FROM collection
        WHERE player_id = %s
        AND transformer = %s
    """, (player_id, transformer)).fetchone()

    return bool(row and row["quantity"] > 0)


def add_bot(con, player_id, transformer, checkpoint=True):

    rarity = rarity_of(transformer)

    if not rarity:
        raise HTTPException(400, "Unknown Transformer.")

    con.execute("""
        INSERT INTO collection (
            player_id, transformer, rarity, quantity
        )
        VALUES (%s, %s, %s, 1)
        ON CONFLICT (player_id, transformer)
        DO UPDATE SET quantity = collection.quantity + 1
    """, (player_id, transformer, rarity))

    if checkpoint:
        return v22_after_gain(con, player_id)
    return 0


def remove_bot(con, player_id, transformer):

    row = con.execute("""
        SELECT quantity
        FROM collection
        WHERE player_id = %s
        AND transformer = %s
        FOR UPDATE
    """, (player_id, transformer)).fetchone()

    if not row:
        return False

    if row["quantity"] <= 1:
        con.execute("""
            DELETE FROM collection
            WHERE player_id = %s
            AND transformer = %s
        """, (player_id, transformer))
    else:
        con.execute("""
            UPDATE collection
            SET quantity = quantity - 1
            WHERE player_id = %s
            AND transformer = %s
        """, (player_id, transformer))

    return True


def get_collection(con, player_id):

    return con.execute("""
        SELECT transformer, rarity, quantity
        FROM collection
        WHERE player_id = %s
        ORDER BY
            CASE rarity
                WHEN 'Godly' THEN 1
                WHEN 'Mythic' THEN 2
                WHEN 'Legendary' THEN 3
                WHEN 'Epic' THEN 4
                WHEN 'Rare' THEN 5
                ELSE 6
            END,
            transformer
    """, (player_id,)).fetchall()


# ============================================================
# ACCOUNT ROUTES
# ============================================================

@app.post("/api/v1/auth/register")
def register(data: AccountRequest):

    username = data.username.strip()

    if not username or not username.replace("_", "").isalnum():
        raise HTTPException(
            400,
            "Username can only contain letters, numbers and underscores."
        )

    if len(username) < 3:
        raise HTTPException(400, "Username must have at least 3 characters.")

    with db() as con:

        exists = con.execute("""
            SELECT id
            FROM players
            WHERE LOWER(username) = LOWER(%s)
        """, (username,)).fetchone()

        if exists:
            raise HTTPException(409, "That username is already taken.")

        player = con.execute("""
            INSERT INTO players (username, password_hash)
            VALUES (%s, %s)
            RETURNING id, username, energon
        """, (username, hash_password(data.password))).fetchone()

    return {"message": "Account created", "player": player}


@app.post("/api/v1/auth/login")
def login(data: AccountRequest):

    with db() as con:

        player = con.execute("""
            SELECT id, username, password_hash, energon
            FROM players
            WHERE LOWER(username) = LOWER(%s)
        """, (data.username.strip(),)).fetchone()

        if not player or not verify_password(
            data.password,
            player["password_hash"]
        ):
            raise HTTPException(401, "Incorrect username or password.")

        token = secrets.token_urlsafe(32)

        con.execute("""
            INSERT INTO tokens (token_hash, player_id, expires_at)
            VALUES (%s, %s, %s)
        """, (
            token_hash(token),
            player["id"],
            time.time() + 30 * 86400
        ))

    return {
        "token": token,
        "player": {
            "id": player["id"],
            "username": player["username"],
            "energon": player["energon"]
        }
    }


@app.post("/api/v1/auth/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    with db() as con:
        con.execute("""
            DELETE FROM tokens
            WHERE token_hash = %s
        """, (token_hash(credentials.credentials),))

    return {"message": "Logged out"}


@app.get("/api/v1/player/me")
def me(player=Depends(current_player)):
    return dict(player)


@app.get("/api/v1/player/collection")
def collection(player=Depends(current_player)):

    with db() as con:
        items = get_collection(con, player["id"])

        ledger = con.execute("SELECT set_key, energon FROM v22_set_rewards WHERE player_id=%s",
                             (player["id"],)).fetchall()
        balance = con.execute("SELECT energon FROM players WHERE id=%s", (player["id"],)).fetchone()
    return {"collection": items, "summary": v22_summary(items, ledger), "energon": balance["energon"]}

@app.post("/api/v1/game/sell-duplicate")
def sell_duplicate(
    data: SellDuplicateRequest,
    player=Depends(current_player)
):
    transformer = data.transformer.strip()

    with db() as con:

        player_row = con.execute("""
            SELECT energon
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        item = con.execute("""
            SELECT rarity, quantity
            FROM collection
            WHERE player_id = %s
            AND transformer = %s
            FOR UPDATE
        """, (player["id"], transformer)).fetchone()

        if not item:
            raise HTTPException(404, "You don't own that Transformer.")

        if item["rarity"] == "Godly":
            raise HTTPException(400, "Godly Transformers cannot be sold.")

        if item["quantity"] < 2:
            raise HTTPException(
                400,
                "You must own at least two copies to sell a duplicate."
            )

        reward = SELL_PRICES.get(item["rarity"])

        if reward is None:
            raise HTTPException(400, "This Transformer cannot be sold.")

        new_quantity = item["quantity"] - 1
        new_balance = player_row["energon"] + reward

        con.execute("""
            UPDATE collection
            SET quantity = quantity - 1
            WHERE player_id = %s
            AND transformer = %s
        """, (player["id"], transformer))

        con.execute("""
            UPDATE players
            SET energon = %s
            WHERE id = %s
        """, (new_balance, player["id"]))

    return {
        "message": f"Sold one {transformer} for {reward} Energon.",
        "transformer": transformer,
        "rarity": item["rarity"],
        "reward": reward,
        "quantity": new_quantity,
        "energon": new_balance
    }


@app.post("/api/v1/game/sell-all-duplicates")
def sell_all_duplicates(
    data: SellDuplicateRequest,
    player=Depends(current_player)
):
    transformer = data.transformer.strip()

    with db() as con:
        player_row = con.execute("""
            SELECT energon
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        item = con.execute("""
            SELECT rarity, quantity
            FROM collection
            WHERE player_id = %s AND transformer = %s
            FOR UPDATE
        """, (player["id"], transformer)).fetchone()

        if not item:
            raise HTTPException(404, "You don't own that Transformer.")
        if item["rarity"] == "Godly":
            raise HTTPException(400, "Godly Transformers cannot be sold.")
        if item["quantity"] < 2:
            raise HTTPException(400, "You must own at least two copies to sell duplicates.")

        price = SELL_PRICES.get(item["rarity"])
        if price is None:
            raise HTTPException(400, "This Transformer cannot be sold.")

        sold_quantity = item["quantity"] - 1
        reward = sold_quantity * price
        new_balance = player_row["energon"] + reward

        con.execute("""
            UPDATE collection SET quantity = 1
            WHERE player_id = %s AND transformer = %s
        """, (player["id"], transformer))
        con.execute("""
            UPDATE players SET energon = %s
            WHERE id = %s
        """, (new_balance, player["id"]))

    return {
        "message": f"Sold {sold_quantity} duplicate {transformer}(s) for {reward} Energon. One copy was kept.",
        "transformer": transformer,
        "rarity": item["rarity"],
        "sold_quantity": sold_quantity,
        "kept_quantity": 1,
        "reward": reward,
        "energon": new_balance
    }


# ============================================================
# TRANSFORMER PROFILE ROUTE
# ============================================================

@app.get("/api/v1/player/transformers/{transformer}")
def transformer_profile(
    transformer: str,
    player=Depends(current_player)
):

    rarity = rarity_of(transformer)

    if not rarity:
        raise HTTPException(404, "Transformer not found.")

    with db() as con:

        item = con.execute("""
            SELECT quantity
            FROM collection
            WHERE player_id = %s
            AND transformer = %s
        """, (player["id"], transformer)).fetchone()

    if not item or item["quantity"] <= 0:
        raise HTTPException(403, "You don't own this Transformer.")

    stats = PROFILE_STATS[transformer]

    return {
        "name": transformer,
        "rarity": rarity,
        "quantity": item["quantity"],
        "description": PROFILE_DESCRIPTIONS[transformer],
        "raid_strength": RAID_STRENGTH[rarity],
        "raid_dps": RAID_BASE_DPS * RAID_STRENGTH[rarity],
        "image_page": PROFILE_IMAGE_PAGES[transformer],
        "stats": {
            "Strength": stats[0],
            "Speed": stats[1],
            "Intelligence": stats[2],
            "Durability": stats[3],
            "Firepower": stats[4]
        }
    }


# Profile artwork is optional. Prefer approved files supplied by the game owner.
PROFILE_IMAGE_DIR = Path(__file__).resolve().parent / "profile_images"
PROFILE_IMAGE_EXTENSIONS = (".webp", ".png", ".jpg", ".jpeg")
PROFILE_IMAGE_CACHE = {}


def profile_image_file(transformer):
    if not rarity_of(transformer):
        return None
    basename = transformer.lower().replace(" ", "-")
    for extension in PROFILE_IMAGE_EXTENSIONS:
        candidate = PROFILE_IMAGE_DIR / (basename + extension)
        if candidate.is_file():
            return candidate
    return None


@app.get("/profile-images/{transformer}")
def serve_profile_image(transformer: str):
    # No arbitrary paths: only the game's catalogue and approved extensions.
    path = profile_image_file(transformer)
    if not path:
        raise HTTPException(404, "Profile artwork unavailable.")
    return FileResponse(path)


def profile_wiki_query(host, params):
    url = "https://" + host + "/w/api.php?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={
        "User-Agent": "TransformersSlotsOnline/1.9 (profile artwork; https://transformers-slots-online.onrender.com)",
        "Accept": "application/json"
    })
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.loads(response.read(2_000_000).decode("utf-8"))
    if data.get("error"):
        return {}
    return data


def profile_open_image(transformer):
    # Request only free-license lead images, and verify the actual Commons
    # file license and attribution. Never substitute unrelated character art.
    titles = [transformer + " (Transformers)", transformer + " (character)", transformer]
    data = profile_wiki_query("en.wikipedia.org", {
        "action": "query", "format": "json", "formatversion": 2,
        "redirects": 1, "titles": "|".join(titles),
        "prop": "pageimages|extracts|pageprops", "exintro": 1, "explaintext": 1,
        "exchars": 900, "piprop": "name", "pilicense": "free"
    })
    accepted_titles = {t.casefold() for t in titles}
    for page in data.get("query", {}).get("pages", []):
        if page.get("title", "").casefold() not in accepted_titles:
            continue
        if "disambiguation" in page.get("pageprops", {}):
            continue
        if "transformers" not in page.get("extract", "").casefold():
            continue
        filename = page.get("pageimage")
        if not filename:
            continue
        commons = profile_wiki_query("commons.wikimedia.org", {
            "action": "query", "format": "json", "formatversion": 2,
            "titles": "File:" + filename, "prop": "imageinfo",
            "iiprop": "url|mime|extmetadata", "iiurlwidth": 600,
            "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist"
        })
        for item in commons.get("query", {}).get("pages", []):
            info = next(iter(item.get("imageinfo", [])), {})
            meta = info.get("extmetadata", {})
            license_name = meta.get("LicenseShortName", {}).get("value", "")
            license_url = meta.get("LicenseUrl", {}).get("value", "")
            artist_html = meta.get("Artist", {}).get("value", "")
            artist = html.unescape(re.sub(r"<[^>]*>", "", artist_html)).strip()
            allowed = (license_name.startswith(("CC BY ", "CC BY-SA ", "CC0"))
                       or license_name in ("Public domain", "Public Domain", "PD"))
            if not allowed or (license_name.startswith("CC BY") and not artist):
                continue
            image_url = info.get("thumburl") or info.get("url") or ""
            parsed = urllib.parse.urlparse(image_url)
            if parsed.scheme != "https" or parsed.hostname != "upload.wikimedia.org":
                continue
            if info.get("mime") not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
                continue
            if not urllib.parse.urlparse(license_url).scheme == "https":
                license_url = None
            return {
                "image_url": image_url,
                "source_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote("File:" + filename.replace(" ", "_")),
                "attribution": (artist + " · " if artist else "") + license_name,
                "license_url": license_url
            }
    return {"image_url": None, "source_url": None}


@app.get("/api/v1/player/transformers/{transformer}/image")
def transformer_image(transformer: str, player=Depends(current_player)):
    if not rarity_of(transformer):
        raise HTTPException(404, "Transformer not found.")

    if profile_image_file(transformer):
        return {"image_url": "/profile-images/" + urllib.parse.quote(transformer),
                "source_url": None, "attribution": "Game profile artwork"}

    cached = PROFILE_IMAGE_CACHE.get(transformer)
    now = time.time()
    if cached and cached[0] > now:
        return cached[1]

    try:
        result = profile_open_image(transformer)
    except (OSError, ValueError, KeyError, TypeError):
        result = {"image_url": None, "source_url": None}

    # Cache successful lookups and briefly cache missing images, so opening
    # the same profile repeatedly does not overload the external service.
    PROFILE_IMAGE_CACHE[transformer] = (now + (86400 if result["image_url"] else 300), result)
    return result


# ============================================================
# HOURLY ENERGON
# ============================================================

@app.post("/api/v1/game/hourly")
def hourly(player=Depends(current_player)):

    now = time.time()

    with db() as con:

        row = con.execute("""
            SELECT energon, last_hourly
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        remaining = HOURLY_SECONDS - (now - row["last_hourly"])

        if remaining > 0:
            raise HTTPException(
                400,
                f"Next reward available in {int(remaining)} seconds."
            )

        balance = row["energon"] + HOURLY_REWARD

        con.execute("""
            UPDATE players
            SET energon = %s, last_hourly = %s
            WHERE id = %s
        """, (balance, now, player["id"]))

        v2_activity(con, player["id"], {"hourly": 1})

    return {"reward": HOURLY_REWARD, "energon": balance}


# ============================================================
# SLOTS
# ============================================================

def weighted_choice(weights):

    return random.choices(
        list(weights.keys()),
        weights=list(weights.values()),
        k=1
    )[0]


@app.post("/api/v1/game/spin")
def spin(player=Depends(current_player)):

    with db() as con:

        row = con.execute("""
            SELECT energon
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        if row["energon"] < SPIN_COST:
            raise HTTPException(400, "Not enough Energon.")

        capsule = weighted_choice(CAPSULE_ODDS)
        rarity = weighted_choice(CAPSULE_CONTENTS[capsule])
        world = v2_selected_world(con, player['id'])
        transformer = random.choice(v2_world_pool(world, rarity))

        balance = row["energon"] - SPIN_COST

        con.execute("""
            UPDATE players
            SET energon = %s
            WHERE id = %s
        """, (balance, player["id"]))

        balance += add_bot(con, player["id"], transformer)
        v2_spin_activity(con, player["id"], world, [{"rarity": rarity}])

        item = con.execute("""
            SELECT quantity
            FROM collection
            WHERE player_id = %s AND transformer = %s
        """, (player["id"], transformer)).fetchone()

    return {
        "capsule": capsule,
        "transformer": transformer,
        "rarity": rarity,
        "quantity": item["quantity"],
        "energon": balance
    }


@app.post("/api/v1/game/spin-multiple")
def spin_multiple(data: MassSpinRequest, player=Depends(current_player)):
    if data.count not in (10, 50, 100):
        raise HTTPException(400, "Choose 10, 50 or 100 spins.")

    total_cost = SPIN_COST * data.count
    results = []

    with db() as con:
        row = con.execute("""
            SELECT energon
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        if row["energon"] < total_cost:
            raise HTTPException(400, f"You need {total_cost} Energon for {data.count} spins.")

        world = v2_selected_world(con, player['id'])
        for _ in range(data.count):
            capsule = weighted_choice(CAPSULE_ODDS)
            rarity = weighted_choice(CAPSULE_CONTENTS[capsule])
            transformer = random.choice(v2_world_pool(world, rarity))
            add_bot(con, player["id"], transformer, checkpoint=False)
            results.append({
                "capsule": capsule,
                "transformer": transformer,
                "rarity": rarity
            })

        balance = row["energon"] - total_cost
        con.execute("""
            UPDATE players SET energon = %s
            WHERE id = %s
        """, (balance, player["id"]))

        balance += v22_after_gain(con, player["id"])
        v2_spin_activity(con, player["id"], world, results)

    return {
        "count": data.count,
        "total_cost": total_cost,
        "spins": results,
        "energon": balance
    }


# ============================================================
# DAILY QUIZ
# ============================================================

@app.post("/api/v1/quiz/start")
def quiz_start(player=Depends(current_player)):

    selected = random.sample(QUIZ, 5)

    questions = [
        {
            "question": q["question"],
            "options": q["options"],
            "answer": q["answer"]
        }
        for q in selected
    ]

    session_id = secrets.token_urlsafe(20)

    with db() as con:
        con.execute("""
            INSERT INTO quiz_sessions (id, player_id, questions, created_at)
            VALUES (%s, %s, %s, %s)
        """, (
            session_id,
            player["id"],
            Jsonb(questions),
            time.time()
        ))

    return {
        "session_id": session_id,
        "questions": [
            {
                "question": q["question"],
                "options": q["options"]
            }
            for q in questions
        ]
    }


@app.post("/api/v1/quiz/submit")
def quiz_submit(
    data: QuizSubmit,
    player=Depends(current_player)
):

    with db() as con:

        session = con.execute("""
            SELECT questions, created_at
            FROM quiz_sessions
            WHERE id = %s AND player_id = %s
        """, (data.session_id, player["id"])).fetchone()

        if not session:
            raise HTTPException(404, "Quiz session not found.")

        if time.time() - session["created_at"] > 3600:
            raise HTTPException(400, "Quiz session expired.")

        questions = session["questions"]

        correct = sum(
            1 for i, q in enumerate(questions)
            if data.answers[i] == q["answer"]
        )

        today = time.strftime("%Y-%m-%d", time.gmtime())

        row = con.execute("""
            SELECT last_quiz, energon
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        rewarded = correct == 5 and str(row["last_quiz"]) != today
        balance = row["energon"]

        if rewarded:
            balance += QUIZ_REWARD

            con.execute("""
                UPDATE players
                SET energon = %s, last_quiz = CURRENT_DATE
                WHERE id = %s
            """, (balance, player["id"]))

        if rewarded:
            v2_activity(con, player["id"], {"quiz": 1})

        con.execute("""
            DELETE FROM quiz_sessions WHERE id = %s
        """, (data.session_id,))

    return {
        "correct": correct,
        "total": 5,
        "rewarded": rewarded,
        "reward": QUIZ_REWARD if rewarded else 0,
        "energon": balance
    }


# ============================================================
# TRADING EXCHANGE
# ============================================================

@app.post("/api/v1/trades/listings")
def create_listing(
    data: ListingRequest,
    player=Depends(current_player)
):

    if not rarity_of(data.transformer):
        raise HTTPException(400, "Choose a valid Transformer.")

    with db() as con:

        if not remove_bot(con, player["id"], data.transformer):
            raise HTTPException(400, "You don't own that Transformer.")

        listing = con.execute("""
            INSERT INTO trade_listings (owner_id, transformer)
            VALUES (%s, %s)
            RETURNING id
        """, (player["id"], data.transformer)).fetchone()

    return {
        "message": "Your Transformer has been listed for trade.",
        "listing_id": listing["id"]
    }


@app.get("/api/v1/trades/listings")
def list_listings(player=Depends(current_player)):

    with db() as con:

        rows = con.execute("""
            SELECT l.id, l.transformer, l.created_at,
                   p.username AS owner
            FROM trade_listings l
            JOIN players p ON p.id = l.owner_id
            WHERE l.status = 'Open' AND l.owner_id <> %s
            ORDER BY l.created_at DESC
        """, (player["id"],)).fetchall()

        mine = con.execute("""
            SELECT id, transformer, created_at, status
            FROM trade_listings
            WHERE owner_id = %s AND status = 'Open'
            ORDER BY created_at DESC
        """, (player["id"],)).fetchall()

    return {"listings": rows, "my_listings": mine}


def trade_offer_bots(offer):
    # Existing pending/history rows have only the legacy single-bot column.
    return offer["transformers"] if offer.get("transformers") is not None else [offer["transformer"]]


@app.post("/api/v1/trades/listings/{listing_id}/offers")
def make_offer(
    listing_id: int,
    data: OfferRequest,
    player=Depends(current_player)
):

    if data.transformer is not None and data.transformers is not None:
        raise HTTPException(400, "Send either a single Transformer or an offer bundle.")
    team = data.transformers if data.transformers is not None else [data.transformer]
    if not team or len(team) > 100 or any(not rarity_of(name) for name in team):
        raise HTTPException(400, "Choose 1 to 100 valid Transformers to offer.")

    with db() as con:

        listing = con.execute("""
            SELECT id, owner_id, status
            FROM trade_listings
            WHERE id = %s
            FOR UPDATE
        """, (listing_id,)).fetchone()

        if not listing or listing["status"] != "Open":
            raise HTTPException(404, "This listing is no longer available.")

        if listing["owner_id"] == player["id"]:
            raise HTTPException(400, "You cannot offer on your own listing.")

        pending = con.execute("""
            SELECT id FROM trade_offers
            WHERE listing_id = %s
            AND offerer_id = %s
            AND status = 'Pending'
        """, (listing_id, player["id"])).fetchone()

        if pending:
            raise HTTPException(409, "You already have a pending offer.")

        # Reserve every copy in a single transaction. If any is missing,
        # the exception rolls back the entire bundle.
        for transformer in sorted(team):
            if not remove_bot(con, player["id"], transformer):
                raise HTTPException(400, f"You do not own enough copies of {transformer}.")

        offer = con.execute("""
            INSERT INTO trade_offers (listing_id, offerer_id, transformer, transformers)
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """, (listing_id, player["id"], team[0], Jsonb(team))).fetchone()

    return {"message": "Your offer has been sent.", "offer_id": offer["id"]}


@app.get("/api/v1/trades/my-offers")
def my_offers(player=Depends(current_player)):

    with db() as con:
        rows = con.execute("""
            SELECT o.id AS offer_id, o.transformer, o.status,
                   COALESCE(o.transformers, jsonb_build_array(o.transformer)) AS transformers,
                   l.id AS listing_id,
                   l.transformer AS listing_transformer,
                   p.username AS listing_owner
            FROM trade_offers o
            JOIN trade_listings l ON l.id = o.listing_id
            JOIN players p ON p.id = l.owner_id
            WHERE o.offerer_id = %s
            ORDER BY o.created_at DESC
        """, (player["id"],)).fetchall()

    return {"offers": rows}


@app.get("/api/v1/trades/incoming")
def incoming_offers(player=Depends(current_player)):

    with db() as con:
        rows = con.execute("""
            SELECT o.id AS offer_id,
                   o.transformer AS offered_transformer,
                   COALESCE(o.transformers, jsonb_build_array(o.transformer)) AS offered_transformers,
                   o.status,
                   l.id AS listing_id,
                   l.transformer AS listed_transformer,
                   p.username AS offerer
            FROM trade_offers o
            JOIN trade_listings l ON l.id = o.listing_id
            JOIN players p ON p.id = o.offerer_id
            WHERE l.owner_id = %s
            AND o.status = 'Pending'
            AND l.status = 'Open'
            ORDER BY o.created_at DESC
        """, (player["id"],)).fetchall()

    return {"offers": rows}


@app.post("/api/v1/trades/offers/{offer_id}/accept")
def accept_offer(offer_id: int, player=Depends(current_player)):

    with db() as con:

        offer = con.execute("""
            SELECT o.id, o.listing_id, o.offerer_id,
                   o.transformer, o.transformers, o.status, l.owner_id,
                   l.transformer AS listed_transformer,
                   l.status AS listing_status
            FROM trade_offers o
            JOIN trade_listings l ON l.id = o.listing_id
            WHERE o.id = %s
            FOR UPDATE OF o, l
        """, (offer_id,)).fetchone()

        if not offer or offer["owner_id"] != player["id"]:
            raise HTTPException(404, "Incoming offer not found.")

        if offer["status"] != "Pending" or offer["listing_status"] != "Open":
            raise HTTPException(400, "This offer is no longer available.")

        for transformer in trade_offer_bots(offer):
            add_bot(con, player["id"], transformer)
        add_bot(con, offer["offerer_id"], offer["listed_transformer"])

        con.execute("""
            UPDATE trade_listings SET status = 'Completed'
            WHERE id = %s
        """, (offer["listing_id"],))

        con.execute("""
            UPDATE trade_offers SET status = 'Accepted'
            WHERE id = %s
        """, (offer_id,))

        other_offers = con.execute("""
            SELECT id, offerer_id, transformer, transformers
            FROM trade_offers
            WHERE listing_id = %s
            AND id <> %s
            AND status = 'Pending'
            FOR UPDATE
        """, (offer["listing_id"], offer_id)).fetchall()

        for other in other_offers:
            for transformer in trade_offer_bots(other):
                add_bot(con, other["offerer_id"], transformer)

            con.execute("""
                UPDATE trade_offers SET status = 'Returned'
                WHERE id = %s
            """, (other["id"],))

    return {"message": "Offer accepted. The trade is complete."}


@app.post("/api/v1/trades/offers/{offer_id}/decline")
def decline_offer(offer_id: int, player=Depends(current_player)):

    with db() as con:

        offer = con.execute("""
            SELECT o.id, o.listing_id, o.offerer_id,
                   o.transformer, o.transformers, o.status, l.owner_id
            FROM trade_offers o
            JOIN trade_listings l ON l.id = o.listing_id
            WHERE o.id = %s
            FOR UPDATE OF o, l
        """, (offer_id,)).fetchone()

        if (
            not offer
            or offer["owner_id"] != player["id"]
            or offer["status"] != "Pending"
        ):
            raise HTTPException(404, "Pending incoming offer not found.")

        con.execute("""
            UPDATE trade_offers SET status = 'Declined'
            WHERE id = %s
        """, (offer_id,))

        for transformer in trade_offer_bots(offer):
            add_bot(con, offer["offerer_id"], transformer)

    return {"message": "Offer declined. All offered Transformers have been returned."}


@app.post("/api/v1/trades/listings/{listing_id}/cancel")
def cancel_listing(listing_id: int, player=Depends(current_player)):

    with db() as con:

        listing = con.execute("""
            SELECT id, owner_id, transformer, status
            FROM trade_listings
            WHERE id = %s
            FOR UPDATE
        """, (listing_id,)).fetchone()

        if (
            not listing
            or listing["owner_id"] != player["id"]
            or listing["status"] != "Open"
        ):
            raise HTTPException(404, "Your open listing wasn't found.")

        con.execute("""
            UPDATE trade_listings SET status = 'Cancelled'
            WHERE id = %s
        """, (listing_id,))

        add_bot(con, player["id"], listing["transformer"])

        pending = con.execute("""
            SELECT id, offerer_id, transformer, transformers
            FROM trade_offers
            WHERE listing_id = %s AND status = 'Pending'
            FOR UPDATE
        """, (listing_id,)).fetchall()

        for offer in pending:
            for transformer in trade_offer_bots(offer):
                add_bot(con, offer["offerer_id"], transformer)

            con.execute("""
                UPDATE trade_offers SET status = 'Returned'
                WHERE id = %s
            """, (offer["id"],))

    return {"message": "Listing cancelled. Reserved Transformers returned."}


# ============================================================
# TRANSFORMER BOUNTIES
# ============================================================

def bounty_reward_counts(rewards):
    counts = {}
    for name in rewards:
        if not rarity_of(name):
            raise HTTPException(400, "Every reward must be a valid Transformer.")
        counts[name] = counts.get(name, 0) + 1
    return counts


def bounty_lock_owned(con, player_id, transformer, amount=1):
    row = con.execute("""
        SELECT quantity FROM collection
        WHERE player_id = %s AND transformer = %s
        FOR UPDATE
    """, (player_id, transformer)).fetchone()
    return bool(row and row["quantity"] >= amount)


@app.post("/api/v1/bounties")
def create_bounty(data: BountyCreateRequest, player=Depends(current_player)):
    if not rarity_of(data.requested_transformer):
        raise HTTPException(400, "Choose exactly one valid requested Transformer.")
    if not data.rewards:
        raise HTTPException(400, "Offer at least one Transformer as a possible reward.")
    counts = bounty_reward_counts(data.rewards)

    with db() as con:
        # Rewards are not reserved or removed. Check all offered copies
        # against the creator's actual collection at publication.
        for name, amount in sorted(counts.items()):
            if not bounty_lock_owned(con, player["id"], name, amount):
                raise HTTPException(400, f"You do not own enough copies of {name}.")

        bounty = con.execute("""
            INSERT INTO transformer_bounties (creator_id, requested_transformer, rewards)
            VALUES (%s, %s, %s)
            RETURNING id
        """, (player["id"], data.requested_transformer, Jsonb(data.rewards))).fetchone()

        v2_bounty_progress(con, player["id"])

    return {"message": "Bounty published.", "bounty_id": bounty["id"]}


@app.get("/api/v1/bounties")
def browse_bounties(player=Depends(current_player)):
    with db() as con:
        owned = get_collection(con, player["id"])
        rows = con.execute("""
            SELECT b.id, b.creator_id, p.username AS creator,
                   b.requested_transformer, b.rewards, b.status,
                   b.claimer_id, c.username AS claimer, b.selected_reward,
                   b.created_at, b.completed_at,
                   ARRAY(
                       SELECT col.transformer
                       FROM collection col
                       WHERE col.player_id = b.creator_id AND col.quantity > 0
                         AND b.rewards ? col.transformer
                   ) AS available_rewards
            FROM transformer_bounties b
            JOIN players p ON p.id = b.creator_id
            LEFT JOIN players c ON c.id = b.claimer_id
            WHERE b.status IN ('Available', 'Completed') OR b.creator_id = %s
            ORDER BY b.created_at DESC, b.id DESC
        """, (player["id"],)).fetchall()

    owned_names = {item["transformer"] for item in owned if item["quantity"] > 0}
    for row in rows:
        row["eligible"] = (
            row["status"] == "Available"
            and row["creator_id"] != player["id"]
            and row["requested_transformer"] in owned_names
            and bool(row["available_rewards"])
        )
    return {
        "available": [r for r in rows if r["status"] == "Available" and r["creator_id"] != player["id"]],
        "mine": [r for r in rows if r["creator_id"] == player["id"]],
        "completed": [r for r in rows if r["status"] == "Completed"],
        "owned": owned,
        "catalogue": [{"transformer": name, "rarity": rarity}
                      for rarity, names in BOTS.items() for name in names]
    }


@app.post("/api/v1/bounties/{bounty_id}/claim")
def claim_bounty(bounty_id: int, data: BountyClaimRequest, player=Depends(current_player)):
    if not rarity_of(data.selected_reward):
        raise HTTPException(400, "Choose exactly one valid offered Transformer.")

    with db() as con:
        # Lock the bounty first. Concurrent claim/cancel requests wait here
        # and then see the final status before they can transfer anything.
        bounty = con.execute("""
            SELECT id, creator_id, requested_transformer, rewards, status
            FROM transformer_bounties WHERE id = %s FOR UPDATE
        """, (bounty_id,)).fetchone()
        if not bounty:
            raise HTTPException(404, "Bounty not found.")
        if bounty["status"] != "Available":
            raise HTTPException(409, "This bounty is no longer available.")
        if bounty["creator_id"] == player["id"]:
            raise HTTPException(400, "You cannot claim your own bounty.")
        if data.selected_reward not in bounty["rewards"]:
            raise HTTPException(400, "That reward is not offered in this bounty.")

        creator_id = bounty["creator_id"]
        claimer_id = player["id"]
        accounts = con.execute("""
            SELECT id FROM players WHERE id IN (%s, %s)
            ORDER BY id FOR KEY SHARE
        """, (creator_id, claimer_id)).fetchall()
        if len(accounts) != 2:
            raise HTTPException(404, "One of the accounts is no longer available.")

        requested = bounty["requested_transformer"]
        chosen = data.selected_reward
        # Lock both giving inventory rows in a consistent order, checking
        # live ownership rather than trusting the displayed bounty.
        outgoing = sorted([(claimer_id, requested), (creator_id, chosen)])
        for owner, name in outgoing:
            if not bounty_lock_owned(con, owner, name):
                if owner == claimer_id:
                    raise HTTPException(400, f"You no longer own {name}.")
                raise HTTPException(409, f"The creator no longer owns {name}. Choose another reward.")

        # Both removals and both additions occur inside this transaction.
        for owner, name in outgoing:
            if not remove_bot(con, owner, name):
                raise HTTPException(409, "A required Transformer is no longer available.")
        add_bot(con, creator_id, requested)
        add_bot(con, claimer_id, chosen)

        con.execute("""
            UPDATE transformer_bounties
            SET status = 'Completed', claimer_id = %s, selected_reward = %s,
                completed_at = NOW()
            WHERE id = %s
        """, (claimer_id, chosen, bounty_id))

        for pid in sorted((creator_id, claimer_id)):
            v2_bounty_progress(con, pid)

    return {"message": f"Bounty completed! You received {chosen} for {requested}.",
            "requested_transformer": requested, "selected_reward": chosen}


@app.post("/api/v1/bounties/{bounty_id}/cancel")
def cancel_bounty(bounty_id: int, player=Depends(current_player)):
    with db() as con:
        bounty = con.execute("""
            SELECT id, creator_id, status
            FROM transformer_bounties WHERE id = %s FOR UPDATE
        """, (bounty_id,)).fetchone()
        if not bounty or bounty["creator_id"] != player["id"]:
            raise HTTPException(404, "Your bounty was not found.")
        if bounty["status"] != "Available":
            raise HTTPException(409, "This bounty is no longer available.")
        con.execute("""
            UPDATE transformer_bounties SET status = 'Cancelled' WHERE id = %s
        """, (bounty_id,))
        # Nothing to refund: the rewards were never removed from the collection.

    return {"message": "Bounty cancelled. All your Transformers remain in your collection."}


# ============================================================
# LEADERBOARDS
# ============================================================

@app.get("/api/v1/leaderboards")
def leaderboards(player=Depends(current_player)):

    with db() as con:
        rows = con.execute("""
            SELECT p.username, p.energon,
                   COALESCE(SUM(c.quantity), 0) AS total_transformers
            FROM players p
            LEFT JOIN collection c ON c.player_id = p.id
            GROUP BY p.id
            ORDER BY total_transformers DESC, p.energon DESC
            LIMIT 100
        """).fetchall()

    return {"leaderboard": rows}


# ============================================================
# SHOWCASES
# ============================================================

@app.post("/api/v1/showcases")
def set_showcase(data: ShowcaseRequest, player=Depends(current_player)):

    with db() as con:

        if not owns(con, player["id"], data.transformer):
            raise HTTPException(400, "You don't own that Transformer.")

        con.execute("""
            UPDATE players SET showcase = %s
            WHERE id = %s
        """, (data.transformer, player["id"]))

    return {"message": "Showcase updated.", "transformer": data.transformer}


@app.get("/api/v1/showcases")
def get_showcases(player=Depends(current_player)):

    with db() as con:
        rows = con.execute("""
            SELECT username, showcase
            FROM players
            WHERE showcase IS NOT NULL
            ORDER BY username
        """).fetchall()

    return {"showcases": rows}


# ============================================================
# WEBSITE
# ============================================================

WEB_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#071426">
<title>Transformers Slots Online</title>

<style>
.version {
    font-size: 14px;
    color: #aaa;
    font-weight: normal;
    margin-left: 8px;
    vertical-align: middle;
}
*{box-sizing:border-box}
body{margin:0;background:#071426;color:#edf5ff;font-family:Arial,sans-serif}
header{padding:22px 16px;background:linear-gradient(120deg,#071426,#123b68);border-bottom:2px solid #168bce;text-align:center}
header h1{margin:0;font-size:27px;letter-spacing:1px}
header p{color:#9fc9ec;margin-bottom:0}
#accountBar{display:none;padding:12px;background:#10243b;text-align:center;border-bottom:1px solid #244c70}
#accountBar span{margin:0 10px}
nav{display:none;overflow-x:auto;gap:8px;padding:12px;background:#0b1d32;border-bottom:1px solid #244c70}
nav button{flex-shrink:0;min-height:46px;padding:10px 16px}
button{background:#1269a5;color:white;border:1px solid #318ac4;border-radius:9px;padding:12px 17px;min-height:46px;font-size:15px;font-weight:bold;cursor:pointer;touch-action:manipulation}
button:hover{background:#1988ce}
button:disabled{opacity:.5;cursor:not-allowed}
button.active{background:#e0a52c;color:#101820;border-color:#ffd36a}
button.secondary{background:#253b53;border-color:#49627c}
button.danger{background:#8e3030;border-color:#bd5151}
main{max-width:1050px;margin:auto;padding:18px}
.panel{display:none;background:#10243b;border:1px solid #244c70;border-radius:13px;padding:20px;margin-bottom:18px}
.panel.active{display:block}
h2{color:#65c5ff;margin-top:0}
h3{color:#f4c35e}
input,select{width:100%;padding:13px;margin:7px 0 13px;border-radius:8px;border:1px solid #46627e;background:#071426;color:white;font-size:16px}
label{display:block;color:#b9d6ed;margin-top:10px}
.stat{display:inline-block;background:#071426;border:1px solid #285477;border-radius:10px;padding:15px;margin:5px;min-width:130px}
.stat strong{display:block;color:#f4c35e;font-size:23px;margin-top:5px}
.card{background:#0a1a2d;border:1px solid #294a69;border-radius:9px;padding:13px;margin:9px 0}
.result{text-align:center;padding:25px 10px;background:#071426;border:1px solid #3676a5;border-radius:12px;margin-top:18px}
.result strong{display:block;color:#f4c35e;font-size:25px;margin:10px}
.muted{color:#9bb4ca}
.message{padding:12px;margin:12px 0;border-radius:8px;background:#173d5b;display:none}
.option{display:block;padding:12px;margin:8px 0;background:#071426;border-radius:8px;border:1px solid #294a69}
.option input{width:auto;margin:0 10px 0 0}
table{width:100%;border-collapse:collapse;margin-top:12px}
th,td{text-align:left;padding:11px 8px;border-bottom:1px solid #294a69}
th{color:#65c5ff}
footer{text-align:center;color:#7993aa;padding:25px}

/* PROFILE WINDOW */

.transformer-card{cursor:pointer;transition:.15s}
.transformer-card:hover{transform:translateY(-2px);border-color:#65c5ff}
.profile-overlay{display:none;position:fixed;inset:0;z-index:1000;background:rgba(0,0,0,.85);padding:15px;overflow-y:auto;align-items:center;justify-content:center}
.profile-overlay.active{display:flex}
.profile-box{width:100%;max-width:650px;background:#10243b;border:2px solid #318ac4;border-radius:15px;padding:20px;margin:auto}
.profile-header{display:flex;justify-content:space-between;align-items:center;gap:10px}
.profile-image{width:100%;max-height:280px;object-fit:contain;background:#071426;border:1px solid #294a69;border-radius:12px;margin:12px 0}
.profile-placeholder{min-height:180px;display:flex;justify-content:center;align-items:center;background:#071426;border:1px solid #294a69;border-radius:12px;color:#9bb4ca;margin:12px 0;text-align:center;padding:20px}
.profile-art-fallback{min-height:180px;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:9px;background:radial-gradient(circle at center,#193d58,#071426 72%);border:1px solid #294a69;border-radius:12px;color:#d7eaff;margin:12px 0;padding:20px;text-align:center}
.profile-art-mark{font-size:45px;font-weight:bold;letter-spacing:2px;color:#82c9ef;text-shadow:0 0 20px #3982a8;border:2px solid #477ca4;border-radius:18px;padding:12px 20px;background:#10243b}
.profile-art-credit{font-size:12px;color:#9bb4ca;text-align:center;overflow-wrap:anywhere;margin:0 0 10px}
.profile-art-credit a{color:#82c9ef}
.profile-stat{margin:14px 0}
.profile-stat-label{display:flex;justify-content:space-between;margin-bottom:5px}
.profile-stat-track{height:12px;background:#071426;border-radius:10px;overflow:hidden}
.profile-stat-fill{height:100%;background:linear-gradient(90deg,#1269a5,#65c5ff);border-radius:10px}
.profile-description{line-height:1.6;color:#c5d9eb}

@media(max-width:600px){
header h1{font-size:21px}
main{padding:10px}
.panel{padding:15px}
nav{padding:8px}
nav button{padding:10px 13px;font-size:14px}
.stat{width:calc(50% - 15px);min-width:0}
table{font-size:13px}
th,td{padding:8px 5px}
.profile-box{padding:14px}
}
.v2-track{height:10px;background:#142a40;border:1px solid #31536d;border-radius:6px;overflow:hidden;margin:8px 0 12px}
.v2-track>div{height:100%;background:linear-gradient(90deg,#429bd4,#69deca);transition:width .3s}
.v2-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:8px;margin:12px 0}
.v2-tile{background:#142a40;padding:10px;border:1px solid #31536d;border-radius:7px;overflow-wrap:anywhere}
.v2-tile small,.v2-display small{display:block;color:#acc4d8;margin-top:4px}
.v2-world{border-left:4px solid #46a8f2}
.v2-earth{border-left-color:#67b97d;background:linear-gradient(120deg,#153244,#192b43)}
.v2-cybertron{background:linear-gradient(120deg,#223954,#17283e)}
.v2-milestone{border-bottom:1px solid #294a69;padding:12px 0}
.v2-milestone:last-child{border-bottom:0}
.v2-milestone p{margin:5px 0}
.v2-hangar{padding:12px;border:1px solid #31536d;border-radius:10px;background:linear-gradient(150deg,#182e42,#101b2b)}
.v2-hangar-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:8px;margin:12px 0}
.v2-display{min-height:105px;padding:12px 6px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;border:1px dashed #527084;border-radius:6px;overflow-wrap:anywhere}
.v2-display-filled{border:1px solid #4785a6;background:#1c3b51}
.v2-bot-symbol{font-size:22px;color:#84d7ef;padding:6px}
.v2-badges{display:flex;flex-wrap:wrap;gap:6px}
.v2-badges span{background:#263e51;border:1px solid #5887a3;padding:6px;border-radius:5px;font-size:12px}
.v2-boss-header{border-left:4px solid #f29b67}
.v2-boss-header .v2-track>div{background:linear-gradient(90deg,#a73736,#ffc16c)}
.v2-error{color:#fca5a5}
#v2-boss-content details,#v2-world-list details{margin:10px 0}

/* Rarity colours are deliberately scoped to the Worlds catalogue only. */
#worlds .v21-common{--v21-rarity:#b0b5bd}
#worlds .v21-rare{--v21-rarity:#66b2ff}
#worlds .v21-epic{--v21-rarity:#b183ff}
#worlds .v21-legendary{--v21-rarity:#ffd166}
#worlds .v21-mythic{--v21-rarity:#ff676c}
#worlds .v21-godly{--v21-rarity:#eef4ff}
#worlds .v21-rarity-group{margin:20px 0}
#worlds .v21-rarity-group h4{color:var(--v21-rarity);display:flex;align-items:baseline;gap:9px;margin:0 0 8px}
#worlds .v21-rarity-group h4 small{font-weight:normal;color:#adc1d4}
#worlds .v21-catalogue-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(132px,1fr));gap:10px}
#worlds .v21-bot{min-width:0;background:#102237;border:1px solid var(--v21-rarity);border-radius:9px;overflow:hidden}
#worlds .v21-owned{box-shadow:inset 0 0 0 1px var(--v21-rarity)}
#worlds .v21-unowned{background:#111d2c}
#worlds .v21-portrait{height:128px;position:relative;display:grid;place-items:center;background:radial-gradient(ellipse at center,#546b7b,#213447 72%);overflow:hidden}
#worlds .v21-portrait img{width:100%;height:100%;object-fit:contain;position:absolute;inset:0}
#worlds .v21-portrait img[hidden],#worlds .v21-art-fallback[hidden],#worlds .v21-image-credit[hidden]{display:none}
#worlds .v21-unowned .v21-portrait img{filter:brightness(0) drop-shadow(0 0 1px #0b111a)}
#worlds .v21-art-fallback{display:grid;place-items:center;width:100%;height:100%}
#worlds .v21-initials{font-size:32px;font-weight:800;color:var(--v21-rarity);border:2px solid var(--v21-rarity);border-radius:12px;padding:14px;letter-spacing:1px}
#worlds .v21-silhouette{display:block;width:82px;height:106px;background:#090e17;clip-path:polygon(37% 3%,63% 3%,70% 12%,70% 24%,82% 28%,100% 37%,94% 59%,82% 60%,77% 43%,73% 65%,82% 97%,57% 97%,50% 72%,43% 97%,18% 97%,27% 65%,23% 43%,18% 60%,6% 59%,0 37%,18% 28%,30% 24%,30% 12%)}
#worlds .v21-caption{padding:9px;display:flex;flex-direction:column;gap:4px;overflow-wrap:anywhere}
#worlds .v21-caption strong{font-size:14px;color:#eff5ff}
#worlds .v21-rarity{font-size:12px;font-weight:700;color:var(--v21-rarity)}
#worlds .v21-caption small{font-size:11px;color:#b2c6d6}
#worlds .v21-owned .v21-caption small{color:#90dfad}
#worlds .v21-image-credit{padding:0 8px 6px;font-size:9px;line-height:1.4;color:#a6bbc9;overflow-wrap:anywhere}
#worlds .v21-image-credit a{color:#a4d7ff}
@media(max-width:600px){#worlds .v21-catalogue-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}#worlds .v21-portrait{height:115px}}

#collection .v22-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:10px}
#collection .v22-metrics div{background:#102237;border-radius:8px;padding:11px}
#collection .v22-metrics strong{display:block;color:#86e2fa;font-size:20px}
#collection .v22-metrics small{color:#c5d9eb}
#collection .v22-set{border-top:1px solid #34506a;padding:12px 0;line-height:1.55}
#collection .v22-set summary{cursor:pointer}
#collection .v22-set summary span{display:block;color:#84d7ef;font-size:13px}
#collection #v22-summary table{width:100%}
@media(max-width:420px){#collection #v22-summary :is(td,th){font-size:11px;padding:7px 2px}}
#aurora-panel{margin:16px 0;border:1px solid #407d8c;border-radius:16px;overflow:hidden;background:radial-gradient(ellipse at 96% -10%,#265d60,transparent 53%),linear-gradient(140deg,#122239,#08121f);color:#e4f5ff;padding:clamp(12px,3vw,24px);text-align:left}
#aurora-panel h3{margin:5px 0;color:#fff;font-size:24px}
#aurora-panel p{font-size:14px;line-height:1.45;margin:8px 0}
#aurora-panel .au-label{font-size:11px;font-weight:bold;letter-spacing:1.6px;color:#78edcf}
.au-badge{width:42px;height:42px;display:block;margin:auto;filter:drop-shadow(0 0 6px currentColor)}
.v21-portrait .au-badge{width:64px;height:64px}
#aurora-panel .au-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;margin:12px 0}
#aurora-panel button{margin:0;width:auto;min-width:0;min-height:44px;white-space:normal}
#aurora-panel .au-pick{border:1px solid #496175;background:#0d192b;color:white;padding:10px 2px;position:relative;font-size:13px;overflow-wrap:anywhere}
#aurora-panel .au-pick[aria-pressed=true]{background:#193c46;border-color:#78edcf}
#aurora-panel .au-pick b{position:absolute;top:4px;right:6px;color:#78edcf}
#aurora-panel small{display:block;font-size:11px;color:#bdd2e2}
#aurora-panel .au-row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;margin:5px 0}
#aurora-panel .au-row span{text-align:center;padding:9px 2px;background:#203349;border-radius:7px;overflow-wrap:anywhere;font-size:13px}
#aurora-panel .au-row .exact{background:#124c43;color:#89fadc}
#aurora-panel .au-row .move{background:#493917;color:#ffdf86}
#aurora-panel .au-actions{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
#aurora-panel .au-actions button:first-child{background:#7aefd1;color:#06252c;font-weight:700}
#aurora-panel button:disabled{opacity:.5}
#aurora-panel button:focus-visible{outline:2px solid white;outline-offset:2px}
@media(max-width:560px){#aurora-panel .au-grid{grid-template-columns:repeat(6,minmax(0,1fr))}#aurora-panel .au-pick{grid-column:span 2}#aurora-panel .au-pick:nth-child(4){grid-column:2/span 2}#aurora-panel .au-row span{font-size:11px}}

</style>
</head>

<body>

<header>
<h1>Transformers Slots <span class="version">v2.5</span></h1>
<p>ONLINE GAME • COLLECT • TRADE • COMPETE</p>
</header>

<div id="accountBar">
<span id="usernameDisplay"></span>
<span>Energon: <strong id="energonDisplay">0</strong></span>
<button class="secondary" onclick="logout()">Log out</button>
</div>

<nav id="navigation">
<button onclick="showPage('home',this)" class="active">Home</button>
<button onclick="showPage('spin',this)">Slots</button>
<button onclick="showPage('collection',this)">Collection</button>
<button onclick="showPage('quiz',this)">Quiz</button>
<button onclick="showPage('trading',this)">Trading</button>
<button onclick="showPage('bounties',this)">Bounties</button>
<button onclick="showPage('leaderboards',this)">Leaderboards</button>
<button onclick="showPage('showcases',this)">Showcases</button>
<button onclick="showPage('worlds',this)">Worlds</button>
<button onclick="showPage('missions',this)">Missions</button>
<button onclick="showPage('hangars',this)">Hangars</button>
<button onclick="showPage('achievements',this)">Achievements</button>
<button onclick="showPage('updates',this)">Update Log</button>
</nav>

<main>

<div id="message" class="message"></div>

<section id="login" class="panel active">
<h2>Welcome to Transformers Slots</h2>
<p class="muted">Log in or create an account.</p>

<h3>Log in</h3>
<label>Username</label>
<input id="loginUsername" maxlength="20" autocomplete="username">
<label>Password</label>
<input id="loginPassword" type="password" autocomplete="current-password">
<button onclick="login()">Log in</button>

<hr style="border-color:#294a69;margin:25px 0">

<h3>Create an account</h3>
<label>Username (3–20 characters)</label>
<input id="registerUsername" maxlength="20" autocomplete="username">
<label>Password (at least 8 characters)</label>
<input id="registerPassword" type="password" autocomplete="new-password">
<button onclick="register()">Create account</button>
</section>


<section id="home" class="panel">
<h2>Command Centre</h2>
<p>Welcome back, <strong id="homeUsername"></strong>.</p>

<div class="stat">Your Energon<strong id="homeEnergon">0</strong></div>
<div class="stat">Collection<strong id="homeCollection">0</strong></div>

<div class="card">
<h3>Hourly Energon</h3>
<p>Collect 100 Energon every hour.</p>
<button onclick="claimHourly()">Claim 100 Energon</button>
</div>

<div class="card">
<h3>Quick links</h3>
<button onclick="showPage('spin')">Open Slots</button>
<button onclick="showPage('collection')">View Collection</button>
<button onclick="showPage('quiz')">Take Quiz</button>
</div>
</section>


<section id="worlds" class="panel">
<h2>Worlds</h2>
<div id="v2-world-list"></div>
</section>
<section id="missions" class="panel">
<h2>Missions</h2>
<div id="v2-mission-list"></div>
</section>
<section id="hangars" class="panel">
<h2>Hangars</h2>
<div id="v2-hangar-mine" class="card"></div>
<div class="card"><h3>Visit a player's Hangar</h3>
<input id="v2-hangar-search" maxlength="20" placeholder="Search usernames">
<button onclick="v2SearchHangars()">Search</button>
<div id="v2-hangar-search-results"></div>
<div id="v2-hangar-visit"></div></div>
</section>
<section id="achievements" class="panel">
<h2>Achievements</h2>
<div id="v2-achievement-list"></div>
</section>

<section id="updates" class="panel">
    <h2>Update Log</h2>
    <div class="card"><h3>UPDATE 2.5 · The Raid Update</h3><p>Deploy up to eight bots across five lanes. Fight enemy Transformers in 15 levels with 30 FPS animation. Each rarity gains 50% raid attack damage over the previous tier. Level 15 fields a Legendary in every lane. Win on levels 11–15 for a 5% chance at a Matrix Core. Exchange three in Armies → Raids for 2,500 personal Army Tokens or 2,500 Energon.</p></div>
    <div class="card"><h3>UPDATE 2.4 · Earth Reinforcements</h3><p>Snarl, Sludge, Rodimus Prime, Omega Supreme and Galvatron have arrived on Earth! Pick up a distress signal in Worlds and solve a new three-bot puzzle each day. Collect the five new Earth bots together to earn 1,000 Energon once. All 40 catalogue slots are now available.</p></div>
    <div class="card"><h3>UPDATE 2.3 · Earth Expansion</h3><p>Mirage joins Jazz in Earth’s Legendary pool. Collect all 35 Transformers and track your progress in the Autobots, Earth Completionist and Ultimate Collector sets. Raids now target 15 FPS with sharper graphics and animated fire.</p></div>
    <div class="card"><h3>UPDATE 2.2</h3><p>The Collector's Update adds ten Collection Sets with automatic one-time Energon rewards, collection statistics and permanent initials artwork.</p></div>
    <div class="card"><h3>UPDATE 2.1</h3><p>Cliffjumper joins Earth as a Common Transformer. The Worlds catalogue now shows collected artwork, undiscovered silhouettes and rarity colours.</p></div>
    <div class="card"><h3>UPDATE 2.0</h3><p>Cybertron and Earth, daily and weekly missions, personal Hangars, achievements and weekly shared Army Boss Battles.</p></div>

    <div class="card">
        <h3>UPDATE 1.9</h3>
        <p>Transformer Bounties</p>
        <p>Improved Transformer profile images</p>
    </div>

    <div class="card">
        <h3>UPDATE 1.8</h3>
        <p>Real-time raid battles</p>
        <p>Multiple Transformers per trade offer</p>
    </div>

</section>

<section id="spin" class="panel">
<h2>Energon Slots</h2>
<p>World: <strong id="v2-slot-world">Cybertron</strong> <button class="secondary" onclick="showPage('worlds')">Change World</button></p>
<p>Each spin costs 50 Energon.</p>

<div class="result">
<h3>CAPSULE MACHINE</h3>
<p>Ready to roll?</p>
<button id="spinButton" onclick="spin()">SPIN — 50 ENERGON</button>
<div style="margin-top:16px">
    <h3>Mass Slots</h3>
    <p class="muted">Open multiple capsules at once. Each spin still costs 50 Energon.</p>
    <button class="secondary" onclick="massSpin(10)">10 Spins — 500 Energon</button>
    <button class="secondary" onclick="massSpin(50)">50 Spins — 2,500 Energon</button>
    <button class="secondary" onclick="massSpin(100)">100 Spins — 5,000 Energon</button>
</div>
<div id="spinResult"></div>
</div>

<h3>Capsule odds</h3>
<div class="card">Basic: 40%</div>
<div class="card">Rare: 25%</div>
<div class="card">Epic: 17%</div>
<div class="card">Legendary: 11%</div>
<div class="card">Mythic: 5%</div>
<div class="card">Godly: 2%</div>
</section>


<section id="collection" class="panel">
<h2>Your Collection</h2>
<p class="muted">Select a Transformer to open its profile.</p>
<button onclick="loadCollection()">Refresh collection</button>
<div id="v22-summary"></div>
<h3>Owned Transformers</h3>
<div id="collectionList"></div>
</section>


<section id="quiz" class="panel">
<h2>Daily Transformers Quiz</h2>
<p>Answer all five correctly to earn 50 Energon.</p>
<button onclick="startQuiz()">Start Quiz</button>
<div id="quizArea"></div>
</section>


<section id="trading" class="panel">
<h2>Trading Exchange</h2>
<p class="muted">List a Transformer, receive offers, and decide which offer to accept.</p>

<div class="card">
<h3>List a Transformer</h3>
<label>Transformer to list</label>
<select id="listingChoice"></select>
<button onclick="createListing()">Put Up for Trade</button>
</div>

<h3>Available Listings</h3>
<button onclick="loadTrading()">Refresh listings</button>
<div id="listingList"></div>

<h3>Your Incoming Offers</h3>
<div id="incomingOffers"></div>

<h3>Your Sent Offers</h3>
<div id="sentOffers"></div>

<h3>Your Active Listings</h3>
<div id="myListings"></div>
</section>


<section id="bounties" class="panel">
<h2>Transformer Bounties</h2>
<p class="muted">Request one Transformer, offer a choice of rewards, and let another player claim exactly one.</p>
<button onclick="loadBounties()">Refresh bounties</button>

<h3>Available Bounties</h3>
<div id="bountyAvailable"><p>Loading bounties...</p></div>

<div class="card">
<h3>Create Bounty</h3>
<label for="bountyWanted">Requested Transformer</label>
<select id="bountyWanted" onchange="clearBountyReview()"></select>
<label>Possible reward Transformers</label>
<p class="muted">Choose from your collection. Rewards stay in your collection until claimed; the claimer receives just one copy of their selected reward.</p>
<div id="bountyRewards"></div>
<button id="bountyReviewButton" onclick="reviewBounty()">Review Bounty</button>
<div id="bountyReview"></div>
</div>

<h3>My Bounties</h3>
<div id="bountyMine"></div>

<h3>Completed Bounties</h3>
<div id="bountyCompleted"></div>
</section>


<section id="leaderboards" class="panel">
<h2>Leaderboards</h2>
<button onclick="loadLeaderboards()">Refresh leaderboard</button>
<div id="leaderboardList"></div>
</section>


<section id="showcases" class="panel">
<h2>Transformer Showcases</h2>

<div class="card">
<h3>Set your showcase</h3>
<label>Choose a Transformer you own</label>
<select id="showcaseChoice"></select>
<button onclick="setShowcase()">Update showcase</button>
</div>

<h3>Player showcases</h3>
<button onclick="loadShowcases()">Refresh showcases</button>
<div id="showcaseList"></div>
</section>


<!-- TRANSFORMER PROFILE POPUP -->

<div id="profileOverlay" class="profile-overlay"
     onclick="closeProfileBackdrop(event)">

    <div class="profile-box">

        <div class="profile-header">
            <h2 id="profileName">Transformer</h2>
            <button class="danger" onclick="closeProfile()">Close</button>
        </div>

        <div id="profileImageArea">
            <div class="profile-placeholder">Loading character image...</div>
        </div>

        <div class="stat">
            Rarity
            <strong id="profileRarity">-</strong>
        </div>

        <div class="stat">
            Quantity Owned
            <strong id="profileQuantity">0</strong>
        </div>

        <h3>Character Description</h3>
        <p id="profileDescription" class="profile-description"></p>

        <h3>Combat Statistics</h3>
        <div id="profileStats"></div>

    </div>
</div>

</main>

<footer>Transformers Slots Online • V2.5</footer>


<script>

const API = "/api/v1";

let token = localStorage.getItem("transformers_token") || "";
let currentUsername = "";
let currentCollection = [];
let quizSession = null;


function message(t) {
    const b = document.getElementById("message");
    b.textContent = t;
    b.style.display = "block";
    window.scrollTo({top: 0, behavior: "smooth"});
}


function clearMessage() {
    document.getElementById("message").style.display = "none";
}


async function api(path, method="GET", body=null) {

    const headers = {};

    if (token) headers.Authorization = "Bearer " + token;

    if (body !== null) headers["Content-Type"] = "application/json";

    let response;

    try {
        response = await fetch(API + path, {
            method,
            headers,
            body: body === null ? null : JSON.stringify(body)
        });
    } catch (e) {
        throw Error("Could not connect to the game server. Please try again.");
    }

    let data;

    try {
        data = await response.json();
    } catch (e) {
        throw Error("The server returned an invalid response.");
    }

    if (!response.ok) {

        if (response.status === 401) {
            token = "";
            localStorage.removeItem("transformers_token");
        }

        const detail = data.detail;
        throw Error(Array.isArray(detail)
            ? detail.map(item => item.msg).join("; ")
            : detail || "Something went wrong.");
    }

    return data;
}


function showPage(page, button=null) {

    document.querySelectorAll(".panel").forEach(p => {
        p.classList.remove("active");
    });

    document.getElementById(page)?.classList.add("active");

    document.querySelectorAll("nav button").forEach(b => {
        b.classList.remove("active");
    });

    if (button) button.classList.add("active");

    clearMessage();

    if (page === "collection") loadCollection();

    if (page === "trading") {
        loadCollection().then(loadTrading);
    }

    if (page === "bounties") loadBounties();
    if (page === "worlds") v2LoadWorlds();
    if (page === "missions") v2LoadMissions();
    if (page === "hangars") v2LoadHangar();
    if (page === "achievements") v2LoadAchievements();
    if (page === "spin") v2SlotWorld();
    if (page !== "page-armies") v2BossStop();
    if (page !== "worlds") { v21WorldEpoch++;  }

    if (page === "leaderboards") loadLeaderboards();

    if (page === "showcases") {
        loadCollection().then(loadShowcases);
    }
}


function updateEnergon(n) {
    document.getElementById("energonDisplay").textContent = n;
    document.getElementById("homeEnergon").textContent = n;
}


async function login() {

    clearMessage();

    const username = document.getElementById("loginUsername").value.trim();
    const password = document.getElementById("loginPassword").value;

    if (!username || !password) {
        return message("Enter your username and password.");
    }

    try {
        const d = await api("/auth/login", "POST", {username, password});

        token = d.token;
        localStorage.setItem("transformers_token", token);

        await refreshPlayer();
        message("Welcome back, " + d.player.username + "!");

    } catch (e) {
        message(e.message);
    }
}


async function register() {

    clearMessage();

    const username = document.getElementById("registerUsername").value.trim();
    const password = document.getElementById("registerPassword").value;

    if (!username || !password) {
        return message("Enter a username and password.");
    }

    try {
        await api("/auth/register", "POST", {username, password});

        message("Account created! Now log in.");

        document.getElementById("loginUsername").value = username;
        document.getElementById("loginPassword").value = password;

    } catch (e) {
        message(e.message);
    }
}


async function refreshPlayer() {

    const p = await api("/player/me");

    currentUsername = p.username;

    document.getElementById("usernameDisplay").textContent = p.username;
    document.getElementById("homeUsername").textContent = p.username;

    updateEnergon(p.energon);

    document.getElementById("accountBar").style.display = "block";
    document.getElementById("navigation").style.display = "flex";

    document.getElementById("login").classList.remove("active");

    showPage("home");

    await loadCollection();
}


async function logout() {
    v2BossStop();
    v21WorldEpoch++; 

    try {
        await api("/auth/logout", "POST", {});
    } catch (e) {}

    token = "";
    currentUsername = "";

    localStorage.removeItem("transformers_token");

    closeProfile();

    document.getElementById("accountBar").style.display = "none";
    document.getElementById("navigation").style.display = "none";

    document.querySelectorAll(".panel").forEach(p => {
        p.classList.remove("active");
    });

    document.getElementById("login").classList.add("active");

    message("You have logged out.");
}


async function claimHourly() {

    try {
        const d = await api("/game/hourly", "POST", {});
        updateEnergon(d.energon);
        message("You received " + d.reward + " Energon!");
    } catch (e) {
        message(e.message);
    }
}


async function spin() {

    const b = document.getElementById("spinButton");
    const r = document.getElementById("spinResult");

    b.disabled = true;
    r.textContent = "Rolling...";

    try {

        const d = await api("/game/spin", "POST", {});

        updateEnergon(d.energon);

        r.innerHTML = `
            <div class="result">
                <p>CAPSULE: ${escapeHTML(d.capsule)}</p>
                <strong>${escapeHTML(d.transformer)}</strong>
                <p>Rarity: ${escapeHTML(d.rarity)}</p>
                <p>You now own: ${d.quantity}</p>
                <p>Remaining Energon: ${d.energon}</p>
            </div>
        `;

        await loadCollection();

    } catch (e) {
        r.textContent = e.message;
    }

    b.disabled = false;
}


async function massSpin(count) {
    const result = document.getElementById("spinResult");
    const buttons = Array.from(document.querySelectorAll('#spin button'));
    const cost = count * 50;

    if (!confirm("Open " + count + " capsules for " + cost.toLocaleString() + " Energon?")) return;

    buttons.forEach(button => button.disabled = true);
    result.textContent = "Opening " + count + " capsules...";

    try {
        const d = await api("/game/spin-multiple", "POST", {count});
        updateEnergon(d.energon);

        const totals = {};
        d.spins.forEach(item => {
            const key = item.transformer + " (" + item.rarity + ")";
            totals[key] = (totals[key] || 0) + 1;
        });

        const summary = Object.entries(totals)
            .sort((a, b) => b[1] - a[1])
            .map(([name, quantity]) => `<li>${escapeHTML(name)} ×${quantity}</li>`)
            .join("");

        result.innerHTML = `
            <div class="result">
                <h3>Mass opening complete!</h3>
                <p>Opened ${d.count} capsules for ${d.total_cost.toLocaleString()} Energon.</p>
                <p>Remaining Energon: ${d.energon.toLocaleString()}</p>
                <ul>${summary}</ul>
            </div>
        `;
        await loadCollection();
    } catch (e) {
        result.textContent = e.message;
    } finally {
        buttons.forEach(button => button.disabled = false);
    }
}


function v22CollectionSummary(s) {
    const pct=(n,total)=>total?(100*n/total).toFixed(1).replace(/\.0$/,"")+"%":"0%";
    const completed=s.sets.filter(x=>x.completed).length;
    const metric=(label,value)=>'<div><strong>'+v2E(value)+'</strong><small>'+v2E(label)+'</small></div>';
    const list=(label,names)=>names.length?'<p><strong>'+label+'</strong> '+names.map(v2E).join(", ")+'</p>':"";
    const target=document.getElementById("v22-summary");
    const expanded=new Set([...target.querySelectorAll("details[open]")].map(el=>el.dataset.set));
    target.innerHTML='<div class="card"><h3>Collection statistics</h3><div class="v22-metrics">'+
        metric("Total copies",v2N(s.total))+metric("Unique bots",s.unique+" / "+s.size)+
        metric("Completion",pct(s.unique,s.size))+metric("Missing",s.size-s.unique)+
        metric("Duplicates",s.total-s.unique)+metric("Set Energon earned",v2N(s.earned))+'</div>'+
        v2Bar(s.unique,s.size)+'<table><thead><tr><th>Rarity</th><th>Unique</th><th>Copies</th><th>Complete</th></tr></thead><tbody>'+
        s.rarity.map(r=>'<tr><td>'+v2E(r.name)+'</td><td>'+r.owned+'/'+r.size+'</td><td>'+v2N(r.copies)+'</td><td>'+pct(r.owned,r.size)+'</td></tr>').join("")+
        '</tbody></table></div><div class="card"><h3>Collection Sets · '+completed+'/'+s.sets.length+'</h3>'+
        '<p class="muted">Own every bot in a set at once to earn its reward automatically. Completed sets stay completed after trades.</p>'+
        s.sets.map((x,i)=>{
            const size=x.owned.length+x.missing.length;
            return '<details class="v22-set" data-set="'+i+'" '+(expanded.has(String(i))?'open':'')+'><summary><strong>'+v2E(x.name)+'</strong> · '+
                (x.completed?'✓ Completed':x.owned.length+'/'+size)+'<span>'+v2N(x.reward)+' Energon'+(x.completed?' paid':'')+'</span></summary>'+
                '<p>Currently owned '+x.owned.length+'/'+size+'</p>'+v2Bar(x.owned.length,size)+list("Owned",x.owned)+list("Missing",x.missing)+'</details>';
        }).join("")+'</div>';
}

async function loadCollection() {

    try {

        const owner = currentUsername;
        const d = await api("/player/collection");
        if (owner !== currentUsername) return;
        v22CollectionSummary(d.summary);
        updateEnergon(d.energon);
        currentCollection = d.collection || [];

        document.getElementById("homeCollection").textContent =
            currentCollection.reduce((s, x) => s + x.quantity, 0);

        const l = document.getElementById("collectionList");

        if (l) {

            l.innerHTML = currentCollection.length
    ? currentCollection.map(x => `
        <div
            class="card transformer-card"
            data-transformer="${escapeHTML(x.transformer)}"
        >
            <div onclick="openTransformerProfile(this.parentElement.dataset.transformer)">
                <strong>${escapeHTML(x.transformer)}</strong>
                — ${escapeHTML(x.rarity)}
                <p>Quantity: ${x.quantity}</p>
                <p class="muted">Click to view profile</p>
            </div>

            ${x.quantity > 1 && x.rarity !== "Godly" ? `
                <button
                    class="danger"
                    onclick="sellDuplicate('${escapeHTML(x.transformer)}')"
                >
                    Sell One Duplicate (+${{
                        Common: 10,
                        Rare: 25,
                        Epic: 50,
                        Legendary: 75,
                        Mythic: 100
                    }[x.rarity] || 0} Energon)
                </button>
                <button
                    class="danger"
                    onclick="sellAllDuplicates('${escapeHTML(x.transformer)}')"
                >
                    Sell All ${x.quantity - 1} Duplicates (+${(x.quantity - 1) * ({
                        Common: 10, Rare: 25, Epic: 50, Legendary: 75, Mythic: 100
                    }[x.rarity] || 0)} Energon)
                </button>
            ` : ""}
        </div>
    `).join("")
    : "<p>You haven't collected any Transformers yet.</p>";
        }

        ["listingChoice", "showcaseChoice"].forEach(id => {

            const s = document.getElementById(id);

            if (!s) return;

            const old = s.value;
            s.innerHTML = "";

            if (!currentCollection.length) {
                s.innerHTML = '<option value="">No available Transformers</option>';
                return;
            }

            currentCollection.forEach(x => {

                const o = document.createElement("option");
                o.value = x.transformer;
                o.textContent =
                    x.transformer + " (" + x.rarity + ") x" + x.quantity;

                s.appendChild(o);
            });

            if (old) s.value = old;
        });

    } catch (e) {
        message(e.message);
    }
}

async function sellDuplicate(transformer) {

    const item = currentCollection.find(
        x => x.transformer === transformer
    );

    if (!item || item.quantity < 2 || item.rarity === "Godly") {
        return message("You cannot sell this Transformer.");
    }

    const prices = {
        Common: 10,
        Rare: 25,
        Epic: 50,
        Legendary: 75,
        Mythic: 100
    };

    const reward = prices[item.rarity];

    if (!confirm(
        "Sell one duplicate " + transformer +
        " for " + reward + " Energon?"
    )) return;

    try {

        const d = await api(
            "/game/sell-duplicate",
            "POST",
            {transformer}
        );

        updateEnergon(d.energon);

        message(d.message);

        await loadCollection();

    } catch (e) {
        message(e.message);
    }
}


async function sellAllDuplicates(transformer) {
    const item = currentCollection.find(x => x.transformer === transformer);
    const prices = {Common: 10, Rare: 25, Epic: 50, Legendary: 75, Mythic: 100};

    if (!item || item.quantity < 2 || item.rarity === "Godly") {
        return message("You cannot sell duplicates of this Transformer.");
    }

    const duplicates = item.quantity - 1;
    const reward = duplicates * (prices[item.rarity] || 0);
    if (!confirm("Sell all " + duplicates + " duplicate " + transformer + " copies for " + reward + " Energon? You will keep one copy.")) return;

    try {
        const d = await api("/game/sell-all-duplicates", "POST", {transformer});
        updateEnergon(d.energon);
        message(d.message);
        await loadCollection();
    } catch (e) {
        message(e.message);
    }
}


/* ==========================================================
   TRANSFORMER PROFILE FUNCTIONS
   ========================================================== */

let profileRequestId = 0;

async function openTransformerProfile(name) {
    const requestId = ++profileRequestId;
    const overlay = document.getElementById("profileOverlay");

    overlay.classList.add("active");

    document.getElementById("profileName").textContent = name;
    document.getElementById("profileRarity").textContent = "Loading...";
    document.getElementById("profileQuantity").textContent = "...";
    document.getElementById("profileDescription").textContent = "";
    document.getElementById("profileStats").innerHTML = "";

    renderProfileFallback(name, "");

    try {

        const d = await api(
            "/player/transformers/" + encodeURIComponent(name)
        );

        if (requestId !== profileRequestId) return;
        document.getElementById("profileName").textContent = d.name;
        document.getElementById("profileRarity").textContent = d.rarity;
        document.getElementById("profileQuantity").textContent = d.quantity;
        document.getElementById("profileDescription").textContent = d.description +
            (d.raid_strength ? " Raid strength "+d.raid_strength+"× · "+d.raid_dps+" damage per second." : "");

        document.getElementById("profileStats").innerHTML =
            Object.entries(d.stats).map(([statName, value]) => {

                const safeValue = Math.max(0, Math.min(100, Number(value) || 0));

                return `
                    <div class="profile-stat">
                        <div class="profile-stat-label">
                            <strong>${escapeHTML(statName)}</strong>
                            <span>${safeValue}/100</span>
                        </div>

                        <div class="profile-stat-track">
                            <div
                                class="profile-stat-fill"
                                style="width:${safeValue}%"
                            ></div>
                        </div>
                    </div>
                `;

            }).join("");

        renderProfileFallback(d.name, d.rarity);

    } catch (e) {
        if (requestId !== profileRequestId) return;
        closeProfile();
        message(e.message);
    }
}


function renderProfileFallback(transformer, rarity) {
    const area = document.getElementById("profileImageArea");
    const initials = transformer.split(/\s+/).map(part => part[0]).slice(0,2).join("").toUpperCase();
    area.innerHTML = `
        <div class="profile-art-fallback">
            <div class="profile-art-mark">${escapeHTML(initials)}</div>
            <strong>${escapeHTML(transformer)}</strong>
            <span>${escapeHTML(rarity)}</span>

        </div>`;
}

function closeProfile() {
    profileRequestId++;
    document.getElementById("profileOverlay").classList.remove("active");
}


function closeProfileBackdrop(event) {
    if (event.target.id === "profileOverlay") {
        closeProfile();
    }
}


document.addEventListener("keydown", function(event) {
    if (event.key === "Escape") closeProfile();
});


/* ==========================================================
   QUIZ
   ========================================================== */

async function startQuiz() {

    const a = document.getElementById("quizArea");
    a.innerHTML = "";

    try {

        const d = await api("/quiz/start", "POST", {});

        quizSession = d.session_id;

        let h = "<form id='quizForm'>";

        d.questions.forEach((q, i) => {

            h += `
                <div class="card">
                    <h3>Question ${i + 1}</h3>
                    <p>${escapeHTML(q.question)}</p>
            `;

            q.options.forEach((o, j) => {
                h += `
                    <label class="option">
                        <input type="radio" name="q${i}" value="${j}" required>
                        ${escapeHTML(o)}
                    </label>
                `;
            });

            h += "</div>";
        });

        h += "<button type='submit'>Submit Answers</button></form>";

        a.innerHTML = h;

        document.getElementById("quizForm").addEventListener(
            "submit",
            submitQuiz
        );

    } catch (e) {
        message(e.message);
    }
}


async function submitQuiz(ev) {

    ev.preventDefault();

    const answers = [];

    for (let i = 0; i < 5; i++) {

        const s = document.querySelector(`input[name="q${i}"]:checked`);

        if (!s) return message("Answer all five questions first.");

        answers.push(Number(s.value));
    }

    try {

        const d = await api("/quiz/submit", "POST", {
            session_id: quizSession,
            answers
        });

        updateEnergon(d.energon);

        document.getElementById("quizArea").innerHTML = `
            <div class="result">
                <h3>Quiz Results</h3>
                <strong>${d.correct} / ${d.total}</strong>
                <p>
                    ${d.rewarded
                        ? "Perfect score! You earned 50 Energon!"
                        : "You did not receive the daily reward."}
                </p>
            </div>
        `;

        quizSession = null;

    } catch (e) {
        message(e.message);
    }
}


/* ==========================================================
   TRADING
   ========================================================== */

async function createListing() {

    const transformer = document.getElementById("listingChoice").value;

    if (!transformer) return message("You need a Transformer in your collection.");

    if (!confirm(
        "List " + transformer +
        " for trade? One copy will be reserved until the listing is completed or cancelled."
    )) return;

    try {

        const d = await api("/trades/listings", "POST", {transformer});

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {
        message(e.message);
    }
}


function tradeBundleText(bots, legacy) {
    const names = Array.isArray(bots) ? bots : [legacy];
    const counts = new Map();
    for (const name of names) {
        counts.set(name, (counts.get(name) || 0) + 1);
    }
    return Array.from(counts, ([name, quantity]) =>
        quantity === 1 ? name : name + " ×" + quantity
    ).join(" + ");
}


async function loadTrading() {

    try {

        const [d, i, s] = await Promise.all([
            api("/trades/listings"),
            api("/trades/incoming"),
            api("/trades/my-offers")
        ]);

        document.getElementById("listingList").innerHTML =
            d.listings.length
                ? d.listings.map(x => `
                    <div class="card">
                        <h3>Listing #${x.id}</h3>
                        <p>Owner: ${escapeHTML(x.owner)}</p>
                        <p>Wants offers for: <strong>${escapeHTML(x.transformer)}</strong></p>

                        <details class="card">
                            <summary>Choose Transformers to offer</summary>
                            <p class="muted">Choose the quantity of each Transformer. You can offer more than one.</p>
                            <div id="offerChoice${x.id}">
                                ${currentCollection.map(c => `
                                    <label style="display:flex;align-items:center;justify-content:space-between;gap:10px">
                                        <span>${escapeHTML(c.transformer)} (${escapeHTML(c.rarity)})<br>Owned: ${c.quantity}</span>
                                        <input type="number" min="0" max="${c.quantity}" step="1" value="0"
                                            data-transformer="${escapeHTML(c.transformer)}"
                                            style="width:80px;margin:4px 0"
                                            aria-label="Quantity of ${escapeHTML(c.transformer)} to offer">
                                    </label>
                                `).join("")}
                            </div>
                        </details>

                        <button onclick="makeOffer(${x.id})"
                            ${currentCollection.length ? "" : "disabled"}>
                            Send Offer
                        </button>
                    </div>
                `).join("")
                : "<p>No available listings right now.</p>";


        document.getElementById("incomingOffers").innerHTML =
            i.offers.length
                ? i.offers.map(x => `
                    <div class="card">
                        <p>
                            <strong>${escapeHTML(x.offerer)}</strong>
                            offers
                            <strong>${escapeHTML(tradeBundleText(x.offered_transformers, x.offered_transformer))}</strong>
                            for your
                            <strong>${escapeHTML(x.listed_transformer)}</strong>
                            (Listing #${x.listing_id})
                        </p>

                        <button onclick="acceptOffer(${x.offer_id})">Accept Offer</button>
                        <button class="danger" onclick="declineOffer(${x.offer_id})">Decline</button>
                    </div>
                `).join("")
                : "<p>No incoming offers.</p>";


        document.getElementById("sentOffers").innerHTML =
            s.offers.length
                ? s.offers.map(x => `
                    <div class="card">
                        <p>
                            You offered <strong>${escapeHTML(tradeBundleText(x.transformers, x.transformer))}</strong>
                            for ${escapeHTML(x.listing_transformer)}
                            from ${escapeHTML(x.listing_owner)}.
                        </p>
                        <p>Status: ${escapeHTML(x.status)}</p>
                    </div>
                `).join("")
                : "<p>You haven't sent any offers.</p>";


        document.getElementById("myListings").innerHTML =
            d.my_listings.length
                ? d.my_listings.map(x => `
                    <div class="card">
                        <p>Listing #${x.id}: ${escapeHTML(x.transformer)}</p>
                        <button class="danger" onclick="cancelListing(${x.id})">
                            Cancel Listing
                        </button>
                    </div>
                `).join("")
                : "<p>You have no active listings.</p>";

    } catch (e) {
        message(e.message);
    }
}


async function makeOffer(id) {

    const s = document.getElementById("offerChoice" + id);
    const transformers = [];
    if (!s) return message("Choose Transformers to offer.");
    for (const input of s.querySelectorAll("input[data-transformer]")) {
        const count = Number(input.value || 0);
        if (!Number.isInteger(count) || count < 0 || count > Number(input.max)) {
            return message("Choose a valid quantity for each Transformer.");
        }
        if (transformers.length + count > 100) return message("Offer at most 100 Transformers at once.");
        for (let i = 0; i < count; i++) transformers.push(input.dataset.transformer);
    }
    if (!transformers.length) return message("Choose at least one Transformer to offer.");

    if (!confirm(
        "Offer " + tradeBundleText(transformers) +
        "? All selected copies will be reserved until the offer is accepted, declined, or the listing is cancelled."
    )) return;

    try {

        const d = await api(
            `/trades/listings/${id}/offers`,
            "POST",
            {transformers}
        );

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {
        message(e.message);
    }
}


async function acceptOffer(id) {

    if (!confirm("Accept this offer? Your listed Transformer will be exchanged for the complete offered bundle.")) return;

    try {

        const d = await api(`/trades/offers/${id}/accept`, "POST", {});

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {
        message(e.message);
    }
}


async function declineOffer(id) {

    if (!confirm("Decline this offer? All offered Transformers will be returned.")) return;

    try {

        const d = await api(`/trades/offers/${id}/decline`, "POST", {});

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {
        message(e.message);
    }
}


async function cancelListing(id) {

    if (!confirm(
        "Cancel this listing? Reserved Transformers and pending offers will be returned."
    )) return;

    try {

        const d = await api(`/trades/listings/${id}/cancel`, "POST", {});

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {
        message(e.message);
    }
}


/* ==========================================================
   LEADERBOARDS
   ========================================================== */

/* ==========================================================
   TRANSFORMER BOUNTIES
   ========================================================== */

let bountyData = null;
let bountyDraft = null;
let bountyBusy = false;

function clearBountyReview() {
    bountyDraft = null;
    const review = document.getElementById("bountyReview");
    if (review) review.innerHTML = "";
}

function bountyRewardText(rewards) {
    return tradeBundleText(rewards);
}

function bountyCard(b, mode) {
    const id = Number(b.id);
    const rewardText = escapeHTML(bountyRewardText(b.rewards));
    const available = b.available_rewards || [];
    let controls = "";
    if (mode === "available") {
        const rewards = [...new Set(b.rewards)];
        if (b.eligible) {
            controls = `
              <label for="bounty-claim-${id}">Choose exactly one reward</label>
              <select id="bounty-claim-${id}">
                <option value="">Select your reward</option>
                ${rewards.map(name => `<option value="${escapeHTML(name)}" ${available.includes(name) ? "" : "disabled"}>${escapeHTML(name)}${available.includes(name) ? "" : " (unavailable)"}</option>`).join("")}
              </select>
              <p class="muted">You give one ${escapeHTML(b.requested_transformer)} and receive one selected reward.</p>
              <button onclick="claimBounty(${id})">Claim Bounty</button>`;
        } else {
            controls = `<p class="muted">${available.length
                ? "You must own the requested Transformer to claim this bounty."
                : "The creator does not currently own any offered rewards."}</p>`;
        }
    } else if (mode === "mine" && b.status === "Available") {
        controls = `<button class="danger" onclick="cancelBounty(${id})">Cancel Bounty</button>`;
    }
    const completed = b.status === "Completed" ? `
        <p>Claimed by: <strong>${escapeHTML(b.claimer || "Former player")}</strong></p>
        <p>Selected reward: <strong>${escapeHTML(b.selected_reward)}</strong></p>` : "";
    return `
      <div class="card">
        <p>Creator: <strong>${escapeHTML(b.creator)}</strong></p>
        <p>Requested: <strong>${escapeHTML(b.requested_transformer)}</strong></p>
        <p>Offered rewards: <strong>${rewardText}</strong></p>
        <p>Status: <strong>${escapeHTML(b.status)}</strong></p>
        ${completed}
        ${controls}
      </div>`;
}

async function loadBounties() {
    const username = currentUsername;
    try {
        const data = await api("/bounties");
        if (username !== currentUsername) return;
        bountyData = data;
        document.getElementById("bountyAvailable").innerHTML = data.available.length
            ? data.available.map(b => bountyCard(b, "available")).join("")
            : "<p>No available bounties right now.</p>";
        document.getElementById("bountyMine").innerHTML = data.mine.length
            ? data.mine.map(b => bountyCard(b, "mine")).join("")
            : "<p>You haven't created any bounties.</p>";
        document.getElementById("bountyCompleted").innerHTML = data.completed.length
            ? data.completed.map(b => bountyCard(b, "completed")).join("")
            : "<p>No bounties have been completed yet.</p>";

        const wanted = document.getElementById("bountyWanted");
        wanted.innerHTML = '<option value="">Choose a Transformer</option>' + data.catalogue.map(c =>
            `<option value="${escapeHTML(c.transformer)}">${escapeHTML(c.transformer)} (${escapeHTML(c.rarity)})</option>`
        ).join("");
        document.getElementById("bountyRewards").innerHTML = data.owned.length
            ? data.owned.map(c => `
                <label style="display:flex;align-items:center;justify-content:space-between;gap:10px">
                    <span>${escapeHTML(c.transformer)} (${escapeHTML(c.rarity)})<br>Owned: ${c.quantity}</span>
                    <input type="number" min="0" max="${c.quantity}" step="1" value="0"
                        data-transformer="${escapeHTML(c.transformer)}"
                        oninput="clearBountyReview()" style="width:80px;margin:4px 0"
                        aria-label="Quantity of ${escapeHTML(c.transformer)} to offer">
                </label>
            `).join("")
            : "<p>You need at least one Transformer in your collection to create a bounty.</p>";
        document.getElementById("bountyReviewButton").disabled = !data.owned.length;
        clearBountyReview();
    } catch (e) {
        message(e.message);
    }
}

function reviewBounty() {
    const requested_transformer = document.getElementById("bountyWanted").value;
    if (!requested_transformer) return message("Choose the Transformer you want.");
    const rewards = [];
    for (const input of document.querySelectorAll("#bountyRewards input[data-transformer]")) {
        const quantity = Number(input.value || 0);
        if (!Number.isSafeInteger(quantity) || quantity < 0 || quantity > Number(input.max)) {
            return message("Choose a valid owned quantity for each reward.");
        }
        for (let i=0; i<quantity; i++) rewards.push(input.dataset.transformer);
    }
    if (!rewards.length) return message("Choose at least one reward Transformer.");
    bountyDraft = {requested_transformer, rewards};
    document.getElementById("bountyReview").innerHTML = `
        <div class="card">
            <h3>Review your bounty</h3>
            <p>You receive: <strong>1 × ${escapeHTML(requested_transformer)}</strong></p>
            <p>Possible rewards: <strong>${escapeHTML(bountyRewardText(rewards))}</strong></p>
            <p>The claimer chooses and receives exactly one reward. All other Transformers stay with you.</p>
            <button onclick="publishBounty()">Publish Bounty</button>
            <button class="secondary" onclick="clearBountyReview()">Edit</button>
        </div>`;
}

async function publishBounty() {
    if (bountyBusy || !bountyDraft) return;
    const draft = bountyDraft;
    bountyBusy = true;
    try {
        const result = await api("/bounties", "POST", draft);
        message(result.message);
        await loadBounties();
    } catch (e) {
        message(e.message);
    } finally {
        bountyBusy = false;
    }
}

async function claimBounty(id) {
    if (bountyBusy) return;
    const bounty = bountyData?.available.find(b => Number(b.id) === id);
    const choice = document.getElementById("bounty-claim-" + id)?.value;
    if (!bounty || !choice) return message("Select exactly one offered reward.");
    if (!confirm("Give 1 " + bounty.requested_transformer + " and receive 1 " + choice + "?")) return;
    bountyBusy = true;
    try {
        const result = await api("/bounties/" + id + "/claim", "POST", {selected_reward: choice});
        message(result.message);
        await loadCollection();
        await loadBounties();
    } catch (e) {
        message(e.message);
        await loadBounties();
    } finally {
        bountyBusy = false;
    }
}

async function cancelBounty(id) {
    if (bountyBusy) return;
    if (!confirm("Cancel this bounty? All your Transformers will remain in your collection.")) return;
    bountyBusy = true;
    try {
        const result = await api("/bounties/" + id + "/cancel", "POST", {});
        message(result.message);
        await loadBounties();
    } catch (e) {
        message(e.message);
    } finally {
        bountyBusy = false;
    }
}


async function loadLeaderboards() {

    try {

        const d = await api("/leaderboards");

        document.getElementById("leaderboardList").innerHTML =
            d.leaderboard.length
                ? `
                    <table>
                        <tr>
                            <th>Rank</th>
                            <th>Player</th>
                            <th>Transformers</th>
                            <th>Energon</th>
                        </tr>

                        ${d.leaderboard.map((p, i) => `
                            <tr>
                                <td>${i + 1}</td>
                                <td>${escapeHTML(p.username)}</td>
                                <td>${p.total_transformers}</td>
                                <td>${p.energon}</td>
                            </tr>
                        `).join("")}
                    </table>
                `
                : "<p>No players yet.</p>";

    } catch (e) {
        message(e.message);
    }
}


/* ==========================================================
   SHOWCASES
   ========================================================== */

async function setShowcase() {

    const transformer = document.getElementById("showcaseChoice").value;

    if (!transformer) return message("Choose a Transformer first.");

    try {

        const d = await api("/showcases", "POST", {transformer});

        message(d.message);

        loadShowcases();

    } catch (e) {
        message(e.message);
    }
}


async function loadShowcases() {

    try {

        const d = await api("/showcases");

        document.getElementById("showcaseList").innerHTML =
            d.showcases.length
                ? d.showcases.map(x => `
                    <div class="card">
                        <strong>${escapeHTML(x.username)}</strong>
                        <p>Showcasing: ${escapeHTML(x.showcase)}</p>
                    </div>
                `).join("")
                : "<p>No player showcases yet.</p>";

    } catch (e) {
        message(e.message);
    }
}


/* ==========================================================
   UTILITIES
   ========================================================== */

function escapeHTML(v) {

    return String(v).replace(/[&<>"']/g, c => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));

}


async function startApp() {

    if (!token) return;

    try {
        await refreshPlayer();
    } catch (e) {
        token = "";
        localStorage.removeItem("transformers_token");
    }
}


// V2.0 interface. All rules and rewards are enforced by the backend.
let v2BossTimer = null;
let v2BossBusy = false;
let v2BossData = null;
let v2BossRequest = 0;
let v2BossPoll = 0;
let v2HangarOwned = [];
let v2PageRequest = 0;
const v2E = v => escapeHTML(v ?? "");
const v2N = v => Math.round(Number(v) || 0).toLocaleString();
function v2Bar(value, max) {
    const pct = Math.max(0, Math.min(100, max ? 100*value/max : 0));
    return '<div class="v2-track"><div style="width:'+pct+'%"></div></div>';
}
function v2Error(el, err) {
    if (el) el.innerHTML = '<div class="card v2-error">'+v2E(err.message || "Request failed.")+'</div>';
}
function v2Active(id) { return document.getElementById(id)?.classList.contains("active"); }
// V2.1 Worlds catalogue only.
const v21Rarities = ["Common","Rare","Epic","Legendary","Mythic","Godly"];
let v21WorldEpoch = 0;


const auroraCrew = [["Snarl", "Epic", "M3 9 12 2 21 9 12 19Z M3 9H21 M12 2V22"], ["Sludge", "Epic", "M3 9 Q7 3 12 9 T21 9 M3 15 Q7 9 12 15 T21 15 M4 20H20"], ["Rodimus Prime", "Legendary", "M12 2 14 10 22 12 14 14 12 22 10 14 2 12 10 10Z"], ["Omega Supreme", "Legendary", "M12 2 21 6 19 16 12 22 5 16 3 6Z M12 2 9 11 15 13 12 22"], ["Galvatron", "Legendary", "M3 12H6L9 4 13 20 17 8 19 12H22"]];
function auroraBadge(name) {
    const bot=auroraCrew.find(x=>x[0]===name);
    if(!bot) return "";
    return '<svg class="au-badge" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" style="color:'+(bot[1]==="Epic"?"#c498ff":"#ffd166")+'"><path d="'+bot[2]+'"/></svg>';
}
function auroraOrder(day) {
    const pool=[0,1,2,3,4];
    let n=((day*37+13)%60+60)%60;
    return [5,4,3].map(size=>{
        const pick=pool.splice(n%size,1)[0];
        n=Math.floor(n/size);
        return pick;
    });
}
function auroraScore(row,answer) {
    return row.map((id,i)=>id===answer[i]?"exact":answer.includes(id)?"move":"absent");
}
function auroraStart(earth) {
    const panel=document.getElementById("aurora-panel");
    const day=Math.floor(Date.now()/86400000);
    const key="aurora24:"+currentUsername;
    const owned=new Set(earth.catalogue.filter(b=>b.owned).map(b=>b.name));
    const daily=auroraOrder(day);
    let answer=daily, picks=[], rows=[], practice=false, saved=true;
    try {
        const record=JSON.parse(localStorage.getItem(key)||"null");
        if(record?.day===day && Array.isArray(record.rows))
            rows=record.rows.slice(0,5).filter(row=>Array.isArray(row)&&row.length===3&&new Set(row).size===3&&row.every(n=>Number.isInteger(n)&&n>=0&&n<5));
    } catch { saved=false; }
    function draw(focus) {
        const win=rows.some(r=>r.every((v,i)=>v===answer[i]));
        const end=win||rows.length>=5;
        const name=i=>auroraCrew[i][0];
        const tile=(r,i)=>{
            const marks=auroraScore(r,answer);
            return '<div class="au-row" aria-label="Scan '+(i+1)+'">'+r.map((id,j)=>'<span class="'+marks[j]+'">'+name(id)+'<small>'+({exact:"✓ Correct",move:"↔ Move",absent:"× Absent"})[marks[j]]+'</small></span>').join("")+'</div>';
        };
        panel.innerHTML='<div class="au-label">EARTH  /  '+(practice?'PRACTICE':'DAILY SIGNAL · '+new Date(day*86400000).toISOString().slice(0,10)+' UTC')+'</div>'+
          '<h3>Daily Signal</h3><p>Three bots sent a distress call. Find them in order in five scans. Tap three different callsigns, then scan. You can play without owning them.</p>'+
          '<div class="au-grid">'+auroraCrew.map(([n,r],i)=>'<button class="au-pick" data-pick="'+i+'" aria-pressed="'+picks.includes(i)+'" '+(end||(!picks.includes(i)&&picks.length===3)?'disabled':'')+'>'+auroraBadge(n)+n+'<small>'+r+(owned.has(n)?' ✓':'')+'</small><b>'+(picks.includes(i)?picks.indexOf(i)+1:'')+'</b></button>').join("")+'</div>'+
          '<div aria-live="polite">'+rows.map(tile).join("")+
          (end?'<p><strong>'+(win?'Signal restored in '+rows.length+'/5!':'Signal lost.')+'</strong> '+answer.map(name).join(' → ')+'</p>':
            '<div class="au-row">'+[0,1,2].map(i=>'<span>'+(picks[i]===undefined?'Slot '+(i+1):name(picks[i]))+'</span>').join("")+'</div>')+'</div>'+
          '<div class="au-actions">'+(end?'<button data-action="practice">Practice again</button>':
          '<button data-action="scan" '+(picks.length===3?'':'disabled')+'>Scan '+(rows.length+1)+'/5</button><button data-action="clear" '+(picks.length?'':'disabled')+'>Clear</button>')+
          (practice?'<button data-action="daily">Back to daily</button>':'')+'</div>'+
          '<small>Free puzzle · '+(practice?'Practice does not affect your daily score.':saved?'Scans saved on this device. Resets at midnight UTC.':'Device storage unavailable.')+'</small>'+
          '<p>Collection bonus · '+auroraCrew.filter(([n])=>owned.has(n)).length+'/5 owned. Hold all five together to earn 1,000 Energon once. The puzzle awards no bots or currency.</p>';
        if(focus)panel.querySelector(focus)?.focus({preventScroll:true});
    }
    panel.onclick=event=>{
        const b=event.target.closest("button");
        if(!b||b.disabled)return;
        if(!practice&&Math.floor(Date.now()/86400000)!==day)return auroraStart(earth);
        const action=b.dataset.action;
        if(action==="daily")return auroraStart(earth);
        if(action==="practice"){
            const choices=Array.from({length:59},(_,i)=>auroraOrder(day+i+1)).filter(row=>row.join()!==answer.join());
            answer=choices[Math.floor(Math.random()*choices.length)];
            practice=true;rows=[];picks=[];
        }else if(action==="clear")picks=[];
        else if(action==="scan"&&picks.length===3&&rows.length<5){
            rows.push(picks);picks=[];
            if(!practice)try {localStorage.setItem(key,JSON.stringify({day,rows}));}catch{saved=false;}
        }else if(b.dataset.pick!==undefined){
            const id=Number(b.dataset.pick);
            if(picks.includes(id))picks=picks.filter(v=>v!==id);
            else if(picks.length<3)picks.push(id);
            return draw(picks.length===3?'[data-action="scan"]':'[data-pick="'+id+'"]');
        }
        draw('[data-action="practice"],[data-pick="0"]:enabled');
    };
    draw();
}

function v21CatalogueCard(b) {
    const rarity = v21Rarities.includes(b.rarity) ? b.rarity.toLowerCase() : "common";
    const initials = b.name.split(" ").map(s=>s[0]).join("").slice(0,3).toUpperCase();
    return '<article class="v21-bot v21-'+rarity+(b.owned?' v21-owned':' v21-unowned')+'" data-name="'+v2E(b.name)+'" data-owned="'+(b.owned?'yes':'no')+'">' +
        '<div class="v21-portrait"><div class="v21-art-fallback" aria-hidden="true">'+
        (b.owned?auroraBadge(b.name)||'<span class="v21-initials">'+v2E(initials)+'</span>':'<span class="v21-silhouette"></span>')+
        '</div></div>'+
        '<div class="v21-caption"><strong>'+v2E(b.name)+'</strong><span class="v21-rarity">'+v2E(b.rarity)+'</span><small>'+ (b.owned?'✓ Collected':'Not collected')+'</small></div>'+
        '</article>';
}

function v21CatalogueGroups(catalogue) {
    return v21Rarities.map(rarity=>{
        const bots=catalogue.filter(b=>b.rarity===rarity);
        if(!bots.length)return "";
        return '<section class="v21-rarity-group v21-'+rarity.toLowerCase()+'"><h4>'+rarity+' <small>'+bots.filter(b=>b.owned).length+'/'+bots.length+'</small></h4>'+
            '<div class="v21-catalogue-grid">'+bots.map(v21CatalogueCard).join("")+'</div></section>';
    }).join("");
}

async function v2LoadWorlds() {
    const el=document.getElementById("v2-world-list"), user=currentUsername, epoch=++v21WorldEpoch;
    
    el.textContent="Loading worlds...";
    try {
        const d=await api("/worlds");
        if(epoch!==v21WorldEpoch||user!==currentUsername||!v2Active("worlds")) return;
        const cyber=d.worlds[0];
        const total=d.worlds.reduce((sum,w)=>sum+w.catalogue.length,0);
        const collected=d.worlds.reduce((sum,w)=>sum+w.owned,0);
        el.innerHTML='<div class="card v21-total"><h3>World Catalogue</h3><p>'+collected+' / '+total+' Transformers collected</p>'+v2Bar(collected,total)+'</div>'+
            '<div id="aurora-panel"></div>'+d.worlds.map(w=>'<div class="card v2-world '+(w.id===2?'v2-earth':'v2-cybertron')+'">'+
            '<h3>'+v2E(w.name)+'</h3><p>'+ (w.id===1?'Your original home world.':'A second planet with a different capsule catalogue and daily and weekly missions.')+'</p>'+
            '<p>'+w.owned+' / '+w.catalogue.length+' Transformers collected</p>'+v2Bar(w.owned,w.catalogue.length)+
            (!w.unlocked?'<p>Locked: collect all '+cyber.catalogue.length+' Cybertron Transformers ('+cyber.owned+'/'+cyber.catalogue.length+').</p>':
              '<button '+(d.selected_world===w.id?'disabled':'')+' onclick="v2SelectWorld('+w.id+')">'+(d.selected_world===w.id?'Selected':'Travel to '+v2E(w.name))+'</button>')+
            '<details open><summary>Transformer catalogue</summary>'+v21CatalogueGroups(w.catalogue)+'</details></div>').join("");
        auroraStart(d.worlds[1]);
        document.getElementById("v2-slot-world").textContent=d.worlds.find(w=>w.id===d.selected_world)?.name || "Cybertron";

    } catch(e) { if(epoch===v21WorldEpoch&&user===currentUsername&&v2Active("worlds")) v2Error(el,e); }
}
async function v2SelectWorld(world) {
    try {
        await api("/worlds/select","POST",{world});
        await v2LoadWorlds();
        message("World selected. Open Slots to collect its Transformers.");
    } catch(e) { message(e.message); }
}
async function v2SlotWorld() {
    const user=currentUsername;
    try {const d=await api("/worlds"); if(user===currentUsername) document.getElementById("v2-slot-world").textContent=d.worlds.find(w=>w.id===d.selected_world)?.name || "Cybertron";} catch(e) {}
}
async function v2LoadMissions() {
    const el=document.getElementById("v2-mission-list"), user=currentUsername;
    el.textContent="Loading missions...";
    try {
        const d=await api("/missions");
        if(user!==currentUsername || !v2Active("missions")) return;
        if(!d.unlocked) {el.innerHTML='<div class="card"><h3>Missions locked</h3><p>Collect all Cybertron Transformers to unlock Earth and its missions.</p><button onclick="showPage(\'worlds\')">View Worlds</button></div>';return;}
        el.innerHTML=["daily","weekly"].map(kind=>{
            const items=d.missions.filter(m=>m.kind===kind);
            return '<details open class="card"><summary><strong>'+ (kind==="daily"?"Daily Missions":"Weekly Missions")+'</strong> · '+items.filter(m=>m.claimed).length+'/'+items.length+' claimed</summary><p class="muted">Resets '+v2E(items[0]?.resets)+' at 00:00 UTC</p>'+
                items.map(m=>'<div class="v2-milestone"><strong>'+v2E(m.name)+'</strong><p>'+m.progress+' / '+m.target+' · '+m.reward+' Energon</p>'+v2Bar(m.progress,m.target)+
                    '<button class="v2-claim-mission" data-period="'+v2E(m.period)+'" data-mission="'+v2E(m.id)+'" '+(!m.complete||m.claimed?'disabled':'')+'>'+ (m.claimed?'Claimed':m.complete?'Claim reward':'In progress')+'</button></div>').join("")+'</details>';
        }).join("");
        el.querySelectorAll(".v2-claim-mission").forEach(b=>b.onclick=()=>v2ClaimMission(b));
    } catch(e){if(user===currentUsername) v2Error(el,e);}
}
async function v2ClaimMission(button) {
    button.disabled=true;
    try {const d=await api("/missions/claim","POST",{period:button.dataset.period,mission:button.dataset.mission});updateEnergon(d.energon);await v2LoadMissions();message(d.message);}
    catch(e){message(e.message);await v2LoadMissions();}
}
async function v2LoadAchievements() {
    const el=document.getElementById("v2-achievement-list"),user=currentUsername;
    el.textContent="Loading achievements...";
    try {
        const d=await api("/achievements");
        if(user!==currentUsername||!v2Active("achievements"))return;
        const groups=[...new Set(d.achievements.map(a=>a.category))];
        el.innerHTML='<p>'+d.achievements.filter(a=>a.complete).length+' / '+d.achievements.length+' achievements unlocked</p>'+groups.map(group=>
            '<details open class="card"><summary><strong>'+v2E(group)+'</strong></summary>'+d.achievements.filter(a=>a.category===group).map(a=>
                '<div class="v2-milestone"><strong>'+v2E(a.name)+'</strong><p>'+v2E(a.description)+'</p><p>'+a.progress+' / '+a.target+' · '+a.reward+' Energon · Title: '+v2E(a.title)+'</p>'+v2Bar(a.progress,a.target)+
                '<button class="v2-claim-achievement" data-key="'+v2E(a.id)+'" '+(!a.complete||a.claimed?'disabled':'')+'>'+ (a.claimed?'Claimed':a.complete?'Claim reward':'Locked')+'</button></div>').join("")+'</details>').join("");
        el.querySelectorAll(".v2-claim-achievement").forEach(b=>b.onclick=()=>v2ClaimAchievement(b));
    } catch(e){if(user===currentUsername)v2Error(el,e);}
}
async function v2ClaimAchievement(button) {
    button.disabled=true;
    try {const d=await api("/achievements/"+encodeURIComponent(button.dataset.key)+"/claim","POST",{});updateEnergon(d.energon);await v2LoadAchievements();message(d.message);}
    catch(e){message(e.message);await v2LoadAchievements();}
}
function v2HangarCard(h) {
    return '<div class="v2-hangar"><h3>'+v2E(h.username)+'</h3><p>'+ (h.army_name?'Army: '+v2E(h.army_name)+' · '+v2E(h.army_rank):'No Army')+'</p>'+
        '<div class="v2-hangar-grid">'+Array.from({length:5},(_,i)=>{
            const b=h.bots[i];return '<div class="v2-display '+(b?'v2-display-filled':'')+'">'+(b?
            '<span class="v2-bot-symbol">'+v2E(b.name.split(" ").map(s=>s[0]).join("").slice(0,3).toUpperCase())+'</span><strong>'+v2E(b.name)+'</strong><small>'+v2E(b.rarity)+'</small>':'<small>Empty slot</small>')+'</div>';
        }).join("")+'</div><h4>Achievements &amp; titles</h4>'+
        (h.badges.length?'<div class="v2-badges">'+h.badges.map(b=>'<span title="'+v2E(b.title)+'">'+v2E(b.name)+' · '+v2E(b.title)+'</span>').join("")+'</div>':'<p class="muted">No achievements unlocked yet.</p>')+'</div>';
}
async function v2LoadHangar() {
    const el=document.getElementById("v2-hangar-mine"),user=currentUsername;
    document.getElementById("v2-hangar-visit").innerHTML="";
    document.getElementById("v2-hangar-search-results").innerHTML="";
    el.textContent="Loading Hangar...";
    try {
        const d=await api("/hangars/me");
        if(user!==currentUsername||!v2Active("hangars"))return;
        v2HangarOwned=d.owned;
        el.innerHTML=v2HangarCard(d.hangar)+'<h3>Customise your Hangar</h3><p>Select up to five different Transformers from your collection.</p><div class="v2-grid">'+
            Array.from({length:5},(_,i)=>'<label>Slot '+(i+1)+'<select class="v2-hangar-select"><option value="">Empty</option>'+d.owned.map(b=>'<option value="'+v2E(b.transformer)+'" '+(d.hangar.bots[i]?.name===b.transformer?'selected':'')+'>'+v2E(b.transformer)+' ('+v2E(b.rarity)+')</option>').join("")+'</select></label>').join("")+
            '</div><button onclick="v2SaveHangar()">Save Hangar</button>';
    } catch(e){if(user===currentUsername)v2Error(el,e);}
}
async function v2SaveHangar() {
    const bots=[...document.querySelectorAll(".v2-hangar-select")].map(e=>e.value).filter(Boolean);
    if(new Set(bots).size!==bots.length){message("Choose five different Transformers or leave slots empty.");return;}
    try {const d=await api("/hangars/me","POST",{bots});await v2LoadHangar();message(d.message);}catch(e){message(e.message);}
}
async function v2SearchHangars() {
    const el=document.getElementById("v2-hangar-search-results"), user=currentUsername;
    try {
        const q=document.getElementById("v2-hangar-search").value;
        const d=await api("/hangars/search?q="+encodeURIComponent(q));
        if(user!==currentUsername||!v2Active("hangars"))return;
        el.innerHTML=d.players.length?d.players.map(p=>'<button class="secondary v2-visit" data-user="'+v2E(p.username)+'">'+v2E(p.username)+'</button>').join(""):'<p>No players found.</p>';
        el.querySelectorAll(".v2-visit").forEach(b=>b.onclick=()=>v2VisitHangar(b.dataset.user));
    }catch(e){v2Error(el,e);}
}
async function v2VisitHangar(username) {
    const el=document.getElementById("v2-hangar-visit"),user=currentUsername;
    try{const d=await api("/hangars/visit/"+encodeURIComponent(username));if(user===currentUsername&&v2Active("hangars"))el.innerHTML=v2HangarCard(d.hangar);}catch(e){v2Error(el,e);}
}
function v2BossVisible(){return v2Active("page-armies")&&armyCurrentTab==="boss"&&document.getElementById("v2-boss-content");}
function v2BossStop(){clearTimeout(v2BossTimer);v2BossTimer=null;v2BossRequest++;}
async function v2LoadBoss(silent=false) {
    if(!v2BossVisible())return;
    const user=currentUsername, request=++v2BossRequest,el=document.getElementById("v2-boss-content");
    clearTimeout(v2BossTimer);
    if(!silent)el.textContent="Loading shared encounter...";
    try {
        const d=await api("/armies/boss");
        if(request!==v2BossRequest||user!==currentUsername||!v2BossVisible())return;
        v2BossData=d;
        v2RenderBoss(d);
        if(d.status==="running")v2BossTimer=setTimeout(()=>v2LoadBoss(true),5000);
        if(d.status==="victory"){
            const balances=await api("/armies/me");
            if(user===currentUsername&&request===v2BossRequest&&v2BossVisible()){
                const t=document.getElementById("army-personal-total");if(t)t.textContent=v2N(balances.army_tokens);
            }
        }
    }catch(e){if(user===currentUsername&&request===v2BossRequest&&v2BossVisible())v2Error(el,e);}
}
function v2RenderBoss(d) {
    const root=document.getElementById("v2-boss-content");if(!root)return;
    const c=d.combat;
    const health=c?c.boss_hp:d.boss.health;
    let html='<div class="card v2-boss-header"><h3>'+v2E(d.boss.name)+'</h3><p>'+v2E(d.status.toUpperCase())+' · '+v2E(d.cycle.slice(2))+' UTC week</p>'+
        '<p>Shared health: '+v2N(health)+' / '+v2N(d.boss.health)+'</p>'+v2Bar(health,d.boss.health)+
        '<p>Reward: '+v2N(d.reward)+' personal Army Tokens for each winning participant.</p>'+
        (d.status==="running"?'<p>Time remaining: '+Math.floor(d.remaining/3600)+'h '+Math.floor(d.remaining%3600/60)+'m</p>':'')+'</div>';
    if(d.status==="preparing"){
        html+='<div class="card"><h3>Prepare your team</h3><p>Choose exactly five owned Transformers, regardless of your raid-slot upgrade. Every submitted team fights from the same start time.</p><div class="v2-grid">'+
            Array.from({length:5},(_,i)=>'<label>Transformer '+(i+1)+'<select class="v2-boss-select"><option value="">Choose</option>'+d.owned.map(b=>'<option value="'+v2E(b.transformer)+'" '+(d.my_team[i]===b.transformer?'selected':'')+'>'+v2E(b.transformer)+' (owned '+b.quantity+')</option>').join("")+'</select></label>').join("")+
            '</div><button onclick="v2SubmitBoss()">Submit / update team</button><p>'+d.teams.length+' teams submitted · '+(d.teams.length*5)+' Transformers ready</p>'+
            d.teams.map(t=>'<p><strong>'+v2E(t.username)+'</strong>: '+t.team.map(v2E).join(", ")+'</p>').join("")+
            (d.role==="Leader"?'<button onclick="v2StartBoss()">Start 24-hour boss battle</button>':'<p>Waiting for the Army Leader to start.</p>')+'</div>';
    }else if(c){
        const byMember={};c.fighters.forEach(b=>(byMember[b.player_id]??=[]).push(b));
        html+='<div class="card"><h3>'+c.fighters.filter(b=>b.hp>0).length+' / '+c.fighters.length+' Transformers active</h3><p>All participating teams attack the same boss automatically.</p>'+
            Object.values(byMember).map(team=>'<details '+(d.status==="running"?'':'open')+'><summary>'+v2E(team[0].username)+' · '+v2N(team.reduce((sum,b)=>sum+b.damage,0))+' damage</summary><div class="v2-grid">'+team.map(b=>'<div class="v2-tile"><strong>'+v2E(b.name)+'</strong>'+v2Bar(b.hp,b.max_hp)+'<small>'+ (b.hp>0?v2N(b.hp)+' health':'Defeated')+' · '+v2N(b.damage)+' damage</small></div>').join("")+'</div></details>').join("")+'</div>';
        if(d.status!=="running")html+='<p>'+(d.status==="victory"?'Boss defeated! Eligible participants have received their reward.':'The battle ended in defeat. All your Transformers remain in your collection.')+'</p><p>Next battle can start after '+v2E(new Date(d.next_start*1000).toLocaleString())+'.</p>';
    }
    html+='<h3>Boss history</h3>'+(d.history.length?d.history.map(h=>'<details class="card"><summary>'+v2E(h.name)+' · '+v2E(h.status)+'</summary><p>'+v2E(h.cycle.slice(2))+' · '+h.participants+' members · '+h.transformers+' Transformers · '+v2N(h.damage)+' damage · '+h.reward_each+' tokens each</p>'+h.teams.map(t=>'<p>'+v2E(t.username)+': '+t.bots.map(v2E).join(", ")+'</p>').join("")+'</details>').join(""):'<p>No completed boss battles yet.</p>');
    root.innerHTML=html;
}
async function v2SubmitBoss(){
    if(v2BossBusy||!v2BossData)return;
    const team=[...document.querySelectorAll(".v2-boss-select")].map(x=>x.value);
    if(team.length!==5||team.some(x=>!x)){armyNotice("Choose all five Transformers.",true);return;}
    v2BossBusy=true;
    try{const d=await api("/armies/boss/team","POST",{battle_id:v2BossData.id,team});await v2LoadBoss();armyNotice(d.message);}catch(e){armyNotice(e.message,true);}finally{v2BossBusy=false;}
}
async function v2StartBoss(){
    if(v2BossBusy||!v2BossData||!confirm("Start the shared boss battle now? Team submission will close."))return;
    v2BossBusy=true;
    try{const d=await api("/armies/boss/start","POST",{battle_id:v2BossData.id});await v2LoadBoss();armyNotice(d.message);}catch(e){armyNotice(e.message,true);}finally{v2BossBusy=false;}
}

startApp();

</script>

</body>
</html>
"""


# ============================================================
# WEBSITE ROUTES
# ============================================================

@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(WEB_PAGE)


@app.get("/health")
def health():

    with db() as con:
        con.execute("SELECT 1")

    return {"status": "healthy"}

# ============================================================
# TRANSFORMERS SLOTS ONLINE V1.7 — ARMY UPDATE
# Add this section after your existing code.
# ============================================================

from datetime import datetime, timezone

# ----------------------------
# ARMY CONFIGURATION
# ----------------------------

ARMY_RANKS = ["Bronze", "Silver", "Gold"]

ARMY_RANK_COSTS = {
    "Bronze": 1000,  # Cost to upgrade to Silver
    "Silver": 5000   # Cost to upgrade to Gold
}

ARMY_RANK_ODDS = {
    "Bronze": {
        "Common": 40, "Rare": 25, "Epic": 17,
        "Legendary": 11, "Mythic": 5, "Godly": 2
    },
    "Silver": {
        "Common": 36, "Rare": 25, "Epic": 18,
        "Legendary": 12, "Mythic": 6, "Godly": 3
    },
    "Gold": {
        "Common": 32, "Rare": 25, "Epic": 19,
        "Legendary": 13, "Mythic": 7, "Godly": 4
    }
}

ARMY_MERCHANT_REFRESH = 24 * 60 * 60

ARMY_MERCHANT_PRICES = {
    "Common": 50,
    "Rare": 100,
    "Epic": 175,
    "Legendary": 250,
    "Mythic": 500,
    "Godly": 1000
}

ARMY_GENERATOR_MAX_LEVEL = 8
ARMY_GENERATOR_BONUS_PER_LEVEL = 20

ARMY_MAX_CAPACITY = 25
ARMY_START_CAPACITY = 5
ARMY_START_RAID_SLOTS = 1

ARMY_CHAT_LIMIT = 300
ARMY_LEAVE_COOLDOWN = 60

ARMY_CAPACITY_COSTS = {
    10: 100,
    15: 200,
    20: 300,
    25: 400
}

ARMY_RAID_SLOT_COSTS = {
    2: 100,
    3: 300,
    4: 750,
    5: 1000, 6: 1500, 7: 2250, 8: 3000
}

ARMY_RAID_REWARDS = {
    1: 50,
    2: 75,
    3: 100,
    4: 125,
    5: 150,
    6: 200,
    7: 250,
    8: 300,
    9: 400,
    10: 500, 11: 600, 12: 700, 13: 800, 14: 900, 15: 1000
}


# ============================================================
# ARMY DATABASE
# ============================================================

def create_army_tables(con):

    # Personal Army Tokens and cooldown.
    con.execute("""
        ALTER TABLE players
        ADD COLUMN IF NOT EXISTS army_tokens INTEGER NOT NULL DEFAULT 0
    """)

    con.execute("""
        ALTER TABLE players
        ADD COLUMN IF NOT EXISTS army_leave_until DOUBLE PRECISION NOT NULL DEFAULT 0
    """)

    con.execute("""
        ALTER TABLE players
        ADD COLUMN IF NOT EXISTS last_generator_claim DOUBLE PRECISION NOT NULL DEFAULT 0
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS armies (
            id SERIAL PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            creator_id INTEGER NOT NULL REFERENCES players(id),
            treasury INTEGER NOT NULL DEFAULT 0,
            rank TEXT NOT NULL DEFAULT 'Bronze',
            capacity INTEGER NOT NULL DEFAULT 5,
            raid_slots INTEGER NOT NULL DEFAULT 1,
            generator_level INTEGER NOT NULL DEFAULT 0,
            merchant_stock JSONB NOT NULL DEFAULT '[]'::jsonb,
            merchant_refreshed DOUBLE PRECISION NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS army_members (
            army_id INTEGER NOT NULL
                REFERENCES armies(id) ON DELETE CASCADE,
            player_id INTEGER NOT NULL
                REFERENCES players(id) ON DELETE CASCADE,
            role TEXT NOT NULL DEFAULT 'Soldier',
            joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (army_id, player_id),
            UNIQUE (player_id)
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS army_chat (
            id SERIAL PRIMARY KEY,
            army_id INTEGER NOT NULL
                REFERENCES armies(id) ON DELETE CASCADE,
            player_id INTEGER NOT NULL
                REFERENCES players(id) ON DELETE CASCADE,
            username TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_army_chat
        ON army_chat(army_id, id DESC)
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS army_proposals (
            id SERIAL PRIMARY KEY,
            army_id INTEGER NOT NULL
                REFERENCES armies(id) ON DELETE CASCADE,
            proposed_by INTEGER NOT NULL
                REFERENCES players(id) ON DELETE CASCADE,
            amount INTEGER NOT NULL,
            purpose TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            approved_by INTEGER REFERENCES players(id),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS army_raid_history (
            id SERIAL PRIMARY KEY,
            army_id INTEGER NOT NULL
                REFERENCES armies(id) ON DELETE CASCADE,
            player_id INTEGER NOT NULL
                REFERENCES players(id) ON DELETE CASCADE,
            raid_level INTEGER NOT NULL,
            team JSONB NOT NULL,
            chance INTEGER NOT NULL,
            won BOOLEAN NOT NULL,
            reward INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)


    # New battle state table; existing accounts and raid history stay intact.
    con.execute("""
        CREATE TABLE IF NOT EXISTS army_raid_battles (
            player_id INTEGER PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
            army_id INTEGER NOT NULL REFERENCES armies(id) ON DELETE CASCADE,
            battle_id TEXT NOT NULL UNIQUE,
            state JSONB NOT NULL,
            FOREIGN KEY (army_id, player_id)
                REFERENCES army_members(army_id, player_id) ON DELETE CASCADE
        )
    """)


@app.on_event("startup")
def startup_army_database():
    with db() as con:
        create_army_tables(con)
        con.execute("""ALTER TABLE players
            ADD COLUMN IF NOT EXISTS matrix_cores INTEGER NOT NULL DEFAULT 0 CHECK (matrix_cores >= 0),
            ADD COLUMN IF NOT EXISTS core_version BIGINT NOT NULL DEFAULT 0""")

        # Shorten previously saved cooldowns to the new maximum.
        # Never extend an existing or expired cooldown.
        deadline = time.time() + ARMY_LEAVE_COOLDOWN
        con.execute("""
            UPDATE players
            SET army_leave_until = %s
            WHERE army_leave_until > %s
        """, (deadline, deadline))


# ============================================================
# ARMY HELPERS
# ============================================================

def army_member(con, player_id, lock=False):

    suffix = " FOR UPDATE" if lock else ""

    return con.execute("""
        SELECT
            m.army_id,
            m.player_id,
            m.role,
            a.name,
            a.creator_id,
            a.treasury,
            a.rank,
            a.capacity,
            a.raid_slots,
            a.generator_level,
            a.merchant_stock,
            a.merchant_refreshed
        FROM army_members m
        JOIN armies a ON a.id = m.army_id
        WHERE m.player_id = %s
    """ + suffix, (player_id,)).fetchone()


def require_army(con, player_id, lock=False):

    member = army_member(con, player_id, lock)

    if not member:
        raise HTTPException(400, "You are not in an army.")

    return member


def require_army_leader(member):

    if member["role"] != "Leader":
        raise HTTPException(403, "Only the Army Leader can do that.")


def require_army_spender(member):

    if member["role"] not in ("Leader", "Commander"):
        raise HTTPException(
            403,
            "Only the Leader or a Commander can spend Army Tokens."
        )


def army_member_count(con, army_id):

    row = con.execute("""
        SELECT COUNT(*) AS amount
        FROM army_members
        WHERE army_id = %s
    """, (army_id,)).fetchone()

    return row["amount"]


EARTH_FIVE = ('Snarl', 'Sludge', 'Rodimus Prime', 'Omega Supreme', 'Galvatron')

def make_merchant_stock(rank):

    odds = ARMY_RANK_ODDS.get(rank, ARMY_RANK_ODDS["Bronze"])
    stock = []
    used = set()

    catalogue = [
        (rarity, name)
        for rarity, names in BOTS.items()
        for name in names if name not in EARTH_FIVE
    ]

    attempts = 0

    while len(stock) < 3 and attempts < 100:
        attempts += 1

        rarity = weighted_choice(odds)
        available = [n for n in BOTS.get(rarity, []) if n not in EARTH_FIVE]

        if not available:
            continue

        name = random.choice(available)

        if name in used:
            continue

        used.add(name)

        stock.append({
            "transformer": name,
            "rarity": rarity,
            "cost": ARMY_MERCHANT_PRICES[rarity]
        })

    # Fallback if a future catalogue contains fewer than 3 choices.
    while len(stock) < 3:
        rarity, name = random.choice(catalogue)
        stock.append({
            "transformer": name,
            "rarity": rarity,
            "cost": ARMY_MERCHANT_PRICES[rarity]
        })

    return stock


def refresh_army_merchant(con, army):

    now = time.time()

    if (
        not army["merchant_stock"]
        or now - army["merchant_refreshed"] >= ARMY_MERCHANT_REFRESH
    ):
        stock = make_merchant_stock(army["rank"])

        con.execute("""
            UPDATE armies
            SET merchant_stock = %s,
                merchant_refreshed = %s
            WHERE id = %s
        """, (Jsonb(stock), now, army["army_id"]))

        army["merchant_stock"] = stock
        army["merchant_refreshed"] = now

    return army["merchant_stock"]


def replace_merchant_item(con, army_id, rank, transformer, stock):
    # Keep the other two items and the original 24-hour refresh timer.
    other_names = {item["transformer"] for item in stock}
    available = {
        rarity: [name for name in names if name not in other_names and name not in EARTH_FIVE]
        for rarity, names in BOTS.items()
    }
    odds = {
        rarity: weight
        for rarity, weight in ARMY_RANK_ODDS[rank].items()
        if available.get(rarity)
    }

    if not odds:
        # Defensive fallback for a very small catalogue.
        return stock

    rarity = weighted_choice(odds)
    replacement = {
        "transformer": random.choice(available[rarity]),
        "rarity": rarity,
        "cost": ARMY_MERCHANT_PRICES[rarity]
    }
    new_stock = [
        replacement if item["transformer"] == transformer else item
        for item in stock
    ]

    con.execute("""
        UPDATE armies
        SET merchant_stock = %s
        WHERE id = %s
    """, (Jsonb(new_stock), army_id))

    return new_stock


# ============================================================
# ARMY ACCOUNT INFORMATION
# ============================================================

@app.get("/api/v1/armies/me")
def army_me(player=Depends(current_player)):

    with db() as con:

        member = army_member(con, player["id"], lock=True)

        token_row = con.execute("""
            SELECT army_tokens, army_leave_until, matrix_cores, core_version
            FROM players
            WHERE id = %s
        """, (player["id"],)).fetchone()

        if not member:
            return {
                "in_army": False,
                "army_tokens": token_row["army_tokens"],
                "leave_cooldown": max(
                    0,
                    int(
                        token_row["army_leave_until"]
                        - time.time()
                    )
                )
            }

        stock = refresh_army_merchant(con, member)
        raid_roster = get_collection(con, player["id"])

        members = con.execute("""
            SELECT p.username, m.player_id, m.role, m.joined_at
            FROM army_members m
            JOIN players p ON p.id = m.player_id
            WHERE m.army_id = %s
            ORDER BY
                CASE m.role
                    WHEN 'Leader' THEN 1
                    WHEN 'Commander' THEN 2
                    WHEN 'Officer' THEN 3
                    ELSE 4
                END,
                p.username
        """, (member["army_id"],)).fetchall()

        proposals = con.execute("""
            SELECT id, proposed_by, amount, purpose, status, created_at
            FROM army_proposals
            WHERE army_id = %s
            ORDER BY id DESC
            LIMIT 20
        """, (member["army_id"],)).fetchall()

    return {
        "in_army": True,
        "army": {
            "id": member["army_id"],
            "name": member["name"],
            "role": member["role"],
            "rank": member["rank"],
            "treasury": member["treasury"],
            "capacity": member["capacity"],
            "member_count": len(members),
            "raid_slots": member["raid_slots"],
            "next_slot_cost": ARMY_RAID_SLOT_COSTS.get(member["raid_slots"]+1),
            "roster": raid_roster,
            "generator_level": member["generator_level"],
            "generator_bonus": (
                member["generator_level"]
                * ARMY_GENERATOR_BONUS_PER_LEVEL
            ),
            "merchant_stock": stock,
            "members": members,
            "proposals": proposals
        },
        "matrix_cores": token_row["matrix_cores"], "core_version": token_row["core_version"],
        "army_tokens": token_row["army_tokens"]
    }


# ============================================================
# CREATE AND FIND ARMIES
# ============================================================

class ArmyCreateRequest(BaseModel):
    name: str = Field(min_length=3, max_length=24)


class ArmyJoinRequest(BaseModel):
    army_id: int


class ArmyRoleRequest(BaseModel):
    player_id: int
    role: str


class ArmyKickRequest(BaseModel):
    player_id: int


class ArmyProposalRequest(BaseModel):
    amount: int = Field(gt=0, le=1000000)
    purpose: str = Field(min_length=3, max_length=150)


class ArmySpendRequest(BaseModel):
    amount: int = Field(gt=0, le=1000000)
    purpose: str = Field(min_length=3, max_length=150)


class ArmyDistributeRequest(BaseModel):
    player_id: int
    amount: int = Field(gt=0, le=1000000)


class ArmyChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=ARMY_CHAT_LIMIT)


class ArmyUpgradeRequest(BaseModel):
    upgrade: str


class ArmyMerchantBuyRequest(BaseModel):
    transformer: str
    payment: str = "treasury"


class ArmyRaidRequest(BaseModel):
    level: int = Field(ge=1, le=15)
    team: list[str] = Field(min_length=1, max_length=8)


class ArmyRaidActionRequest(BaseModel):
    action: str
    bot_index: int | None = None
    lane: int | None = None


@app.post("/api/v1/armies/create")
def create_army(data: ArmyCreateRequest, player=Depends(current_player)):

    name = data.name.strip()

    if not name or not name.replace(" ", "").replace("_", "").isalnum():
        raise HTTPException(
            400,
            "Army names can only contain letters, numbers, spaces and underscores."
        )

    with db() as con:

        if army_member(con, player["id"]):
            raise HTTPException(400, "You are already in an army.")

        player_row = con.execute("""
            SELECT army_leave_until
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        if player_row["army_leave_until"] > time.time():
            remaining = int(player_row["army_leave_until"] - time.time())
            raise HTTPException(
                400,
                f"You must wait {remaining} seconds before joining or creating another army."
            )

        try:
            army = con.execute("""
                INSERT INTO armies (name, creator_id)
                VALUES (%s, %s)
                RETURNING id
            """, (name, player["id"])).fetchone()
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "An army with that name already exists.")

        con.execute("""
            INSERT INTO army_members (army_id, player_id, role)
            VALUES (%s, %s, 'Leader')
        """, (army["id"], player["id"]))

        stock = make_merchant_stock("Bronze")

        con.execute("""
            UPDATE armies
            SET merchant_stock = %s,
                merchant_refreshed = %s
            WHERE id = %s
        """, (Jsonb(stock), time.time(), army["id"]))

        v2_rank_progress(con, player["id"], "Bronze")

    return {
        "message": "Army created. You are its Leader.",
        "army_id": army["id"]
    }


@app.get("/api/v1/armies/search")
def search_armies(player=Depends(current_player)):

    with db() as con:
        rows = con.execute("""
            SELECT
                a.id,
                a.name,
                a.rank,
                a.capacity,
                COUNT(m.player_id) AS member_count
            FROM armies a
            LEFT JOIN army_members m ON m.army_id = a.id
            GROUP BY a.id
            ORDER BY a.name
            LIMIT 100
        """).fetchall()

    return {"armies": rows}


@app.post("/api/v1/armies/join")
def join_army(data: ArmyJoinRequest, player=Depends(current_player)):

    with db() as con:

        if army_member(con, player["id"]):
            raise HTTPException(400, "You are already in an army.")

        player_row = con.execute("""
            SELECT army_leave_until
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        if player_row["army_leave_until"] > time.time():
            remaining = int(player_row["army_leave_until"] - time.time())
            raise HTTPException(
                400,
                f"You must wait {remaining} seconds before joining another army."
            )

        army = con.execute("""
            SELECT id, capacity, rank
            FROM armies
            WHERE id = %s
            FOR UPDATE
        """, (data.army_id,)).fetchone()

        if not army:
            raise HTTPException(404, "Army not found.")

        count = army_member_count(con, army["id"])

        if count >= army["capacity"]:
            raise HTTPException(400, "This army is full.")

        con.execute("""
            INSERT INTO army_members (army_id, player_id, role)
            VALUES (%s, %s, 'Soldier')
        """, (army["id"], player["id"]))

        v2_rank_progress(con, player["id"], army["rank"])

    return {"message": "You joined the army."}


# ============================================================
# LEAVE, DISBAND AND MEMBER MANAGEMENT
# ============================================================

@app.post("/api/v1/armies/leave")
def leave_army(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"], lock=True)

        v2_rank_progress(con, player["id"], member["rank"])
        if member["role"] == "Leader":
            # Leaving as Leader disbands the entire army.
            con.execute("""
                UPDATE players
                SET army_leave_until = %s
                WHERE id IN (
                    SELECT player_id
                    FROM army_members
                    WHERE army_id = %s
                )
            """, (time.time() + ARMY_LEAVE_COOLDOWN, member["army_id"]))

            v2_before_disband(con, member["army_id"])
            con.execute("""
                DELETE FROM armies WHERE id = %s
            """, (member["army_id"],))

            return {
                "message": "You left as Leader. The army was disbanded and all army data was deleted."
            }

        con.execute("""
            DELETE FROM army_members
            WHERE army_id = %s AND player_id = %s
        """, (member["army_id"], player["id"]))

        con.execute("""
            UPDATE players
            SET army_leave_until = %s
            WHERE id = %s
        """, (time.time() + ARMY_LEAVE_COOLDOWN, player["id"]))

    return {
        "message": f"You left the army. You must wait {ARMY_LEAVE_COOLDOWN} seconds before joining or creating another."
    }


@app.post("/api/v1/armies/disband")
def disband_army(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        require_army_leader(member)

        con.execute("""
            UPDATE players
            SET army_leave_until = %s
            WHERE id IN (
                SELECT player_id
                FROM army_members
                WHERE army_id = %s
            )
        """, (time.time() + ARMY_LEAVE_COOLDOWN, member["army_id"]))

        v2_before_disband(con, member["army_id"])
        con.execute("""
            DELETE FROM armies WHERE id = %s
        """, (member["army_id"],))

    return {"message": "Army disbanded. Its treasury, upgrades, chat and history were deleted."}


@app.post("/api/v1/armies/role")
def change_army_role(
    data: ArmyRoleRequest,
    player=Depends(current_player)
):

    if data.role not in ("Commander", "Officer", "Soldier"):
        raise HTTPException(400, "Invalid army role.")

    with db() as con:

        leader = require_army(con, player["id"], lock=True)
        require_army_leader(leader)

        target = con.execute("""
            SELECT player_id, role
            FROM army_members
            WHERE army_id = %s AND player_id = %s
            FOR UPDATE
        """, (leader["army_id"], data.player_id)).fetchone()

        if not target:
            raise HTTPException(404, "That player is not in your army.")

        if target["role"] == "Leader":
            raise HTTPException(400, "Leadership cannot be transferred or changed.")

        if data.role == "Commander":
            commanders = con.execute("""
                SELECT COUNT(*) AS amount
                FROM army_members
                WHERE army_id = %s AND role = 'Commander'
            """, (leader["army_id"],)).fetchone()["amount"]

            if target["role"] != "Commander" and commanders >= 2:
                raise HTTPException(400, "An army can only have 2 Commanders.")

        if data.role == "Officer":
            officers = con.execute("""
                SELECT COUNT(*) AS amount
                FROM army_members
                WHERE army_id = %s AND role = 'Officer'
            """, (leader["army_id"],)).fetchone()["amount"]

            if target["role"] != "Officer" and officers >= 5:
                raise HTTPException(400, "An army can only have 5 Officers.")

        con.execute("""
            UPDATE army_members
            SET role = %s
            WHERE army_id = %s AND player_id = %s
        """, (data.role, leader["army_id"], data.player_id))

    return {"message": "Army role updated."}


@app.post("/api/v1/armies/kick")
def kick_army_member(
    data: ArmyKickRequest,
    player=Depends(current_player)
):

    with db() as con:

        leader = require_army(con, player["id"], lock=True)
        require_army_leader(leader)

        if data.player_id == player["id"]:
            raise HTTPException(400, "Use Leave Army or Disband Army instead.")

        target = con.execute("""
            SELECT role
            FROM army_members
            WHERE army_id = %s AND player_id = %s
            FOR UPDATE
        """, (leader["army_id"], data.player_id)).fetchone()

        if not target:
            raise HTTPException(404, "That player is not in your army.")

        v2_rank_progress(con, data.player_id, leader["rank"])
        con.execute("""
            DELETE FROM army_members
            WHERE army_id = %s AND player_id = %s
        """, (leader["army_id"], data.player_id))

        con.execute("""
            UPDATE players
            SET army_leave_until = %s
            WHERE id = %s
        """, (time.time() + ARMY_LEAVE_COOLDOWN, data.player_id))

    return {"message": "Player removed from the army."}

# ============================================================
# ARMY TREASURY AND SPENDING
# ============================================================

@app.post("/api/v1/armies/proposals")
def create_army_proposal(
    data: ArmyProposalRequest,
    player=Depends(current_player)
):

    with db() as con:

        member = require_army(con, player["id"], lock=True)

        if member["role"] != "Officer":
            raise HTTPException(
                403,
                "Only Officers can propose treasury spending."
            )

        if data.amount > member["treasury"]:
            raise HTTPException(
                400,
                "The proposal amount is greater than the army treasury."
            )

        proposal = con.execute("""
            INSERT INTO army_proposals (
                army_id, proposed_by, amount, purpose
            )
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """, (
            member["army_id"],
            player["id"],
            data.amount,
            data.purpose.strip()
        )).fetchone()

    return {
        "message": "Spending proposal submitted.",
        "proposal_id": proposal["id"]
    }


@app.post("/api/v1/armies/proposals/{proposal_id}/approve")
def approve_army_proposal(
    proposal_id: int,
    player=Depends(current_player)
):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        require_army_spender(member)

        proposal = con.execute("""
            SELECT id, amount, status, proposed_by
            FROM army_proposals
            WHERE id = %s AND army_id = %s
            FOR UPDATE
        """, (proposal_id, member["army_id"])).fetchone()

        if not proposal:
            raise HTTPException(404, "Proposal not found.")

        if proposal["status"] != "Pending":
            raise HTTPException(400, "This proposal has already been handled.")

        if proposal["proposed_by"] == player["id"]:
            raise HTTPException(403, "You cannot approve your own proposal.")

        if member["treasury"] < proposal["amount"]:
            raise HTTPException(400, "The army treasury no longer has enough tokens.")

        con.execute("""
            UPDATE armies
            SET treasury = treasury - %s
            WHERE id = %s
        """, (proposal["amount"], member["army_id"]))

        con.execute("""
            UPDATE army_proposals
            SET status = 'Approved', approved_by = %s
            WHERE id = %s
        """, (player["id"], proposal_id))

    return {"message": "Proposal approved and tokens spent."}


@app.post("/api/v1/armies/proposals/{proposal_id}/reject")
def reject_army_proposal(
    proposal_id: int,
    player=Depends(current_player)
):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        require_army_spender(member)

        proposal = con.execute("""
            SELECT id, status
            FROM army_proposals
            WHERE id = %s AND army_id = %s
            FOR UPDATE
        """, (proposal_id, member["army_id"])).fetchone()

        if not proposal:
            raise HTTPException(404, "Proposal not found.")

        if proposal["status"] != "Pending":
            raise HTTPException(400, "This proposal has already been handled.")

        con.execute("""
            UPDATE army_proposals
            SET status = 'Rejected', approved_by = %s
            WHERE id = %s
        """, (player["id"], proposal_id))

    return {"message": "Proposal rejected."}


@app.post("/api/v1/armies/spend")
def spend_army_tokens(
    data: ArmySpendRequest,
    player=Depends(current_player)
):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        require_army_spender(member)

        if data.amount > member["treasury"]:
            raise HTTPException(400, "Not enough tokens in the army treasury.")

        con.execute("""
            UPDATE armies
            SET treasury = treasury - %s
            WHERE id = %s
        """, (data.amount, member["army_id"]))

        con.execute("""
            INSERT INTO army_proposals (
                army_id, proposed_by, amount, purpose,
                status, approved_by
            )
            VALUES (%s, %s, %s, %s, 'Approved', %s)
        """, (
            member["army_id"],
            player["id"],
            data.amount,
            data.purpose.strip(),
            player["id"]
        ))

    return {"message": "Army Tokens spent."}


@app.post("/api/v1/armies/distribute")
def distribute_army_tokens(
    data: ArmyDistributeRequest,
    player=Depends(current_player)
):

    with db() as con:

        leader = require_army(con, player["id"], lock=True)
        require_army_leader(leader)

        target = con.execute("""
            SELECT player_id
            FROM army_members
            WHERE army_id = %s AND player_id = %s
        """, (leader["army_id"], data.player_id)).fetchone()

        if not target:
            raise HTTPException(404, "That player is not in your army.")

        if data.amount > leader["treasury"]:
            raise HTTPException(400, "Not enough tokens in the army treasury.")

        con.execute("""
            UPDATE armies
            SET treasury = treasury - %s
            WHERE id = %s
        """, (data.amount, leader["army_id"]))

        con.execute("""
            UPDATE players
            SET army_tokens = army_tokens + %s
            WHERE id = %s
        """, (data.amount, data.player_id))

    return {"message": "Army Tokens distributed to the member."}


# ============================================================
# ARMY UPGRADES
# ============================================================

@app.post("/api/v1/armies/upgrade")
def upgrade_army(
    data: ArmyUpgradeRequest,
    player=Depends(current_player)
):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        require_army_spender(member)

        army_id = member["army_id"]
        upgrade = data.upgrade.strip().lower()
        treasury = member["treasury"]

        if upgrade == "capacity":

            count = army_member_count(con, army_id)

            if count < member["capacity"]:
                raise HTTPException(
                    400,
                    "Your army must be full before buying more member slots."
                )

            if member["capacity"] >= ARMY_MAX_CAPACITY:
                raise HTTPException(400, "Your army has reached maximum capacity.")

            new_capacity = min(
                member["capacity"] + 5,
                ARMY_MAX_CAPACITY
            )

            cost = ARMY_CAPACITY_COSTS[new_capacity]

            if treasury < cost:
                raise HTTPException(400, f"This upgrade costs {cost} Army Tokens.")

            con.execute("""
                UPDATE armies
                SET capacity = %s, treasury = treasury - %s
                WHERE id = %s
            """, (new_capacity, cost, army_id))

            return {
                "message": f"Army capacity increased to {new_capacity}.",
                "cost": cost
            }

        elif upgrade == "raid_slots":

            if member["raid_slots"] >= 8:
                raise HTTPException(400, "Your army has reached the raid slot limit.")

            new_slots = member["raid_slots"] + 1
            cost = ARMY_RAID_SLOT_COSTS[new_slots]

            if treasury < cost:
                raise HTTPException(400, f"This upgrade costs {cost} Army Tokens.")

            con.execute("""
                UPDATE armies
                SET raid_slots = %s, treasury = treasury - %s
                WHERE id = %s
            """, (new_slots, cost, army_id))

            return {
                "message": f"Raid team slots increased to {new_slots}.",
                "cost": cost
            }

        elif upgrade == "generator":

            if member["generator_level"] >= ARMY_GENERATOR_MAX_LEVEL:
                raise HTTPException(400, "The Energon Generator is already at maximum level.")

            new_level = member["generator_level"] + 1
            cost = new_level * 1000

            if treasury < cost:
                raise HTTPException(400, f"This upgrade costs {cost} Army Tokens.")

            con.execute("""
                UPDATE armies
                SET generator_level = %s, treasury = treasury - %s
                WHERE id = %s
            """, (new_level, cost, army_id))

            bonus = new_level * ARMY_GENERATOR_BONUS_PER_LEVEL

            return {
                "message": f"Generator upgraded to level {new_level}. Each member gets {bonus} extra Energon per hourly claim.",
                "cost": cost,
                "generator_level": new_level,
                "bonus": bonus
            }

        elif upgrade == "rank":

            if member["rank"] not in ARMY_RANKS:
                raise HTTPException(400, "Invalid army rank.")

            current_index = ARMY_RANKS.index(member["rank"])

            if current_index >= len(ARMY_RANKS) - 1:
                raise HTTPException(400, "Your army has reached the highest available rank.")

            cost = ARMY_RANK_COSTS[member["rank"]]
            new_rank = ARMY_RANKS[current_index + 1]

            if treasury < cost:
                raise HTTPException(400, f"This rank upgrade costs {cost} Army Tokens.")

            con.execute("""
                UPDATE armies
                SET rank = %s,
                    treasury = treasury - %s
                WHERE id = %s
            """, (new_rank, cost, army_id))

            for row in con.execute('SELECT player_id FROM army_members WHERE army_id=%s ORDER BY player_id', (army_id,)).fetchall():
                v2_rank_progress(con, row['player_id'], new_rank)

            # Rank upgrades refresh the army's Merchant stock.
            stock = make_merchant_stock(new_rank)

            con.execute("""
                UPDATE armies
                SET merchant_stock = %s,
                    merchant_refreshed = %s
                WHERE id = %s
            """, (Jsonb(stock), time.time(), army_id))

            return {
                "message": f"Your army is now {new_rank} rank.",
                "cost": cost,
                "rank": new_rank
            }

        else:
            raise HTTPException(
                400,
                "Choose capacity, raid_slots, generator or rank."
            )


# ============================================================
# ENERGON GENERATOR CLAIM
# ============================================================

@app.post("/api/v1/armies/generator-claim")
def claim_generator_bonus(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"], lock=True)

        if member["generator_level"] <= 0:
            raise HTTPException(400, "Your army does not have an Energon Generator.")

        row = con.execute("""
            SELECT last_hourly, last_generator_claim
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        # The bonus is available only after the player has claimed
        # their normal hourly reward.
        if row["last_hourly"] <= row["last_generator_claim"]:
            raise HTTPException(
                400,
                "Claim your normal hourly Energon reward before claiming this bonus."
            )

        bonus = (
            member["generator_level"]
            * ARMY_GENERATOR_BONUS_PER_LEVEL
        )

        con.execute("""
            UPDATE players
            SET energon = energon + %s,
                last_generator_claim = last_hourly
            WHERE id = %s
        """, (bonus, player["id"]))

        balance = con.execute("""
            SELECT energon
            FROM players
            WHERE id = %s
        """, (player["id"],)).fetchone()["energon"]

    return {
        "message": f"You received {bonus} bonus Energon from your army generator.",
        "bonus": bonus,
        "energon": balance
    }


# ============================================================
# ARMY CHAT
# ============================================================

@app.get("/api/v1/armies/chat")
def get_army_chat(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"])

        rows = con.execute("""
            SELECT username, message, created_at
            FROM army_chat
            WHERE army_id = %s
            ORDER BY id DESC
            LIMIT 50
        """, (member["army_id"],)).fetchall()

    rows.reverse()

    return {"messages": rows}


@app.post("/api/v1/armies/chat")
def send_army_chat(
    data: ArmyChatRequest,
    player=Depends(current_player)
):

    message_text = data.message.strip()

    if not message_text:
        raise HTTPException(400, "Message cannot be empty.")

    with db() as con:

        member = require_army(con, player["id"])

        con.execute("""
            INSERT INTO army_chat (
                army_id, player_id, username, message
            )
            VALUES (%s, %s, %s, %s)
        """, (
            member["army_id"],
            player["id"],
            player["username"],
            message_text
        ))

    return {"message": "Message sent."}


# ============================================================
# ARMY MERCHANT
# ============================================================

@app.get("/api/v1/armies/merchant")
def get_army_merchant(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        stock = refresh_army_merchant(con, member)

        treasury = con.execute("""
            SELECT treasury
            FROM armies
            WHERE id = %s
        """, (member["army_id"],)).fetchone()["treasury"]

    return {
        "stock": stock,
        "treasury": treasury,
        "rank": member["rank"],
        "refresh_seconds": max(
            0,
            int(
                ARMY_MERCHANT_REFRESH
                - (time.time() - member["merchant_refreshed"])
            )
        )
    }


@app.post("/api/v1/armies/merchant/buy")
def buy_army_merchant_item(
    data: ArmyMerchantBuyRequest,
    player=Depends(current_player)
):

    if data.payment not in ("personal", "treasury"):
        raise HTTPException(400, "Choose personal or treasury payment.")

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        if data.payment == "treasury":
            require_army_spender(member)
        stock = refresh_army_merchant(con, member)

        item = next(
            (
                x for x in stock
                if x["transformer"] == data.transformer
            ),
            None
        )

        if not item:
            raise HTTPException(
                404,
                "That Transformer is no longer in the Merchant stock."
            )

        army = con.execute("""
            SELECT treasury, rank
            FROM armies
            WHERE id = %s
            FOR UPDATE
        """, (member["army_id"],)).fetchone()

        if data.payment == "personal":
            # Deduct only the buyer's personal Army Tokens, not Energon
            # or the shared treasury. Conditional update is atomic.
            balance = con.execute("""
                UPDATE players
                SET army_tokens = army_tokens - %s
                WHERE id = %s AND army_tokens >= %s
                RETURNING army_tokens
            """, (item["cost"], player["id"], item["cost"])).fetchone()

            if not balance:
                raise HTTPException(
                    400,
                    f"You need {item['cost']} personal Army Tokens."
                )
        else:
            if army["treasury"] < item["cost"]:
                raise HTTPException(
                    400,
                    f"The army treasury needs {item['cost']} Army Tokens."
                )

            con.execute("""
                UPDATE armies
                SET treasury = treasury - %s
                WHERE id = %s
            """, (item["cost"], member["army_id"]))

        add_bot(con, player["id"], item["transformer"])

        # Keep exactly three items available after every purchase.
        new_stock = replace_merchant_item(
            con,
            member["army_id"],
            army["rank"],
            item["transformer"],
            stock
        )

    return {
        "message": f"{item['transformer']} purchased using {data.payment} Army Tokens.",
        "transformer": item["transformer"],
        "rarity": item["rarity"],
        "cost": item["cost"],
        "stock": new_stock
    }


# ============================================================
# INDIVIDUAL ARMY RAIDS
# ============================================================

# Real-time raid simulation. All combat and rewards are server-authoritative.
class CoreExchange(BaseModel):
    reward: str
    version: int = Field(ge=0, le=9223372036854775807, strict=True)


@app.post("/api/v1/armies/cores/exchange")
def exchange_cores(data: CoreExchange, player=Depends(current_player)):
    if data.reward not in ("tokens", "energon"):
        raise HTTPException(400, "Choose personal Army Tokens or Energon.")
    # A stale or replayed click cannot consume a second set, even with 6+ cores.
    with db() as con:
        result = con.execute("""
            UPDATE players SET matrix_cores=matrix_cores-3, core_version=core_version+1,
                army_tokens=army_tokens+%s, energon=energon+%s
            WHERE id=%s AND matrix_cores>=3 AND core_version=%s
            RETURNING matrix_cores, core_version, army_tokens, energon
        """, (2500 if data.reward=="tokens" else 0, 2500 if data.reward=="energon" else 0,
              player["id"],data.version)).fetchone()
        if not result:
            raise HTTPException(409,"Three cores required or balance changed. Refresh your Army.")
        return result


RAID_LANES = (70, 210, 350, 490, 630)


RAID_STRENGTH = {tier: 1.5 ** i for i, tier in enumerate(
    ("Common", "Rare", "Epic", "Legendary", "Mythic", "Godly"))}
RAID_BASE_DPS = 64


def raid_guards(level):
    count = min(5, 1 + (level-1)//2)
    pool = ("Spyglass","Spectro","Skywarp","Thundercracker","Viewfinder")
    elite = ("Shockwave","Soundwave","Blitzwing","Galvatron","Jazz")
    guards = []
    for i,lane in enumerate((2,0,4,1,3)[:count]):
        name = (elite if i < max(0, level-10) else pool)[(level+i)%5]
        strength,speed,intel,armour,power = PROFILE_STATS[name]
        hp = 30 + level*13 + armour//2 + max(0,level-10)*22
        guards.append(dict(id=f"guard-{lane}",kind="guard",name=name,rarity=rarity_of(name),
            hp=hp,max_hp=hp,lane=lane,x=208,y=RAID_LANES[lane],speed=15+speed/5,
            damage=3+power/16+level*1.65+max(0,level-10)*2,range=66+intel/5))
    return guards
RAID_DURATION = 90
RAID_TICK = 0.2


def new_raid_battle(level, team):
    bots = []
    for i, name in enumerate(team):
        strength, speed, intelligence, durability, firepower = PROFILE_STATS[name]
        health = 100 + durability * 3
        bots.append({
            "id": i, "name": name, "hp": health, "max_hp": health,
            "speed": 28 + speed * 0.30,
            "damage": RAID_BASE_DPS * RAID_STRENGTH[rarity_of(name)],
            "range": 38 + intelligence * 0.35,
            "ability_power": 50 + intelligence * 1.25,
            "ability_used": False, "deployed": False, "lane": None,
            "x": 40, "y": 210
        })
    buildings = []
    for lane, y in enumerate(RAID_LANES):
        # Each lane offers a different balance of armour and firepower.
        wall_health = 75 + level * (23 + 3 * lane)
        turret_health = 95 + level * (39 - 4 * lane)
        buildings.extend([
            {"id": f"wall-{lane}", "kind": "wall", "lane": lane,
             "x": 265, "y": y, "hp": wall_health, "max_hp": wall_health},
            {"id": f"turret-{lane}", "kind": "turret", "lane": lane,
             "x": 440, "y": y, "hp": turret_health, "max_hp": turret_health,
             "damage": 6 + level * (2.5 + 0.4 * lane), "range": 165 + level * 2}
        ])
    buildings.extend(raid_guards(level))
    hq_health = 170 + level * 65 + max(0,level-10)*80
    buildings.append({"id": "hq", "kind": "hq", "lane": None,
                      "x": 630, "y": 350, "hp": hq_health, "max_hp": hq_health})
    return {"lanes": list(RAID_LANES), "level": level, "team": team, "bots": bots, "buildings": buildings,
            "elapsed": 0.0, "last_tick": time.time(), "status": "running",
            "recorded": False, "reward": 0, "message": "Deploy your team to a lane."}


def raid_distance(a, b):
    return ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5


def raid_target(state, bot):
    # A bot must clear its own lane before reaching the headquarters.
    targets = [b for b in state["buildings"]
               if b["hp"] > 0 and b["lane"] == bot["lane"]]
    if targets:
        return min(targets, key=lambda b: b["x"])
    return next((b for b in state["buildings"] if b["kind"] == "hq" and b["hp"] > 0), None)


def raid_aim(bot, target, state):
    if "lanes" in state and target["kind"]=="hq":
        return dict(target,y=bot["y"])
    return target


def raid_check_end(state):
    hq = next(b for b in state["buildings"] if b["kind"] == "hq")
    if hq["hp"] <= 0:
        state["status"] = "victory"
        state["message"] = "Headquarters destroyed!"
    elif state["elapsed"] >= RAID_DURATION:
        state["status"] = "defeat"
        state["message"] = "Time ran out."
    elif all(b["deployed"] and b["hp"] <= 0 for b in state["bots"]):
        state["status"] = "defeat"
        state["message"] = "All deployed Transformers were defeated."


def advance_raid_battle(state, now):
    if state["status"] != "running":
        return
    # Fixed short steps prevent client timing from altering combat damage.
    while (now - state["last_tick"] >= RAID_TICK - 0.000001
           and state["status"] == "running"):
        dt = min(RAID_TICK, RAID_DURATION - state["elapsed"])
        state["elapsed"] = min(RAID_DURATION, state["elapsed"] + dt)
        state["last_tick"] += RAID_TICK
        for bot in state["bots"]:
            if not bot["deployed"] or bot["hp"] <= 0:
                continue
            target = raid_target(state, bot)
            if not target:
                continue
            aim = raid_aim(bot,target,state)
            distance = raid_distance(bot, aim)
            if distance > bot["range"] + 0.000001:
                step = min(bot["speed"] * dt, distance - bot["range"])
                bot["x"] += (target["x"] - bot["x"]) / distance * step
                bot["y"] += (aim["y"] - bot["y"]) / distance * step
            else:
                target["hp"] = max(0, target["hp"] - bot["damage"] * dt)
        for building in state["buildings"]:
            if building["kind"]=="hq" and state["level"]>10 and building["hp"]>0:
                for unit in state["bots"]:
                    if unit["deployed"] and unit["hp"]>0 and unit["x"]>=490:
                        unit["hp"]=max(0,unit["hp"]-(10+5*(state["level"]-10))*dt)
            if building["kind"] not in ("turret","guard") or building["hp"] <= 0:
                continue
            targets = [b for b in state["bots"] if b["deployed"] and b["hp"] > 0
                       and ("lanes" not in state or building["lane"] == b["lane"])]
            if targets:
                target = min(targets, key=lambda b: raid_distance(building, b))
                gap = raid_distance(building,target) - building["range"]
                if gap <= 0.000001:
                    target["hp"] = max(0, target["hp"] - building["damage"] * dt)
                elif building["kind"]=="guard":
                    building["x"] -= min(gap,building["speed"]*dt)
        raid_check_end(state)


def raid_battle_action(state, action, bot_index=None, lane=None):
    if state["status"] != "running" or action == "tick":
        return
    if action == "retreat":
        state["status"] = "defeat"
        state["message"] = "Your team retreated."
        return
    if bot_index is None or not 0 <= bot_index < len(state["bots"]):
        raise HTTPException(400, "Choose a valid Transformer.")
    bot = state["bots"][bot_index]
    if action == "deploy":
        lanes = state.get("lanes", RAID_LANES[:3])
        if bot["deployed"] or lane is None or not 0 <= lane < len(lanes):
            raise HTTPException(400, "Choose an undeployed Transformer and a valid lane.")
        bot.update(deployed=True, lane=lane, x=40, y=lanes[lane])
        state["message"] = f"{bot['name']} deployed."
    elif action == "ability":
        if not bot["deployed"] or bot["hp"] <= 0 or bot["ability_used"]:
            raise HTTPException(400, "That ability is not available.")
        target = raid_target(state, bot)
        if not target or raid_distance(bot, raid_aim(bot,target,state)) > bot["range"] + 40:
            raise HTTPException(400, "Move closer to a target before using the ability.")
        target["hp"] = max(0, target["hp"] - bot["ability_power"])
        bot["hp"] = min(bot["max_hp"], bot["hp"] + bot["max_hp"] * 0.20)
        bot["ability_used"] = True
        state["message"] = f"{bot['name']} used Overcharge."
        raid_check_end(state)


def persist_raid_battle(con, row, state, player_id, army_id):
    # Row locks and this recorded flag ensure each battle can pay out only once.
    if state["status"] != "running" and not state["recorded"]:
        won = state["status"] == "victory"
        reward = ARMY_RAID_REWARDS[state["level"]] if won else 0
        personal = reward // 2
        treasury = reward - personal
        state["core_drop"] = int(won and 11 <= state["level"] <= 15 and secrets.randbelow(100) < 5)
        if won:
            con.execute("""UPDATE players SET army_tokens=army_tokens+%s,
                        matrix_cores=matrix_cores+%s, core_version=core_version+%s WHERE id=%s""",
                        (personal,state["core_drop"],state["core_drop"],player_id))
            con.execute("UPDATE armies SET treasury = treasury + %s WHERE id = %s",
                        (treasury, army_id))
        if won:
            v2_record_raid_win(con, player_id, state["level"])
            v2_activity(con, player_id, {"raid_wins": 1, "raid_advanced": int(state["level"] >= 6)})
        con.execute("""
            INSERT INTO army_raid_history (army_id, player_id, raid_level, team, chance, won, reward)
            VALUES (%s, %s, %s, %s, 0, %s, %s)
        """, (army_id, player_id, state["level"], Jsonb(state["team"]), won, reward))
        state.update(recorded=True, reward=reward, personal_reward=personal,
                     treasury_reward=treasury)
    con.execute("UPDATE army_raid_battles SET state = %s WHERE player_id = %s AND battle_id = %s",
                (Jsonb(state), player_id, row["battle_id"]))
    balances = con.execute("""
        SELECT p.army_tokens,p.matrix_cores,p.core_version, a.treasury FROM players p CROSS JOIN armies a
        WHERE p.id = %s AND a.id = %s
    """, (player_id, army_id)).fetchone()
    return {"battle_id": row["battle_id"], "state": state,
            "remaining": max(0, RAID_DURATION - state["elapsed"]),
            "matrix_cores": balances["matrix_cores"], "core_version": balances["core_version"],
            "personal_balance": balances["army_tokens"], "army_treasury": balances["treasury"]}


def locked_raid_battle(con, player_id, army_id):
    return con.execute("""
        SELECT battle_id, state FROM army_raid_battles
        WHERE player_id = %s AND army_id = %s FOR UPDATE
    """, (player_id, army_id)).fetchone()


@app.post("/api/v1/armies/raid")
def attempt_army_raid(data: ArmyRaidRequest, player=Depends(current_player)):
    with db() as con:
        member = require_army(con, player["id"], lock=True)
        army_id = member["army_id"]
        existing = locked_raid_battle(con, player["id"], army_id)
        if existing and existing["state"]["status"] == "running":
            state = existing["state"]
            advance_raid_battle(state, time.time())
            return persist_raid_battle(con, existing, state, player["id"], army_id)

        if len(data.team) > member["raid_slots"]:
            raise HTTPException(400, f"Your army currently allows {member['raid_slots']} raid team slot(s).")
        selected_counts = {}
        for name in data.team:
            if name not in PROFILE_STATS or not rarity_of(name):
                raise HTTPException(400, f"Unknown Transformer: {name}")
            selected_counts[name] = selected_counts.get(name, 0) + 1
        for name, quantity in sorted(selected_counts.items()):
            owned = con.execute("""
                SELECT quantity FROM collection
                WHERE player_id = %s AND transformer = %s FOR UPDATE
            """, (player["id"], name)).fetchone()
            if not owned or owned["quantity"] < quantity:
                raise HTTPException(400, f"You do not own enough copies of {name}.")
        state = new_raid_battle(data.level, data.team)
        battle_id = secrets.token_hex(16)
        con.execute("""
            INSERT INTO army_raid_battles (player_id, army_id, battle_id, state)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (player_id) DO UPDATE SET army_id = EXCLUDED.army_id,
                battle_id = EXCLUDED.battle_id, state = EXCLUDED.state
        """, (player["id"], army_id, battle_id, Jsonb(state)))
        return persist_raid_battle(con, {"battle_id": battle_id}, state, player["id"], army_id)


@app.get("/api/v1/armies/raid/active")
def active_army_raid(player=Depends(current_player)):
    with db() as con:
        member = require_army(con, player["id"], lock=True)
        row = locked_raid_battle(con, player["id"], member["army_id"])
        if not row:
            return {"battle_id": None}
        state = row["state"]
        advance_raid_battle(state, time.time())
        return persist_raid_battle(con, row, state, player["id"], member["army_id"])


@app.post("/api/v1/armies/raid/{battle_id}/action")
def act_army_raid(battle_id: str, data: ArmyRaidActionRequest, player=Depends(current_player)):
    if data.action not in ("tick", "deploy", "ability", "retreat"):
        raise HTTPException(400, "Unknown battle action.")
    with db() as con:
        member = require_army(con, player["id"], lock=True)
        row = locked_raid_battle(con, player["id"], member["army_id"])
        if not row or row["battle_id"] != battle_id:
            raise HTTPException(404, "Battle not found.")
        state = row["state"]
        advance_raid_battle(state, time.time())
        raid_battle_action(state, data.action, data.bot_index, data.lane)
        return persist_raid_battle(con, row, state, player["id"], member["army_id"])


@app.get("/api/v1/armies/raids/history")
def army_raid_history(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"])

        rows = con.execute("""
            SELECT
                p.username,
                h.raid_level,
                h.team,
                h.chance,
                h.won,
                h.reward,
                h.created_at
            FROM army_raid_history h
            JOIN players p ON p.id = h.player_id
            WHERE h.army_id = %s
            ORDER BY h.id DESC
            LIMIT 50
        """, (member["army_id"],)).fetchall()

    return {"history": rows}

# ============================================================
# ARMY INTERFACE — UPDATE 1.7
# ============================================================

ARMY_CSS = r"""
.raid-battle { margin-top: 15px; padding: 12px; background: #0d1a24; border: 1px solid #405e70; border-radius: 10px; }
.raid-header { display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; margin-bottom:10px; color:#bbe6ed; }
#army-raid-canvas { display:block; width:100%; height:auto; border-radius:7px; border:1px solid #507082; touch-action:manipulation; }
#raid-battle-end { margin-top:12px; }

#page-armies {
    color: #e8edf5;
    padding: 16px;
}
.army-wrap {
    max-width: 1100px;
    margin: 0 auto;
}
.army-header {
    background: linear-gradient(135deg, #172b48, #101722);
    border: 1px solid #345477;
    border-radius: 14px;
    padding: 20px;
    margin-bottom: 16px;
}
.army-header h2 {
    margin: 0 0 7px;
    color: #fff;
    font-size: 25px;
}
.army-muted {
    color: #9eacbd;
    font-size: 13px;
}
.army-card {
    background: #171f2b;
    border: 1px solid #303d4e;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 14px;
}
.army-card h3 {
    margin: 0 0 12px;
    color: #d9e9ff;
}
.army-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 12px;
}
.army-stat {
    background: #101722;
    border: 1px solid #303d4e;
    border-radius: 9px;
    padding: 13px;
}
.army-stat strong {
    display: block;
    color: #fff;
    font-size: 21px;
    margin-top: 5px;
}
.army-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
}
.army-btn {
    border: 1px solid #456486;
    background: #243c59;
    color: #fff;
    border-radius: 7px;
    padding: 9px 13px;
    cursor: pointer;
    font-weight: 600;
}
.army-btn:hover {
    background: #315477;
}
.army-btn.primary {
    background: #1762a4;
    border-color: #398bd0;
}
.army-btn.danger {
    background: #702d35;
    border-color: #a94a55;
}
.army-btn:disabled {
    opacity: .45;
    cursor: not-allowed;
}
.army-input, .army-select {
    width: 100%;
    box-sizing: border-box;
    padding: 10px;
    margin: 5px 0 10px;
    border: 1px solid #40536b;
    border-radius: 7px;
    background: #0e1621;
    color: #fff;
}
.army-label {
    display: block;
    color: #b9c8d9;
    font-size: 13px;
    margin-top: 8px;
}
.army-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    margin-bottom: 14px;
}
.army-tab {
    background: #202d3d;
    color: #cbd8e7;
    border: 1px solid #3b4c60;
    padding: 9px 12px;
    border-radius: 7px;
    cursor: pointer;
}
.army-tab.active {
    background: #1c5c91;
    color: #fff;
    border-color: #4b9bd5;
}
.army-panel {
    display: none;
}
.army-panel.active {
    display: block;
}
.army-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding: 10px 0;
    border-bottom: 1px solid #303d4e;
}
.army-row:last-child {
    border-bottom: 0;
}
.army-role {
    color: #83bfff;
    font-size: 12px;
    font-weight: bold;
    text-transform: uppercase;
}
.army-message {
    background: #101722;
    border: 1px solid #303d4e;
    border-radius: 8px;
    padding: 10px;
    margin: 7px 0;
    overflow-wrap: anywhere;
}
.army-notice {
    padding: 11px;
    border-radius: 8px;
    margin: 10px 0;
    background: #20364b;
    color: #d7eaff;
}
.army-error {
    background: #4b242b;
    color: #ffdce0;
}
.army-success {
    background: #1c4635;
    color: #d7ffe8;
}
.army-small {
    font-size: 12px;
    color: #9eacbd;
}
.army-empty {
    color: #9eacbd;
    padding: 15px 0;
    text-align: center;
}
.army-table {
    width: 100%;
    border-collapse: collapse;
}
.army-table th, .army-table td {
    text-align: left;
    padding: 9px;
    border-bottom: 1px solid #303d4e;
}
@media(max-width:600px) {
    #page-armies { padding: 8px; }
    .army-card { padding: 12px; }
    .army-header { padding: 15px; }
}
"""

ARMY_HTML = r"""
<section id="page-armies" class="panel">
  <div class="army-wrap">
    <div class="army-header">
      <h2>⚔️ Armies</h2>
      <div class="army-muted">Build your army. Upgrade your base. Fight raids together.</div>
      <div class="army-actions">
        <button class="army-btn" onclick="loadArmy()">↻ Refresh</button>
      </div>
    </div>

    <div id="army-notice" class="army-notice" style="display:none;"></div>
    <div id="army-content">
      <div class="army-card">
        Loading your Army information...
      </div>
    </div>
  </div>
</section>
"""

ARMY_JS = r"""
// ============================================================
// ARMY INTERFACE JAVASCRIPT
// ============================================================

let armyData = null;
let armyCurrentTab = "overview";
let armyRaidSelection = null;

function rememberArmyRaidSelection() {
    const level = document.getElementById("army-raid-level");
    const team = document.getElementById("army-raid-team");
    if (!level || !team || !armyData?.army) return;
    armyRaidSelection = {
        username: currentUsername,
        armyId: armyData.army.id,
        level: level.value,
        team: team.value
    };
}

function restoreArmyRaidSelection() {
    if (!armyRaidSelection ||
        armyRaidSelection.username !== currentUsername ||
        armyRaidSelection.armyId !== armyData?.army?.id) {
        armyRaidSelection = null;
        return;
    }
    const level = document.getElementById("army-raid-level");
    const team = document.getElementById("army-raid-team");
    if (level && team) {
        level.value = armyRaidSelection.level;
        team.value = armyRaidSelection.team;
    }
}

function armyNotice(message, error=false) {
    const el = document.getElementById("army-notice");
    if (!el) return;
    el.textContent = message;
    el.className = "army-notice" + (error ? " army-error" : " army-success");
    el.style.display = "block";
    window.setTimeout(() => {
        if (el) el.style.display = "none";
    }, 5000);
}

function armyEscape(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[ch]);
}

function armyNumber(value) {
    const n = Number(value);
    return Number.isFinite(n) ? n.toLocaleString() : "0";
}

function armyGet(obj, keys, fallback=null) {
    for (const key of keys) {
        if (obj && obj[key] !== undefined && obj[key] !== null) {
            return obj[key];
        }
    }
    return fallback;
}

// Uses the website's existing API helper so its existing login
// and authentication handling are reused.
async function armyRequest(path, method="GET", body=null) {
    if (typeof api !== "function") {
        throw new Error("The website API helper was not found.");
    }
    return await api(path.replace(/^\/api\/v1(?=\/)/, ""), method, body);
}

async function armyRun(path, method="GET", body=null) {
    try {
        const result = await armyRequest(path, method, body);
        armyNotice("Done.");
        await loadArmy();
        return result;
    } catch (err) {
        armyNotice(err.message || "The request failed.", true);
        throw err;
    }
}

async function loadArmy() {
    const content = document.getElementById("army-content");
    if (!content) return;

    content.innerHTML = '<div class="army-card">Loading Army information...</div>';

    try {
        armyData = await armyRequest("/api/v1/armies/me");
        if (!armyData) armyData = {};

        if (!armyData.in_army || !armyData.army) {
            renderArmyJoin();
        } else {
            renderArmyDashboard();
        }
    } catch (err) {
        content.innerHTML =
            '<div class="army-card army-error">' +
            armyEscape(err.message || "Could not load Army information.") +
            '</div><button class="army-btn" onclick="loadArmy()">Try again</button>';
    }
}

function renderArmyJoin() {
    v2BossStop();
    clearTimeout(armyBattleTimer);
    armyBattle = null;
    armyBattleSelected = null;
    armyBattleOwner = null;
    armyBattlePendingAction = null;
    armyRaidSelection = null;
    armyCurrentTab = "overview";
    const content = document.getElementById("army-content");
    content.innerHTML = `
      <div class="army-card">
        <h3>You are not in an army</h3>
        <p class="army-muted">Create your own army or search for an existing one.</p>
        ${armyData.leave_cooldown > 0 ? `<p class="army-notice">Joining cooldown: ${armyData.leave_cooldown} seconds remaining (refresh to update).</p>` : ""}
        <label class="army-label">Army name</label>
        <input class="army-input" id="army-create-name" maxlength="24"
               placeholder="Enter an army name">
        <button class="army-btn primary" onclick="armyCreate()">Create Army</button>
      </div>

      <div class="army-card">
        <h3>Find an Army</h3>
        <label class="army-label">Search by name</label>
        <input class="army-input" id="army-search-name"
               placeholder="Search armies">
        <button class="army-btn" onclick="armySearch()">Search</button>
        <div id="army-search-results"></div>
      </div>
    `;
}

async function armyCreate() {
    const name = document.getElementById("army-create-name").value.trim();
    if (!name) return armyNotice("Enter an Army name first.", true);

    try {
        await armyRequest("/api/v1/armies/create", "POST", {name});
        armyNotice("Your Army has been created.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not create the Army.", true);
    }
}

async function armySearch() {
    const name = document.getElementById("army-search-name").value.trim();
    const results = document.getElementById("army-search-results");
    results.innerHTML = '<div class="army-empty">Searching...</div>';

    try {
        const data = await armyRequest(
            "/api/v1/armies/search"
        );
        const allArmies = Array.isArray(data) ? data :
            armyGet(data, ["armies", "results"], []);
        const armies = allArmies.filter(a =>
            String(a.name || "").toLowerCase().includes(name.toLowerCase())
        );

        if (!Array.isArray(armies) || !armies.length) {
            results.innerHTML = '<div class="army-empty">No armies found.</div>';
            return;
        }

        results.innerHTML = armies.map(a => {
            const id = armyGet(a, ["id", "army_id"], "");
            const name = armyGet(a, ["name"], "Unnamed Army");
            const count = armyGet(a, ["member_count", "members"], "?");
            return `
              <div class="army-row">
                <div>
                  <strong>${armyEscape(name)}</strong>
                  <div class="army-small">Members: ${armyEscape(count)}</div>
                </div>
                <button class="army-btn primary"
                  onclick="armyJoin('${armyEscape(id)}')">Join</button>
              </div>`;
        }).join("");
    } catch (err) {
        results.innerHTML =
            '<div class="army-notice army-error">' +
            armyEscape(err.message || "Search failed.") + '</div>';
    }
}

async function armyJoin(id) {
    if (!confirm("Join this Army?")) return;
    try {
        await armyRequest("/api/v1/armies/join", "POST", {army_id: id});
        armyNotice("You joined the Army.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not join this Army.", true);
    }
}

function renderArmyDashboard() {
    const content = document.getElementById("army-content");
    const data = armyData || {};
    const army = data.army || {};
    const members = army.members || [];
    const proposals = army.proposals || [];
    const treasury = army.treasury || 0;
    const personalTokens = data.army_tokens || 0;
    const isLeader = army.role === "Leader";
    const canSpend = isLeader || army.role === "Commander";
    const isOfficer = army.role === "Officer";
    const name = armyGet(army, ["name"], "Your Army");
    const rank = armyGet(army, ["rank"], "Bronze");
    const capacity = armyGet(army, ["capacity", "member_capacity"], 5);
    const generator = armyGet(army, ["generator_level"], 0);
    const slots = armyGet(army, ["raid_slots"], 1);

    content.innerHTML = `
      <div class="army-card">
        <h3>${armyEscape(name)}</h3>
        <p class="army-muted">Your role: ${armyEscape(army.role)}</p>
        <div class="army-grid">
          <div class="army-stat"><span class="army-muted">Personal Army Tokens</span>
            <strong id="army-personal-total">${armyNumber(personalTokens)}</strong></div>
          <div class="army-stat"><span class="army-muted">Army Rank</span>
            <strong>${armyEscape(rank)}</strong></div>
          <div class="army-stat"><span class="army-muted">Treasury</span>
            <strong id="army-treasury-total">${armyNumber(treasury)} Tokens</strong></div>
          <div class="army-stat"><span class="army-muted">Members</span>
            <strong>${members.length} / ${armyEscape(capacity)}</strong></div>
          <div class="army-stat"><span class="army-muted">Raid Slots</span>
            <strong>${armyEscape(slots)}</strong></div>
          <div class="army-stat"><span class="army-muted">Generator Level</span>
            <strong>${armyEscape(generator)}</strong></div>
        </div>
      </div>

      <div class="army-tabs">
        <button class="army-tab active" onclick="armyTab('overview',this)">Overview</button>
        <button class="army-tab" onclick="armyTab('members',this)">Members</button>
        <button class="army-tab" onclick="armyTab('upgrades',this)">Upgrades</button>
        <button class="army-tab" onclick="armyTab('raids',this)">Raids</button>
        <button class="army-tab" onclick="armyTab('boss',this)">Boss Battles</button>
        <button class="army-tab" onclick="armyTab('merchant',this)">Merchant</button>
        <button class="army-tab" onclick="armyTab('treasury',this)">Treasury</button>
        <button class="army-tab" onclick="armyTab('chat',this)">Chat</button>
      </div>

      <div id="army-panel-overview" class="army-panel active">
        <div class="army-card">
          <h3>Army Overview</h3>
          <p class="army-muted">Work together to earn Army Tokens, improve your Army and take on raids.</p>
          <div class="army-actions">
            <button class="army-btn primary" onclick="armyClaimGenerator()">Claim Generator</button>
            <button class="army-btn" onclick="armyTab('raids')">View Raids</button>
          </div>
        </div>
        <div class="army-card">
          <h3>Army Rules</h3>
          <ul class="army-muted">
            <li>Leaders manage the Army and its members.</li>
            <li>Commanders and Officers help manage Army activities.</li>
            <li>Army Tokens are shared through the Treasury.</li>
            <li>Raids are completed by individual players.</li>
            <li>Leaving or being kicked starts the joining cooldown.</li>
          </ul>
        </div>
        <div class="army-card">
          <h3>Army Actions</h3>
          <div class="army-actions">
            <button class="army-btn danger" onclick="armyLeave()">Leave Army</button>
            ${isLeader ? '<button class="army-btn danger" onclick="armyDisband()">Disband Army</button>' : ""}
          </div>
          ${isLeader ? '<div class="army-small">Leaving as Leader or disbanding permanently deletes this Army and its data.</div>' : ""}
        </div>
      </div>

      <div id="army-panel-members" class="army-panel">
        <div class="army-card">
          <h3>Army Members</h3>
          <div id="army-members-list">${renderArmyMembers(members)}</div>
        </div>
      </div>

      <div id="army-panel-upgrades" class="army-panel">
        <div class="army-card">
          <h3>Army Upgrades</h3>
          <p class="army-muted">Upgrade your Army's capacity, raid slots, generator and rank.</p>
          <div class="army-actions">
            <button class="army-btn" ${canSpend ? "" : "disabled"} onclick="armyUpgrade('capacity')">Upgrade Capacity</button>
            <button class="army-btn" ${canSpend ? "" : "disabled"} ${slots>=8?"disabled":""} onclick="armyUpgrade('raid_slots')" >Raid slots ${slots}/8 · ${army.next_slot_cost?armyNumber(army.next_slot_cost)+" Treasury Tokens":"Max"}</button>
            <button class="army-btn" ${canSpend ? "" : "disabled"} onclick="armyUpgrade('generator')">Upgrade Generator</button>
            <button class="army-btn" ${canSpend ? "" : "disabled"} onclick="armyUpgrade('rank')">Upgrade Rank</button>
          </div>
        </div>
      </div>

      <div id="army-panel-boss" class="army-panel"><div class="army-card"><h3>Weekly Army Boss</h3><button class="army-btn" onclick="v2LoadBoss()">Refresh Boss</button><div id="v2-boss-content"></div></div></div>
      <div id="army-panel-raids" class="army-panel">
        <div class="army-card">
          <h3>Army Raids</h3>
          <div style="background:linear-gradient(120deg,#103846,#132038);border:1px solid #367387;border-radius:12px;padding:14px">
            <strong style="color:#73f7db;font-size:19px">◆ Matrix Cores · <span id="core-total"></span></strong>
            <p>Each level 11–15 victory has a 5% chance to drop one core. Spend 3 for one personal reward.</p>
            <div class="army-actions">
              <button class="army-btn" id="core-tokens" disabled onclick="redeemCores('tokens')">2,500 Army Tokens</button>
              <button class="army-btn" id="core-energon" disabled onclick="redeemCores('energon')">2,500 Energon</button>
            </div>
            <div id="core-note" role="status"></div>
          </div>
          <p>Each rarity hits 1.5× as hard as the previous one. Each bot stays in its lane. All lanes lead to the same HQ. On levels 11–15 the HQ fires back at every bot in reach.</p>

          <p class="army-muted">Choose a level and any owned Transformers within your team-slot limit. Deploy them to a lane, clear the defences and destroy the HQ before time runs out.</p>
          <label class="army-label">Raid level (1–15)</label>
          <select class="army-select" id="army-raid-level" onchange="rememberArmyRaidSelection()">
            ${Array.from({length:15},(_,i)=>`<option value="${i+1}">Level ${i+1}${i>=10?" · Matrix Core chance":""}</option>`).join("")}
          </select>
          <label class="army-label" id="raid-count"></label>
          <select class="army-select" id="raid-pick" onchange="raidPick(this)"></select>
          <div class="army-actions" id="raid-chips"></div>
          <input type="hidden" id="army-raid-team">
          <button class="army-btn primary" id="army-raid-start" onclick="armyRaid()">Start Raid</button>
          <div id="army-raid-field"></div>
        </div>
        <div class="army-card">
          <h3>Raid History</h3>
          <button class="army-btn" onclick="armyLoadRaidHistory()">Load History</button>
          <div id="army-raid-history"></div>
        </div>
      </div>

      <div id="army-panel-merchant" class="army-panel">
        <div class="army-card">
          <h3>Army Merchant</h3>
          <p class="army-muted">Each Army has its own Merchant stock. All members can use personal Army Tokens. Leaders and Commanders can also use the shared Treasury.</p>
          <button class="army-btn" onclick="armyLoadMerchant()">Refresh Merchant</button>
          <div id="army-merchant-stock"></div>
        </div>
      </div>

      <div id="army-panel-treasury" class="army-panel">
        <div class="army-card">
          <h3>Treasury</h3>
          <p>Available: <strong id="army-treasury-available">${armyNumber(treasury)} Army Tokens</strong></p>
          ${isOfficer ? `
          <label class="army-label">Propose spending (Officers)</label>
          <input class="army-input" type="number" min="1" id="army-proposal-amount" placeholder="Amount">
          <input class="army-input" id="army-proposal-purpose" maxlength="150" placeholder="What is it for?">
          <button class="army-btn" onclick="armyPropose()">Submit Proposal</button>
          ` : ""}
          ${canSpend ? `
          <hr>
          <h3>Direct Spending (Leader / Commander)</h3>
          <input class="army-input" type="number" min="1" id="army-spend-amount" placeholder="Amount">
          <input class="army-input" id="army-spend-purpose" maxlength="150" placeholder="Purpose">
          <button class="army-btn" onclick="armySpend()">Spend Treasury Tokens</button>
          ` : ""}
          ${isLeader ? `
          <hr>
          <h3>Distribute Tokens (Leader)</h3>
          <input class="army-input" type="number" min="1" id="army-distribute-player" placeholder="Player ID">
          <input class="army-input" type="number" min="1" id="army-distribute-amount" placeholder="Amount">
          <button class="army-btn" onclick="armyDistribute()">Distribute</button>
          ` : ""}
        </div>
        <div class="army-card">
          <h3>Spending Proposals</h3>
          <div id="army-proposals-list">${renderArmyProposals(proposals)}</div>
        </div>
      </div>

      <div id="army-panel-chat" class="army-panel">
        <div class="army-card">
          <h3>Army Chat</h3>
          <button class="army-btn" onclick="armyLoadChat()">Refresh Chat</button>
          <div id="army-chat-messages"></div>
          <label class="army-label">Message</label>
          <input class="army-input" id="army-chat-input" maxlength="300"
                 placeholder="Write a message...">
          <button class="army-btn primary" onclick="armySendChat()">Send</button>
        </div>
      </div>
    `;

    restoreArmyRaidSelection();
    raidChoices();
    showCores(data);
    armyTab(armyCurrentTab);
}

function renderArmyMembers(members) {
    if (!Array.isArray(members) || !members.length) {
        return '<div class="army-empty">No member information available.</div>';
    }

    return members.map(member => {
        const id = armyGet(member, ["player_id", "id"], "");
        const name = armyGet(member, ["username", "name"], "Player");
        const role = armyGet(member, ["role"], "Soldier");
        const isLeader = String(role).toLowerCase() === "leader";

        return `
          <div class="army-row">
            <div>
              <strong>${armyEscape(name)}</strong>
              <div class="army-role">${armyEscape(role)}</div>
              <div class="army-small">Player ID: ${armyEscape(id)}</div>
            </div>
            ${isLeader || armyData.army.role !== "Leader" ? "" : `
              <div class="army-actions">
                <select class="army-select" id="army-role-${armyEscape(id)}">
                  <option value="Soldier" ${role === "Soldier" ? "selected" : ""}>Soldier</option>
                  <option value="Officer" ${role === "Officer" ? "selected" : ""}>Officer</option>
                  <option value="Commander" ${role === "Commander" ? "selected" : ""}>Commander</option>
                </select>
                <button class="army-btn" onclick="armyChangeRole('${armyEscape(id)}')">Change Role</button>
                <button class="army-btn danger" onclick="armyKick('${armyEscape(id)}')">Kick</button>
              </div>`}
          </div>`;
    }).join("");
}

function renderArmyProposals(proposals) {
    if (!Array.isArray(proposals) || !proposals.length) {
        return '<div class="army-empty">No pending proposals.</div>';
    }

    return proposals.map(p => {
        const id = armyGet(p, ["id", "proposal_id"], "");
        const amount = armyGet(p, ["amount"], 0);
        const purpose = armyGet(p, ["purpose"], "No purpose provided");
        return `
          <div class="army-message">
            <strong>${armyNumber(amount)} Tokens</strong>
            <div>${armyEscape(purpose)}</div>
            <div class="army-small">${armyEscape(p.status)}</div>
            ${p.status === "Pending" && ["Leader", "Commander"].includes(armyData.army.role) ? `
            <div class="army-actions">
              <button class="army-btn primary" onclick="armyProposalAction('${armyEscape(id)}','approve')">Approve</button>
              <button class="army-btn danger" onclick="armyProposalAction('${armyEscape(id)}','reject')">Reject</button>
            </div>` : ""}
          </div>`;
    }).join("");
}

function armyTab(name, button=null) {
    armyCurrentTab = name;
    document.querySelectorAll("#page-armies .army-panel").forEach(el => {
        el.classList.remove("active");
    });
    document.querySelectorAll("#page-armies .army-tab").forEach(el => {
        el.classList.remove("active");
    });

    const panel = document.getElementById("army-panel-" + name);
    if (panel) panel.classList.add("active");
    if (button) button.classList.add("active");
    else document.querySelector(`#page-armies .army-tab[onclick*="'${name}'"]`)?.classList.add("active");

    if (name === "boss") v2LoadBoss();
    else v2BossStop();
    if (name === "merchant") armyLoadMerchant();
    if (name === "chat") armyLoadChat();
    if (name === "raids") { armyLoadRaidHistory(); armyResumeRaid(); }
}

async function armyLeave() {
    const warning = armyData.army.role === "Leader"
        ? "Leaving as Leader permanently disbands this Army and deletes its Army data. Continue?"
        : "Leave this Army? A cooldown applies before joining or creating another Army.";
    if (!confirm(warning)) return;
    try {
        await armyRequest("/api/v1/armies/leave", "POST", {});
        armyNotice("You left the Army.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not leave the Army.", true);
    }
}

async function armyDisband() {
    if (!confirm("WARNING: Disband this Army? This permanently deletes its members, Treasury, upgrades, Merchant stock, chat and raid history.")) return;
    if (!confirm("Are you absolutely sure? This cannot be undone.")) return;
    try {
        await armyRequest("/api/v1/armies/disband", "POST", {});
        armyNotice("Army disbanded.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not disband the Army.", true);
    }
}

async function armyChangeRole(player_id) {
    const select = document.getElementById("army-role-" + player_id);
    if (!select) return;
    try {
        await armyRequest("/api/v1/armies/role", "POST", {
            player_id: Number(player_id),
            role: select.value
        });
        armyNotice("Member role updated.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not change role.", true);
    }
}

async function armyKick(player_id) {
    if (!confirm("Kick this member from the Army?")) return;
    try {
        await armyRequest("/api/v1/armies/kick", "POST", {
            player_id: Number(player_id)
        });
        armyNotice("Member kicked.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not kick member.", true);
    }
}

async function armyUpgrade(upgrade) {
    if (!confirm("Purchase the " + upgrade.replace("_", " ") + " upgrade using Army Tokens?")) return;
    try {
        await armyRequest("/api/v1/armies/upgrade", "POST", {upgrade});
        armyNotice("Upgrade purchased.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Upgrade failed.", true);
    }
}

async function armyClaimGenerator() {
    try {
        const result = await armyRequest("/api/v1/armies/generator-claim", "POST", {});
        updateEnergon(result.energon);
        armyNotice(armyGet(result, ["message"], "Generator reward claimed."));
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Generator claim failed.", true);
    }
}

async function armyPropose() {
    const amount = Number(document.getElementById("army-proposal-amount").value);
    const purpose = document.getElementById("army-proposal-purpose").value.trim();
    if (!amount || amount < 1 || !purpose) {
        return armyNotice("Enter an amount and purpose.", true);
    }
    try {
        await armyRequest("/api/v1/armies/proposals", "POST", {amount, purpose});
        armyNotice("Proposal submitted.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Could not submit proposal.", true);
    }
}

async function armySpend() {
    const amount = Number(document.getElementById("army-spend-amount").value);
    const purpose = document.getElementById("army-spend-purpose").value.trim();
    if (!amount || amount < 1 || !purpose) {
        return armyNotice("Enter an amount and purpose.", true);
    }
    if (!confirm("Spend " + amount + " Army Tokens?")) return;
    try {
        await armyRequest("/api/v1/armies/spend", "POST", {amount, purpose});
        armyNotice("Treasury spending completed.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Spending failed.", true);
    }
}

async function armyDistribute() {
    const player_id = Number(document.getElementById("army-distribute-player").value);
    const amount = Number(document.getElementById("army-distribute-amount").value);
    if (!player_id || !amount || amount < 1) {
        return armyNotice("Enter a valid Player ID and amount.", true);
    }
    if (!confirm("Distribute " + amount + " Army Tokens to player " + player_id + "?")) return;
    try {
        await armyRequest("/api/v1/armies/distribute", "POST", {player_id, amount});
        armyNotice("Tokens distributed.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Distribution failed.", true);
    }
}

async function armyProposalAction(id, action) {
    if (!confirm(action === "approve" ? "Approve this proposal?" : "Reject this proposal?")) return;
    try {
        await armyRequest("/api/v1/armies/proposals/" + id + "/" + action, "POST", {});
        armyNotice("Proposal " + action + "d.");
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Proposal action failed.", true);
    }
}

async function armyLoadMerchant() {
    const el = document.getElementById("army-merchant-stock");
    if (!el) return;
    el.innerHTML = '<div class="army-empty">Loading Merchant...</div>';

    try {
        const data = await armyRequest("/api/v1/armies/merchant");
        const stock = armyGet(data, ["merchant_stock", "stock", "items"], []);
        if (!Array.isArray(stock) || !stock.length) {
            el.innerHTML = '<div class="army-empty">No Merchant items available.</div>';
            return;
        }

        el.innerHTML = stock.map((item, index) => {
            const transformer = armyGet(item, ["transformer", "name"], "Unknown Transformer");
            const rarity = armyGet(item, ["rarity"], "Unknown");
            const price = armyGet(item, ["price", "cost"], 0);
            return `
              <div class="army-row">
                <div>
                  <strong>${armyEscape(transformer)}</strong>
                  <div class="army-small">${armyEscape(rarity)} · ${armyNumber(price)} Army Tokens</div>
                </div>
                <div class="army-actions">
                  <button class="army-btn primary"
                    onclick="armyBuyMerchant('${armyEscape(transformer)}', 'personal')">Buy (Personal)</button>
                  ${["Leader", "Commander"].includes(armyData.army.role) ? `
                    <button class="army-btn"
                      onclick="armyBuyMerchant('${armyEscape(transformer)}', 'treasury')">Buy (Treasury)</button>
                  ` : ""}
                </div>
              </div>`;
        }).join("");
    } catch (err) {
        el.innerHTML = '<div class="army-notice army-error">' +
            armyEscape(err.message || "Could not load Merchant.") + '</div>';
    }
}

async function armyBuyMerchant(transformer, payment) {
    const source = payment === "personal" ? "your personal Army Tokens" : "the Army Treasury";
    if (!confirm("Buy " + transformer + " using " + source + "?")) return;
    try {
        const result = await armyRequest("/api/v1/armies/merchant/buy", "POST", {transformer, payment});
        armyNotice(result.message || "Merchant purchase completed.");
        await loadCollection();
        await loadArmy();
    } catch (err) {
        armyNotice(err.message || "Purchase failed.", true);
    }
}

function raidChoices(){
    const field=document.getElementById("army-raid-team"), army=armyData.army;
    const names=field.value.split(",").map(x=>x.trim()).filter(Boolean);
    const roster=army.roster||[], slots=army.raid_slots;
    const valid=[];
    for(const n of names)if(valid.length<slots&&valid.filter(v=>v===n).length<(roster.find(v=>v.transformer===n)?.quantity||0))valid.push(n);
    field.value=valid.join(",");
    document.getElementById("raid-count").textContent="Raid team · "+valid.length+" / "+slots+" slots";
    const picker=document.getElementById("raid-pick");
    picker.disabled=valid.length>=slots;
    picker.innerHTML='<option value="">'+(picker.disabled?"Team full":"Add an owned Transformer")+'</option>'+roster.map(b=>{
        const left=b.quantity-valid.filter(n=>n===b.transformer).length;
        return '<option '+(left<=0?'disabled':'')+' value="'+armyEscape(b.transformer)+'">'+armyEscape(b.transformer)+' · '+armyEscape(b.rarity)+' × '+left+'</option>';
    }).join("");
    document.getElementById("raid-chips").innerHTML=valid.map((n,i)=>'<button class="army-btn" onclick="raidRemove('+i+')">'+armyEscape(n)+' ×</button>').join("");
    rememberArmyRaidSelection();
}
function raidPick(p){
    if(!p.value)return;
    const f=document.getElementById("army-raid-team");
    f.value+=(f.value?",":"")+p.value;raidChoices();
}
function raidRemove(i){
    const f=document.getElementById("army-raid-team"),team=f.value.split(",");
    team.splice(i,1);f.value=team.join(",");raidChoices();
}
let coreBusy=false;
function showCores(data){
    if(!armyData || data.core_version<armyData.core_version)return;
    armyData.matrix_cores=data.matrix_cores;armyData.core_version=data.core_version;
    const total=document.getElementById("core-total");
    if(!total)return;
    total.textContent=data.matrix_cores;
    for(const n of ["tokens","energon"])document.getElementById("core-"+n).disabled=coreBusy||data.matrix_cores<3;
}
async function redeemCores(reward){
    const user=currentUsername,version=armyData.core_version, note=document.getElementById("core-note");
    const label=reward==="tokens"?"personal Army Tokens":"Energon";
    if(coreBusy||armyData.matrix_cores<3||!confirm("Exchange 3 Matrix Cores for 2,500 "+label+"?"))return;
    coreBusy=true;showCores(armyData);
    try{
        const d=await armyRequest("/api/v1/armies/cores/exchange","POST",{reward,version});
        if(currentUsername!==user||!armyData?.army)return;
        if(d.core_version>=armyData.core_version){
            showCores(d);armyData.army_tokens=d.army_tokens;
            document.getElementById("army-personal-total").textContent=armyNumber(d.army_tokens);
        }
        updateEnergon(d.energon);note.textContent="Received 2,500 "+label+".";
    }catch(e){note.textContent=e.message||"Refresh to check your balance.";}
    finally{coreBusy=false;if(armyData?.army)showCores(armyData);}
}

let armyBattle = null;
let armyBattleBusy = false;
let armyBattleTimer = null;
let armyBattleSelected = null;
let armyBattleOwner = null;
let armyBattlePendingAction = null;

function armyRaidVisible() {
    return document.getElementById("page-armies")?.classList.contains("active")
        && armyCurrentTab === "raids" && document.getElementById("army-raid-field");
}

function armyRaidSchedule() {
    clearTimeout(armyBattleTimer);
    const queued = armyBattlePendingAction;
    armyBattlePendingAction = null;
    if (armyBattleOwner !== currentUsername) return;
    if (armyRaidVisible() && armyBattle?.state?.status === "running") {
        if (queued && queued.id === armyBattle.battle_id) {
            armyBattleTimer = setTimeout(() => armyRaidAction(queued.action, queued.bot_index, queued.lane), 0);
        } else {
            armyBattleTimer = setTimeout(() => armyRaidAction("tick"), 700);
        }
    }
}

function armyRaidBalances(result) {
    if (!armyData?.army) return;
    if (result.core_version < armyData.core_version) return;
    showCores(result);
    armyData.army_tokens = result.personal_balance;
    armyData.army.treasury = result.army_treasury;
    const personal = document.getElementById("army-personal-total");
    const shared = document.getElementById("army-treasury-total");
    const available = document.getElementById("army-treasury-available");
    if (personal) personal.textContent = armyNumber(result.personal_balance);
    if (shared) shared.textContent = armyNumber(result.army_treasury) + " Tokens";
    if (available) available.textContent = armyNumber(result.army_treasury) + " Army Tokens";
}

// Keep combat authoritative on the server. Animate only the canvas between snapshots.
const raidFrameMs = 1000 / 30;
let raidAnimation = null;

function raidFrontTarget(buildings, bot) {
    const lane = buildings.filter(b=>b.hp>0 && b.lane===bot.lane);
    return lane.sort((a,b)=>a.x-b.x)[0] || buildings.find(b=>b.kind==="hq" && b.hp>0);
}

function raidDisplayState(state, seconds, previous) {
    const bots=state.bots.map(bot=>{
        if (!bot.deployed || bot.hp<=0) return bot;
        let target=raidFrontTarget(state.buildings,bot);
        if(state.lanes && target?.kind==="hq")target={...target,y:bot.y};
        if (!target) return bot;
        const dx=target.x-bot.x, dy=target.y-bot.y, d=Math.hypot(dx,dy);
        const move=d ? Math.min(Math.max(0,d-bot.range),bot.speed*seconds)/d : 0;
        const old=previous?.find(b=>b.id===bot.id && b.deployed && b.hp>0);
        const blend=old ? Math.max(0,1-seconds/0.2) : 0;
        const x=bot.x+dx*move, y=bot.y+dy*move;
        return {...bot,x:old?x+(old.x-bot.x)*blend*(1-move):x,y:old?y+(old.y-bot.y)*blend*(1-move):y};
    });
    const buildings=state.buildings.map(b=>{
        if(b.kind!=="guard"||b.hp<=0)return b;
        const front=bots.filter(u=>u.deployed&&u.hp>0&&u.lane===b.lane).sort((u,v)=>v.x-u.x)[0];
        if(!front)return b;
        return {...b,x:b.x-Math.min(b.speed*seconds,Math.max(0,b.x-front.x-b.range))};
    });
    return {...state,bots,buildings};
}

function raidAnimate(result) {
    const {state,battle_id}=result;
    if (!state || state.status!=="running") {
        if (raidAnimation) cancelAnimationFrame(raidAnimation.frame);
        raidAnimation=null;
        if (state) armyRaidDraw(state);
        return;
    }
    const now=performance.now();
    if (raidAnimation?.id===battle_id) {
        if (raidAnimation.state!==state) {
            Object.assign(raidAnimation,{state,received:now,previous:raidAnimation.display});
        }
        return;
    }
    if (raidAnimation) cancelAnimationFrame(raidAnimation.frame);
    const a=raidAnimation={id:battle_id,state,received:now,next:now,display:state.bots};
    function paint(t) {
        if (raidAnimation!==a) return;
        if (!armyRaidVisible() || armyBattleOwner!==currentUsername) {
            raidAnimation=null;
            return;
        }
        if (t>=a.next-0.5) {
            // Skip missed frames on slower devices. Freeze movement on stale data.
            a.next+=Math.max(1,Math.floor((t-a.next+0.5)/raidFrameMs)+1)*raidFrameMs;
            const display=raidDisplayState(a.state,Math.min(1,Math.max(0,t-a.received)/1000),a.previous);
            a.display=display.bots;
            armyRaidDraw(display,t);
        }
        a.frame=requestAnimationFrame(paint);
    }
    paint(now);
}

function armyRaidDraw(state, time=0) {
    const canvas = document.getElementById("army-raid-canvas");
    if (!canvas) return;
    const c = canvas.getContext("2d");
    const scale=Math.min(2,window.devicePixelRatio || 1);
    const lanes=state.lanes||[70,210,350], height=lanes.length*140;
    if (canvas.width!==Math.round(720*scale)||canvas.height!==Math.round(height*scale)) {
        canvas.width=Math.round(720*scale);
        canvas.height=Math.round(height*scale);
    }
    c.setTransform(canvas.width/720,0,0,canvas.height/height,0,0);
    c.lineWidth=1;
    c.clearRect(0,0,720,height);
    c.fillStyle="#101f2a"; c.fillRect(0,0,720,height);
    for (let i=0;i<lanes.length;i++) {
        const y=lanes[i];
        c.fillStyle = i%2 ? "#172f3a" : "#142832";
        c.fillRect(0, y-56, 720, 112);
        c.strokeStyle = "#416473"; c.setLineDash([5,8]);
        c.beginPath(); c.moveTo(55,y); c.lineTo(620,y); c.stroke(); c.setLineDash([]);
        c.fillStyle = "#1d5261"; c.fillRect(7,y-38,60,76);
        c.strokeStyle = "#5cc5d7"; c.strokeRect(7,y-38,60,76);
        c.fillStyle = "#bcebf1"; c.font = "12px Arial";
        c.textAlign = "center"; c.fillText(state.lanes?"L"+(i+1):["UPPER","CENTRE","LOWER"][i],37,y+4);
    }
    c.textAlign = "center";
    const health = (x,y,w,h,hp,max,color) => {
        c.fillStyle="#090f15"; c.fillRect(x,y,w,h);
        c.fillStyle=color; c.fillRect(x,y,w*Math.max(0,hp/max),h);
    };
    for (const b of state.buildings) {
        const alive=b.hp>0;
        if(b.kind==="guard"){
            if(!alive) continue;
            c.fillStyle="#ad384b"; c.strokeStyle=b.rarity==="Legendary"?"#ffd166":"#ffa291";
            c.lineWidth=2; c.fillRect(b.x-15,b.y-14,30,28);c.strokeRect(b.x-15,b.y-14,30,28);
            c.fillStyle="#ffeacf";c.fillRect(b.x-13,b.y-6,20,5);
            c.fillRect(b.x-25,b.y+4,14,6);
            c.fillStyle=c.strokeStyle; c.font="bold 14px Arial";c.fillText(b.name,b.x,b.y-26);
            health(b.x-24,b.y+20,48,5,b.hp,b.max_hp,"#ff667c");
            continue;
        }
        if(state.lanes&&b.kind==="hq"){
            c.fillStyle="#44292f";c.fillRect(617,14,26,height-28);
            for(const y of lanes){
                c.fillStyle="#945c35";c.fillRect(606,y-23,48,46);
                c.fillStyle="#ffe6aa";c.font="bold 15px Arial";c.fillText("HQ",630,y+4);
            }
            health(675,14,12,height-28,0,1,"#000");
            const h=(height-28)*b.hp/b.max_hp;
            c.fillStyle="#ffb764";c.fillRect(675,height-14-h,12,h);
            continue;
        }
        let size=b.kind==="hq"?76:b.kind==="wall"?35:46;
        c.fillStyle=alive?(b.kind==="hq"?"#825c39":b.kind==="wall"?"#7f929a":"#a75a47"):"#2a3435";
        c.fillRect(b.x-size/2,b.y-size/2,size,size);
        c.strokeStyle=alive?"#e2b584":"#4a5557";c.lineWidth=2;
        c.strokeRect(b.x-size/2,b.y-size/2,size,size);
        if (b.kind==="turret" && alive) {
            c.fillStyle="#e2a46a";c.fillRect(b.x-34,b.y-4,34,8);
            c.fillRect(b.x-10,b.y-10,20,20);
        }
        if (b.kind==="hq" && alive) {
            c.fillStyle="#e3b15a";c.fillRect(b.x-17,b.y-17,34,34);
            c.fillStyle="#3f2a22";c.fillRect(b.x-8,b.y-8,16,16);
        }
        c.fillStyle=alive?"#f3e7ce":"#849596";c.font="12px Arial";
        c.fillText(b.kind==="hq"?"HQ":b.kind==="wall"?"BARRIER":"TURRET",b.x,b.y-size/2-12);
        health(b.x-size/2,b.y+size/2+5,size,5,b.hp,b.max_hp,"#ef9e61");
    }
    const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
    const line=(a,b,color)=>{
        const phase=(time%400)/400;
        c.fillStyle=color;
        c.beginPath(); c.arc(a.x+(b.x-a.x)*phase,a.y+(b.y-a.y)*phase,3,0,Math.PI*2); c.fill();
        c.strokeStyle=color+"85"; c.lineWidth=1.5;
        c.beginPath(); c.moveTo(a.x,a.y); c.lineTo(b.x,b.y); c.stroke();
    };
    // Spread overlapping units within the lane without changing combat coordinates.
    const point=bot=>{
        const pack=state.bots.filter(b=>b.deployed&&b.hp>0&&b.lane===bot.lane&&Math.abs(b.x-bot.x)<35);
        if(!bot.hp||pack.length<=1)return bot;
        const i=pack.indexOf(bot), rows=Math.min(3,pack.length);
        return {x:Math.max(20,bot.x-Math.floor(i/3)*40),y:bot.y+(i%rows-(rows-1)/2)*39};
    };
    if(state.status==="running") {
        for(const bot of state.bots.filter(b=>b.deployed&&b.hp>0)) {
            let target=raidFrontTarget(state.buildings,bot);
            if(state.lanes&&target?.kind==="hq"){
                target={...target,y:bot.y};
                if(state.level>10&&bot.x>=490) line(target,point(bot),"#ff577d");
            }
            if(target&&distance(bot,target)<=bot.range+0.01) line(point(bot),target,"#63caf5");
        }
        for(const turret of state.buildings.filter(b=>(b.kind==="turret"||b.kind==="guard")&&b.hp>0)) {
            const targets=state.bots.filter(b=>b.deployed&&b.hp>0&&(!state.lanes||b.lane===turret.lane)&&distance(b,turret)<=turret.range+0.01).sort((a,b)=>distance(a,turret)-distance(b,turret));
            if(targets[0]) line(turret,point(targets[0]),"#f6a16c");
        }
    }
    for (const bot of state.bots) {
        if (!bot.deployed) continue;
        const alive=bot.hp>0;
        const {x,y}=point(bot);
        c.fillStyle=alive?"#3985ab":"#35444d"; c.strokeStyle=alive?"#a0e1eb":"#73818b";
        c.fillRect(x-12,y-12,24,24); c.strokeRect(x-12,y-12,24,24);
        c.fillRect(x-18,y-5,6,13);c.fillRect(x+12,y-5,6,13);
        c.fillStyle=alive?"#cff6ff":"#8797a0";c.font="bold 11px Arial";
        if(state.bots.some(b=>b!==bot&&b.deployed&&b.lane===bot.lane&&Math.abs(b.x-bot.x)<45)){
            c.fillText(String(bot.id+1),x,y+4);
        }else c.fillText(bot.name,x,y-18);
        health(x-17,y+16,34,5,bot.hp,bot.max_hp,"#77e9aa");
        if (alive && !bot.ability_used) {
            c.fillStyle="#f9cc68";c.fillRect(x+9,y-12,5,5);
        }
    }
}

function armyRaidRender(result) {
    if (!result?.state) raidAnimate({});
    const field = document.getElementById("army-raid-field");
    if (!field) return;
    const state = result?.state;
    if (!state) {
        field.innerHTML = "";
        return;
    }
    const running = state.status === "running";
    if (!document.getElementById("army-raid-canvas")) {
        field.innerHTML = `
          <div class="raid-battle">
            <div class="raid-header"><strong id="raid-battle-title"></strong><strong id="raid-battle-clock"></strong></div>
            <canvas id="army-raid-canvas" width="720" height="420" aria-label="Raid battlefield" onclick="armyRaidCanvasClick(event)"></canvas>
            <div id="raid-battle-message" class="army-notice"></div>
            <div id="raid-deploy-controls"></div>
            <div id="raid-battle-bots"></div>
            <div id="raid-battle-end"></div>
          </div>`;
    }
    const hq=state.buildings.find(b=>b.kind==="hq");
    document.getElementById("raid-battle-title").textContent = "Level " + state.level+" · HQ "+Math.ceil(hq.hp)+" / "+hq.max_hp;
    document.getElementById("raid-battle-clock").textContent = running
      ? Math.ceil(result.remaining) + "s remaining" : state.status.toUpperCase();
    document.getElementById("raid-battle-message").textContent = state.message;
    raidAnimate(result);
    const selected=state.bots.find(b => b.id===armyBattleSelected && !b.deployed);
    if (!selected) armyBattleSelected=state.bots.find(b=>!b.deployed)?.id ?? null;
    const activeBot=state.bots.find(b=>b.id===armyBattleSelected && !b.deployed);
    const controls=document.getElementById("raid-deploy-controls");
    const controlMarkup=running && activeBot ? `
      <p class="army-muted">Deploy ${armyEscape(activeBot.name)}: tap a marked lane on the field or use a button.</p>
      <div class="army-actions">
        ${(state.lanes?state.lanes.map((_,i)=>"L"+(i+1)):["Upper","Centre","Lower"]).map((name,i)=>`<button class="army-btn primary" onclick="armyRaidDeploy(${i})">Deploy ${name}</button>`).join("")}
      </div>` : "";
    if(controls.dataset.markup!==controlMarkup){
        controls.innerHTML=controlMarkup;controls.dataset.markup=controlMarkup;
    }
    document.getElementById("raid-battle-bots").innerHTML=state.bots.map(bot=>`
      <div class="army-row">
        <div><strong>#${bot.id+1} · ${armyEscape(bot.name)}</strong> · ${Number(bot.damage.toFixed(2))} DPS
        <div class="army-small">${bot.deployed ? "Lane "+(bot.lane+1)+" · "+Math.ceil(bot.hp) + " / " + bot.max_hp + " HP" : "In reserve"}</div></div>
        ${!running ? "" : !bot.deployed ? `<button class="army-btn ${bot.id===armyBattleSelected?"primary":""}" onclick="armyRaidSelectBot(${bot.id})">${bot.id===armyBattleSelected?"Selected":"Select"}</button>`
          : bot.hp>0 && !bot.ability_used ? `<button class="army-btn" onclick="armyRaidAction('ability',${bot.id})">Overcharge</button>` : bot.hp<=0 ? "Defeated" : "Ability used"}
      </div>`).join("");
    document.getElementById("raid-battle-end").innerHTML=running
      ? '<button class="army-btn danger" onclick="armyRaidRetreat()">Retreat</button>'
      : `<div class="army-notice ${state.status==="victory"?"army-success":"army-error"}">
           <strong>${state.status==="victory"?"Victory!":"Defeat"}</strong>
           <p>Personal: +${armyNumber(state.personal_reward)} Army Tokens · Treasury: +${armyNumber(state.treasury_reward)} Army Tokens</p>
           ${state.core_drop?'<strong style="color:#6cf4e4">◆ +1 Matrix Core</strong>':""}
           <p class="army-small">Your Transformers remain in your collection.</p>
         </div>`;
    const start=document.getElementById("army-raid-start");
    if(start) start.disabled=running;
}

function armyRaidSelectBot(id) {
    armyBattleSelected=id;
    armyRaidRender(armyBattle);
}

function armyRaidCanvasClick(event) {
    if (!armyBattle || armyBattle.state.status!=="running") return;
    const bounds=event.currentTarget.getBoundingClientRect();
    const x=(event.clientX-bounds.left)*720/bounds.width;
    const count=armyBattle.state.lanes?.length||3;
    const lane=Math.floor((event.clientY-bounds.top)*count/bounds.height);
    if(x<=75&&lane>=0&&lane<count) armyRaidDeploy(lane);
}

function armyRaidDeploy(lane) {
    if (armyBattleSelected===null) return;
    armyRaidAction("deploy",armyBattleSelected,lane);
}

function armyRaidRetreat() {
    if(confirm("Retreat from this raid? No Army Tokens will be awarded.")) armyRaidAction("retreat");
}

function armyRaidAccept(result) {
    const previous=armyBattle;
    if (!result?.battle_id) {
        armyBattle=null; armyBattleSelected=null;
        armyRaidRender(null);
        const start=document.getElementById("army-raid-start");
        if(start) start.disabled=false;
        return;
    }
    armyBattle=result;
    armyBattleOwner=currentUsername;
    if(previous?.battle_id!==result.battle_id) armyBattleSelected=null;
    armyRaidBalances(result);
    armyRaidRender(result);
    if(result.state.status!=="running" && (previous?.state?.status==="running" || previous?.battle_id!==result.battle_id)) {
        armyLoadRaidHistory();
    }
}

async function armyResumeRaid() {
    if (!armyRaidVisible() || armyBattleBusy) return;
    if (armyBattleOwner !== currentUsername) {
        armyBattle = null;
        armyBattleSelected = null;
        armyBattlePendingAction = null;
    }
    armyBattleBusy=true;
    clearTimeout(armyBattleTimer);
    const owner=currentUsername;
    try {
        const result=await armyRequest("/api/v1/armies/raid/active");
        if(owner===currentUsername) armyRaidAccept(result);
    } catch(err) {
        armyNotice(err.message || "Could not load battle.",true);
    } finally {
        armyBattleBusy=false;
        armyRaidSchedule();
    }
}

async function armyRaid() {
    if(armyBattleBusy) return;
    rememberArmyRaidSelection();
    const level=Number(document.getElementById("army-raid-level").value);
    const team=document.getElementById("army-raid-team").value.split(",").map(x=>x.trim()).filter(Boolean);
    if(!team.length) return armyNotice("Enter at least one Transformer for your team.",true);
    armyBattleBusy=true;
    clearTimeout(armyBattleTimer);
    const owner=currentUsername;
    try {
        const result=await armyRequest("/api/v1/armies/raid","POST",{level,team});
        if(owner===currentUsername) armyRaidAccept(result);
    } catch(err) {
        armyNotice(err.message || "Raid failed to start.",true);
    } finally {
        armyBattleBusy=false;
        armyRaidSchedule();
    }
}

async function armyRaidAction(action, bot_index=null, lane=null) {
    if(!armyBattle || armyBattleOwner!==currentUsername || armyBattle.state.status!=="running") return;
    if(action==="tick" && !armyRaidVisible()) return;
    if(armyBattleBusy) {
        if(action!=="tick") armyBattlePendingAction={id:armyBattle.battle_id,action,bot_index,lane};
        return;
    }
    armyBattleBusy=true;
    clearTimeout(armyBattleTimer);
    const owner=currentUsername;
    try {
        const result=await armyRequest("/api/v1/armies/raid/"+armyBattle.battle_id+"/action","POST",{action,bot_index,lane});
        if(owner===currentUsername) armyRaidAccept(result);
    } catch(err) {
        if(action!=="tick") armyNotice(err.message || "Battle action failed.",true);
        else armyNotice("Battle connection interrupted. Retrying...",true);
    } finally {
        armyBattleBusy=false;
        armyRaidSchedule();
    }
}

async function armyLoadRaidHistory() {
    const el = document.getElementById("army-raid-history");
    if (!el) return;
    el.innerHTML = '<div class="army-empty">Loading raid history...</div>';

    try {
        const data = await armyRequest("/api/v1/armies/raids/history");
        const history = armyGet(data, ["history"], []);
        if (!Array.isArray(history) || !history.length) {
            el.innerHTML = '<div class="army-empty">No raids completed yet.</div>';
            return;
        }
        el.innerHTML = history.map(r => `
          <div class="army-message">
            <strong>Raid Level ${armyEscape(armyGet(r, ["raid_level"], "?"))}</strong>
            <div class="army-small">
              ${armyEscape(r.username)} · ${r.won ? "Won" : "Lost"} · ${r.chance === 0 ? "Real-time battle" : "Legacy raid"}
              · Reward: ${armyNumber(armyGet(r, ["reward"], 0))}
            </div>
          </div>`).join("");
    } catch (err) {
        el.innerHTML = '<div class="army-notice army-error">' +
            armyEscape(err.message || "Could not load raid history.") + '</div>';
    }
}

async function armyLoadChat() {
    const el = document.getElementById("army-chat-messages");
    if (!el) return;
    el.innerHTML = '<div class="army-empty">Loading chat...</div>';

    try {
        const data = await armyRequest("/api/v1/armies/chat");
        const messages = armyGet(data, ["messages", "chat"], []);
        if (!Array.isArray(messages) || !messages.length) {
            el.innerHTML = '<div class="army-empty">No messages yet. Start the conversation!</div>';
            return;
        }
        el.innerHTML = messages.map(m => `
          <div class="army-message">
            <strong>${armyEscape(armyGet(m, ["username", "name"], "Player"))}</strong>
            <div>${armyEscape(armyGet(m, ["message", "content"], ""))}</div>
            <div class="army-small">${armyEscape(armyGet(m, ["created_at", "time"], ""))}</div>
          </div>`).join("");
    } catch (err) {
        el.innerHTML = '<div class="army-notice army-error">' +
            armyEscape(err.message || "Could not load chat.") + '</div>';
    }
}

async function armySendChat() {
    const input = document.getElementById("army-chat-input");
    const message = input.value.trim();
    if (!message) return;
    if (message.length > 300) return armyNotice("Messages are limited to 300 characters.", true);

    try {
        await armyRequest("/api/v1/armies/chat", "POST", {message});
        input.value = "";
        await armyLoadChat();
    } catch (err) {
        armyNotice(err.message || "Could not send message.", true);
    }
}

"""

# ============================================================
# ADD THE ARMY INTERFACE TO THE EXISTING WEBSITE
# ============================================================

WEB_PAGE = WEB_PAGE.replace(
    "</style>",
    ARMY_CSS + "\n</style>"
)

WEB_PAGE = WEB_PAGE.replace(
    "</nav>",
    '<button onclick="showPage(&quot;page-armies&quot;,this)">Armies</button>\n</nav>'
)

WEB_PAGE = WEB_PAGE.replace(
    "<!-- TRANSFORMER PROFILE POPUP -->",
    ARMY_HTML + "\n<!-- TRANSFORMER PROFILE POPUP -->"
)

WEB_PAGE = WEB_PAGE.replace(
    "</script>",
    ARMY_JS + "\n</script>"
)

WEB_PAGE = WEB_PAGE.replace(
    'if (page === "collection") loadCollection();',
    'if (page === "collection") loadCollection();\n'
'    if (page === "page-armies") loadArmy();'
)

WEB_PAGE = WEB_PAGE.replace("v1.6", "v1.7").replace("V1.6", "V1.7")


# ============================================================
# V2.0 EXPANSION: worlds, missions, hangars, achievements, bosses
# ============================================================
import asyncio
import logging
from collections import Counter
from datetime import timedelta

# Cybertron has a fixed, existing 20-bot catalogue. Every other
# BOTS entry belongs to Earth, including any future additions.
V2_CYBERTRON_BOTS = {
    "Common": ("Hound", "Brawn", "Perceptor", "Kup"),
    "Rare": ("Jetfire", "Springer", "Viewfinder"),
    "Epic": ("Ultra Magnus", "Hot Rod", "Prowl", "Red Alert"),
    "Legendary": ("Ratchet", "Ironhide", "Shockwave", "Soundwave", "Blitzwing"),
    "Mythic": ("Optimus Prime", "Megatron", "Sixshot"),
    "Godly": ("Unicron",)
}
V2_WORLD_NAMES = {1: "Cybertron", 2: "Earth"}
V2_MISSION_REWARD = 50
V2_BOSS_REWARD = 1000
V2_BOSS_DURATION = 24 * 3600
V2_BOSS_COOLDOWN = 7 * 86400
V2_BOSSES = (
    {"name": "Orbital Warden", "health": 32000, "attack_per_hour": 18},
    {"name": "Rift Colossus", "health": 45000, "attack_per_hour": 20},
    {"name": "Siege Engine", "health": 38000, "attack_per_hour": 22},
)

# key, category, name, description, target, Energon, title
V2_ACHIEVEMENTS = (
    ("collection_25", "Collection", "Collector", "Own 25 Transformers (copies included).", 25, 50, "Collector"),
    ("collection_50", "Collection", "Collector II", "Own 50 Transformers (copies included).", 50, 100, "Veteran Collector"),
    ("collection_100", "Collection", "Collector III", "Own 100 Transformers (copies included).", 100, 200, "Master Collector"),
    ("unique_20", "Collection", "Diverse Collection", "Own 20 different Transformers.", 20, 100, "Archivist"),
    ("unique_40", "Collection", "Complete Catalogue", "Own 40 different Transformers.", 40, 500, "Completionist"),
    ("mythic", "Collection", "Mythic Discovery", "Own a Mythic Transformer.", 1, 50, "Mythic Hunter"),
    ("godly", "Collection", "Godly Discovery", "Own a Godly Transformer.", 1, 100, "Titan Keeper"),
    ("raid_1", "Raids", "First Victory", "Win an Army raid.", 1, 50, "Raider"),
    ("raid_10", "Raids", "Raider II", "Win 10 Army raids.", 10, 100, "Battle Veteran"),
    ("raid_50", "Raids", "Raider III", "Win 50 Army raids.", 50, 250, "Raid Champion"),
    ("raid_level10", "Raids", "Ultimate Raid", "Win a level 10 raid.", 1, 150, "Conqueror"),
    ("army_join", "Army", "United", "Join or create an Army.", 1, 50, "Ally"),
    ("army_silver", "Army", "Silver Standard", "Be a member of a Silver or Gold Army.", 1, 100, "Silver Guard"),
    ("army_gold", "Army", "Golden Standard", "Be a member of a Gold Army.", 1, 200, "Gold Guard"),
    ("earth", "Worlds", "Earthbound", "Unlock Earth by collecting Cybertron's entire catalogue.", 1, 200, "Explorer"),
    ("mission_1", "Worlds", "On a Mission", "Claim a mission reward.", 1, 50, "Operative"),
    ("mission_10", "Worlds", "Mission Specialist", "Claim 10 mission rewards.", 10, 100, "Specialist"),
    ("mission_50", "Worlds", "Mission Master", "Claim 50 mission rewards.", 50, 250, "Mission Master"),
    ("bounty_create", "Bounties", "Bounty Board", "Publish a bounty.", 1, 50, "Broker"),
    ("bounty_claim", "Bounties", "Bounty Hunter", "Successfully claim a bounty.", 1, 50, "Hunter"),
    ("bounty_10", "Bounties", "Bounty Expert", "Complete 10 bounties as creator or claimer.", 10, 150, "Bounty Expert"),
    ("boss_join", "Boss Battles", "United Front", "Participate in a started Army Boss Battle.", 1, 100, "Vanguard"),
    ("boss_win", "Boss Battles", "Boss Slayer", "Defeat a shared Army boss.", 1, 250, "Boss Slayer"),
)
V2_ACH_BY_KEY = {item[0]: item for item in V2_ACHIEVEMENTS}


def v2_world_pool(world, rarity):
    if world == 1:
        return [name for name in V2_CYBERTRON_BOTS[rarity] if name in BOTS[rarity]]
    return [name for name in BOTS[rarity] if name not in V2_CYBERTRON_BOTS[rarity]]


def v2_create_tables(con):
    # All new state is additive. No existing tables or rows are reset.
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_worlds (
            player_id INTEGER PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
            selected_world INTEGER NOT NULL DEFAULT 1 CHECK (selected_world IN (1, 2)),
            earth_unlocked BOOLEAN NOT NULL DEFAULT FALSE
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_hangars (
            player_id INTEGER PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
            bots JSONB NOT NULL DEFAULT '[]'::jsonb
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_achievement_progress (
            player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            achievement TEXT NOT NULL,
            progress INTEGER NOT NULL CHECK (progress >= 0),
            claimed BOOLEAN NOT NULL DEFAULT FALSE,
            PRIMARY KEY (player_id, achievement)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_mission_progress (
            player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            period TEXT NOT NULL,
            metric TEXT NOT NULL,
            amount INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (player_id, period, metric)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_mission_claims (
            player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            period TEXT NOT NULL,
            mission TEXT NOT NULL,
            claimed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (player_id, period, mission)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_army_bosses (
            id SERIAL PRIMARY KEY,
            army_id INTEGER NOT NULL REFERENCES armies(id) ON DELETE CASCADE,
            cycle TEXT NOT NULL,
            boss JSONB NOT NULL,
            status TEXT NOT NULL DEFAULT 'preparing'
                CHECK (status IN ('preparing','running','victory','defeat')),
            started_at DOUBLE PRECISION,
            ended_at DOUBLE PRECISION,
            combatants JSONB NOT NULL DEFAULT '[]'::jsonb,
            boss_hp DOUBLE PRECISION,
            UNIQUE (army_id, cycle)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_raid_totals (
            player_id INTEGER PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
            wins BIGINT NOT NULL DEFAULT 0,
            level10 BIGINT NOT NULL DEFAULT 0
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_boss_teams (
            battle_id INTEGER NOT NULL REFERENCES v2_army_bosses(id) ON DELETE CASCADE,
            player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            team JSONB NOT NULL,
            PRIMARY KEY (battle_id, player_id)
        )
    """)
    # Personal participation persists even if an Army later disbands.
    # This is also the once-per-week eligibility and payout ledger.
    con.execute("""
        CREATE TABLE IF NOT EXISTS v2_boss_participation (
            player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            cycle TEXT NOT NULL,
            battle_id INTEGER NOT NULL,
            army_id INTEGER NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('running','victory','defeat','cancelled')),
            started_at DOUBLE PRECISION NOT NULL,
            reward INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (player_id, cycle)
        )
    """)
    con.execute("CREATE INDEX IF NOT EXISTS v2_boss_running_idx ON v2_army_bosses(status, army_id)")
    con.execute("CREATE INDEX IF NOT EXISTS v2_boss_part_battle_idx ON v2_boss_participation(battle_id)")


@app.on_event("startup")
def startup_v2_database():
    with db() as con:
        v2_create_tables(con)


def v2_save_progress(con, player_id, values):
    progress = [{"achievement": key, "progress": min(int(value), V2_ACH_BY_KEY[key][4])}
                for key, value in values.items() if value > 0]
    if not progress:
        return
    con.execute("""
        INSERT INTO v2_achievement_progress (player_id, achievement, progress)
        SELECT %s, x.achievement, x.progress
        FROM jsonb_to_recordset(%s) AS x(achievement TEXT, progress INTEGER)
        WHERE NOT EXISTS (
            SELECT 1 FROM v2_achievement_progress old
            WHERE old.player_id = %s AND old.achievement = x.achievement AND old.progress >= x.progress
        )
        ORDER BY x.achievement
        ON CONFLICT (player_id, achievement) DO UPDATE
        SET progress = GREATEST(v2_achievement_progress.progress, EXCLUDED.progress)
        WHERE v2_achievement_progress.progress < EXCLUDED.progress
    """, (player_id, Jsonb(progress), player_id))


def v2_collection_checkpoint(con, player_id, owned=None):
    if owned is None:
        owned = get_collection(con, player_id)
    names = {r["transformer"] for r in owned if r["quantity"] > 0}
    total = sum(r["quantity"] for r in owned)
    required = {n for group in V2_CYBERTRON_BOTS.values() for n in group}
    world = con.execute("SELECT selected_world, earth_unlocked FROM v2_worlds WHERE player_id = %s",
                        (player_id,)).fetchone()
    unlocked = bool(world and world["earth_unlocked"])
    if not unlocked and required.issubset(names):
        con.execute("""
            INSERT INTO v2_worlds (player_id, earth_unlocked) VALUES (%s, TRUE)
            ON CONFLICT (player_id) DO UPDATE SET earth_unlocked = TRUE
        """, (player_id,))
        unlocked = True
    v2_save_progress(con, player_id, {
        "collection_25": total, "collection_50": total, "collection_100": total,
        "unique_20": len(names), "unique_40": len(names),
        "mythic": any(r["rarity"] == "Mythic" and r["quantity"] > 0 for r in owned),
        "godly": any(r["rarity"] == "Godly" and r["quantity"] > 0 for r in owned),
        "earth": unlocked
    })
    return {"selected_world": world["selected_world"] if world else 1,
            "earth_unlocked": unlocked, "owned_names": names}


def v2_selected_world(con, player_id):
    row = con.execute("SELECT selected_world, earth_unlocked FROM v2_worlds WHERE player_id = %s",
                      (player_id,)).fetchone()
    return 2 if row and row["earth_unlocked"] and row["selected_world"] == 2 else 1


def v2_world_view(con, player_id):
    state = v2_collection_checkpoint(con, player_id)
    worlds = []
    for world, title in V2_WORLD_NAMES.items():
        catalogue = [{"name": n, "rarity": r, "owned": n in state["owned_names"]}
                     for r in BOTS for n in v2_world_pool(world, r)]
        worlds.append({"id": world, "name": title, "unlocked": world == 1 or state["earth_unlocked"],
                       "catalogue": catalogue, "owned": sum(x["owned"] for x in catalogue)})
    return {"selected_world": state["selected_world"], "worlds": worlds}


class V2WorldRequest(BaseModel):
    world: int = Field(ge=1, le=2)


@app.get("/api/v1/worlds")
def v2_worlds(player=Depends(current_player)):
    with db() as con:
        return v2_world_view(con, player["id"])


@app.post("/api/v1/worlds/select")
def v2_select_world(data: V2WorldRequest, player=Depends(current_player)):
    with db() as con:
        state = v2_collection_checkpoint(con, player["id"])
        if data.world == 2 and not state["earth_unlocked"]:
            raise HTTPException(403, "Collect every Cybertron Transformer to unlock Earth.")
        con.execute("""
            INSERT INTO v2_worlds (player_id, selected_world, earth_unlocked)
            VALUES (%s, %s, %s)
            ON CONFLICT (player_id) DO UPDATE SET selected_world = EXCLUDED.selected_world
        """, (player["id"], data.world, state["earth_unlocked"]))
        return v2_world_view(con, player["id"])


# ---------- Daily and weekly missions ----------
def v2_periods(now=None):
    date = datetime.fromtimestamp(time.time() if now is None else now, timezone.utc).date()
    monday = date - timedelta(days=date.weekday())
    return [
        ("daily", "D:" + date.isoformat(), (date + timedelta(days=1)).isoformat()),
        ("weekly", "W:" + monday.isoformat(), (monday + timedelta(days=7)).isoformat())
    ]


def v2_activity(con, player_id, metrics, now=None):
    # Only actual, committed actions after unlocking Earth count.
    state = con.execute("SELECT earth_unlocked FROM v2_worlds WHERE player_id = %s",
                        (player_id,)).fetchone()
    if not state or not state["earth_unlocked"]:
        if not v2_collection_checkpoint(con, player_id)["earth_unlocked"]:
            return
    for _, period, _ in v2_periods(now):
        values = [{"metric": k, "amount": int(v)} for k, v in sorted(metrics.items()) if v > 0]
        if values:
            con.execute("""
                INSERT INTO v2_mission_progress (player_id, period, metric, amount)
                SELECT %s, %s, x.metric, x.amount
                FROM jsonb_to_recordset(%s) AS x(metric TEXT, amount INTEGER)
                ORDER BY x.metric
                ON CONFLICT (player_id, period, metric)
                DO UPDATE SET amount = v2_mission_progress.amount + EXCLUDED.amount
            """, (player_id, period, Jsonb(values)))


def v2_spin_activity(con, player_id, world, results):
    metrics = Counter({"spins": len(results), "earth_spins" if world == 2 else "cybertron_spins": len(results)})
    for item in results:
        metrics["spin_" + item["rarity"]] += 1
    v2_activity(con, player_id, metrics)


# Each cycle picks 25 daily and 25 weekly missions from larger pools.
# Stable period-based rotation is identical across devices/restarts.
def v2_mission_defs(kind, period):
    scale = 1 if kind == "daily" else 5
    families = [
        ("spins", "Open {n} capsules", [5, 10, 15, 20, 30, 40, 50]),
        ("earth_spins", "Open {n} capsules on Earth", [5, 10, 15, 20, 30, 40]),
        ("cybertron_spins", "Open {n} capsules on Cybertron", [5, 10, 15, 20]),
        ("spin_Common", "Spin {n} Common Transformers", [2, 4, 6, 8, 10]),
        ("spin_Rare", "Spin {n} Rare Transformers", [1, 2, 3, 4, 5]),
        ("spin_Epic", "Spin {n} Epic Transformers", [1, 2, 3, 4, 5]),
        ("spin_Legendary", "Spin {n} Legendary Transformers", [1, 2, 3]),
        ("spin_Mythic", "Spin {n} Mythic Transformers", [1, 2]),
        ("spin_Godly", "Spin {n} Godly Transformers", [1]),
        ("hourly", "Claim {n} hourly Energon rewards", [1, 2, 3, 4]),
        ("raid_wins", "Win {n} Army raids", [1, 2, 3, 5]),
        ("raid_advanced", "Win {n} raids at level 6 or above", [1, 2, 3]),
    ]
    pool = []
    for metric, label, targets in families:
        for target in targets:
            n = target * scale
            pool.append({"id": metric + ":" + str(n), "metric": metric,
                         "target": n, "name": label.format(n=n)})
    pool.append({"id": "quiz:" + str(scale), "metric": "quiz", "target": scale,
                 "name": "Complete " + str(scale) + " perfect rewarded daily quizzes"})
    rng = random.Random("V2-missions-" + period)
    rng.shuffle(pool)
    return pool[:25]


def v2_mission_view(con, player_id, now=None):
    state = v2_collection_checkpoint(con, player_id)
    if not state["earth_unlocked"]:
        return {"unlocked": False, "missions": []}
    missions = []
    for kind, period, resets in v2_periods(now):
        counts = {r["metric"]: r["amount"] for r in con.execute("""
            SELECT metric, amount FROM v2_mission_progress WHERE player_id = %s AND period = %s
        """, (player_id, period)).fetchall()}
        claimed = {r["mission"] for r in con.execute("""
            SELECT mission FROM v2_mission_claims WHERE player_id = %s AND period = %s
        """, (player_id, period)).fetchall()}
        for item in v2_mission_defs(kind, period):
            amount = counts.get(item["metric"], 0)
            missions.append({**item, "kind": kind, "period": period, "resets": resets,
                             "progress": min(amount, item["target"]), "complete": amount >= item["target"],
                             "claimed": item["id"] in claimed, "reward": V2_MISSION_REWARD})
    return {"unlocked": True, "missions": missions}


class V2MissionClaim(BaseModel):
    period: str = Field(max_length=16)
    mission: str = Field(max_length=80)


@app.get("/api/v1/missions")
def v2_missions(player=Depends(current_player)):
    with db() as con:
        return v2_mission_view(con, player["id"])


@app.post("/api/v1/missions/claim")
def v2_claim_mission(data: V2MissionClaim, player=Depends(current_player)):
    pid = player["id"]
    with db() as con:
        con.execute("SELECT id FROM players WHERE id = %s FOR UPDATE", (pid,))
        view = v2_mission_view(con, pid)
        mission = next((m for m in view["missions"] if m["period"] == data.period and m["id"] == data.mission), None)
        if not mission or not mission["complete"]:
            raise HTTPException(400, "That mission is locked, expired or incomplete.")
        inserted = con.execute("""
            INSERT INTO v2_mission_claims(player_id, period, mission) VALUES (%s,%s,%s)
            ON CONFLICT DO NOTHING RETURNING mission
        """, (pid, data.period, data.mission)).fetchone()
        if not inserted:
            raise HTTPException(409, "Mission reward already claimed.")
        balance = con.execute("UPDATE players SET energon = energon + %s WHERE id = %s RETURNING energon",
                              (V2_MISSION_REWARD, pid)).fetchone()["energon"]
        count = con.execute("SELECT COUNT(*) AS n FROM v2_mission_claims WHERE player_id=%s", (pid,)).fetchone()["n"]
        v2_save_progress(con, pid, {"mission_1": count, "mission_10": count, "mission_50": count})
        return {"energon": balance, "message": "Mission complete! +50 Energon."}


# ---------- Achievements ----------
def v2_raid_progress(con, pid):
    row = v2_raid_totals(con,pid)
    v2_save_progress(con,pid,{"raid_1":row["wins"],"raid_10":row["wins"],
                            "raid_50":row["wins"],"raid_level10":row["level10"]})


def v2_bounty_progress(con, pid):
    row = con.execute("""
        SELECT COUNT(*) FILTER (WHERE creator_id=%s) AS made,
               COUNT(*) FILTER (WHERE claimer_id=%s AND status='Completed') AS claimed,
               COUNT(*) FILTER (WHERE status='Completed') AS completed
        FROM transformer_bounties WHERE creator_id=%s OR claimer_id=%s
    """, (pid, pid, pid, pid)).fetchone()
    v2_save_progress(con, pid, {"bounty_create": row["made"], "bounty_claim": row["claimed"],
                               "bounty_10": row["completed"]})


def v2_rank_progress(con, pid, rank):
    v2_save_progress(con, pid, {"army_join": 1, "army_silver": rank in ("Silver","Gold"),
                               "army_gold": rank == "Gold"})


def v2_sync_achievements(con, pid):
    v2_collection_checkpoint(con, pid)
    v2_raid_progress(con, pid)
    v2_bounty_progress(con, pid)
    member = army_member(con, pid)
    if member:
        v2_rank_progress(con, pid, member["rank"])
    count = con.execute("SELECT COUNT(*) AS n FROM v2_mission_claims WHERE player_id=%s", (pid,)).fetchone()["n"]
    boss = con.execute("""
        SELECT COUNT(*) AS joined, COUNT(*) FILTER (WHERE status='victory') AS wins
        FROM v2_boss_participation WHERE player_id=%s
    """, (pid,)).fetchone()
    v2_save_progress(con, pid, {"mission_1": count, "mission_10": count, "mission_50": count,
                               "boss_join": boss["joined"], "boss_win": boss["wins"]})


def v2_achievement_view(con, pid):
    rows = {r["achievement"]: r for r in con.execute("""
        SELECT achievement, progress, claimed FROM v2_achievement_progress WHERE player_id=%s
    """, (pid,)).fetchall()}
    result = []
    for key, category, name, description, target, reward, title in V2_ACHIEVEMENTS:
        row = rows.get(key, {})
        amount = min(target, row.get("progress", 0))
        result.append({"id": key, "category": category, "name": name, "description": description,
                       "progress": amount, "target": target, "complete": amount >= target,
                       "claimed": row.get("claimed", False), "reward": reward, "title": title})
    return result


@app.get("/api/v1/achievements")
def v2_achievements(player=Depends(current_player)):
    with db() as con:
        v2_sync_achievements(con, player["id"])
        return {"achievements": v2_achievement_view(con, player["id"])}


@app.post("/api/v1/achievements/{achievement}/claim")
def v2_claim_achievement(achievement: str, player=Depends(current_player)):
    definition = V2_ACH_BY_KEY.get(achievement)
    if not definition:
        raise HTTPException(404, "Achievement not found.")
    pid = player["id"]
    with db() as con:
        con.execute("SELECT id FROM players WHERE id=%s FOR UPDATE", (pid,))
        v2_sync_achievements(con, pid)
        row = con.execute("""
            UPDATE v2_achievement_progress SET claimed=TRUE
            WHERE player_id=%s AND achievement=%s AND progress >= %s AND NOT claimed
            RETURNING achievement
        """, (pid, achievement, definition[4])).fetchone()
        if not row:
            raise HTTPException(400, "Achievement incomplete or reward already claimed.")
        balance = con.execute("UPDATE players SET energon=energon+%s WHERE id=%s RETURNING energon",
                              (definition[5], pid)).fetchone()["energon"]
        return {"energon": balance, "message": f"Achievement claimed! +{definition[5]} Energon."}


# ---------- Personal public Hangars ----------
class V2HangarRequest(BaseModel):
    bots: list[str] = Field(max_length=5)


def v2_hangar_view(con, pid):
    p = con.execute("""
        SELECT p.username, a.name AS army_name, a.rank AS army_rank
        FROM players p LEFT JOIN army_members m ON m.player_id=p.id
        LEFT JOIN armies a ON a.id=m.army_id WHERE p.id=%s
    """, (pid,)).fetchone()
    if not p:
        raise HTTPException(404, "Player not found.")
    row = con.execute("SELECT bots FROM v2_hangars WHERE player_id=%s", (pid,)).fetchone()
    owned = {x["transformer"]: x for x in get_collection(con, pid) if x["quantity"] > 0}
    bots = [{"name": n, "rarity": owned[n]["rarity"]} for n in (row["bots"] if row else []) if n in owned]
    earned = [a for a in v2_achievement_view(con, pid) if a["complete"]]
    return {**p, "bots": bots, "badges": [{"name": a["name"], "title": a["title"]} for a in earned]}


@app.get("/api/v1/hangars/me")
def v2_my_hangar(player=Depends(current_player)):
    with db() as con:
        v2_sync_achievements(con, player["id"])
        return {"hangar": v2_hangar_view(con, player["id"]), "owned": get_collection(con, player["id"])}


@app.post("/api/v1/hangars/me")
def v2_save_hangar(data: V2HangarRequest, player=Depends(current_player)):
    if len(set(data.bots)) != len(data.bots):
        raise HTTPException(400, "Choose different Transformers for your display slots.")
    with db() as con:
        for name in sorted(data.bots):
            if not rarity_of(name) or not bounty_lock_owned(con, player["id"], name):
                raise HTTPException(400, f"You do not own {name}.")
        con.execute("""
            INSERT INTO v2_hangars (player_id,bots) VALUES (%s,%s)
            ON CONFLICT (player_id) DO UPDATE SET bots=EXCLUDED.bots
        """, (player["id"], Jsonb(data.bots)))
        return {"hangar": v2_hangar_view(con, player["id"]), "message": "Hangar saved."}


@app.get("/api/v1/hangars/search")
def v2_find_hangars(q: str = "", player=Depends(current_player)):
    with db() as con:
        players = con.execute("""
            SELECT username FROM players WHERE strpos(lower(username), lower(%s)) > 0
            ORDER BY username LIMIT 50
        """, (q[:20],)).fetchall()
        return {"players": players}


@app.get("/api/v1/hangars/visit/{username}")
def v2_visit_hangar(username: str, player=Depends(current_player)):
    with db() as con:
        row = con.execute("SELECT id FROM players WHERE username=%s", (username,)).fetchone()
        if not row:
            raise HTTPException(404, "Player not found.")
        v2_sync_achievements(con, row["id"])
        return {"hangar": v2_hangar_view(con, row["id"])}


# ---------- Shared weekly Army Boss Battles ----------
def v2_boss_cycle(now=None):
    return v2_periods(now)[1][1]


def v2_boss_config(cycle):
    return V2_BOSSES[int(hashlib.sha256(cycle.encode()).hexdigest(), 16) % len(V2_BOSSES)].copy()


def v2_boss_bot(name, pid, username, index, boss):
    strength, speed, intelligence, durability, firepower = PROFILE_STATS[name]
    return {"name": name, "player_id": pid, "username": username, "index": index,
            "max_hp": 100 + durability * 3,
            "damage_per_hour": round((strength + firepower) * .8 + speed * .25 + intelligence * .15, 3),
            "incoming_per_hour": round(boss["attack_per_hour"] * (1 - durability / 200), 3)}


def v2_boss_combat(row, now):
    # All bots attack concurrently from the same start timestamp.
    # Integrate each bot's damage up to its defeat time or the common deadline.
    boss = row["boss"]
    bots = row["combatants"]
    elapsed = max(0, min(V2_BOSS_DURATION, now - row["started_at"])) / 3600
    lifetimes = [b["max_hp"] / b["incoming_per_hour"] for b in bots]
    limit = min(elapsed, max(lifetimes, default=0))
    def dealt(hours):
        return sum(b["damage_per_hour"] * min(hours, life) for b, life in zip(bots, lifetimes))
    status = "running"
    if dealt(limit) >= boss["health"]:
        lo, hi = 0.0, limit
        for _ in range(48):
            mid = (lo + hi) / 2
            if dealt(mid) >= boss["health"]:
                hi = mid
            else:
                lo = mid
        limit = hi
        status = "victory"
    elif elapsed >= 24 or elapsed >= max(lifetimes, default=0):
        status = "defeat"
    damage = dealt(limit)
    ratio = min(1.0, boss["health"] / damage) if damage else 1.0
    fighters = [{**b, "hp": max(0, round(b["max_hp"] - b["incoming_per_hour"] * limit, 2)),
                 "damage": round(b["damage_per_hour"] * min(limit, life) * ratio, 2)}
                for b, life in zip(bots, lifetimes)]
    return {"status": status, "boss_hp": 0 if status == "victory" else max(0, boss["health"] - damage),
            "elapsed": limit * 3600, "fighters": fighters}


def v2_finish_boss(con, row, now):
    if row["status"] != "running":
        return row
    result = v2_boss_combat(row, now)
    if result["status"] == "running":
        return row
    status = result["status"]
    ended = row["started_at"] + result["elapsed"]
    # The Army and encounter are locked. Updating the participation ledger
    # and crediting every winning participant are in the same transaction.
    participants = con.execute("""
        UPDATE v2_boss_participation SET status=%s, reward=%s
        WHERE battle_id=%s AND status='running' RETURNING player_id
    """, (status, V2_BOSS_REWARD if status == "victory" else 0, row["id"])).fetchall()
    for p in sorted(participants, key=lambda x: x["player_id"]):
        pid = p["player_id"]
        if status == "victory":
            con.execute("UPDATE players SET army_tokens=army_tokens+%s WHERE id=%s", (V2_BOSS_REWARD, pid))
            v2_save_progress(con, pid, {"boss_win": 1})
    con.execute("UPDATE v2_army_bosses SET status=%s, ended_at=%s, boss_hp=%s WHERE id=%s",
                (status, ended, result["boss_hp"], row["id"]))
    return {**row, "status": status, "ended_at": ended, "boss_hp": result["boss_hp"]}


def v2_boss_latest(con, army_id, now):
    last = con.execute("""
        SELECT * FROM v2_army_bosses WHERE army_id=%s ORDER BY id DESC LIMIT 1 FOR UPDATE
    """, (army_id,)).fetchone()
    if last and last["status"] == "running":
        last = v2_finish_boss(con, last, now)
    return last


def v2_boss_current(con, army_id, now):
    cycle = v2_boss_cycle(now)
    last = v2_boss_latest(con, army_id, now)
    if last and (last["cycle"] == cycle or last["status"] == "running" or
                 (last["started_at"] and now < last["started_at"] + V2_BOSS_COOLDOWN)):
        return last
    if last and last["status"] == "preparing":
        # Carry preparation into the new week's encounter without losing submitted teams.
        return con.execute("""
            UPDATE v2_army_bosses SET cycle=%s, boss=%s, boss_hp=%s
            WHERE id=%s RETURNING *
        """, (cycle, Jsonb(v2_boss_config(cycle)), v2_boss_config(cycle)["health"], last["id"])).fetchone()
    boss = v2_boss_config(cycle)
    return con.execute("""
        INSERT INTO v2_army_bosses (army_id,cycle,boss,boss_hp) VALUES (%s,%s,%s,%s) RETURNING *
    """, (army_id, cycle, Jsonb(boss), boss["health"])).fetchone()


def v2_boss_view(con, row, member, pid, now):
    teams = con.execute("""
        SELECT t.player_id,p.username,t.team
        FROM v2_boss_teams t JOIN players p ON p.id=t.player_id
        JOIN army_members m ON m.player_id=t.player_id AND m.army_id=%s
        WHERE t.battle_id=%s ORDER BY p.username
    """, (member["army_id"], row["id"])).fetchall() if row["status"] == "preparing" else []
    combat = None
    if row["started_at"] is not None:
        combat = v2_boss_combat(row, row["ended_at"] if row["ended_at"] is not None else now)
        combat["status"] = row["status"]
        if row["status"] == "victory":
            combat["boss_hp"] = 0
    history = con.execute("""
        SELECT id,cycle,boss,status,started_at,ended_at,boss_hp,combatants
        FROM v2_army_bosses WHERE army_id=%s AND status IN ('victory','defeat')
        ORDER BY id DESC LIMIT 10
    """, (member["army_id"],)).fetchall()
    summaries = []
    for h in history:
        summaries.append({"name": h["boss"]["name"], "cycle": h["cycle"], "status": h["status"],
                          "participants": len({b["player_id"] for b in h["combatants"]}),
                          "transformers": len(h["combatants"]), "damage": round(h["boss"]["health"]-h["boss_hp"]),
                          "reward_each": V2_BOSS_REWARD if h["status"]=="victory" else 0,
                          "teams": [{"username": u, "bots": [b["name"] for b in h["combatants"] if b["username"] == u]}
                                    for u in sorted({b["username"] for b in h["combatants"]})]})
    return {"id": row["id"], "cycle": row["cycle"], "boss": row["boss"], "status": row["status"],
            "teams": teams, "combat": combat, "role": member["role"], "reward": V2_BOSS_REWARD,
            "remaining": max(0, V2_BOSS_DURATION - (now-row["started_at"])) if row["status"]=="running" else 0,
            "next_start": row["started_at"] + V2_BOSS_COOLDOWN if row["started_at"] is not None else None,
            "my_team": next((t["team"] for t in teams if t["player_id"]==pid), []),
            "owned": get_collection(con, pid) if row["status"]=="preparing" else [],
            "history": summaries}


class V2BossTeam(BaseModel):
    battle_id: int
    team: list[str] = Field(min_length=5, max_length=5)


class V2BossStart(BaseModel):
    battle_id: int


def v2_validate_boss_team(con, pid, team):
    if len(team) != 5:
        return False
    for name, count in sorted(Counter(team).items()):
        if not rarity_of(name) or name not in PROFILE_STATS or not bounty_lock_owned(con, pid, name, count):
            return False
    return True


def v2_boss_player_available(con, pid, cycle, now):
    row = con.execute("""
        SELECT 1 FROM v2_boss_participation WHERE player_id=%s
        AND (cycle=%s OR started_at>%s) LIMIT 1
    """, (pid, cycle, now-V2_BOSS_COOLDOWN)).fetchone()
    return not row


@app.get("/api/v1/armies/boss")
def v2_get_boss(player=Depends(current_player)):
    with db() as con:
        member = require_army(con, player["id"], lock=True)
        now = time.time()
        row = v2_boss_current(con, member["army_id"], now)
        return v2_boss_view(con, row, member, player["id"], now)


@app.post("/api/v1/armies/boss/team")
def v2_submit_boss_team(data: V2BossTeam, player=Depends(current_player)):
    pid = player["id"]
    with db() as con:
        member = require_army(con, pid, lock=True)
        now = time.time()
        row = v2_boss_current(con, member["army_id"], now)
        if row["id"] != data.battle_id or row["status"] != "preparing":
            raise HTTPException(409, "This boss is no longer accepting teams.")
        if not v2_boss_player_available(con, pid, row["cycle"], now):
            raise HTTPException(400, "You can only participate in one boss battle per week.")
        if not v2_validate_boss_team(con, pid, data.team):
            raise HTTPException(400, "Choose exactly five owned Transformers, including enough copies of each.")
        con.execute("""
            INSERT INTO v2_boss_teams(battle_id, player_id, team) VALUES (%s,%s,%s)
            ON CONFLICT (battle_id,player_id) DO UPDATE SET team=EXCLUDED.team
        """, (row["id"], pid, Jsonb(data.team)))
        return {"message": "Team submitted. All five will fight together when the Leader starts."}


@app.post("/api/v1/armies/boss/start")
def v2_start_boss(data: V2BossStart, player=Depends(current_player)):
    with db() as con:
        member = require_army(con, player["id"], lock=True)
        require_army_leader(member)
        now = time.time()
        row = v2_boss_current(con, member["army_id"], now)
        if row["id"] != data.battle_id or row["status"] != "preparing":
            raise HTTPException(409, "This encounter has already started or ended.")
        teams = con.execute("""
            SELECT t.player_id,p.username,t.team FROM v2_boss_teams t
            JOIN army_members m ON m.player_id=t.player_id AND m.army_id=%s
            JOIN players p ON p.id=t.player_id
            WHERE t.battle_id=%s ORDER BY t.player_id
        """, (member["army_id"], row["id"])).fetchall()
        # Lock player rows in a stable order; a member cannot start with two Armies,
        # and the participation ledger blocks repeated weekly rewards.
        combatants = []
        excluded = []
        for t in teams:
            pid = t["player_id"]
            con.execute("SELECT id FROM players WHERE id=%s FOR UPDATE", (pid,))
            if not v2_boss_player_available(con, pid, row["cycle"], now) or not v2_validate_boss_team(con, pid, t["team"]):
                excluded.append(t["username"])
                continue
            joined = con.execute("""
                INSERT INTO v2_boss_participation(player_id,cycle,battle_id,army_id,status,started_at)
                VALUES (%s,%s,%s,%s,'running',%s)
                ON CONFLICT DO NOTHING RETURNING player_id
            """, (pid, row["cycle"], row["id"], member["army_id"], now)).fetchone()
            if not joined:
                excluded.append(t["username"])
                continue
            combatants.extend(v2_boss_bot(name, pid, t["username"], i, row["boss"]) for i,name in enumerate(t["team"]))
            v2_save_progress(con, pid, {"boss_join": 1})
        if not combatants:
            raise HTTPException(400, "No eligible teams. Members must submit five Transformers they still own.")
        con.execute("""
            UPDATE v2_army_bosses SET status='running', started_at=%s, combatants=%s WHERE id=%s
        """, (now, Jsonb(combatants), row["id"]))
        return {"message": f"Boss battle started with {len(combatants)} Transformers."
                + (" Ineligible teams skipped: " + ", ".join(excluded) if excluded else "")}


def v2_boss_disband(con, army_id):
    # A disbanded Army's encounter data cascades away, but earned personal
    # achievements and the reward ledger survive. Unfinished fights cancel.
    row = v2_boss_latest(con, army_id, time.time())
    if row and row["status"] == "running":
        con.execute("UPDATE v2_boss_participation SET status='cancelled' WHERE battle_id=%s AND status='running'",
                    (row["id"],))


def v2_settle_bosses():
    # Periodic server settlement. On sleeping hosts the next poll catches up
    # analytically from the stored timestamp, without client-side rewards.
    with db() as con:
        ids = con.execute("SELECT DISTINCT army_id FROM v2_army_bosses WHERE status='running'").fetchall()
    for item in ids:
        try:
            with db() as con:
                guard = con.execute("SELECT id FROM armies WHERE id=%s FOR UPDATE", (item["army_id"],)).fetchone()
                if guard:
                    v2_boss_latest(con, item["army_id"], time.time())
        except Exception:
            logging.getLogger("uvicorn.error").exception("V2 boss settlement failed")


async def v2_boss_worker():
    # Catch writes made by a retiring instance during the rolling deploy.
    catch_up_at = time.monotonic()+90
    while True:
        try:
            await asyncio.to_thread(v2_settle_bosses)
            if catch_up_at and time.monotonic()>=catch_up_at:
                await asyncio.to_thread(v241_upgrade,"v241_earth_catch_up")
                catch_up_at=None
        except Exception:
            logging.getLogger("uvicorn.error").exception("V2 boss worker failed")
        await asyncio.sleep(60)


@app.on_event("startup")
async def start_v2_boss_worker():
    app.state.v2_boss_task = asyncio.create_task(v2_boss_worker())


@app.on_event("shutdown")
async def stop_v2_boss_worker():
    task = getattr(app.state, "v2_boss_task", None)
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


def v2_raid_totals(con, pid):
    # Bootstrap exactly once from existing raid history before new wins.
    con.execute("""
        INSERT INTO v2_raid_totals(player_id,wins,level10)
        SELECT %s,COUNT(*) FILTER (WHERE won),COUNT(*) FILTER (WHERE won AND raid_level=10)
        FROM army_raid_history WHERE player_id=%s
        ON CONFLICT DO NOTHING
    """, (pid,pid))
    return con.execute("SELECT wins,level10 FROM v2_raid_totals WHERE player_id=%s", (pid,)).fetchone()


def v2_record_raid_win(con, pid, level):
    v2_raid_totals(con, pid)
    row=con.execute("""
        UPDATE v2_raid_totals SET wins=wins+1,level10=level10+%s
        WHERE player_id=%s RETURNING wins,level10
    """, (int(level==10),pid)).fetchone()
    v2_save_progress(con,pid,{"raid_1":row["wins"],"raid_10":row["wins"],
                            "raid_50":row["wins"],"raid_level10":row["level10"]})


def v2_before_disband(con, army_id):
    for p in con.execute("SELECT DISTINCT player_id FROM army_raid_history WHERE army_id=%s ORDER BY player_id",
                         (army_id,)).fetchall():
        v2_raid_progress(con,p["player_id"])
    for p in con.execute("""
        SELECT m.player_id,a.rank FROM army_members m JOIN armies a ON a.id=m.army_id
        WHERE m.army_id=%s ORDER BY m.player_id
    """,(army_id,)).fetchall():
        v2_rank_progress(con,p["player_id"],p["rank"])
    v2_boss_disband(con,army_id)


# V2.2 Collection Sets. Stable keys preserve the award if a set is renamed.
V22_CATALOGUE = tuple(n for group in BOTS.values() for n in group)
V22_DECEPTICONS = (
    "Spyglass", "Spectro", "Skywarp", "Thundercracker", "Viewfinder",
    "Shockwave", "Soundwave", "Blitzwing", "Megatron", "Starscream", "Sixshot", "Galvatron"
)
# Unicron is independent. Metroplex belongs to the Autobots.
V22_AUTOBOTS = tuple(n for n in V22_CATALOGUE if n not in V22_DECEPTICONS and n != "Unicron")
V22_SETS = (
    ("autobots", "Autobots", 1500, V22_AUTOBOTS),
    ("decepticons", "Decepticons", 1500, V22_DECEPTICONS),
    ("seekers", "Seekers", 300, ("Starscream", "Skywarp", "Thundercracker")),
    ("reflector", "Reflector", 250, ("Spyglass", "Spectro", "Viewfinder")),
    ("triple", "Triple Changers", 300, ("Springer", "Blitzwing")),
    ("rivals", "Prime Rivals", 500, ("Optimus Prime", "Megatron")),
    ("titans", "Titans", 2000, ("Unicron", "Metroplex")),
    ("cybertron", "Cybertron Completionist", 2500,
     tuple(n for r in BOTS for n in v2_world_pool(1, r))),
    ("earth", "Earth Completionist", 2500,
     tuple(n for r in BOTS for n in v2_world_pool(2, r))),
    ("ultimate", "Ultimate Collector", 5000, V22_CATALOGUE),
    ("aurora5", "Earth Reinforcements", 1000, EARTH_FIVE),
)


def v22_award(con, pid, names):
    # Insert and credit in the caller's transaction. Only rows newly inserted
    # by this transaction can contribute to the player's balance.
    eligible = [(k, amount) for k, _, amount, required in V22_SETS
                if required and names.issuperset(required)]
    if not eligible:
        return 0
    values = ",".join(["(%s,%s,%s)"] * len(eligible))
    params = tuple(value for k, amount in eligible for value in (pid, k, amount))
    inserted = con.execute(
        "INSERT INTO v22_set_rewards (player_id,set_key,energon) VALUES " + values +
        " ON CONFLICT (player_id,set_key) DO NOTHING RETURNING energon", params
    ).fetchall()
    earned = sum(r["energon"] for r in inserted)
    if earned:
        con.execute("UPDATE players SET energon=energon+%s WHERE id=%s", (earned, pid))
    return earned


def v22_after_gain(con, pid):
    # Serialize simultaneous gains before reading the updated inventory.
    con.execute("SELECT id FROM players WHERE id=%s FOR NO KEY UPDATE", (pid,))
    owned = get_collection(con, pid)
    state = v2_collection_checkpoint(con, pid, owned)
    return v22_award(con, pid, state["owned_names"])


# Preserve the v2.4 save slots, including duplicate copies and pending exchanges.
V241_NAMES = dict(zip(("Kitewire","Tideforge","Polarflare","Riftmantle","Echoquill"), EARTH_FIVE))

def v241_payload(column, value):
    def names(items):
        return [V241_NAMES.get(n,n) for n in items]
    def fighters(items):
        return [{**b, "name": V241_NAMES.get(b["name"],b["name"])} for b in items]
    if column == "combatants":
        return fighters(value)
    if column == "state":
        changed = dict(value, team=names(value["team"]), bots=fighters(value["bots"]))
        for old, new in V241_NAMES.items():
            if changed.get("message","").startswith(old+" "):
                changed["message"] = new + changed["message"][len(old):]
        return changed
    return names(value)

def v241_convert(con):
    for old, new in V241_NAMES.items():
        con.execute("""
            INSERT INTO collection (player_id, transformer, rarity, quantity)
            SELECT player_id, %s, rarity, quantity FROM collection WHERE transformer=%s
            ON CONFLICT (player_id, transformer) DO UPDATE
            SET quantity=collection.quantity + excluded.quantity
        """,(new,old))
        con.execute("DELETE FROM collection WHERE transformer=%s",(old,))
        for table, col in (("trade_listings","transformer"), ("trade_offers","transformer"),
                           ("transformer_bounties","requested_transformer"),("transformer_bounties","selected_reward")):
            con.execute(f"UPDATE {table} SET {col}=%s WHERE {col}=%s",(new,old))
    # Only change bot fields, never a username matching an old bot name.
    for table, keys, col in (
        ("trade_offers","id","transformers"), ("transformer_bounties","id","rewards"),
        ("army_raid_history","id","team"), ("army_raid_battles","player_id","state"),
        ("v2_hangars","player_id","bots"), ("v2_boss_teams","battle_id player_id","team"),
        ("v2_army_bosses","id","combatants")):
        fields=keys.split()
        filt=" OR ".join(f"CAST({col} AS TEXT) LIKE %s" for _ in V241_NAMES)
        rows=con.execute(f"SELECT {','.join(fields)}, {col} FROM {table} WHERE {filt} FOR UPDATE",
                         tuple('%'+n+'%' for n in V241_NAMES)).fetchall()
        where=" AND ".join(f"{k}=%s" for k in fields)
        for row in rows:
            updated=v241_payload(col,row[col])
            if updated != row[col]:
                con.execute(f"UPDATE {table} SET {col}=%s WHERE {where}",
                            (Jsonb(updated), *(row[k] for k in fields)))

def v241_upgrade(key):
    with db() as con:
        if con.execute("""INSERT INTO app_migrations(migration_key) VALUES (%s)
                          ON CONFLICT DO NOTHING RETURNING migration_key""",(key,)).fetchone():
            con.execute("LOCK TABLE collection IN SHARE ROW EXCLUSIVE MODE")
            v241_convert(con)

@app.on_event("startup")
def v241_upgrade_roster():
    v241_upgrade("v241_earth_roster")


@app.on_event("startup")
def startup_v22_sets():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS v22_set_rewards (
                player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
                set_key TEXT NOT NULL,
                energon INTEGER NOT NULL CHECK (energon > 0),
                earned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                PRIMARY KEY (player_id, set_key)
            )
        """)
        first = con.execute("""
            INSERT INTO app_migrations(migration_key) VALUES (%s)
            ON CONFLICT DO NOTHING RETURNING migration_key
        """, ("v22_collection_sets_initial_credit",)).fetchone()
        if first:
            rows = con.execute("""
                SELECT player_id, array_agg(transformer) AS names
                FROM collection WHERE quantity > 0 GROUP BY player_id ORDER BY player_id
            """).fetchall()
            for row in rows:
                v22_award(con, row["player_id"], set(row["names"]))


def v22_summary(items, ledger):
    counts = {r["transformer"]: r["quantity"] for r in items if r["quantity"] > 0}
    names = set(counts).intersection(V22_CATALOGUE)
    paid = {r["set_key"]: r["energon"] for r in ledger}
    sets = []
    for key, label, reward, required in V22_SETS:
        sets.append({"name": label, "reward": paid.get(key, reward), "completed": key in paid,
                     "owned": [n for n in required if n in names],
                     "missing": [n for n in required if n not in names]})
    rarity = [{"name": r, "owned": len(names.intersection(pool)), "size": len(pool),
               "copies": sum(counts.get(n, 0) for n in pool)} for r, pool in BOTS.items()]
    return {"total": sum(counts.values()), "unique": len(names), "size": len(V22_CATALOGUE),
            "rarity": rarity, "sets": sets, "earned": sum(paid.values())}
