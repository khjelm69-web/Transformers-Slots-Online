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

from fastapi import Request, Response, FastAPI, HTTPException, Depends
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field


# ============================================================
# TRANSFORMERS SLOTS ONLINE V3.0
# ============================================================

app = FastAPI(title="Transformers Slots Online")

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

# Original two-world pools also define the established Army stock and set requirements.
LEGACY_BOTS = {r:tuple(names) for r,names in BOTS.items()}
V30_DATA = {
    "Clocker":    ("Common",    (45,86,65,48,45), "A quick starter who knows the best line through a crowded track."),
    "Brakedown":  ("Common",    (62,58,90,74,50), "A veteran racer who taught Clocker to read the road ahead."),
    "Ransack":    ("Rare",      (52,88,79,48,69), "A motorcycle racer who slips through narrow gaps."),
    "Crumplezone":("Rare",      (94,71,45,93,80), "Ransack’s teammate favours a heavy chassis that can take a hit."),
    "Dirt Boss":  ("Epic",      (89,77,65,96,80), "An off-road specialist who holds his line in the dunes."),
    "Road Rocket":("Epic",      (66,94,86,62,70), "A motorcycle racer who can find a shortcut in a maze of turns."),
    "Hot Shot":   ("Legendary", (80,97,83,78,84), "An ambitious challenger who came to Velocitron to race Override."),
    "Scourge":    ("Legendary", (97,79,86,98,93), "A heavy contender in the Speedia 500 who powers through rough terrain."),
    "Blurr":      ("Mythic",    (71,100,95,76,82),"A lightning-fast racer with a gift for timing the final sprint."),
    "Override":   ("Mythic",    (86,99,94,92,89), "Velocitron’s leader sets the pace on her home circuit.")
}
V30_NAMES=tuple(V30_DATA)
V30_POOL={r:tuple(n for n in V30_NAMES if V30_DATA[n][0]==r) for r in BOTS}
for _r,_names in V30_POOL.items():
    BOTS[_r].extend(_names)
for _n,(_, _stats,_desc) in V30_DATA.items():
    PROFILE_STATS[_n]=_stats
    PROFILE_DESCRIPTIONS[_n]=_desc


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


def web_cookie(request):
    return "ts_dev" if request.url.hostname in ("127.0.0.1","localhost","::1","testserver") else "__Host-ts"


def access_key(request):
    auth=request.headers.get("authorization","")
    if auth.lower().startswith("bearer "):
        return auth[7:]
    # Cookie authentication is only available to the same-origin game client.
    if request.headers.get("x-ts-game")=="1" and request.headers.get("sec-fetch-site","same-origin")=="same-origin":
        return request.cookies.get(web_cookie(request),"")
    return ""


def clear_cookie(request,response):
    name=web_cookie(request)
    response.delete_cookie(name,path="/",secure=name.startswith("__Host-"),httponly=True,samesite="strict")


def current_player(request: Request):
    key=access_key(request)
    if not key:
        raise HTTPException(401,"Sign in to play.")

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
            token_hash(key),
            time.time()
        )).fetchone()

    if not player:
        raise HTTPException(
            401,
            "Invalid or expired login. Please log in again."
        )

    expected=request.headers.get("x-ts-player")
    if expected and expected!=str(player["id"]):
        raise HTTPException(409,"Your signed-in account changed. Reload the game.")
    return player


# ============================================================
# REQUEST MODELS
# ============================================================

class AccountRequest(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(AccountRequest):
    remember: bool = False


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

        new_command(con,player["id"])

    return {"message": "Account created", "player": player}


@app.post("/api/v1/auth/login")
def login(data: LoginRequest, request: Request, response: Response):
    web=request.headers.get("x-ts-game")=="1"
    ttl=30*86400 if data.remember else 12*3600
    response.headers["Cache-Control"]="no-store"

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
            time.time()+ttl
        ))

        if web and access_key(request):
            con.execute("DELETE FROM tokens WHERE token_hash=%s",(token_hash(access_key(request)),))

    if web:
        name=web_cookie(request)
        response.set_cookie(name,token,httponly=True,secure=name.startswith("__Host-"),samesite="strict",
                            path="/",max_age=ttl if data.remember else None)
    return {
        **({} if web else {"token":token}),
        "player": {
            "id": player["id"],
            "username": player["username"],
            "energon": player["energon"]
        }
    }


@app.post("/api/v1/auth/logout")
def logout(request: Request,response: Response):
    key=access_key(request)
    if key:
        with db() as con:
            owner=con.execute("SELECT player_id FROM tokens WHERE token_hash=%s",(token_hash(key),)).fetchone()
            if owner and request.headers.get("x-ts-player",str(owner["player_id"]))!=str(owner["player_id"]):
                raise HTTPException(409,"Your signed-in account changed. Reload the game.")
            con.execute("DELETE FROM tokens WHERE token_hash=%s",(token_hash(key),))
        clear_cookie(request,response)
    return {"message":"Logged out"}


@app.get("/api/v1/player/me")
def me(player=Depends(current_player)):
    with db() as c:
        inbox=idea_owner(c)==player["id"]
    return dict(player,idea_inbox=inbox)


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

    if transformer in V30_NAMES:
        return {"image_url":None,"source_url":None}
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

        world = v2_selected_world(con, player['id'])
        capsule,rarity,transformer=draw_capsule(world)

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
            capsule,rarity,transformer=draw_capsule(world)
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


/* V3.0 · Circuit Cup */
#racing{position:relative;overflow:hidden;background:#09182b;border-color:#284862;padding:clamp(11px,2vw,22px);--race:#96f1cb;--ash:#adbed0}
#racing button{min-height:42px;padding:9px 13px;font-size:14px}
#racing button:focus-visible,#racing select:focus-visible{outline:3px solid #79eace;outline-offset:1px}
.v30-promo,.r30head,.r30-row,.r30-result{display:flex;justify-content:space-between;align-items:center;gap:10px}
.v30-promo,#racing .r30-lock{position:relative;isolation:isolate;overflow:hidden;border:1px solid #427977;border-radius:12px;background:radial-gradient(ellipse at 72% 90%,#296e6b66,transparent 55%),linear-gradient(110deg,#0b1b30,#15334a);padding:clamp(14px,2vw,22px);margin:16px 0;flex-wrap:wrap}
.v30-promo:after,.r30-lock:after{content:"";position:absolute;right:-30px;top:-60px;height:340px;width:40%;z-index:-1;transform:skewX(-33deg);background:repeating-conic-gradient(#84ecdc13 0 25%,transparent 25% 50%) 0 0/42px 42px;border-left:22px solid #6bf7d52a;box-shadow:-10px 0 #15334a,-16px 0 #70fbdb40}
.v30-promo small,#racing small{color:#89eac9;font-weight:bold;font-size:11px;letter-spacing:1.5px}
.v30-promo h3,#racing h2{font-weight:900;font-style:italic;font-size:clamp(26px,5vw,36px);letter-spacing:-1px;color:white;margin:4px 0}
.v30-promo button,#racing .r30gold,.r30gold{color:#071a2a;background:#ffcb66;border:1px solid #ffe19b;font-weight:800}
.v30-promo button:hover,#racing .r30gold:hover,.r30gold:hover{background:#ffdd93}
#v30-progress{color:#c2dae9;font-size:14px;line-height:1.5}
.v30-world{border-left:4px solid #ffad6e;background:linear-gradient(120deg,#272443,#132539)}
.r30-crest{height:100px;width:125px;max-width:100%;filter:drop-shadow(0 4px 6px #06122499)}
#v30-detail{display:block;resize:vertical;background:#071426;color:#ecfaff;width:100%;font:16px/1.5 Arial;padding:12px;margin:7px 0 13px;border:1px solid #46627e;border-radius:8px}
#v30-reply{color:#9fdbc9}
.i30{overflow-wrap:anywhere}
.i30 small{color:#a6c6e9}
.i30 h3{margin:8px 0}
.i30 p{white-space:pre-wrap;line-height:1.45}
.i30 strong{color:#7bedd1}
.i30 button{margin-top:9px}
#r30-wallet{text-align:right}
#r30-wallet b{display:block;font-size:23px;color:#ffd17a;margin:4px 0}
#r30-tabs{display:flex;gap:6px;margin:13px 0}
#r30-tabs button{flex:1;color:#b8cfe6;background:#142940;border-color:#2e4760}
#r30-tabs button[aria-pressed=true]{background:#234646;color:#99ffdc;border-color:#69d4bf}
#r30-content{scroll-margin-top:14px}
#r30-msg:not(:empty){padding:14px 10px;border-radius:10px;background:#113333;color:#a5fad3;margin-bottom:12px}
#r30-msg.oops:not(:empty){background:#42282f;color:#ffc2c8}
#racing p{font:14px/1.5 Arial;color:#b2cadd;margin:10px 0 14px}
#racing h3{font-size:21px;color:#f2f6ff;margin:4px 0}
.r30-row>span{color:#98e4d1;font-weight:bold;font-size:13px}
.r30-row>b{font-size:20px;color:var(--race)}
.r30-result,.r30-team,.r30-map,.r30-live,.r30-help,.r30-stock>div{border:1px solid #2a435e;border-radius:12px;padding:14px;background:linear-gradient(135deg,#14283f,#101f32);min-width:0}
.r30-layout{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:12px;align-items:start}
#racing .r30-map p,#racing .r30-live p{margin-bottom:0}
#track30{display:block;width:100%;height:auto;border-radius:10px;margin:12px 0;background:#081624;border:1px solid #29516a}
.r30-tracks{display:grid;grid-template-columns:repeat(10,minmax(0,1fr));gap:4px}
#racing .r30-tracks button{padding:6px 0;border:1px solid #34485a;background:#0e2032;color:#c6d6ee}
#racing .r30-tracks .won{color:#8af9bb;border-color:#427d70}
#racing .r30-tracks button[aria-pressed=true]{color:#0b2532;background:var(--race)}
.r30-team label{margin:5px 0 0}
.r30-team label span{display:flex;justify-content:space-between;color:#a8c3df;font-size:14px}
.r30-team label strong{color:var(--race)}
.r30-team select{padding:10px;margin:5px 0 10px}
#racing #r30-start{width:100%;font-size:16px;min-height:49px;margin-top:7px}
.r30-note{text-align:center;margin-top:10px;font-size:13px;color:var(--ash)}
.r30-help{margin-top:12px}
.r30-help summary{cursor:pointer;font-weight:bold;color:#a2d7fc}
.r30-result{background:#153638;border-color:#3a6e67;margin-bottom:12px;flex-wrap:wrap}
.r30-result strong{display:block;margin:5px 0 0}
.r30-result span{font-size:14px;color:#ffe18d}
.r30-markers{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.r30-markers span{background:#0c1c2e;padding:9px 10px;color:var(--crew);border-top:3px solid var(--crew);font-size:14px;font-weight:bold}
.r30-markers b{float:right;color:#d9e5ee}
.r30-boost{margin-top:16px}
.r30-boost strong{display:block;font-size:20px;margin-top:4px}
#racing #r30-boost{min-height:56px;min-width:30%;font-size:20px;font-style:italic;touch-action:manipulation;background:#ffc468;border-color:#fff0af;color:#111d2f}
#racing #r30-boost.green{background:#76ffbd;border-color:white;box-shadow:0 0 22px #6dffcd45}
.r30-stock{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:10px}
.r30-stock strong{display:block;font-size:17px;margin:8px 0 15px}
.r30-stock button{width:100%;margin-top:4px}
.r30-table{overflow:auto}
.r30-table .mine{color:#9affd9;background:#123638}
.r30-table td:nth-child(2){overflow-wrap:anywhere}
@media(max-width:840px){
.r30-layout{grid-template-columns:1fr}
.r30-tracks{grid-template-columns:repeat(5,minmax(0,1fr))}
#racing .r30-row h3{font-size:19px}
#racing small,.v30-promo small{font-size:10px;letter-spacing:1px}
#racing .r30head h2{font-size:26px}
#racing button{padding:8px 6px;font-size:13px}
#racing .r30-live,#racing .r30-map,#racing .r30-team{padding:10px}
#racing .r30-live{border:0;padding:6px 0;background:none}
.r30-markers{gap:4px}
.r30-markers span{font-size:13px;padding:8px 4px;text-align:center}
.r30-markers b{display:block;float:none;margin-top:5px}
.r30-table td,.r30-table th{font-size:13px;padding:9px 5px}
#racing #r30-boost{min-width:43%;font-size:17px}
}

.r30-links{display:flex;gap:8px;flex-wrap:wrap}
.r30-links h3{margin:5px 0;width:100%}
.r30-links button{flex-grow:1}
.r30-links [hidden]{display:none}
.i30 div{display:flex;gap:6px;flex-wrap:wrap}
.i30 button{flex-grow:1;padding:8px}

</style>
</head>

<body>

<header>
<h1>Transformers Slots <span class="version">v3.0</span></h1>
<p>ONLINE GAME • COLLECT • TRADE • COMPETE</p>
</header>

<div id="accountBar">
<span id="usernameDisplay"></span>
<span>Energon: <strong id="energonDisplay">0</strong></span>
<button class="secondary" onclick="showPage('settings')">Account</button>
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
<button id="v30-nav" onclick="showPage('racing',this)">Racing</button>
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
<label class="remember28"><input id="remember28" type="checkbox"> Remember me for 30 days on this device</label>
<button onclick="login()">Log in</button>

<hr style="border-color:#294a69;margin:25px 0">

<h3>Create an account</h3>
<label>Username (3–20 characters)</label>
<input id="registerUsername" maxlength="20" autocomplete="username">
<label>Password (at least 8 characters)</label>
<input id="registerPassword" type="password" autocomplete="new-password">
<button onclick="register()">Create account</button>
</section>


<section id="settings" class="panel">
  <h2>Account</h2>
  <div class="card"><h3 id="signedAs"></h3>
    <p>Use Remember me at login to stay signed in on a trusted device for up to 30 days. Log out to end this session.</p>
    <button class="secondary" onclick="logout()">Log out of this device</button>
  </div>
  <div class="card"><h3>Delete account</h3>
    <p>This permanently removes your profile, collection, Army, balances and progress. Other players get their pending trade offers back. Shared battle results may remain without your name.</p>
    <button class="danger28" onclick="openDelete()">Delete account</button>
  </div>
  <dialog id="deleteDialog" aria-labelledby="deleteHeading">
    <h2 id="deleteHeading">Permanently delete your account?</h2>
    <p>This cannot be undone. You will be signed out on every device.</p>
    <form id="deleteForm" onsubmit="event.preventDefault();removeSelf()">
      <label>Username <strong id="matchName"></strong><input id="deleteName" autocomplete="off" maxlength="20" required></label>
      <label>Current password<input id="deletePassword" type="password" autocomplete="current-password" maxlength="128" required></label>
      <label>Type DELETE to confirm<input id="deleteWord" autocomplete="off" pattern="DELETE" required></label>
      <p role="alert" id="deleteError"></p>
      <button class="secondary" type="button" onclick="document.getElementById('deleteDialog').close()" autofocus>Cancel</button>
      <button class="danger28" id="deleteSubmit" type="submit">Permanently delete my account</button>
    </form>
  </dialog>
</section>

<section id="home" class="panel">
<h2>Command Centre</h2>
<p>Welcome back, <strong id="homeUsername"></strong>.</p>

<div class="stat">Your Energon<strong id="homeEnergon">0</strong></div>
<div class="stat">Collection<strong id="homeCollection">0</strong></div>

<div class="v30-promo">
    <div><small>WORLD 03 &nbsp; / &nbsp; CIRCUIT CUP</small><h3>Velocitron</h3>
    <div id="v30-progress">Finish Earth to enter the races.</div></div>
    <button onclick="showPage('racing',document.getElementById('v30-nav'))">Go to Racing ›</button>
</div>
<div class="card">
<h3>Hourly Energon</h3>
<p>Collect 100 Energon every hour.</p>
<button onclick="claimHourly()">Claim 100 Energon</button>
</div>

<div class="card r30-links">
<h3>Quick links</h3>
<button onclick="showPage('ideas')">Suggest a Feature</button>
<button id="v30-private" hidden onclick="showPage('inbox')">Suggestions Inbox</button>
<button onclick="showPage('spin')">Open Slots</button>
<button onclick="showPage('collection')">View Collection</button>
<button onclick="showPage('quiz')">Take Quiz</button>
</div>
</section>


<section id="racing" class="panel">
    <div class="r30head">
        <div><small>WORLD 03 &nbsp; / &nbsp; CIRCUIT CUP</small><h2>Velocitron</h2></div>
        <div id="r30-wallet"></div>
    </div>
    <div id="r30-tabs"></div>
    <div role="status" id="r30-msg"></div>
    <div id="r30-content"></div>
</section>
<section id="ideas" class="panel">
    <h2>Suggest a Feature</h2>
    <p>Send a game idea privately to TFSlotsOwner. Your username and submission time are included. Leave out passwords and personal details.</p>
    <form id="v30-send" onsubmit="sendIdea(event)">
        <label>Title<input id="v30-subject" required maxlength="80" placeholder="Name your idea"></label>
        <label>Description<textarea id="v30-detail" required maxlength="1200" rows="6" placeholder="How would this work in the game?"></textarea></label>
        <p role="status" id="v30-reply"></p>
        <button id="v30-submit" disabled>Send suggestion</button>
        <button class="secondary" type="button" onclick="showPage('home')">Back home</button>
    </form>
</section>
<section id="inbox" class="panel">
    <h2>Suggestions Inbox</h2>
    <button class="secondary" onclick="showPage('home')">Back home</button>
    <button id="v30-refresh" onclick="loadIdeas()">Refresh inbox</button>
    <p id="v30-result" role="status"></p>
    <div id="v30-ideas"></div>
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
    <div class="card"><h3>UPDATE 3.0 · Velocitron</h3>
    <p>Finish Earth to unlock 10 new Transformers, relay racing and the Racing Merchant. Win all 10 circuits to earn the Velocitron Champion title and 1,000 Racing Credits.</p>
    <p>Choose a lane to deploy your full raid team or place each bot yourself. All 15 levels have been rebalanced. Send game ideas to TFSlotsOwner from Home.</p></div>
    <div class="card"><h3>UPDATE 2.9 · Army Bases</h3><p>Open Armies to build your own 10×10 base. Tap Headquarters to manage your Army, build facilities to unlock features and launch raids immediately. Fill all available building plots before expanding. Each rank unlocks one more expansion, up to 26×26 at Prime.</p></div>
    <div class="card"><h3>UPDATE 2.8 · The Boss Update</h3><p>Fight with up to eight Transformers and your AI recruits. Invite allies, take on eight difficulties and join the weekly World Boss. Spend Boss Tokens at the Boss Shop. Find five rotating Transformers and new supplies at the Merchant.</p><p>Optional 30-day sign-in and account deletion are now available.</p></div>
    <div class="card"><h3>UPDATE 2.7 · Army Wars</h3><p>Challenge other commanders in three lanes, reinforce allies and climb the trophy leaderboard. Train recruits to level 30, scout elite applicants and advance from Gold to Prime.</p></div>
    <div class="card"><h3>UPDATE 2.6 · Army Command</h3><p>Lead your own Army. Recruit AI squads, promote your officers and join weekly operations with allied players. Former members keep their upgrades and receive a share of their old Treasury.</p></div>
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
<div class="card" id="v30-odds">Mythic: 5%</div>
<div class="card" id="v30-godly">Godly: 2%</div>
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

<footer>Transformers Slots Online • V3.0</footer>


<script>

const API = "/api/v1";

let token = localStorage.getItem("transformers_token") || "";
let currentUsername = "";
let sessionPlayerId=0;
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

    const headers = {"X-TS-Game":"1"};

    if(sessionPlayerId && !path.startsWith("/auth/login"))headers["X-TS-Player"]=String(sessionPlayerId);
    if (token && path!=="/auth/login") headers.Authorization = "Bearer " + token;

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
    raceLeave();
    if(page==="racing")raceEnter();
    if(page==="ideas")ideaForm();
    if(page==="inbox")loadIdeas();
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
        const remember=document.getElementById("remember28").checked;
        const d=await api("/auth/login","POST",{username,password,remember});
        token="";
        localStorage.removeItem("transformers_token");
        document.getElementById("loginPassword").value="";
        document.getElementById("registerPassword").value="";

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
        document.getElementById("registerPassword").value="";

    } catch (e) {
        message(e.message);
    }
}


async function refreshPlayer() {

    const p = await api("/player/me");

    currentUsername = p.username;
    document.getElementById("v30-private").hidden=!p.idea_inbox;
    sessionPlayerId=p.id;
    document.getElementById("signedAs").textContent="Signed in as "+currentUsername;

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
    } catch (e) {message("Log out failed. Please retry when connected.");return;}
    localStorage.removeItem("transformers_token");
    location.replace("/");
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
        const earthSet=d.summary.sets.find(x=>x.name==="Earth Completionist");
        const full=d.summary.sets.find(x=>x.name==="Velocitron Completionist");
        const clearedEarth=earthSet?.completed&&d.summary.sets.some(x=>x.name==="Cybertron Completionist"&&x.completed);
        document.getElementById("v30-progress").textContent=clearedEarth?
            "10 tracks · "+(full?.owned.length||0)+" / 10 collected":
            (earthSet?.owned.length||0)+" / 20 on Earth · Complete Earth to race.";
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
            ${pitBadge(transformer)||'<div class="profile-art-mark">'+escapeHTML(initials)+'</div>'}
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



function openDelete(){
    const dialog=document.getElementById("deleteDialog");
    document.getElementById("matchName").textContent="("+currentUsername+")";
    document.getElementById("deleteError").textContent="";
    dialog.onclose=()=>document.getElementById("deleteForm").reset();
    dialog.showModal();
}
async function removeSelf(){
    const el=id=>document.getElementById(id);
    if(el("deleteSubmit").disabled)return;
    el("deleteSubmit").disabled=true;
    try{
        await api("/auth/delete-account","POST",{username:el("deleteName").value,
            password:el("deletePassword").value,confirmation:el("deleteWord").value});
        el("deleteDialog").close();
        localStorage.removeItem("aurora24:"+currentUsername);
        localStorage.removeItem("transformers_token");
        location.replace("/");
    }catch(err){
        el("deletePassword").value="";
        el("deleteError").textContent=err.message;
    }finally{el("deleteSubmit").disabled=false}
}

async function startApp(){
    try{await refreshPlayer()}catch(e){
        if(token)message(e.message);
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
        (b.owned?pitBadge(b.name)||auroraBadge(b.name)||'<span class="v21-initials">'+v2E(initials)+'</span>':'<span class="v21-silhouette"></span>')+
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
            '<div id="aurora-panel"></div>'+d.worlds.map(w=>'<div class="card v2-world '+(w.id===3?'v30-world':w.id===2?'v2-earth':'v2-cybertron')+'">'+
            '<h3>'+v2E(w.name)+'</h3><p>'+ (w.id===1?'Your original home world.':w.id===3?'The Speed Planet. Ten racers from Common to Mythic, with no Godly drops.':'A second planet with a different capsule catalogue and daily and weekly missions.')+'</p>'+
            '<p>'+w.owned+' / '+w.catalogue.length+' Transformers collected</p>'+v2Bar(w.owned,w.catalogue.length)+
            (w.id===3&&w.unlocked?'<button class="r30gold" onclick="showPage(&quot;racing&quot;,document.getElementById(&quot;v30-nav&quot;))">Go to Racing</button> ':"")+
            (!w.unlocked&&w.id===3?'<p>Collect all 20 Earth Transformers to unlock Velocitron. You have '+d.worlds[1].owned+'/20.</p>':!w.unlocked?'<p>Locked: collect all '+cyber.catalogue.length+' Cybertron Transformers ('+cyber.owned+'/'+cyber.catalogue.length+').</p>':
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
    try {const d=await api("/worlds"); if(user===currentUsername){
        document.getElementById("v2-slot-world").textContent=d.worlds.find(w=>w.id===d.selected_world)?.name || "Cybertron";
        document.getElementById("v30-odds").textContent=d.selected_world===3?"Mythic: 7% · Highest capsule on Velocitron":"Mythic: 5%";
        document.getElementById("v30-godly").hidden=d.selected_world===3;
    }} catch(e) {}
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

const siegeHue=u=>u.ai?"#60edbc":({Common:"#80cfff",Rare:"#5e9bff",Epic:"#cd9aff",Legendary:"#ffcc62",Mythic:"#ff667f",Godly:"#7bf8ff"})[u.rarity]||"#8ccff7";
let siegeMode="army",siegeFrame=0,siegePick=null,siegeTier=0,siegeOwner="";
function v2BossStop(){
    clearTimeout(v2BossTimer);
    cancelAnimationFrame(siegeFrame);
    v2BossRequest++;
}
function siegeSelection(){
    const all=[...document.querySelectorAll("#siegePick select")];
    if(all.length)siegePick=all.map(s=>s.value);
    return (siegePick||[]).filter(Boolean);
}
function siegeModeSet(mode){
    siegeSelection();siegeMode=mode;v2LoadBoss();
}
async function v2LoadBoss(silent=false){
    if(!v2BossVisible())return;
    const request=++v2BossRequest,root=document.getElementById("v2-boss-content"),user=currentUsername;
    clearTimeout(v2BossTimer);
    if(!silent&&!root.childElementCount)root.textContent="Contacting command…";
    try{
        const d=await api("/armies/siege");
        if(!v2BossVisible()||user!==currentUsername||request!==v2BossRequest)return;
        if(siegeOwner!==user){siegePick=null;siegeOwner=user;siegeTier=0;siegeMode="army"}
        v2BossData=d;
        const b=d[siegeMode];
        document.getElementById("bossTotal").textContent=armyNumber(d.wallet.boss_tokens);
        document.getElementById("army-personal-total").textContent=armyNumber(d.wallet.army_tokens);
        if(!silent||!document.getElementById("siegeLive")||!b?.active)renderSiege(d);
        else renderLive(d);
        if(b?.active)v2BossTimer=setTimeout(()=>v2LoadBoss(true),b.me&&!b.me.finished?1100:4000);
        else if(d.legacy?.status==="running"&&siegeMode==="army")v2BossTimer=setTimeout(()=>v2LoadBoss(true),30000);
    }catch(e){
        if(request===v2BossRequest){
            if(silent){armyNotice(e.message,true);v2BossTimer=setTimeout(()=>v2LoadBoss(true),4000)}
            else root.textContent=e.message;
        }
    }
}
function autoSiege(){
    const picks=[];
    for(const r of armyData.army.roster){
        for(let j=0;j<r.quantity&&picks.length<8;j++)picks.push(r.transformer)
    }
    siegePick=picks;
    renderSiege(v2BossData);
}
async function siegeSend(action,target=0,tier=siegeTier){
    if(v2BossBusy||!v2BossData)return;
    const d=v2BossData,team=siegeSelection();
    if(["join","save","start","world"].includes(action)&&!team.length)return armyNotice("Choose at least one Transformer.",true);
    const ready=d.invites.filter(i=>i.host===armyData.army.id&&i.ready);
    const warn={
        start:"Launch "+d.tiers[tier].name+" with "+ready.length+" ready allies? This uses your weekly attempt. Unanswered invitations will close.",
        world:"Use today's World Boss attack with this team?",
        join:"Commit this team to "+d.tiers[tier].name+"? Your ally can start the fight while you are offline and use your weekly Army attempt."
    };
    if(warn[action]&&!confirm(warn[action]))return;
    v2BossBusy=true;
    try{
        const r=await api("/armies/siege","POST",{action,team,target,tier,cycle:d.cycle,day:d.day});
        await v2LoadBoss();
        armyNotice(r.message);
    }catch(err){armyNotice(err.message,true)}
    finally{v2BossBusy=false}
}
function siegeLineup(d){
    const esc=armyEscape;
    const roster=armyData.army.roster;
    if(!roster.length)return '<p>Open a capsule in Slots to collect your first Transformer.</p>';
    if(!siegePick)siegePick=d.wallet.siege_team.length?d.wallet.siege_team:(d.legacy?.my_team||[]);
    return `<div class="siegeSplit"><h3>Strike team</h3><button class="army-btn" onclick="autoSiege()">Auto-fill strongest</button></div>
    <p class="army-muted">Choose 1 to 8 owned Transformers. Each copy fills one slot. The two highest-level recruits join automatically.</p>
    <div class="siegePicks" id="siegePick">${Array.from({length:8},(_,i)=>`<label>Slot ${i+1}<select onchange="siegeSelection()">
        <option value="">Empty</option>${roster.map(r=>`<option value="${esc(r.transformer)}" ${r.transformer===siegePick[i]?"selected":""}>${esc(r.transformer)} ×${r.quantity} · ${esc(r.rarity)}</option>`).join("")}
        </select></label>`).join("")}</div>
    <p>${d.ai.length?"AI support · "+d.ai.map(r=>esc(r.callsign)+" Lv "+r.level).join(" + "):"No active recruits yet."}</p>
    <button class="army-btn" onclick="siegeSend('save')">Save team</button>`;
}
function renderSiege(d){
    cancelAnimationFrame(siegeFrame);
    const root=document.getElementById("v2-boss-content"),esc=armyEscape;
    const a=armyData.army,world=siegeMode==="world",b=d[siegeMode],active=b?.me&&!b.me.finished;
    const out=d.invites.filter(x=>x.host===a.id),inc=d.invites.filter(x=>x.guest===a.id);
    const committed=inc.find(i=>i.ready),allies=a.command.links.filter(x=>x.status==="active");
    if(out.length)siegeTier=out[0].tier;
    const tier=d.tiers[siegeTier],canFight=world?b.hp>0&&b.me?.period!==d.day&&!active:d.available&&!committed;
    const button=(label,action,arg=0,diff=siegeTier)=>`<button class="army-btn" onclick="siegeSend('${action}',${arg},${diff})">${label}</button>`;
    const prep=world?"":`<div class="siegeSplit"><h3>${esc(d.army_name)}</h3><span>Weekly encounter</span></div>
        <label>Difficulty<select id="siegeTier" ${out.length?"disabled":""} onchange="siegeSelection();siegeTier=Number(this.value);renderSiege(v2BossData)">
        ${d.tiers.map((t,i)=>`<option value="${i}" ${i===siegeTier?"selected":""}>${t.name} · ${t.rank} recommended</option>`).join("")}</select></label>
        <div class="siegeBrief"><b>${armyNumber(tier.hp)} HP</b><b>${tier.attack} ATK</b><b>${tier.reward} Boss Tokens</b></div>
        <p>Win to earn 1,000 personal Army Tokens plus the Boss Tokens shown. A defeat with damage earns 5 Boss Tokens. One battle every seven days.</p>`;
    let invitations="";
    if(!world&&d.available){
        invitations=`<h3>Alliance support</h3>
        ${!allies.length?"<p>Fight solo or form an alliance to invite another Army.</p>":""}
        ${inc.map(i=>`<div class="war-row"><div>${esc(i.sender)} · ${d.tiers[i.tier].name}<small>${i.ready?"Team committed · Waiting for host":"Incoming invitation"}</small></div>
        ${!committed&&!out.length?button("Join with team","join",i.host,i.tier):""}${button(i.ready?"Leave team":"Decline","decline",i.host)}</div>`).join("")}
        ${committed?"":allies.map(l=>{
            const inv=out.find(x=>x.guest===l.other);
            return `<div class="war-row"><div>${esc(l.name)}<small>${inv?(inv.ready?"Ready":"Invited"):"Available to invite"}</small></div>
            ${button(inv?"Withdraw invitation":"Invite ally",inv?"withdraw":"invite",l.other)}</div>`
        }).join("")}
        ${out.length?"<p>Refresh to check who is ready. Withdraw invitations to change difficulty.</p>":""}`;
    }
    const old=d.legacy;
    const legacy=!world&&old?.status==="running"?`<div class="card"><h3>Ongoing V2.7 battle · ${esc(old.boss.name)}</h3>
        ${v2Bar(old.combat.boss_hp,old.boss.health)}${Math.ceil(old.remaining/60)} minutes left · Original reward of ${old.reward} Army Tokens.</div>`:"";
    root.innerHTML=`<section class="army-card">
      <div class="army-actions">
        <button class="army-btn ${world?"":"primary"}" aria-pressed="${!world}" onclick="siegeModeSet('army')">Army Boss</button>
        <button class="army-btn ${world?"primary":""}" aria-pressed="${world}" onclick="siegeModeSet('world')">World Boss</button>
        <button class="army-btn" onclick="v2LoadBoss()">Refresh Boss</button>
      </div>
      ${legacy}
      ${!world&&canFight?prep:""}
      <div id="siegeLive"></div>
      ${world?`<h3>World milestones</h3><p>One attack per UTC day, shared health all week. Each damaging strike pays 10 Boss Tokens when it ends. Contributors earn each unlocked milestone once. Resets ${esc(d.reset)} UTC.</p>
        <div class="siegeBrief">${d.milestones.map(([step,bonus])=>`<b>${b.grants.some(x=>x.step===step)?"✓ ":""}${step}% HP · +${bonus}</b>`).join("")}</div>`:""}
      ${canFight?`<p class="army-muted">Combat lasts up to 60 seconds and continues if you leave the page.</p>${siegeLineup(d)}`:""}
      ${invitations}
      ${canFight&&a.roster.length?`<button class="siegeLaunch" onclick="siegeSend('${world?"world":"start"}')">${world?"Attack World Boss":"Start Army Boss"}</button>`:""}
      ${world&&!canFight&&!active&&b.hp?"<p>Daily attack used. Next attack at 00:00 UTC.</p>":""}
      ${!world&&!d.available&&!active?"<p>Next Army attempt · "+esc(new Date(d.cooldown*1000).toLocaleString())+"</p>":""}
      <details><summary>Boss phases &amp; abilities</summary>
      <p>75% HP · The boss uses its special attack every five seconds.</p>
      <p>50% HP · Drones intercept shots and fire back until destroyed.</p>
      <p>25% HP · Rage increases attack damage by 65%.</p>
      <p>10% HP · The boss unleashes a final blast against all fighters.</p></details>
      ${!world?`<details><summary>Army battle history</summary>
        ${d.history.map(h=>`<p>${esc(h.cycle.slice(2))} · ${esc(h.name)} · ${d.tiers[h.tier].name} · ${esc(h.status)} · ${armyNumber(h.damage)} damage · +${h.earned} Boss Tokens</p>`).join("")}
        ${(old?.history||[]).map(h=>`<p>${esc(h.cycle.slice(2))} · ${esc(h.name)} · ${esc(h.status)} · ${armyNumber(h.damage)} damage · ${h.reward_each} Army Tokens</p>`).join("")||(!d.history.length?"<p>No previous battles.</p>":"")}
      </details>`:""}
    </section>`;
    renderLive(d);
}
function renderLive(d){
    const root=document.getElementById("siegeLive"),b=d[siegeMode],esc=armyEscape;
    if(!root||!b)return;
    const world=!b.host,me=b.me,playing=me&&!me.finished,pct=100*b.hp/b.boss.health;
    const phase=pct<=0?"Victory":b.status==="defeat"?"Defeat":pct<=10?"Final blast":pct<=25?"Rage":b.drones?"Drone wave":pct<=75?b.boss.skill:"Opening salvo";
    const before=root.querySelector("canvas");
    const elapsed=playing?Math.max(0,d.now-me.started):0;
    const units=me?.units||[];
    root.innerHTML=`<div class="siegeSplit"><h3>${esc(b.boss.name)} · ${world?"World":d.tiers[b.tier].name}</h3>
      <strong>${esc(phase)} ${playing?" · "+Math.max(0,d.duration-elapsed)+"s":""}</strong></div>
      <div class="siegeHp"><div style="width:${pct}%"></div></div>
      <div class="siegeSplit"><span>${armyNumber(b.hp)} / ${armyNumber(b.boss.health)} HP</span>
      <span>${b.drones?armyNumber(b.drones)+" drone HP":esc(b.boss.skill)}</span></div>
      <div class="siegeStage"></div>
      ${me?`<p>${me.finished?"Last strike":"Your strike"} · ${armyNumber(me.damage)} damage ${me.finished?" · +"+me.earned+" Boss Tokens":""}
      ${!world&&b.status==="victory"?" · +1,000 personal Army Tokens":""}</p>
      <div class="siegeUnits">${units.map(u=>`<div style="--unit:${siegeHue(u)}"><b>${esc(u.name)}</b> ${u.hp?armyNumber(u.hp)+" HP":"KO"}${v2Bar(u.hp,u.max_hp)}</div>`).join("")}</div>`:""}
      <h3>${world?"Global":"Alliance"} damage</h3>
      ${b.board.map((s,i)=>`<div class="war-row"><b>#${i+1} · ${esc(s.username)}</b><span>${armyNumber(s.damage)} damage</span></div>`).join("")||"<p>Be the first to attack this week.</p>"}`;
    const canvas=before||document.createElement("canvas");
    root.querySelector(".siegeStage").appendChild(canvas);
    if(!before){canvas.width=900;canvas.height=330;canvas.setAttribute("aria-label","Combat arena · "+b.boss.name)}
    drawSiege(canvas,b,playing,elapsed);
}


function drawSiege(canvas,b,playing,elapsed){
    cancelAnimationFrame(siegeFrame);
    const ctx=canvas.getContext("2d"),start=performance.now();
    if(canvas.strike!==b.me?.started){
        canvas.strike=b.me?.started;
        canvas.origin=start-elapsed*1000;
    }
    const units=b.me?.units||[], reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
    const kind=b.boss.name,accent={"Orbital Warden":"#ffb35e","Rift Colossus":"#d589ff","Siege Engine":"#ff656e","Void Titan":"#ef7ffc"}[kind];
    function fill(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(x,y,w,h)}
    function beam(x,y,X,Y,c,w){
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);ctx.lineWidth=w;ctx.strokeStyle=c;ctx.stroke();
    }
    function ring(x,y,r,c,w=2,a=0,z=Math.PI*2){
        ctx.beginPath();ctx.arc(x,y,r,a,z);ctx.strokeStyle=c;ctx.lineWidth=w;ctx.stroke()
    }
    function disk(x,y,r,c){
        ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fillStyle=c;ctx.fill()
    }
    function facet(points,color){
        ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
        ctx.fillStyle=color;ctx.fill();ctx.strokeStyle="#07111d";ctx.lineWidth=2;ctx.stroke()
    }
    function glow(x,y,r,c){
        const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,c);g.addColorStop(1,c+"00");disk(x,y,r,g);
    }
    function fire(x,y,X,Y,t,c,arc){
        const u=Math.min(1,t*1.39),v=Math.max(0,u-.12);
        const px=f=>x+(X-x)*f,py=f=>y+(Y-y)*f-4*arc*f*(1-f);
        if(u<1){beam(px(v),py(v),px(u),py(u),c,3);glow(px(u),py(u),11,c);disk(px(u),py(u),2.8,"#ffffff")}
        else{
            const p=(t-.72)*3.5;
            glow(X,Y,Math.max(1,24-22*p),c);
            for(let j=0;j<7;j++)disk(X+Math.cos(j*7.2)*p*30,Y+Math.sin(j*7.2)*p*30+15*p*p,2,c)
        }
    }
    let last=-100;
    function paint(ms){
        if(!canvas.isConnected||!v2BossVisible())return;
        if(playing&&!reduced)siegeFrame=requestAnimationFrame(paint);
        if(ms-last<32)return;
        last=ms-((ms-last)%(1000/30));
        const t=playing?(ms-canvas.origin)/1000:0,alive=units.map((u,i)=>u.hp?i:-1).filter(i=>i>=0);
        const flash=playing&&b.hp/b.boss.health<=.75&&Math.floor(t)%5===4;
        const cx=698,cy=150+Math.sin(t*2.8)*5;
        fill(0,0,900,330,"#070e20");
        glow(172,190,360,"#113a5a");glow(cx,cy,285,"#47224f");
        for(let i=1;i<115;i++)fill(i*173%899,i*i*193%240,i%3===0?2:1,1.5,"#85acf1");
        for(let i=0;i<50;i++){
            const y=213-Math.abs(Math.sin(i*3.2))*75;
            fill(i*20,y,19,247-y,"#09162b");fill(i*20+2,y+4,4,2,"#2e5579")
        }
        fill(0,235,900,95,"#09182d");
        for(let i=-12;i<=12;i++)beam(450+50*i,235,450+96*i,330,"#183958",1);
        for(let y of [235,244,257,275,301,329])beam(0,y,900,y,"#204063",1);
        // A segmented armoured reactor with a pair of independently moving turrets.
        ctx.save();ctx.translate(cx,cy);
        if(!b.hp){ctx.translate(0,85);ctx.rotate(.25);ctx.globalAlpha=.4}
        ring(0,0,112,accent+"44",2);
        for(let i=0;i<12;i++){
            let a=i*Math.PI/6+t*.32;
            ring(0,0,117,accent,4,a,a+.31)
        }
        for(let side of [-1,1]){
            ctx.save();ctx.scale(side,1);
            let lift=playing?Math.sin(t*4+side)*6:0;
            facet([[19,29],[60,54],[79,111],[27,111],[17,61]],"#263044");
            facet([[17,-29],[58,-73],[117,-56],[95,8],[64,18]],"#62718a");
            facet([[39,-18],[90,-44],[100,-5],[76,27],[31,2]],"#303a54");
            beam(61,-51,94,-42,accent,5);
            fill(71,lift,25,50,"#152139");
            facet([[60,19+lift],[101,15+lift],[115,63+lift],[72,70+lift]],"#526078");
            fill(80,31+lift,17,15,"#0a1329");
            disk(86,38+lift,5,accent);
            if(kind==="Void Titan"||kind==="Rift Colossus")facet([[24,-53],[81,-115],[61,-62],[27,-26]],"#9062b5");
            if(kind==="Siege Engine")for(let k=0;k<3;k++)disk(60+k*15,-27,5,accent);
            ctx.restore()
        }
        facet([[-31,-89],[0,-101],[31,-89],[25,-45],[-25,-45]],"#485676");
        fill(-24,-76,48,15,"#09162b");fill(-17,-72,34,5,accent);
        facet([[-74,-43],[0,-53],[74,-43],[47,32],[0,56],[-47,32]],"#34405a");
        facet([[-65,-37],[-8,-17],[0,19],[8,-17],[65,-37],[36,18],[0,37],[-36,18]],"#71839b");
        disk(0,-6,32,"#081527");ring(0,-6,26,accent,3);glow(0,-6,flash?83:36,accent);disk(0,-6,11,"#fff0db");
        ctx.restore();
        if(b.drones&&b.hp)for(let j=0;j<3;j++){
            const x=505+Math.cos(t*2+j)*19,y=65+85*j+Math.sin(t*4+j)*12;
            facet([[x-29,y],[x,y-12],[x+28,y],[x,y+15]],"#7a638f");disk(x-5,y,5,accent)
        }
        const pos=i=>[92+117*(i%2)+Math.floor(i/2)*15,62+Math.floor(i/2)*52+(i%2)*15];
        units.forEach((u,i)=>{
            const [x,y]=pos(i),hue=siegeHue(u),pulse=(t+i*.13)%1;
            ctx.save();ctx.translate(x+(playing&&u.hp?Math.sin(pulse*6)*2:0),y);
            if(!u.hp){ctx.globalAlpha=.25;ctx.rotate(-1)}
            fill(-13,4,9,17,"#63768b");fill(4,4,10,17,"#63768b");
            fill(-10,-24,18,13,"#a6bfd5");fill(-2,-21,12,5,hue);
            facet([[-20,-12],[17,-12],[14,7],[0,12],[-14,7]],"#3581a2");
            fill(-13,-9,9,11,hue);fill(3,-6,27,9,"#a0bace");fill(27,-8,7,13,"#4a6b86");
            ctx.restore();fill(x-22,y+23,44,3,"#283854");fill(x-22,y+23,44*u.hp/u.max_hp,3,hue);
            if(playing&&u.hp)fire(x+33,y,b.drones?505:cx-30,b.drones?150:cy+i*4-24,pulse,hue,i%3*15);
        });
        if(playing&&alive.length){
            const selected=alive[Math.floor(t)%alive.length];
            const shot=i=>{const [x,y]=pos(i);fire(cx-84,cy+36,x,y,t%1,accent,kind==="Siege Engine"?80:12)};
            if(flash&&kind==="Rift Colossus"){
                const heavy=alive.reduce((a,i)=>units[i].hp>units[a].hp?i:a);
                const [x,y]=pos(heavy);
                ring(x,y,42-25*(t%1),accent,4);shot(heavy)
            }else if(flash&&kind==="Siege Engine")alive.filter((i,n)=>(n+Math.floor(t)+1)%3===0).forEach(shot);
            else if(flash) {
                alive.forEach(shot);
                if(kind==="Void Titan")ring(cx,cy,120+555*(t%1),accent,4)
            }else shot(selected);
            if(b.drones){const [x,y]=pos(alive[0]);fire(505,65,x,y,t%1,accent,0)}
        }
        if(!units.length){
            ctx.font="bold 20px monospace";ctx.fillStyle="#84caff";ctx.fillText("WEEKLY TARGET",40,104);
            ctx.font="bold 50px sans-serif";ctx.fillStyle="#e0f4ff";ctx.fillText(kind,38,167);
            ctx.font="22px sans-serif";ctx.fillStyle="#ddabfa";ctx.fillText(b.boss.skill,41,207)
        }
    }
    paint(start)
}



const by30=id=>document.getElementById(id);
function pitBadge(name){
    const n=["Clocker","Brakedown","Ransack","Crumplezone","Dirt Boss","Road Rocket","Hot Shot","Scourge","Blurr","Override"].indexOf(name);
    if(n<0)return "";
    const color=["#93daff","#dfb780","#ff7669","#9ad956","#c5a4ff","#ff6c88","#ffd058","#7ae9c8","#56bcff","#ffada1"][n];
    return `<svg class="r30-crest" viewBox="0 0 136 108" aria-hidden="true" style="color:${color}">
        <path fill="#081426" stroke="currentColor" stroke-width="2" d="M19 18L68 4 117 18 112 73 68 103 24 73Z"/>
        <path fill="currentColor" d="M8 35h42L25 47H8zm120 0H86l25 12h17zM15 51h19l-4 5H15zm106 0H102l4 5h15zM44 78h48L68 93Z"/>
        <text x="68" y="26" text-anchor="middle" font-size="10" font-weight="bold" fill="white" letter-spacing="2">CIRCUIT</text>
        <text x="68" y="69" text-anchor="middle" font-family="Arial" font-weight="1000" font-style="italic" font-size="49" fill="currentColor">${String(n+1).padStart(2,"0")}</text></svg>`;
}
const date30=t=>new Date(t*1000).toLocaleString();
let ideaBusy=false,ideaTimer=0,reviewEpoch=0;
function ideaCooldown(seconds){
    clearTimeout(ideaTimer);
    if(seconds<=0){
        by30("v30-submit").disabled=false;
        by30("v30-reply").textContent="One suggestion every 24 hours.";
        return;
    }
    by30("v30-submit").disabled=true;
    ideaTimer=setTimeout(()=>{if(v2Active("ideas"))ideaForm()},seconds*1000+150);
}
async function ideaForm(){
    if(ideaBusy)return;
    by30("v30-submit").disabled=true;
    by30("v30-reply").textContent="Checking availability…";
    try{
        const d=await api("/ideas");
        if(!d.ready){by30("v30-reply").textContent="The inbox is currently unavailable.";return}
        const wait=d.next_time-d.now;
        if(wait>0)by30("v30-reply").textContent="You can send another idea on "+date30(d.next_time)+".";
        ideaCooldown(wait);
    }catch(e){by30("v30-reply").textContent=e.message}
}
async function sendIdea(ev){
    ev.preventDefault();
    if(ideaBusy||by30("v30-submit").disabled)return;
    by30("v30-submit").disabled=true;ideaBusy=true;
    const out=by30("v30-reply");
    try{
        const r=await api("/ideas","POST",{title:by30("v30-subject").value.trim(),detail:by30("v30-detail").value.trim()});
        by30("v30-send").reset();
        out.textContent=r.message+" Next suggestion available on "+date30(r.next_time)+".";
        ideaCooldown(86400);
    }catch(e){out.textContent=e.message;by30("v30-submit").disabled=false}
    finally{ideaBusy=false}
}
function ideaCard(it){
    return `<article class="card i30" id="idea30-${it.id}">
        <small>${v2E(it.username)} · ${v2E(date30(it.submitted))}</small>
        <h3>${v2E(it.title)}</h3><p>${v2E(it.detail)}</p>
        <strong>${v2E(it.state)}</strong>
        <div>${["Reviewed","Accepted","Rejected"].map((s,i)=>`<button ${s===it.state?"disabled":""} class="${i===2?"danger":i===0?"secondary":""}" onclick="decide30(${it.id},'${s}',${it.revision})">${["Mark reviewed","Accept","Reject"][i]}</button>`).join(" ")}</div></article>`;
}
let review30=[];
async function loadIdeas(before=0){
    const el=by30("v30-ideas"),epoch=++reviewEpoch;
    if(!before){review30=[];el.textContent="Loading suggestions…"}
    by30("v30-result").textContent="";
    try{
        const d=await api("/ideas/inbox?before="+before);
        if(!v2Active("inbox")||epoch!==reviewEpoch)return;
        review30=review30.concat(d.items);
        el.innerHTML=review30.map(ideaCard).join("")||"<p>No suggestions yet.</p>";
        if(d.more)el.insertAdjacentHTML("beforeend",`<button onclick="loadIdeas(${review30.at(-1).id})">Load older suggestions</button>`);
    }catch(e){v2Error(el,e)}
}
async function decide30(id,state,revision){
    const el=by30("idea30-"+id), it=review30.find(x=>x.id===id);
    if(!el||!it)return;
    el.querySelectorAll("button").forEach(b=>b.disabled=true);
    by30("v30-result").textContent="";
    try{
        const reply=await api("/ideas/inbox/"+id,"POST",{state,revision});
        Object.assign(it,reply);
    }catch(e){by30("v30-result").textContent=e.message}
    finally{el.outerHTML=ideaCard(it)}
}



// Pre-render each circuit once. Sample by distance so a corner does not change the race clock.
function paintCircuit30(track){
    const canvas=by30("track30"),g=canvas.getContext("2d");
    const backdrop=document.createElement("canvas");
    backdrop.width=840;backdrop.height=464;
    const c=backdrop.getContext("2d"),tau=Math.PI*2;
    const hues=["#61ead2","#ffc77e","#a490ff","#67c9ff","#e39ef3","#f69572","#84dcfb","#9ee79c","#78acff","#ffd66e"];
    const tint=hues[track-1],trail=new Path2D();
    let seed=47*track+82;
    const random=()=>((seed=seed*16807%2147483647)/2147483647);
    const line=(w,col,dash=[])=>{c.strokeStyle=col;c.lineWidth=w;c.setLineDash(dash);c.stroke(trail);c.setLineDash([])};
    const bg=c.createRadialGradient(411,222,3,405,168,535);
    bg.addColorStop(0,"#081225");bg.addColorStop(.56,"#0c2134");bg.addColorStop(1,"#152f43");
    c.fillStyle=bg;c.fillRect(0,0,840,464);
    // City blocks and lit windows around the outside of the elevated course.
    c.save();c.translate(420,232);c.rotate(-.22);
    for(let j=-8;j<=8;j++)for(let i=-12;i<=12;i++){
        const x=i*43,y=j*43;
        if(x*x/270**2+y*y/110**2<1)continue;
        const z=random(),h=12+z*24,w=10+random()*25;
        c.fillStyle="#07101ea8";c.fillRect(x+4,y+7,w,h);
        c.fillStyle=z>.5?"#173043":"#102736";c.fillRect(x,y,w,h);
        c.fillStyle=tint+"22";c.fillRect(x,y,w,2);
        c.fillStyle="#081727";c.fillRect(x+3,y+4,w*.46,h*.49);
        if(z>.42)for(let l=4;l<w-2;l+=4){c.fillStyle=random()>.82?"#ffd79c99":tint+"55";c.fillRect(x+l,y+h-4,2,2)}
    }
    c.restore();
    const fade=c.createRadialGradient(420,232,65,420,232,256);
    fade.addColorStop(0,"#071324");fade.addColorStop(1,"#07132400");
    c.fillStyle=fade;c.fillRect(0,0,840,464);
    const points=[],phase=track*.96;
    const wav=t=>Math.cos(t);
    let total=0;
    for(let i=0;i<=720;i++){
        const a=tau*i/720-Math.PI/2;
        const x=420+318*wav(a)+25*wav(a*2+phase)+10*wav(3*a-phase);
        const y=230+150*Math.sin(a)+16*wav(3*a+phase)+8*wav(2*a+track)+5*Math.sin(4*a+phase*2);
        if(i)total+=Math.hypot(x-points[i-1].x,y-points[i-1].y);
        points.push({x,y,dist:total});
        if(i)trail.lineTo(x,y);else trail.moveTo(x,y);
    }
    trail.closePath();
    function locate(p,off=0){
        const at=Math.min(total,Math.max(0,p*total));
        let l=0,h=720;
        while(h-l>1){const m=(l+h)>>1;if(points[m].dist>at)h=m;else l=m}
        const A=points[l],B=points[h],f=(at-A.dist)/(B.dist-A.dist),a=Math.atan2(B.y-A.y,B.x-A.x);
        return {x:A.x+f*(B.x-A.x)-off*Math.sin(a),y:A.y+f*(B.y-A.y)+off*Math.cos(a),a};
    }
    c.lineJoin="round";
    c.save();c.translate(0,11);line(117,"#010814bc");c.restore();
    line(111,"#081529");line(105,"#354b59");line(100,"#112835");
    line(95,tint);line(91,"#182334");line(88,"#617283",[12,13]);line(82,"#273748");
    line(42,"#2e3e4e");line(41,"#91a7b765",[8,11]);line(38,"#2b3b4c");line(1.6,"#a4b8cc99",[8,11]);
    for(let i=0;i<192;i++){
        const pt=locate(i/192,i%2?49:-49);
        c.save();c.translate(pt.x,pt.y);c.rotate(pt.a);c.fillStyle=i%24<6?"#fff4df":tint+"84";c.fillRect(-3,-1,6,2);c.restore();
    }
    for(let i=0;i<3;i++){
        const pt=locate(i/3);
        c.save();c.translate(pt.x,pt.y);c.rotate(pt.a);
        if(i===0){
            for(let j=0;j<16;j++)for(let x=0;x<3;x++){
                c.fillStyle=(x+j)%2===0?"#f0fbff":"#0d1a25";c.fillRect(-8+x*5,-40+j*5,5,5);
            }
        }else{
            c.fillStyle="#071c3380";c.fillRect(-6,-42,12,84);
            c.strokeStyle=tint;c.lineWidth=2;
            for(let y=-30;y<=30;y+=20){
                c.beginPath();c.moveTo(-5,y-6);c.lineTo(3,y);c.lineTo(-5,y+6);c.stroke();
            }
        }
        for(let side of [-1,1]){
            c.fillStyle="#0d1426";c.fillRect(-16,side*49-6,32,12);
            c.fillStyle=tint;c.fillRect(-14,side*49-2,28,4);
        }
        c.restore();
    }
    const title=(str,y,font,col)=>{
        g.font=font;g.textAlign="center";g.fillStyle=col;
        g.fillText(str,420,y);
    };
    const draw=(t,cars,powered,green)=>{
        g.drawImage(backdrop,0,0);
        const during=!!cars;
        const v=during?t<0?String(Math.ceil(-t)):t<.56?"GO":t.toFixed(2)+"s":two30(track);
        title(during?"CIRCUIT  /  "+two30(track):"SECTOR RELAY",199,"bold 15px Arial",tint);
        title(v,250,"italic 900 52px Arial","#f6fcff");
        if(during){
            const f=cars[0].fraction;
            g.fillStyle="#35475d";g.fillRect(340,267,160,7);
            g.fillStyle=green?"#85ffbc":"#438f7e";g.fillRect(364,267,72,7);
            g.fillStyle="#fff";g.fillRect(338+f*160,263,4,15);
        }else{
            const order=R30.data.tracks[track-1].order;
            title([...order].map(a=>({S:"SPD",I:"INT",D:"DUR"})[a]).join("  ·  "),275,"bold 18px Arial","#a8c1d4")
        }
        const offsets=[-30,-10,10,30];
        for(let i=3;i>=0;i--){
            const p=cars?cars[i].at:0;
            const pt=locate(p,offsets[i]),boost=i===0&&powered&&t>0;
            g.save();g.translate(pt.x,pt.y);g.rotate(pt.a);
            const colour=raceColours[i];
            if(during&&p>0&&p<1){
                const reach=boost?63:21;
                const plume=g.createLinearGradient(-reach-12,0,-12,0);
                plume.addColorStop(0,colour+"00");plume.addColorStop(1,colour);
                g.fillStyle=plume;g.fillRect(-reach-12,-5,reach,3);g.fillRect(-reach-12,2,reach,3);
                if(boost){g.fillStyle="#f2fff9";g.fillRect(-28,-3,18,6)}
            }
            g.fillStyle="#091223";g.fillRect(-15,-8,28,18);
            g.fillStyle=colour;g.beginPath();g.moveTo(-14,-8);g.lineTo(4,-8);g.lineTo(17,-3);
            g.lineTo(17,3);g.lineTo(4,8);g.lineTo(-14,8);g.lineTo(-11,0);g.closePath();g.fill();
            g.fillStyle="#0a1b30";g.fillRect(-7,-5,12,10);
            g.fillStyle="#c3edff";g.fillRect(3,-4,3,8);g.fillStyle="#f7fdff";g.fillRect(10,-2,6,4);
            g.fillStyle="#fa855d";g.fillRect(-14,-6,3,4);g.fillRect(-14,2,3,4);
            g.restore();
            if(!i){
                const tag=locate(p,-70);
                g.fillStyle=colour;
                g.fillRect(Math.max(0,Math.min(792,tag.x-24)),Math.max(2,Math.min(438,tag.y-12)),48,24);
                g.fillStyle="#041c25";g.textAlign="center";g.font="900 16px Arial";
                g.fillText("YOU",Math.max(24,Math.min(816,tag.x)),Math.max(20,Math.min(456,tag.y+6)));
            }
        }
    };
    return {draw};
}



const R30={data:null,epoch:0,tab:"track",track:0,team:[],busy:false,offset:0,frame:null,timer:null,armed:""};
const raceAxes={S:"Speed",I:"Intelligence",D:"Durability"};
const raceColours=["#8af9bb","#ff896e","#79c4ff","#dda2ff"];
const raceN=n=>Number(n).toLocaleString("en-US");
const two30=n=>String(n).padStart(2,"0");
const raceTime=()=>R30.offset+performance.now()/1000;
const raceLive=d=>d?.race&&!d.race.result;
function raceLeave(){
    ++R30.epoch;R30.busy=false;R30.armed="";
    cancelAnimationFrame(R30.frame);clearInterval(R30.timer);
}
function raceMessage(t="",error=false){
    by30("r30-msg").textContent=t;
    by30("r30-msg").classList.toggle("oops",!!error);
}
function raceEnter(){
    R30.tab="track";R30.data=null;raceMessage();
    for(const id of ["r30-content","r30-wallet","r30-tabs"])by30(id).replaceChildren();
    by30("r30-content").textContent="Checking your race entry…";
    loadRace30();
}
async function loadRace30(values=null){
    if(R30.busy||!v2Active("racing"))return;
    R30.busy=true;
    const epoch=R30.epoch,owner=currentUsername,old=R30.data;
    const before=performance.now();
    try{
        const d=values?await api("/racing","POST",{...values,revision:old.revision}):await api("/racing");
        if(epoch!==R30.epoch||owner!==currentUsername||!v2Active("racing"))return;
        const received=performance.now();
        R30.offset=d.now-received/1000+Math.min(.15,(received-before)/2400);
        R30.data=d;R30.armed="";
        raceMessage(d.notice||"");
        if(d.unlocked){
            updateEnergon(d.energon);
            if(!R30.track||R30.track>d.completed+1||d.race?.result?.cleared&&old?.race&&!old.race.result){
                R30.track=Math.min(d.completed+1,10);R30.team=[];
            }
            if(raceLive(d)){R30.track=d.race.track;R30.team=d.race.team.slice();R30.tab="track"}
            if(values?.action==="buy")loadCollection();
        }
        if(values?.action==="nitro"&&raceLive(d))return;
        renderRace30();
        if(values?.action==="start"||values?.action==="finish"&&d.race.result)
            by30("r30-content").scrollIntoView({block:"start"});
    }catch(e){
        if(epoch!==R30.epoch)return;
        raceMessage(e.message,true);
        const out=by30("r30-content");
        if(values?.action==="nitro")return;
        if(!old||raceLive(old)){
            clearInterval(R30.timer);cancelAnimationFrame(R30.frame);
            out.innerHTML='<p>Reconnect to sync your race.</p><button onclick="loadRace30()">Reconnect</button>';
        }else {
            R30.armed="";renderRace30();
            by30("r30-msg").insertAdjacentHTML("beforeend",' <button class="secondary" onclick="loadRace30()">Refresh</button>');
        }
    }finally{if(epoch===R30.epoch){R30.busy=false;updateStart30()}}
}
function tab30(t){
    if(R30.busy||raceLive(R30.data))return;
    R30.tab=t;R30.armed="";raceMessage();
    if(t==="board"||t==="shop")loadRace30();else renderRace30();
}
function renderRace30(){
    clearInterval(R30.timer);cancelAnimationFrame(R30.frame);
    const d=R30.data,out=by30("r30-content");
    if(!d.unlocked){
        out.innerHTML=`<div class="r30-lock"><small>QUALIFYING</small><h3>Complete Earth to enter</h3>
           <p>${d.earth} of ${d.total} Earth Transformers collected</p>${v2Bar(d.earth,d.total)}
           <p>Race three of your bots across ten circuits. The first win on the final circuit earns the Velocitron Champion title and 1,000 Racing Credits.</p>
           <button onclick="showPage('worlds')">View World Catalogue</button></div>`;
        return;
    }
    by30("r30-wallet").innerHTML=`<small>RACING CREDITS</small><b>${raceN(d.credits)}</b>`;
    by30("r30-tabs").innerHTML=[["track","Race"],["shop","Merchant"],["board","Weekly Cup"]].map(([k,l])=>
        `<button ${raceLive(d)?"disabled":""} aria-pressed="${R30.tab===k}" onclick="tab30('${k}')">${l}</button>`).join("");
    if(R30.tab==="shop")return raceShop30();
    if(R30.tab==="board")return raceBoard30();
    const r=d.race;
    if(raceLive(d)){
        out.innerHTML=`<div class="r30-live">
        <div class="r30-row"><div><small>TRACK ${two30(r.track)} / 10</small><h3>${d.tracks[r.track-1].name}</h3></div>
        <b id="r30-place"></b></div>
        <canvas id="track30" width="840" height="464" aria-label="Race against three AI teams"></canvas>
        <div class="r30-markers" id="pit30"></div>
        <div class="r30-row r30-boost"><div><small id="r30-leg"></small><strong id="r30-driver"></strong></div>
        <button id="r30-boost" disabled onclick="pressNitro30()">Nitro</button></div>
        <p id="r30-guide">Tap Nitro once. The green window on any leg gives twice the boost.</p>
        </div>`;
        playCircuit30();return;
    }
    const track=d.tracks[R30.track-1];
    const result=r?.result;
    out.innerHTML=`${result?`<div class="r30-result" role="status"><div><small>${d.tracks[r.track-1].name.toUpperCase()} · ${r.finish.toFixed(2)}s</small>
        <strong>${["1st","2nd","3rd","4th"][result.place-1]} place · +${result.credits} credits</strong></div>
        <span>${result.bonus?"Velocitron Champion · +1,000 credits":result.cleared?"Track "+two30(r.track+1)+" unlocked":result.place===1?"Replay won":"Try a different team"}</span></div>`:""}
        <div class="r30-layout">
        <div class="r30-map">
            <div class="r30-row"><div><small>TRACK ${two30(R30.track)} / 10</small><h3>${track.name}</h3></div>
            <span>${d.completed===10?"Cup won":d.completed+" / 10 won"}</span></div>
            <canvas id="track30" width="840" height="464" aria-label="Circuit preview"></canvas>
            <div class="r30-tracks">${d.tracks.map((t,i)=>`<button title="${t.name}" aria-label="Track ${i+1} · ${t.name}" class="${i<d.completed?"won":""}" aria-pressed="${i+1===R30.track}" ${i>d.completed?"disabled":""} onclick="chooseTrack30(${i+1})">${two30(i+1)}</button>`).join("")}</div>
            <p>Win each track to open the next. Win all ten for the <b>Velocitron Champion</b> title and 1,000 extra credits.</p>
        </div>
        <div class="r30-team"><div class="r30-row"><h3>Relay team</h3><button class="secondary" onclick="autofill30()">Auto-pick</button></div>
            <p>Pick three different bots from any world. Match their stats to each leg.</p>
            <div id="r30-picks"></div>
            <button class="r30gold" id="r30-start" disabled onclick="start30()">Start race</button>
            <div class="r30-note">One Nitro Boost · 60s cooldown</div>
        </div></div>
        <details class="r30-help"><summary>How racing works</summary><p>You face three AI teams. Each bot runs one third of the course. The highlighted stat matters most. The other two stats help too. Tap Nitro once during a race, ideally while the button is green. Watch the light bar to time it.</p><p>Earn 100, 60, 30 or 10 credits for 1st through 4th. Race points also count towards the Weekly Cup. You can replay any track you've won.</p></details>`;
    const ring=paintCircuit30(R30.track);ring.draw(0,null);
    if(R30.team.length!==3||!R30.team.every(n=>d.roster.some(x=>x.name===n)))autofill30();
    else lineup30();
    updateStart30();
    R30.timer=setInterval(updateStart30,350);
}
function chooseTrack30(n){
    if(R30.busy)return;
    R30.track=n;R30.team=[];renderRace30();
}
function choices30(axis){
    const score=x=>.55*x[axis]+.15*(x.S+x.I+x.D);
    return R30.data.roster.slice().sort((a,b)=>score(b)-score(a)||a.name.localeCompare(b.name));
}
function autofill30(){
    R30.team=[];
    for(const axis of R30.data.tracks[R30.track-1].order){
        const best=choices30(axis).find(x=>!R30.team.includes(x.name));
        if(best)R30.team.push(best.name);
    }
    lineup30();
}
function select30(idx,name){
    const other=R30.team.indexOf(name);
    if(other>=0)R30.team[other]=R30.team[idx];
    R30.team[idx]=name;lineup30();
}
function lineup30(){
    const d=R30.data;
    by30("r30-picks").innerHTML=[...d.tracks[R30.track-1].order].map((axis,i)=>{
        const bot=d.roster.find(x=>x.name===R30.team[i]);
        return `<label><span><b>${two30(i+1)} &nbsp; ${raceAxes[axis]}</b><strong>${bot?bot[axis]+" / 100":""}</strong></span>
        <select aria-label="Leg ${i+1} · ${raceAxes[axis]}" onchange="select30(${i},this.value)">
        ${choices30(axis).map(b=>`<option value="${v2E(b.name)}" ${b===bot?"selected":""}>${v2E(b.name)} · ${b[axis]}${b!==bot&&R30.team.includes(b.name)?" (swap)":""}</option>`).join("")}</select></label>`;
    }).join("");
}
function updateStart30(){
    const btn=by30("r30-start");
    if(!btn)return;
    const sec=Math.ceil(R30.data.next_start-raceTime()), ready=R30.team.length===3;
    btn.disabled=R30.busy||sec>0||!ready;
    btn.textContent=!ready?"Collect three different bots":sec>0?`Next race in ${sec}s`:"Start race";
}
function start30(){
    if(R30.busy)return;
    loadRace30({action:"start",track:R30.track,team:R30.team});updateStart30();
}
function pressNitro30(){
    const r=R30.data?.race;
    if(!r||r.nitro||R30.busy)return;
    by30("r30-boost").disabled=true;
    loadRace30({action:"nitro",race_id:r.id});
}
function progress30(t,legs){
    let leg=0;
    while(leg<2&&t>=legs[leg])t-=legs[leg++];
    const fraction=Math.min(1,Math.max(0,t/legs[leg]));
    return {leg,fraction,at:(leg+fraction)/3};
}
function playCircuit30(){
    const canvas=by30("track30"),view=paintCircuit30(R30.track);
    const rivals=["You",...R30.data.race.rivals.map(x=>x.name)];
    by30("pit30").innerHTML=rivals.map((x,i)=>`<span style="--crew:${raceColours[i]}">${x} <b id="crew30-${i}"></b></span>`).join("");
    let last=-100,frame=0;
    function tick(ms){
        if(!canvas.isConnected)return;
        R30.frame=requestAnimationFrame(tick);
        if(ms-last<30)return;
        last=ms;
        const d=R30.data,r=d.race,t=raceTime()-r.start;
        if(!raceLive(d))return;
        const power=r.nitro?Math.min(1,Math.max(0,(t-r.nitro.at)/2)):0;
        const mine=progress30(t+(r.nitro?r.nitro.bonus*power:0),r.legs);
        const cars=[mine,...r.rivals.map(x=>progress30(t,x.legs))];
        const green=mine.fraction>=.15&&mine.fraction<=.60;
        const place=1+cars.slice(1).filter((x,i)=>x.at>mine.at||x.at===1&&r.rivals[i].legs.reduce((a,b)=>a+b)<r.finish).length;
        view.draw(t,cars,r.nitro&&power<1,green&&!r.nitro);
        if(++frame%3===0){
            const btn=by30("r30-boost");
            const countdown=t<0,done=t>=r.finish;
            by30("r30-place").textContent=countdown?"On the grid":(["1st","2nd","3rd","4th"][place-1]+" / 4");
            by30("r30-leg").textContent="LEG "+(mine.leg+1)+" · "+raceAxes[d.tracks[r.track-1].order[mine.leg]];
            by30("r30-driver").textContent=r.team[mine.leg];
            btn.disabled=!!r.nitro||countdown||done||R30.busy;
            btn.classList.toggle("green",!btn.disabled&&green);
            if(r.nitro)by30("r30-guide").textContent=r.nitro.bonus>1.5?"Perfect timing! Double boost applied.":"Boost applied. Aim for green next race for double power.";
            btn.textContent=r.nitro?"Nitro used":done?"Finish":countdown?"Ready":R30.busy?"Boosting…":green?"Nitro ×2":"Nitro";
            cars.forEach((c,i)=>by30("crew30-"+i).textContent=Math.floor(c.at*100)+"%");
        }
        if(t>=r.finish+.28&&!R30.busy){
            cancelAnimationFrame(R30.frame);
            by30("r30-guide").textContent="Checking the finish…";
            loadRace30({action:"finish",race_id:r.id});
        }
    }
    R30.frame=requestAnimationFrame(tick);
}


function raceShop30(){
    const d=R30.data;
    by30("r30-content").innerHTML=`<h3>Racing Merchant</h3>
        <p>Shop with Racing Credits. Capsules draw from Velocitron. Limited stock resets at midnight UTC, next on ${d.refresh}.</p>
        <div class="r30-stock">${d.goods.map((g,i)=>{
            const confirm=R30.armed===g.sku,ok=g.left>0&&d.credits>=g.price;
            return `<div><small>${["ENERGON","MYSTERY","PERSONAL","EPIC","HANGAR","LEGENDARY","MYTHIC"][i]} · ${g.owned?"COLLECTED":g.left+" LEFT"}</small>
            <strong>${g.title}</strong>
            <button ${ok?"":"disabled"} class="${confirm?"r30gold":"secondary"}" onclick="buy30('${g.sku}')">${g.owned?"Owned":!g.left?"Sold out":(confirm?"Confirm · ":"")+raceN(g.price)+" credits"}</button>
            ${confirm?'<button class="secondary" onclick="buy30(null)">Cancel</button>':""}</div>`;
        }).join("")}</div>`;
}
function buy30(key){
    if(R30.busy)return;
    if(!key||R30.armed!==key){R30.armed=key;raceMessage();return raceShop30()}
    loadRace30({action:"buy",sku:key,day:R30.data.day});
}
function raceBoard30(){
    const d=R30.data;
    by30("r30-content").innerHTML=`<div class="r30-row"><h3>Weekly Cup</h3><button class="secondary" onclick="loadRace30()">Refresh</button></div>
    <p>Every finish counts. Spending credits leaves your points intact. Next reset on ${d.week_reset} at 00:00 UTC.</p>
    <div class="r30-table"><table><thead><tr><th>Rank</th><th>Driver</th><th>Wins</th><th>Points</th></tr></thead><tbody>${d.board.map(x=>`<tr class="${x.mine?"mine":""}"><td>${x.rank}</td><td>${v2E(x.username)}</td><td>${x.wins}</td><td>${raceN(x.points)}</td></tr>`).join("")||'<tr><td colspan="4">Win the first points of the week!</td></tr>'}</tbody></table></div>`;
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
    return HTMLResponse(WEB_PAGE,headers={"Cache-Control":"no-store","X-Frame-Options":"DENY"})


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

ARMY_RANKS = ["Bronze", "Silver", "Gold", "Platinum", "Diamond", "Master", "Grandmaster", "Prime"]

ARMY_RANK_COSTS = {
    "Bronze": 1000,  # Cost to upgrade to Silver
    "Silver": 5000, "Gold": 10000, "Platinum": 25000, "Diamond": 50000,
    "Master": 100000, "Grandmaster": 250000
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

for tier,rank_name in enumerate(ARMY_RANKS[3:],1):
    ARMY_RANK_ODDS[rank_name]=dict(zip(ARMY_RANK_ODDS["Gold"],
        (32-4*tier,25-2*tier,19+tier,13+2*tier,7+2*tier,4+tier)))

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
            a.creator_id, a.badge, a.tint, a.base_layout, a.base_revision, a.base_expansions,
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
        SELECT 1+COUNT(*) AS amount FROM command_ai WHERE army_id=%s AND grade>=0
    """, (army_id,)).fetchone()

    return row["amount"]


EARTH_FIVE = ('Snarl', 'Sludge', 'Rodimus Prime', 'Omega Supreme', 'Galvatron')

def make_merchant_stock(rank):

    odds = ARMY_RANK_ODDS.get(rank, ARMY_RANK_ODDS["Bronze"])
    stock = []
    used = set()

    catalogue = [
        (rarity, name)
        for rarity, names in LEGACY_BOTS.items()
        for name in names if name not in EARTH_FIVE
    ]

    attempts = 0

    while len(stock) < 5 and attempts < 100:
        attempts += 1

        rarity = weighted_choice(odds)
        available = [n for n in LEGACY_BOTS.get(rarity, []) if n not in EARTH_FIVE]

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

    # Fallback if a future catalogue contains fewer than 5 choices.
    while len(stock) < 5:
        rarity, name = random.choice(catalogue)
        stock.append({
            "transformer": name,
            "rarity": rarity,
            "cost": ARMY_MERCHANT_PRICES[rarity]
        })

    return stock


def merchant_period(con, aid):
    collector = con.execute("""SELECT 1 FROM command_ai WHERE army_id=%s AND grade>=0
                            AND specialty='Collector' LIMIT 1""",(aid,)).fetchone()
    return 18*3600 if collector else ARMY_MERCHANT_REFRESH


def refresh_army_merchant(con, army):

    now = time.time()

    if (
        not army["merchant_stock"]
        or now - army["merchant_refreshed"] >= merchant_period(con,army["army_id"])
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

    if len(army["merchant_stock"]) < 5:
        stock=list(army["merchant_stock"])
        for item in make_merchant_stock(army["rank"]):
            if item["transformer"] not in [x["transformer"] for x in stock]:
                stock.append(item)
            if len(stock)==5:
                break
        con.execute("UPDATE armies SET merchant_stock=%s WHERE id=%s",(Jsonb(stock),army["army_id"]))
        army["merchant_stock"]=stock
    return army["merchant_stock"]


def replace_merchant_item(con, army_id, rank, transformer, stock):
    # Keep the other items and the original 24-hour refresh timer.
    other_names = {item["transformer"] for item in stock}
    available = {
        rarity: [name for name in names if name not in other_names and name not in EARTH_FIVE]
        for rarity, names in LEGACY_BOTS.items()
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
            SELECT army_tokens, army_leave_until, matrix_cores, core_version, boss_tokens
            FROM players
            WHERE id = %s
        """, (player["id"],)).fetchone()

        if not member:
            con.execute("SELECT id FROM players WHERE id=%s FOR UPDATE",(player["id"],))
            if not army_member(con,player["id"]):
                new_command(con,player["id"])
            member = require_army(con,player["id"],lock=True)
        if "members" in member["base_layout"]:
            settle_recruits(con,member)
            recruit(con,member)
        command = command_view(con,member)
        stock = refresh_army_merchant(con, member) if "merchant" in member["base_layout"] else []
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

    return {
        "in_army": True,
        "boss_tokens": token_row["boss_tokens"],
        "army": {
            "id": member["army_id"],
            "name": member["name"],
            "role": member["role"],
            "rank": member["rank"],
            "treasury": member["treasury"],
            "capacity": member["capacity"],
            "member_count": 1+sum(r["grade"]>=0 for r in command["ai"]),
            "raid_slots": member["raid_slots"],
            "next_rank": (ARMY_RANKS[ARMY_RANKS.index(member["rank"])+1] if member["rank"] in ARMY_RANK_COSTS else None),
            "rank_cost": ARMY_RANK_COSTS.get(member["rank"]),
            "next_slot_cost": ARMY_RAID_SLOT_COSTS.get(member["raid_slots"]+1),
            "roster": raid_roster,
            "generator_level": member["generator_level"],
            "generator_bonus": (
                member["generator_level"]
                * ARMY_GENERATOR_BONUS_PER_LEVEL
            ),
            "merchant_stock": stock,
            "members": members,
            "base":base_view(member),
            "command": command
        },
        "matrix_cores": token_row["matrix_cores"], "core_version": token_row["core_version"],
        "army_tokens": token_row["army_tokens"]
    }


# ============================================================
# CREATE AND FIND ARMIES
# ============================================================

class ArmyUpgradeRequest(BaseModel):
    upgrade: str


class ArmyMerchantBuyRequest(BaseModel):
    transformer: str
    payment: str = "treasury"


class ArmyRaidRequest(BaseModel):
    auto_lane: int | None = Field(default=None,ge=1,le=5,strict=True)
    level: int = Field(ge=1, le=15)
    team: list[str] = Field(min_length=1, max_length=8)


class ArmyRaidActionRequest(BaseModel):
    action: str
    bot_index: int | None = None
    lane: int | None = None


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
            need_building(member,"members")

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
            need_building(member,"generator")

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
        need_building(member,"generator")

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
# ARMY MERCHANT
# ============================================================

@app.get("/api/v1/armies/merchant")
def get_army_merchant(player=Depends(current_player)):

    with db() as con:

        member = require_army(con, player["id"], lock=True)
        need_building(member,"merchant")
        stock = refresh_army_merchant(con, member)

        period = merchant_period(con,member["army_id"])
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
                period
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
        need_building(member,"merchant")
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
        need_building(require_army(con,player["id"],lock=True),"lab")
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


# Level tuning uses the damage of a reference team, never the attacker's loadout.
# Each row specifies damage/second reference, turret damage, HQ exposure seconds and splash damage.
RAID_DEFENCES = (
    (96,44,4,0), (192,64,5,0), (288,78,6,0), (432,92,6,0), (504,101,7,0),
    (648,112,8,0), (864,134,8,0), (1188,153,9,0), (1296,164,10,0), (1620,176,11,0),
    (1944,178,9.8,16), (2430,180,9.2,19), (2592,183,8.85,22),
    (2916,185,8.35,25), (3240,188,7.85,29)
)


def raid_guards(level):
    count = min(5, 1 + (level-1)//2)
    pool = ("Spyglass","Spectro","Skywarp","Thundercracker","Viewfinder")
    elite = ("Shockwave","Soundwave","Blitzwing","Galvatron","Jazz")
    guards = []
    for i,lane in enumerate((2,0,4,1,3)[:count]):
        name = (elite if i < max(0, level-10) else pool)[(level+i)%5]
        strength,speed,intel,armour,power = PROFILE_STATS[name]
        hp = round(RAID_DEFENCES[level-1][0]*(.9+armour/170+level*.026))
        guards.append(dict(id=f"guard-{lane}",kind="guard",name=name,rarity=rarity_of(name),
            hp=hp,max_hp=hp,lane=lane,x=208,y=RAID_LANES[lane],speed=15+speed/5,
            damage=7+power/14+level*2,range=66+intel/5))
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
    budget,turret_dps,hq_seconds,hq_dps=RAID_DEFENCES[level-1]
    buildings = []
    for lane, y in enumerate(RAID_LANES):
        # Each lane offers a different balance of armour and firepower.
        wall_health = round(budget*(2.3+.24*lane))
        turret_health = round(budget*(2.5-.18*lane))
        buildings.extend([
            {"id": f"wall-{lane}", "kind": "wall", "lane": lane,
             "x": 265, "y": y, "hp": wall_health, "max_hp": wall_health},
            {"id": f"turret-{lane}", "kind": "turret", "lane": lane,
             "x": 440, "y": y, "hp": turret_health, "max_hp": turret_health,
             "damage": round(turret_dps*(.94+.04*lane)), "range": 165 + level * 2}
        ])
    buildings.extend(raid_guards(level))
    hq_health = round(budget*hq_seconds)
    buildings.append({"id": "hq", "kind": "hq", "lane": None,
                      "x": 630, "y": 350, "hp": hq_health, "max_hp": hq_health})
    return {"hq_dps":hq_dps,"lanes": list(RAID_LANES), "level": level, "team": team, "bots": bots, "buildings": buildings,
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
                        unit["hp"]=max(0,unit["hp"]-state.get("hq_dps",10+5*(state["level"]-10))*dt)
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
            alliance_hits(con, army_id, state["level"])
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
        if data.auto_lane is not None:
            for i in range(len(data.team)):
                raid_battle_action(state,"deploy",i,data.auto_lane-1)
            state["message"]=f"Full team deployed in lane {data.auto_lane}."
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
            WHERE h.player_id = %s
            ORDER BY h.id DESC
            LIMIT 50
        """, (player["id"],)).fetchall()

    return {"history": rows}

# ============================================================
# ARMY INTERFACE — UPDATE 1.7
# ============================================================

ARMY_CSS = r"""

#page-armies{background:#0a1828;border-color:#29445e;padding:clamp(9px,1.8vw,18px)}
.b29Top,.b29Title,.b29Wallet,.b29Sub,.b29Bar,.b29Heading,.b29Inline,.b29Steps{display:flex;align-items:center;gap:10px}
.b29Top,.b29Sub,.b29Heading{justify-content:space-between}
.b29Top{flex-wrap:wrap;margin:0 0 16px}
.b29Title{min-width:0}
.b29Title div:last-child{min-width:0}
.b29Title small{font-weight:bold;font-size:10px;letter-spacing:2px;color:#82dce8}
#page-armies .b29Title h2{font-size:clamp(18px,2.6vw,26px);margin:3px 0 0;color:#edf7ff;overflow-wrap:anywhere}
.b29Badge{flex:none;width:48px;height:53px;display:grid;place-items:center;color:var(--accent);font-size:27px;clip-path:polygon(0 0,100% 0,100% 75%,50% 100%,0 75%);background:linear-gradient(145deg,#32516b,#15293b);box-shadow:inset 0 2px var(--accent)}
.b29Wallet{gap:18px}
.b29Wallet div{font-size:12px;color:#9cb6cf}
.b29Wallet strong{display:block;font-size:16px;margin-top:4px;color:#fff2c6}
.b29Wallet div:last-child strong{color:#ccaaff}
.b29Sub{margin-bottom:15px;flex-wrap:wrap;color:#80cfff}
.b29Sub[hidden]{display:none}
.b29Shell{display:grid;grid-template-columns:minmax(0,1fr) 275px;gap:14px;align-items:start}
.b29Bar{margin-bottom:10px;gap:6px}
.b29Bar button,.b29Steps button,.b29Inline button,.b29Alt,.b29Heading button,.b29Zoom button{background:#172c42;color:#c7e5ff;border:1px solid #34516a;border-radius:8px;font-size:14px;padding:9px 12px;min-height:42px}
.b29Bar button{flex:1 0 auto}
.b29Bar .b29Active,.b29Bar button:hover,.b29Steps button:hover,.b29Alt:hover{background:#254362;color:#a1efff;border-color:#6ddff6}
.b29Bar .b29Go,.b29Commit{background:#ffbf59;color:#171d27;border:1px solid #ffda83}
.b29Bar .b29Go:hover,.b29Commit:hover{background:#ffda87;color:#101822}
.b29Deck{position:relative;isolation:isolate;overflow:hidden;border:1px solid #28516d;border-radius:14px;background:radial-gradient(ellipse at center,#17455a 0%,#0b2439 53%,#071424 87%)}
.b29Deck:before{content:"";position:absolute;inset:0;pointer-events:none;z-index:-1;background-image:radial-gradient(#91dbee59 1px,transparent 1px),radial-gradient(#4497b550 .85px,transparent 1px);background-size:67px 49px,37px 31px;background-position:21px 8px,3px 2px}
#b29-stage,#b29-tools{min-width:0;scroll-margin-top:10px}
#b29-view{overflow:auto;aspect-ratio:1.37;display:block;scrollbar-width:thin;scrollbar-color:#426781 #0c1b2b}
#b29-map{display:block;width:100%;min-height:100%;max-width:none;filter:drop-shadow(0px 9px 9px #010a167d);touch-action:manipulation;-webkit-tap-highlight-color:transparent;user-select:none}
.b29Tiles use,.b29Block{cursor:pointer}
.b29Tiles use:hover{fill:#39637a}
.b29Block:hover,.b29Block:focus-visible{filter:brightness(1.3);outline:none}
.b29Block:hover polygon:first-of-type,.b29Block:focus-visible polygon:first-of-type{stroke:white;stroke-width:3}
.b29Placing .b29Block{pointer-events:none;opacity:.45}
.b29Placing .b29Tiles use{cursor:crosshair}
.b29Zoom,.b29Limit,.b29Data{position:absolute;z-index:3;display:flex;align-items:center;gap:6px;left:12px;bottom:12px;color:#b1d2ea;font-size:12px;pointer-events:none;background:#091625cd;padding:5px;border-radius:6px}
.b29Zoom{left:auto;right:10px;bottom:9px;pointer-events:auto;gap:3px;padding:0}
.b29Zoom button{font-size:14px;min-height:34px;min-width:34px;line-height:1;padding:7px}
.b29Data{top:12px;bottom:auto;flex-wrap:wrap}
.b29Data span:first-child{color:#79e6f7;font-weight:bold}
#b29-tools{background:linear-gradient(140deg,#172e45,#0f1f32);border-radius:14px;border:1px solid #2a4963;padding:14px}
.b29Heading h3{margin:0;color:#f7fbff;font-size:18px}
.b29Heading button{font-size:19px;min-height:32px;min-width:34px;padding:4px}
#b29-tools p{font-size:13px;color:#b0cbdf;line-height:1.45;margin:10px 0 12px}
.b29List{display:flex;flex-direction:column;gap:7px;max-height:356px;overflow:auto;scrollbar-width:thin}
.b29Entry{display:flex;flex-shrink:0;padding:10px;text-align:left;justify-content:space-between;align-items:center;gap:6px;min-width:0;background:#0d2033;border:1px solid #2e4961;border-left:3px solid var(--hue);font-size:14px;line-height:1.3}
.b29Entry:disabled{opacity:.56;cursor:default}.b29Entry i{font-style:normal;color:var(--hue);font-size:20px}
.b29Entry small{display:block;font-weight:normal;color:#abc1d6;font-size:12px;margin-top:3px}
.b29Entry:hover{background:#16344d;border-color:var(--hue)}
.b29Commit,.b29Alt{width:100%;margin-top:12px}
.b29Read{font-size:14px;padding:10px 7px;color:#fff0bd;background:#0b1e32;border-radius:8px;text-align:center}
.b29Steps button,.b29Inline button{flex:1}
.b29Steps,.b29Inline{margin-top:10px}
.b29Steps button{font-size:18px}
#b29-tools select{margin:5px 0 0;font-size:14px;padding:9px}
@media(max-width:760px){
    .b29Shell{grid-template-columns:minmax(0,1fr);gap:10px}
    .b29Wallet{width:100%;justify-content:space-between;gap:4px}
    .b29Wallet strong{font-size:14px}
    .b29Top{gap:12px;margin:3px 4px 12px}
    .b29Bar button{padding:8px 4px;font-size:13px}
    .b29Bar{gap:4px}
    #b29-view{aspect-ratio:1.16}
    .b29Data{top:4px;left:6px}
    .b29Limit{left:5px;bottom:8px}
    .b29Zoom{right:6px;bottom:6px}
    #b29-tools{padding:11px}
    .b29Sub b{display:none}
    .b29List{max-height:none}
}



.remember28{display:flex;gap:10px;align-items:center;cursor:pointer;margin:16px 0}
.remember28 input{width:18px;height:18px;margin:0;accent-color:#67dbff}
#deleteDialog{width:min(410px,93vw);padding:22px;border:1px solid #a24c5c;background:#101c2e;color:#ecf4ff;border-radius:15px}
#deleteDialog::backdrop{background:#030b19db}
#deleteDialog input{width:100%;box-sizing:border-box}
#deleteError{color:#ff9faa}
button.danger28{background:#a82c41;color:#fff;border:1px solid #f56976}
#bossSupplies .cmd-card,#merchantSupplies .cmd-card{min-width:0}
#bossSupplies select,#merchantSupplies select{max-width:100%;margin:6px 0}


#v2-boss-content .army-card{overflow-wrap:anywhere}
#v2-boss-content summary{cursor:pointer;color:#a3dcff;padding:7px 0}
#v2-boss-content p{line-height:1.45}
#v2-boss-content .army-actions{margin:0 0 12px}
.siegeSplit,.siegeBrief{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}
.siegeSplit h3{margin:14px 0}
.siegeSplit strong{color:#f7c788}
.siegeBrief b{background:#10253e;border:1px solid #335572;border-radius:9px;padding:10px;font-size:14px;flex:1 0 auto;color:#8fdbff}
.siegeStage canvas{display:block;width:100%;border:1px solid #30557b;border-radius:12px;margin:14px 0}
.siegeHp{background:#0b1420;border:1px solid #774655;border-radius:10px;height:14px;overflow:hidden;margin:6px 0 10px}
.siegeHp>div{height:100%;background:linear-gradient(90deg,#e35b4e,#ffc76b);transition:width 0.5s}
.siegePicks,.siegeUnits{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.siegePicks select{margin-bottom:3px;font-size:14px;padding:11px 5px}
.siegeUnits>div{padding:10px;border-radius:8px;background:#0b1c31;color:#b6d3ef;font-size:13px}
.siegeUnits b{display:block;color:white;margin-bottom:5px}
.siegeUnits .v2-track{margin:5px 0;height:6px}
.siegeLaunch{margin:18px 0 8px;width:100%;background:#ffc262;border-color:#ffe4a8;color:#122235}
.siegeLaunch:hover{background:#ffdb91}
@media(max-width:750px){.siegePicks,.siegeUnits{grid-template-columns:repeat(2,minmax(0,1fr))}}


#army-notice{position:fixed;left:50%;bottom:max(14px,env(safe-area-inset-bottom));transform:translateX(-50%);z-index:1100;box-shadow:0 8px 35px #000a;border:1px solid #6588a8;width:max-content;max-width:min(90vw,570px);text-align:center;pointer-events:none}
.siegeUnits b{border-left:3px solid var(--unit);padding-left:5px}
.siegeStage{overflow:hidden}
#siegeLive h3{margin-block:14px}


#army-panel-wars .cmd-card{min-width:0;overflow-wrap:anywhere}
#army-panel-wars select{margin:6px 0;width:100%;min-width:0}
.war-row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:14px 0;border-top:1px solid #34445e}
.war-row small,#army-panel-wars summary{display:block;color:#97dfff;margin:6px 0}
#army-panel-wars summary{cursor:pointer}
#army-panel-wars input[type=checkbox]{width:auto;accent-color:#52d7ff}

#page-armies .cmd-title{color:var(--accent);display:flex;align-items:center;gap:12px;overflow-wrap:anywhere}
.cmd-title span{display:grid;place-items:center;border:1px solid currentColor;width:44px;height:44px;border-radius:14px;font-size:28px;background:#101c32}
.cmd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,245px),1fr));gap:14px;margin-top:16px}
.cmd-card,.cmd-front{padding:16px;background:linear-gradient(130deg,#142a40,#091324);border:1px solid #314967;border-radius:14px;overflow-wrap:anywhere}
.cmd-card small,.cmd-card b,.cmd-log b{color:#78e2ff;letter-spacing:.04em}
.cmd-card summary{cursor:pointer;color:#b4cfea}
.cmd-front progress{display:block;width:100%;margin:12px 0;accent-color:#5ce5bf}
.cmd-log{max-height:240px;overflow:auto;overflow-wrap:anywhere;background:#081321;padding:12px;border-radius:10px}
.cmd-log p{margin:6px 0}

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
let armyCurrentTab = "base";
let armyLoadVersion=0;
let armyRaidSelection = null;

const raidModeKey=()=>"raid-deployment-"+sessionPlayerId+"-"+armyData.army.id;
const raidTarget=["1 Rare or Epic","2 Rares","2 Epics","3 Epics","2 Epics + 1 Legendary","3 Legendaries","4 Legendaries","4 Legendaries + 1 Mythic","3 Legendaries + 2 Mythics","5 Mythics","6 Mythics","6 Mythics + 1 Godly","5 Mythics + 2 Godlies","6 Mythics + 2 Godlies","4 Mythics + 4 Godlies"];
function rememberArmyRaidSelection() {
    const level = document.getElementById("army-raid-level");
    const team = document.getElementById("army-raid-team");
    if (!level || !team || !armyData?.army) return;
    try{localStorage.setItem(raidModeKey(), document.getElementById("raid-mode").value)}catch{}
    document.getElementById("raid-target").textContent="Suggested team · "+raidTarget[Number(level.value)-1];
    armyRaidSelection = {
        username: currentUsername,
        armyId: armyData.army.id,
        level: level.value,
        team: team.value
    };
}

function restoreArmyRaidSelection() {
    try{document.getElementById("raid-mode").value=localStorage.getItem(raidModeKey())||""}catch{}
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
    clearTimeout(el.dismissTimer);
    el.setAttribute("role",error?"alert":"status");
    el.textContent = message;
    el.className = "army-notice" + (error ? " army-error" : " army-success");
    el.style.display = "block";
    el.dismissTimer=window.setTimeout(() => {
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
    const version=++armyLoadVersion;
    const content = document.getElementById("army-content");
    if (!content) return;

    content.innerHTML = '<div class="army-card">Loading Army information...</div>';

    try {
        const freshArmy=await armyRequest("/api/v1/armies/me");
        if(version!==armyLoadVersion)return;
        armyData=freshArmy||{};

        renderArmyDashboard();
    } catch (err) {
        content.innerHTML =
            '<div class="army-card army-error">' +
            armyEscape(err.message || "Could not load Army information.") +
            '</div><button class="army-btn" onclick="loadArmy()">Try again</button>';
    }
}

const cmdColor={Ice:"#74deff",Amber:"#ffc568",Mint:"#60edbc",Violet:"#c9a4ff"};
const cmdMark={Eclipse:"☾",Tempest:"⚡",Star:"★",Shield:"⛨",Bolt:"ϟ",Crown:"♛"};
const cmdSkill={Raider:"Raids every 30 minutes",Defender:"30% more squad health",Strategist:"20% more squad damage",Support:"6 extra tokens per win",Collector:"Finds squad bots and shortens merchant restocks to 18 hours"};
function cmdButton(action,id,label,style=""){
    return `<button class="army-btn ${style}" onclick="commandAct('${action}',${id})">${label}</button>`;
}
function cmdOptions(list,v){
    return list.map(n=>`<option ${n===v?'selected':''}>${armyEscape(n)}</option>`).join("");
}
let cmdBusy=false;
async function commandAct(action,target=0){
    if(cmdBusy)return;
    if(action==="dismiss"&&!confirm("Dismiss this AI recruit? Its level and service record will be lost."))return;
    if(action==="end"&&!confirm("Close this invitation or Alliance? Its shared progress and chat will no longer be available."))return;
    const body={action,target};
    if(action==="customise"){
        body.text=document.getElementById("cmd-name").value;
        body.badge=document.getElementById("cmd-badge").value;
        body.tint=document.getElementById("cmd-tint").value;
    }
    if(action==="chat"){
        body.text=document.getElementById("msg-"+target).value.trim();
        if(!body.text)return;
    }
    cmdBusy=true;
    try{
        const r=await armyRequest("/armies/command","POST",body);
        await loadArmy();
        armyNotice(r.message);
    }catch(e){armyNotice(e.message,true)}
    finally{cmdBusy=false}
}
function aiCards(rows){
    if(!rows.length)return '<p class="army-muted">Accept an applicant to start your first patrol.</p>';
    return '<div class="cmd-grid">'+rows.map(r=>{
        const button=(action,label,style)=>cmdButton(action,r.id,label,style);
        const active=r.grade>=0;
        return `<article class="cmd-card">
            <small>${r.elite?'★ ELITE':'AI'} · ${armyEscape(r.role)} · LV ${r.level}/30</small>
            <h3>${armyEscape(r.callsign)}</h3>
            <b>${armyEscape(r.specialty)}</b>
            <p>${cmdSkill[r.specialty]}</p>
            <p>${r.personality} · ${{Bold:"+25% attack",Steady:"+35% HP",Tactical:"Double hit on turns 1, 4, 7…"}[r.personality]} in wars</p>
            <small>${r.stats.atk} ATK · ${r.stats.hp} HP · ${r.battles} wars · ${r.knockouts} KOs · ${armyNumber(r.damage)} damage</small>
            <details><summary>Squad · ${r.squad.length}</summary><p>${r.squad.map(armyEscape).join(" · ")}</p></details>
            ${active?`<p>${r.wins} wins · ${armyNumber(r.earned)} tokens<br>Next patrol in ${r.next} min</p>
                <p class="army-muted">${armyEscape(r.report||"First patrol underway")}</p>`:""}
            <div class="army-actions">${active?
                (r.grade<2?button("promote","Promote"):"")+(r.grade>0?button("demote","Demote"):"")+button("dismiss","Dismiss","danger"):
                button("accept","Accept","primary")+button("reject","Reject")}</div>
        </article>`;
    }).join("")+'</div>';
}
function alliancePanel(cmd){
    const esc=armyEscape;
    return `<div class="army-card"><h3>Alliance operations</h3>
      <p>Invite another commander to fight a shared weekly siege. Members and Treasuries stay separate. Each active alliance has its own chat.</p>
      <p class="army-muted">Week ${esc(cmd.cycle)} · Each raid victory deals damage equal to its level. Each ally must deal 100 damage. Earn 500 Treasury Tokens once per Army per week.</p>
      <button class="army-btn" onclick="loadArmy()">Refresh Alliances</button></div>
      ${cmd.links.map(l=>{
        const btn=(a,t,style)=>cmdButton(a,l.id,t,style);
        return `<div class="army-card"><h3>${esc(l.name)} · ${esc(l.username)}</h3>
         ${l.status==="pending"?`<p>${l.incoming?"Invitation received":"Invitation sent"}</p>
           ${l.incoming?btn("ally","Accept alliance","primary"):""} ${btn("end",l.incoming?"Decline":"Withdraw")}`:
         `<div class="cmd-front"><b>Alliance siege · ${200-l.mine-l.theirs} HQ remaining</b>
           <progress max="200" value="${l.mine+l.theirs}"></progress>
           You ${l.mine}/100 · Ally ${l.theirs}/100</div>
           ${cmd.claimed?"Weekly reward collected":l.mine+l.theirs===200?btn("claim","Claim 500 Treasury Tokens","primary"):'<button class="army-btn" onclick="armyTab(\'raids\')">Launch a raid</button>'}
           <h4>Alliance chat</h4><div class="cmd-log">${l.messages.map(m=>`<p><b>${esc(m.username)}</b> ${esc(m.message)}</p>`).join("")||"No messages yet."}</div>
           <input class="army-input" aria-label="Message ${esc(l.name)}" id="msg-${l.id}" maxlength="300" placeholder="Message your ally">
           ${btn("chat","Send","primary")} ${btn("end","End alliance","danger")}`}
         </div>`;
      }).join("")}
      <div class="army-card"><h3>Find allies</h3><div class="cmd-grid">
      ${cmd.others.map(a=>`<article class="cmd-card"><small>${esc(a.rank)}</small><h3>${esc(a.name)}</h3><p>Leader · ${esc(a.username)}</p>${cmdButton("invite",a.id,"Invite")}</article>`).join("")||"No other available Armies yet."}</div></div>`;
}

let warBusy=false;
async function sendWar(action,target=0){
    if(warBusy)return;
    const val=id=>document.getElementById("war-"+id).value;
    const body={action,target};
    if(action==="save"){
        body.bots=[0,1,2].map(i=>val("b"+i));
        body.ai=[0,1,2].map(i=>Number(val("a"+i)));
        body.defend=document.getElementById("war-auto").checked;
    }
    if(action==="pledge"){
        body.target=Number(val("ally"));
        body.helper=Number(val("helper"));
    }
    warBusy=true;
    try{
        const res=await armyRequest("/armies/wars","POST",body);
        await loadArmy();
        armyNotice(res.message);
    }catch(e){armyNotice(e.message,true)}
    finally{warBusy=false}
}
async function loadWars(){
    const panel=document.getElementById("army-panel-wars");
    if(!panel)return;
    try{
        const w=await armyRequest("/armies/wars"),army=armyData.army,id=army.id;
        const e=armyEscape,fmt=armyNumber;
        const team=army.command.ai.filter(x=>x.grade>=0);
        const allies=army.command.links.filter(x=>x.status==="active");
        const name=i=>e(w.board.find(a=>a.id===i)?.name||"Former army");
        const other=x=>x.attacker===id?x.defender:x.attacker;
        const btn=(label,action,n=0)=>`<button class="army-btn" onclick="sendWar('${action}',${n})">${label}</button>`;
        const pick=(key,label,opts,current)=>`<label>${label}<select class="army-select" id="war-${key}">
          <option value="">None</option>${opts.map(([v,t])=>`<option value="${e(v)}" ${v===current?"selected":""}>${e(t)}</option>`).join("")}</select></label>`;
        const ai=team.map(x=>[x.id,x.callsign+" · Lv "+x.level+" · "+x.personality+(x.elite?" ★":"")]);
        const me=w.board.find(a=>a.id===id);
        const history=x=>{
            const [a,b]=x.report.teams;
            const units=row=>row.map(u=>`${e(u.name)} · ${u.hp}/${u.start} HP · ${u.dealt} damage`).join("<br>")||"Empty";
            return `<details class="cmd-card"><summary>${!x.winner?"Draw":x.winner===id?"Victory · +25 trophies · +100 tokens":"Defeat"} · ${name(x.attacker)} ${x.report.scores.join(" : ")} ${name(x.defender)}</summary>
             ${a.map((lane,i)=>`<div class="war-row"><b>Lane ${i+1}</b><div><small>${name(x.attacker)}</small>${units(lane)}<small>${name(x.defender)}</small>${units(b[i])}</div></div>`).join("")}</details>`;
        };
        panel.innerHTML=`<section class="army-card">
          <div class="war-row"><h2>Army Wars</h2><b>🏆 ${fmt(me.trophies)} · ${me.war_wins} wins</b>
          <button class="army-btn" onclick="loadArmy()">Refresh</button></div>
          <p>Win more lanes than your opponent to earn 25 trophies and 100 personal Army Tokens. Each lane goes to the side with more HP left. Draws pay nothing.</p>
          ${w.pending.length?"<h3>Challenges</h3>":""}
          ${w.pending.map(x=>`<div class="war-row"><b>${x.defender===id?"From":"To"} ${name(other(x))} · ${x.minutes}m left</b><div>${x.defender===id?btn("Accept","accept",x.id):""} ${btn(x.defender===id?"Decline":"Withdraw","close",x.id)}</div></div>`).join("")}
          ${w.history.length?"<h3>Battle reports</h3>"+w.history.map(history).join(""):""}
        </section>
        <section class="army-card"><h3>Formation · Attack & defence</h3>
          <p>Save before challenging or accepting. Each lane can have one Transformer and one recruit. Your Transformer takes the first hits. Recruits can only fight in one lane.</p>
          <div class="cmd-grid">${[0,1,2].map(i=>`<div class="cmd-card"><h3>Lane ${i+1}</h3>
            ${pick("b"+i,"Transformer",army.roster.filter(t=>t.quantity>0).map(t=>[t.transformer,t.transformer+" ×"+t.quantity+" · "+t.rarity]),w.formation?.bots[i])}
            ${pick("a"+i,"Recruit",ai,w.formation?.ai[i])}</div>`).join("")}</div>
          <p><label><input id="war-auto" type="checkbox" ${w.defend?"checked":""}> Automatically fight new challenges, even offline</label></p>
          ${btn("Save formation","save")}
        </section>
        <section class="army-card"><h3>Allied reinforcements</h3>
          <p>${w.backup?e(w.backup.callsign)+" from "+e(w.backup.ally)+" covers your weakest lane.":"No incoming support."} The highest-level recruit offered joins the fight.</p>
          ${allies.length?`<div class="cmd-grid">${pick("ally","Support an ally",allies.map(l=>[l.id,l.name]),w.pledge)}${pick("helper","Send a recruit",ai,w.helper)}</div>
          <p>Choose None for the ally to withdraw support.</p>${btn("Update support","pledge")}`:"Form an alliance to send a recruit."}
        </section>
        <section class="army-card"><h3>Global leaderboard</h3>
          <p>Challenges last 24 hours. Automatic defenders fight immediately. Rematches unlock after 24 hours.</p>
          ${w.board.map((a,i)=>{
            const wait=w.cool.find(x=>other(x)===a.id);
            return `<div class="war-row"><div><b>#${i+1} · ${e(a.name)} · 🏆 ${fmt(a.trophies)}</b>
            <small>${e(a.rank)} · ${a.war_wins} wins / ${a.war_games} wars</small></div>
            ${a.id===id?"Your army":allies.some(l=>l.other===a.id)?"Ally":wait?"Rematch in "+wait.minutes+"m":w.pending.some(x=>other(x)===a.id)?"Pending":btn(a.defend?"Fight now":"Challenge","challenge",a.id)}</div>`
          }).join("")}
        </section>`;
    }catch(err){panel.textContent=err.message}
}


let supplyBusy=false;
async function loadSupplies(shop){
    const el=document.getElementById(shop+"Supplies");
    if(!el)return;
    el.textContent="Checking stock…";
    try{
        const d=await armyRequest("/armies/supplies");
        if(!el.isConnected)return;
        const boss=shop==="boss", roster=armyData.army.command.ai, esc=armyEscape;
        const selector=(id,items)=>items.length?`<select id="opt-${id}" class="army-select" aria-label="Choose recruit">${items.map(r=>`<option value="${r.id}">${esc(r.callsign)} · Lv ${r.level}</option>`).join("")}</select>`:"";
        const trainees=roster.filter(x=>x.grade>=0&&x.level<30);
        const applicants=roster.filter(x=>x.grade<0&&!x.elite);
        const button=(x,payment,label)=>`<button class="army-btn" onclick="supplyOrder('${x}','${payment}',${d.supply_version},${d.world},this)">${label}</button>`;
        el.innerHTML=`<h3>${boss?"Boss Shop":"Field supplies"}</h3>
         <p class="army-muted">${boss?armyNumber(d.boss_tokens)+" Boss Tokens · "+d.matrix_cores+" Matrix Cores. Emblems equip immediately.":"Capsules open immediately in "+esc(d.world_name)+". Each gives one random Transformer of the listed rarity."}</p>
         <div class="cmd-grid">${d.goods.filter(x=>x.shop===shop).map(x=>`<div class="cmd-card">
          <h3>${esc(x.title)}</h3><p>${x.price} ${boss?"Boss":"Army"} Tokens</p>
          ${x.sku==="drill"?selector("drill",trainees):""}
          <div class="army-actions">${x.owned?"Unlocked":boss?button(x.sku,"boss","Buy"):x.sku==="drill"&&!trainees.length?"Build Barracks and accept a recruit below level 30 first.":button(x.sku,"personal","Buy (Personal)")+button(x.sku,"treasury","Buy (Treasury)")}</div>
         </div>`).join("")}</div>${boss?`<h3>Elite recruitment · ${d.elite_tickets} tickets</h3><p>Upgrade an applicant to Elite for +25% attack and health. Accept the applicant in AI recruits to add them to your Army.</p>
         ${d.elite_tickets?(applicants.length?selector("redeem",applicants)+button("redeem","ticket","Use 1 ticket"):"Build Barracks and choose a non-Elite applicant."):"" }`:""}`;
    }catch(err){el.textContent=err.message}
}
async function supplyOrder(sku,payment,version,world,button){
    if(supplyBusy)return;
    const target=document.getElementById("opt-"+sku);
    const card=button.closest(".cmd-card");
    const cost=card?card.querySelector("p").textContent:"1 Elite ticket";
    const item=card?card.querySelector("h3").textContent:"Upgrade applicant to Elite";
    const from={treasury:" from the Army Treasury",personal:" from your personal balance"}[payment]||"";
    if(!confirm(item+(target?" · "+target.selectedOptions[0].textContent:"")+"\nSpend "+cost+from+"?"))return;
    supplyBusy=true;
    try{
        const result=await armyRequest("/armies/supplies","POST",{sku,payment,version,world,target:Number(target?.value||0)});
        updateEnergon(result.wallet.energon);
        await Promise.all([loadCollection(),loadArmy()]);
        armyNotice(result.message);
    }catch(err){armyNotice(err.message,true)}
    finally{supplyBusy=false}
}


const map29Hue={hq:"#62dfff",members:"#8af1ba",merchant:"#ffbc68",generator:"#81ffdb",wars:"#ff776b",boss:"#ca93ff",bossShop:"#ff94c7",lab:"#93a7ff",allies:"#f5d977",tower:"#8fddf5",hangar:"#abc1da"};
const map29Names={hq:"HQ",members:"Barracks",merchant:"Merchant",generator:"Power",wars:"War Room",boss:"Portal",bossShop:"Boss Shop",lab:"Matrix",allies:"Embassy"};
const map29Point=(i,j,z=0)=>[(i-j)*30,(i+j)*16-z];
function diamond29(x,y,w){
    return [[x,y],[x+w,y],[x+w,y+w],[x,y+w]].map(v=>map29Point(...v).join(",")).join(" ");
}
function structure29(key,tint){
    const f=map29Hue[key],G="#536c86",D="#253951",S="#101f33",L="#b9d6e4",A="#fdad47";
    let a="";
    const p=map29Point;
    const poly=(points,fill,line="#091c2b",width=.85)=>a+=`<polygon points="${points.map(q=>q.join(',')).join(' ')}" fill="${fill}" stroke="${line}" stroke-width="${width}" stroke-linejoin="round"/>`;
    const line=(x,y,u,v,c,w=1)=>a+=`<path d="M${x},${y} L${u},${v}" stroke="${c}" stroke-width="${w}"/>`;
    const dot=(x,y,r,c)=>a+=`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
    const ellipse=(x,y,rx,ry,c,s="none",w=1)=>a+=`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${c}" stroke="${s}" stroke-width="${w}"/>`;
    function box(x,y,w,d,z,h,top=G,left=D,right=S){
        const i=x-w/2,j=y-d/2;
        const pt=(u,v,r)=>p(i+w*u,j+d*v,z+h*r);
        poly([pt(0,1,0),pt(1,1,0),pt(1,1,1),pt(0,1,1)],left);
        poly([pt(1,1,0),pt(1,0,0),pt(1,0,1),pt(1,1,1)],right);
        poly([pt(0,0,1),pt(1,0,1),pt(1,1,1),pt(0,1,1)],top);
        line(...pt(0,0,1),...pt(0,1,1),"#daeeff80");
    }
    function mast(x,y,h,flag=false){
        line(x,y,x,y-h,"#859ab2",2);
        if(flag)poly([[x,y-h],[x+19,y-h+4],[x+14,y-h+9],[x+19,y-h+13],[x,y-h+10]],tint);
        dot(x,y-h,3,"#fff0af");dot(x,y-h,6,"#ffd27a32");
    }
    const side=({hq:4,boss:3,members:3,wars:3,hangar:3})[key]||2;
    const w=side-.16;
    box(0,0,w,w,0,6,"#334c65","#0b2135","#11273a");
    box(0,0,w-.18,w-.18,6,3,"#48637b","#314156","#1d344a");
    for(let i of [-1,1]){
        line(i*w*27,-6,0,w*14.4-6,f,1.5);
        for(let j=0;j<3;j++)line(i*(11+6*j),w*15-8-j*3,i*(14+6*j),w*15-9-j*3,A,1.8)
    }
    if(key==="hq"){
        box(0,0,3.03,3.03,9,9);
        for(let i of [-1,1]){
            const x=i*1.03;
            box(x,-1,.67,.68,18,30,L,G,D);
            box(x,-1,.77,.8,48,5,L,f,D);
            box(x,-1,.59,.6,53,6);
            if(i<0)mast(...p(x,-1,59),23);
            box(x,.75,.78,1.47,18,21,L,G,D);
            for(let k=0;k<4;k++)box(x,.22+.33*k,.58,.20,39,3,D,S,S);
            line(...p(x-.24,1.5,31),...p(x+.24,1.5,31),tint,3);
        }
        box(0,-.15,1.65,1.62,18,29,G,D,S);
        for(let i=0;i<3;i++){
            box(0,-.15,1.67,1.63,46+i*8,4,G,tint,"#2679ac");
            box(0,-.15,1.73,1.69,50+i*8,4,"#839eb5",D,S);
        }
        box(0,-.15,1.47,1.45,70,5,L,G,D);
        box(0,-.15,1.08,1.06,75,5,D);
        box(0,-.15,.71,.70,80,4,tint,"#277197","#215e84");
        mast(...p(0,-.15,84),29,true);
        box(.39,1,.76,.7,17,12,S);
        for(let j=0;j<5;j++)box(.39,.97+j*.16,.58,.16,8,18-3*j,L,D,S);
        box(1.20,1,.42,.58,17,25,L,"#d48630","#724622");
        box(.98,-1,.4,.43,58,6,tint);
    }else if(key==="members"||key==="hangar"){
        for(let j=0;j<2;j++){
            const y=-.69+j*1.19;
            box(-.19,y,1.9,1.02,9,19,G,"#426574",D);
            box(-.19,y,1.6,.76,28,7,key==="hangar"?G:"#729789",D,S);
            for(let i=0;i<5;i++)box(-.86+i*.32,y,.09,.8,35,2,D);
            box(.8,y,.06,.81,10,14,S,S,S);
            for(let i=0;i<3;i++)line(...p(.84,y-.37,12+4*i),...p(.84,y+.37,12+4*i),i===2?f:G,1.7);
        }
        box(-.94,.93,.55,.66,10,26,L,D,S);mast(...p(-.94,.93,37),17,true);
        for(let j=0;j<6;j++)box(1.1,-.92+j*.34,.27,.09,9,1,A);
    }else if(key==="tower"||key==="generator"){
        for(const i of key==="tower"?[0]:[-1,1]){
            const x=i*.39;
            box(x,0,.65,.97,9,9);
            const [u,v]=p(x,0,18),h=key==="tower"?34:29;
            if(key==="tower"){
                for(let dir of [-1,1]){
                    line(u+12*dir,v,u+4*dir,v-h,G,5);
                    line(u+10*dir,v-3,u-6*dir,v-h+3,L,2)
                }
                box(0,0,.7,.7,h+14,7,L,D,S);mast(u,v-h-4,19);
            }else{
                a+=`<rect x="${u-10}" y="${v-h}" width="20" height="${h}" fill="url(#neon29)"/>`;
                for(let n of [0,5,17,28])ellipse(u,v-n,11,5,"none",S,2);
                ellipse(u,v-h,11,6,L,D,2);ellipse(u,v-h,7,4,S);ellipse(u,v-h,5,2,f)
            }
        }
    }else if(key==="merchant"||key==="bossShop"){
        box(-.16,-.15,1.15,1.18,9,19,L,D,S);
        const c=key==="merchant"?"#de6e37":"#af477f";
        for(let i=0;i<6;i++){
            const x=-.91+i*.25;
            box(x+.125,-.12,.25,1.45,27,5,i%2?c:"#ffe3bb",i%2?c:"#efbc81",c);
        }
        box(-.08,-.15,.72,.68,32,3,S);
        poly([[-10,-40],[0,-47],[10,-40],[0,-33]],f);
        for(let i=0;i<3;i++)box(.61,-.41+.45*i,.38,.38,9,8+i*2,i===1?f:L,c,D);
    }else if(key==="boss"||key==="lab"){
        const portal=key==="boss",r=portal?38:19;
        box(0,0,1.28,1.28,9,10,G);
        if(portal){
            ellipse(0,-48,r+9,r+9,S,D,4);
            ellipse(0,-48,r,r,"url(#rift29)",f,4);
            for(let i=0;i<12;i++){
                const a=i*Math.PI/6;
                line(40*Math.cos(a),-48+40*Math.sin(a),48*Math.cos(a),-48+48*Math.sin(a),i%3===0?f:G,6);
            }
            for(let i=0;i<4;i++)ellipse(0,-48,25-i*5,25-i*5,"none","#f4bbff88");
            dot(0,-48,5,"#fae0ff");
            for(let i of [-1,1])box(.6+i*.57,.6-i*.57,.6,.6,9,20,L,G,D);
        }else{
            ellipse(0,-20,23,11,S,f,2);
            for(let i=0;i<3;i++)a+=`<ellipse cx="0" cy="-42" rx="26" ry="10" stroke="${f}" fill="none" stroke-width="1.7" transform="rotate(${i*60} 0 -42)"/>`;
            poly([[-9,-42],[0,-57],[9,-42],[0,-27]],"#78ebff",L);
            poly([[0,-57],[9,-42],[0,-27]],"#6f78ea",L);
        }
    }else if(key==="wars"){
        box(0,0,2.2,2.2,9,16,G,"#924449","#592c41");box(0,0,1.58,1.58,25,8,D);
        for(let i of [-1,1]){
            box(i*.93,-.7,.56,.85,24,17,L,D,S);mast(...p(i*.93,-.7,41),19);
        }
        for(let i=0;i<3;i++)line(2+i*9,-25-i*4,24+i*9,-54-i*4,D,9);
        ellipse(-9,-43,25,15,G,S,4);ellipse(-9,-47,19,12,S,f,2);dot(-9,-47,6,f);
        line(-9,-47,-20,-69,L,2);dot(-20,-69,4,f);
    }else{
        for(let i of [-1,1]){
            box(.4*i,0,.52,1.02,9,29,L,G,D);
            box(.4*i,0,.58,1.08,38,4,f,D,G);
            mast(...p(.4*i,0,43),17,true);
        }
    }
    return a;
}



let baseTool="home",basePick=null,baseZoom=1,baseWallet="treasury",baseBusy=false,baseOwner=null;
const b29=id=>document.getElementById("b29-"+id);
const baseKind=k=>k.split("-")[0];
function baseSpec(k){return armyData.army.base.catalog.find(f=>f.key===baseKind(k))}
function baseTop(a,d){
    const cmd=a.command;
    if(baseOwner!==a.id){baseOwner=a.id;resetBase();armyCurrentTab="base"}
    return `<div class="b29Top">
        <div class="b29Title"><div class="b29Badge" style="--accent:${cmdColor[cmd.tint]}">${cmdMark[cmd.badge]}</div>
        <div><small>ARMY BASE · ${armyEscape(a.rank.toUpperCase())}</small><h2 class="cmd-title">${armyEscape(a.name)}</h2></div></div>
        <div class="b29Wallet"><div>Personal<strong id="army-personal-total">${armyNumber(d.army_tokens)}</strong></div>
        <div>Treasury<strong id="army-treasury-total">${armyNumber(a.treasury)} Tokens</strong></div>
        <div>Boss Tokens<strong id="bossTotal">${armyNumber(d.boss_tokens)}</strong></div></div>
        </div>
        <div id="b29-sub" class="b29Sub"><button class="army-btn" onclick="backToBase()">‹ Back to base</button>
        <b id="b29-section"></b><button class="army-btn" onclick="loadArmy()">Refresh</button></div>
        <div id="army-panel-base" class="army-panel"></div>`;
}
function resetBase(){
    basePick=null;baseZoom=1;baseTool="home";baseWallet="treasury";
}
function openArmyBase(){
    resetBase();armyCurrentTab="base";loadArmy();
}
function backToBase(){
    if(baseBusy)return;
    openArmyBase();
    document.getElementById("page-armies")?.scrollIntoView({block:"start"});
}
function facility29(k){
    if(baseBusy)return;
    const a=armyData.army;
    if(!Object.hasOwn(a.base.layout,k))return;
    if(armyCurrentTab==="base"&&baseTool==="move")return chooseSite(k,true);
    const kind=baseKind(k);
    if(kind==="tower")return baseMode("expand");
    if(kind==="hangar")return showPage("hangars");
    armyTab(kind==="hq"?"overview":kind);
    document.getElementById("page-armies").scrollIntoView({block:"start"});
}
function baseMode(mode){
    if(baseBusy)return;
    basePick=null;baseTool=mode;
    renderBase();
    if(innerWidth<=760&&mode!=="home"&&mode!=="move")b29("tools").scrollIntoView({block:"start"});
}
function baseValid(x,y){
    if(!basePick)return false;
    const b=armyData.army.base,w=baseSpec(basePick.key).size;
    return x>=0&&y>=0&&x+w<=b.size&&y+w<=b.size&&Object.entries(b.layout).every(([k,[i,j]])=>{
        if(basePick.move&&k===basePick.key)return true;
        const v=baseSpec(k).size;
        return x+w<=i||i+v<=x||y+w<=j||j+v<=y;
    });
}
function chooseSite(k,move=false){
    if(baseBusy)return;
    const b=armyData.army.base,f=baseSpec(k);
    const [x,y]=move?b.layout[k]:(f.site||[0,0]);
    basePick={key:k,move,x,y};
    if(!move&&(!f.site))return baseMode("expand");
    baseTool="place";renderBase();
    b29("stage").scrollIntoView({block:"nearest"});
    if(innerWidth<=760)b29("stage").scrollIntoView({block:"start"});
}
function plot29(x,y){
    if(baseBusy)return;
    if(!basePick)return baseMode("build");
    const b=armyData.army.base,limit=b.size-baseSpec(basePick.key).size;
    basePick.x=Math.min(limit,Math.max(0,x));basePick.y=Math.min(limit,Math.max(0,y));
    drawGhost();renderInspector();
}
function drawGhost(){
    if(!basePick)return;
    const {x,y,key}=basePick,f=baseSpec(key),w=f.size,ok=baseValid(x,y);
    const color=ok?"#7affbc":"#ff757e",[u,v]=map29Point(x+w/2,y+w/2);
    b29("ghost").innerHTML=`<polygon points="${diamond29(x,y,w)}" fill="${color}" fill-opacity=".47" stroke="${color}" stroke-width="3"/>
        <use href="#art29-${f.key}" x="${u}" y="${v-4}" opacity=".72"/>
        <polygon points="${diamond29(x,y,w)}" fill="none" stroke="${color}" stroke-width="3" stroke-dasharray="6 4"/>`;
}
function makeMap(){
    const a=armyData.army,b=a.base,s=b.size,r=30*s,h=32*s;
    const deck=diamond29(0,0,s),tint=cmdColor[a.command.tint];
    let floor="",buildings="",walkers="";
    for(let y=0;y<s;y++)for(let x=0;x<s;x++){
        const [u,v]=map29Point(x,y);
        floor+=`<use href="#tile29" data-cell="${x},${y}" x="${u}" y="${v}" fill="${(x+y)%2?"#1e3c51":"#234257"}"/>`;
    }
    const tiles=Object.entries(b.layout).sort((l,r)=>l[1][0]+l[1][1]+baseSpec(l[0]).size-r[1][0]-r[1][1]-baseSpec(r[0]).size);
    for(const [k,[x,y]] of tiles){
        const f=baseSpec(k),w=f.size,kind=f.key,fade=basePick?.move&&basePick.key===k;
        const [u,v]=map29Point(x+w/2,y+w/2);
        const label=map29Names[kind],bw=label?Math.max(47,label.length*7+14):0;
        buildings+=`<g class="b29Block" data-facility="${k}" role="button" tabindex="${basePick?-1:0}" aria-label="${baseTool==='move'?'Move ':''}${f.name}" opacity="${fade?.18:1}">
          <title>${f.name} · ${x+1}, ${y+1}</title>
          <polygon points="${diamond29(x,y,w)}" fill="#0b202c" stroke="${map29Hue[kind]}" stroke-opacity=".57" stroke-width="2"/>
          <use href="#art29-${kind}" x="${u}" y="${v}"/>
          ${label?`<g transform="translate(${u} ${v+w*12-5})"><rect x="${-bw/2}" y="-8" width="${bw}" height="17" rx="5" fill="#06141f" stroke="${map29Hue[kind]}"/>
          <text y="4" fill="#f3fbff" text-anchor="middle" font-size="12" font-weight="bold">${label}</text></g>`:""}
        </g>`;
    }
    const ai=a.command.ai.filter(r=>r.grade>=0).slice(0,8);
    if(!matchMedia("(prefers-reduced-motion: reduce)").matches&&!basePick){
        walkers=ai.map((unit,n)=>`<g pointer-events="none">
           <animateMotion path="M 0 -11 L ${r+18} ${h/2} 0 ${h+11} ${-r-18} ${h/2} Z" begin="-${n*5}s" dur="42s" repeatCount="indefinite"/>
           <ellipse cy="2" rx="7" ry="3" fill="#081425"/>
           <path stroke="#9cbbcd" stroke-width="3" d="M-3 -5v6M3 -5v6"><animateTransform attributeName="transform" type="skewX" values="-16;16;-16" dur=".55s" repeatCount="indefinite"/></path>
           <rect x="-6" y="-12" width="12" height="8" rx="2" fill="${unit.elite?"#ffb956":tint}"/>
           <rect x="-4" y="-18" width="8" height="7" rx="2" fill="#aec4db"/>
           <path d="M-2 -15h5" stroke="#072234" stroke-width="2"/>
        </g>`).join("");
    }
    return `<svg id="b29-map" class="${basePick?'b29Placing':''}" viewBox="${-r-35} -84 ${2*r+70} ${h+137}" xmlns="http://www.w3.org/2000/svg" aria-label="Army base, ${s} by ${s}">
      <defs>
        <linearGradient id="neon29"><stop stop-color="#13757a"/><stop offset=".45" stop-color="#b4ffeb"/><stop offset="1" stop-color="#13b8ad"/></linearGradient>
        <radialGradient id="rift29"><stop stop-color="#fce5ff"/><stop offset=".25" stop-color="#c488ff"/><stop offset=".7" stop-color="#562689"/><stop offset="1" stop-color="#2b1852"/></radialGradient>
        <linearGradient id="wall29"><stop stop-color="#254468"/><stop offset=".5" stop-color="#2b5871"/><stop offset=".5" stop-color="#142c45"/><stop offset="1" stop-color="#112339"/></linearGradient>
        <g id="tile29"><path d="M0 0L30 16 0 32 -30 16Z" stroke="#487088" stroke-width=".84"/><path d="M-2 3l2 -1 2 1M-25 16l3 1.5" fill="none" stroke="#6393a3" stroke-width=".9"/></g>
        ${b.catalog.map(f=>`<g id="art29-${f.key}">${structure29(f.key,tint)}</g>`).join("")}
      </defs>
      <path d="M${-r-23} ${h/2}L0 ${h+13} ${r+23} ${h/2} v18L0 ${h+31} ${-r-23} ${h/2+18}Z" fill="url(#wall29)" stroke="#315b79"/>
      <path d="M${-r-23} ${h/2+9}L0 ${h+22} ${r+23} ${h/2+9}" fill="none" stroke="#6fedff" stroke-width="3" stroke-dasharray="11 17 3 19"/>
      <path d="M0 -13 L ${r+23} ${h/2} 0 ${h+13} ${-r-23} ${h/2} Z" fill="#132a3b" stroke="#578da4" stroke-width="2"/>
      <polygon points="${deck}" stroke="#82e8f9" stroke-width="4"/>
      <g class="b29Tiles">${floor}</g>
      ${buildings}${walkers}<g id="b29-ghost" pointer-events="none"></g>
    </svg>`;
}
function mapClick(event){
    const target=event.target.closest("[data-facility],[data-cell]");
    if(!target)return;
    if(target.dataset.facility)facility29(target.dataset.facility);
    else if(baseTool!=="move")plot29(...target.dataset.cell.split(",").map(Number));
}
function zoom29(step){
    const map=b29("map"),view=b29("view");
    const midX=(view.scrollLeft+view.clientWidth/2)/view.scrollWidth;
    const midY=(view.scrollTop+view.clientHeight/2)/view.scrollHeight;
    baseZoom=step?Math.min(3,Math.max(1,baseZoom+step)):1;
    map.style.width=100*baseZoom+"%";
    view.scrollLeft=midX*view.scrollWidth-view.clientWidth/2;
    view.scrollTop=midY*view.scrollHeight-view.clientHeight/2;
}
function renderBase(){
    const el=document.getElementById("army-panel-base");
    const a=armyData.army,b=a.base;
    const action=(tool,label)=>`<button class="${(baseTool===tool||basePick&&tool===(basePick.move?"move":"build"))?'b29Active':''}" aria-pressed="${baseTool===tool}" onclick="baseMode('${baseTool===tool?"home":tool}')">${label}</button>`;
    el.innerHTML=`<div class="b29Shell">
      <div id="b29-stage">
        <div class="b29Bar">
          ${action("build","Build")}${action("move","Move")}${action("expand","Expand")}
          <button class="b29Go" onclick="armyTab('raids')">Raids</button>
        </div>
        <div class="b29Deck">
          <div class="b29Data"><span>${b.size} × ${b.size}</span> <span>${b.used} / ${b.size**2} tiles</span></div>
          <div id="b29-view">${makeMap()}</div>
          <div class="b29Zoom"><button aria-label="Zoom out" onclick="zoom29(-.5)">−</button><button onclick="zoom29(0)">Fit</button><button aria-label="Zoom in" onclick="zoom29(.5)">+</button></div>
          <span class="b29Limit">${b.expansions} / ${b.cap} expansions</span>
        </div>
      </div>
      <aside id="b29-tools"></aside>
    </div>`;
    const map=b29("map");
    map.onclick=mapClick;
    map.onkeydown=ev=>{if(["Enter"," "].includes(ev.key)){ev.preventDefault();mapClick(ev)}};
    map.style.width=100*baseZoom+"%";
    if(baseZoom>1){
        const view=b29("view");
        view.scrollLeft=(view.scrollWidth-view.clientWidth)/2;
        view.scrollTop=(view.scrollHeight-view.clientHeight)/2;
    }
    drawGhost();renderInspector();
}


function renderInspector(){
    const a=armyData.army,b=a.base,el=b29("tools"),fmt=armyNumber;
    const owned=k=>Object.hasOwn(b.layout,k);
    const heading=(title,body)=>`<div class="b29Heading"><h3>${title}</h3>${baseTool==="home"?'<button onclick="loadArmy()" aria-label="Refresh base">↻</button>':'<button onclick="baseMode(\'home\')" aria-label="Close">×</button>'}</div><p>${body}</p>`;
    const price=(amount,label,act,disabled=false)=>{
        const funds=baseWallet==="personal"?armyData.army_tokens:a.treasury;
        return `${amount?`<label>Pay with<select id="b29-money" onchange="baseWallet=this.value;renderInspector()">
          <option value="treasury" ${baseWallet==="treasury"?"selected":""}>Treasury · ${fmt(a.treasury)} tokens</option>
          <option value="personal" ${baseWallet==="personal"?"selected":""}>Personal · ${fmt(armyData.army_tokens)} tokens</option>
          </select></label>`:""}
          <button class="b29Commit" ${disabled||funds<amount?"disabled":""} onclick="postBase('${act}')">${label}${amount?" · "+fmt(amount)+" tokens":""}</button>
          ${funds<amount?`<p>Earn ${fmt(amount-funds)} more tokens through raids or change the payment source.</p>`:""}`;
    };
    const directory=(key,action,detail)=>{
        const f=baseSpec(key);
        return `<button class="b29Entry" style="--hue:${map29Hue[f.key]}" onclick="${action}">
          <span><b>${f.name}</b><small>${detail}</small></span><i>›</i></button>`;
    };
    if(basePick){
        const {x,y,key,move}=basePick,f=baseSpec(key),ok=baseValid(x,y);
        const same=move&&x===b.layout[key][0]&&y===b.layout[key][1];
        el.innerHTML=heading(f.name,move?"Tap a new plot or use the arrows. Moving is free.":f.info)+`
            <div class="b29Read"><strong>${f.size} × ${f.size}</strong> · ${x+1}, ${y+1} · <span style="color:${ok?"#80f0d6":"#ff8a80"}">${!ok?"Blocked":same?"Current site":"Available"}</span></div>
            <div class="b29Steps">${[[-1,0,"↖"],[0,-1,"↗"],[0,1,"↙"],[1,0,"↘"]].map(([dx,dy,arrow])=>`<button onclick="plot29(${x+dx},${y+dy})">${arrow}</button>`).join("")}</div>
            ${price(move?0:f.cost,move?"Confirm move":f.cost?"Build here":"Build for free",move?"move":"build",!ok||same)}
            <div class="b29Inline"><button onclick="baseMode('${move?'move':'build'}')">Cancel</button>
            ${f.repeat&&move?'<button onclick="postBase(\'remove\')">Remove</button>':""}</div>`;
        return;
    }
    if(baseTool==="expand"){
        const limit=b.expansions>=b.cap;
        el.innerHTML=heading("Base expansion","Each expansion adds two rows and two columns. Your buildings keep their positions.")+
          `<div class="b29Read">${a.rank} · ${b.expansions} of ${b.cap} used</div>
          <p>${limit?(a.next_rank?"Upgrade to "+a.next_rank+" at Headquarters for one more expansion.":"Maximum base size reached."):
            b.fits?"A building still fits. Fill the remaining plots first. The smallest building is a 2×2 Relay Tower.":"No building fits. You can expand now."}</p>
          ${limit?'<button class="b29Commit" onclick="facility29(\'hq\')">Headquarters</button>':
             b.fits?`<div class="b29Read">Next · ${b.size+2} × ${b.size+2} · ${fmt(b.next_cost)} tokens</div><button class="b29Commit" onclick="baseMode('build')">View buildings</button>`:
             price(b.next_cost,`Expand to ${b.size+2} × ${b.size+2}`,"expand")}`;
        return;
    }
    if(baseTool==="build"){
        const offers=b.catalog.filter(f=>!owned(f.key)||f.repeat);
        el.innerHTML=heading("Construction","Choose a building and tap a plot or use the suggested site. Only the final build button spends tokens.")+
          `<div class="b29List">${offers.map(f=>`<button class="b29Entry" style="--hue:${map29Hue[f.key]}" onclick="chooseSite('${f.key}')" ${f.site?"":"disabled"}>
          <span><b>${f.name}</b><small>${f.size}×${f.size} · ${f.site?f.cost?fmt(f.cost)+" tokens":"Free":"No plot fits"}</small></span><i>+</i></button>`).join("")}</div>
          ${offers.some(f=>!f.site&&!f.repeat)?'<p>Short on space? Use Move to rearrange buildings or remove a free tower or hangar.</p>':""}
          ${b.fits?"":'<button class="b29Commit" onclick="baseMode(\'expand\')">Check expansion</button>'}`;
        return;
    }
    const moving=baseTool==="move";
    el.innerHTML=heading(moving?"Move a building":"Your facilities",moving?"Select a building to reposition it. Free towers and hangars can also be removed.":"Tap a building to open it. Add facilities with Build and earn Army Tokens in Raids.")+
        `<div class="b29List">${Object.keys(b.layout).filter(k=>moving||!baseSpec(k).repeat).map(k=>{
            const f=baseSpec(k);
            return directory(k,`facility29('${k}')`,moving?"Plot "+b.layout[k].map(n=>n+1).join(", "):f.key==="members"?(a.member_count-1)+(a.member_count===2?" active recruit":" active recruits"):f.key==="generator"?"Level "+a.generator_level:f.info)
        }).join("")}</div>
        ${moving?'<button class="b29Alt" onclick="postBase(\'organise\')">Auto-arrange buildings</button>':
        `<button class="b29Alt" onclick="baseMode('build')">+ Build facilities</button>`}`;
}
async function postBase(action){
    if(baseBusy)return;
    if(action==="organise"&&!confirm("Rearrange facilities in a compact layout? Free Relay Towers and Hangars will be removed. Your permanent buildings and expansions are kept."))return;
    const b=armyData.army.base,pick=basePick;
    const body={action,revision:b.revision,payment:baseWallet};
    if(pick)Object.assign(body,{key:pick.key,x:pick.x,y:pick.y});
    baseBusy=true;
    try{
        const result=await armyRequest("/armies/base","POST",body);
        basePick=null;baseTool="home";baseZoom=1;
        await loadArmy();armyNotice(result.message);
        if(armyCurrentTab==="base")b29("stage")?.scrollIntoView({block:"nearest"});
    }catch(e){
        armyNotice(e.message,true);
        if(e.message.includes("base changed")){resetBase();await loadArmy()}
    }finally{baseBusy=false}
}


function renderArmyDashboard() {
    const content = document.getElementById("army-content");
    const data = armyData || {};
    const army = data.army || {};
    const cmd = army.command;
    const treasury = army.treasury || 0;
    const personalTokens = data.army_tokens || 0;
    const isLeader = army.role === "Leader";
    const canSpend = isLeader || army.role === "Commander";

    const name = armyGet(army, ["name"], "Your Army");
    const rank = armyGet(army, ["rank"], "Bronze");
    const capacity = armyGet(army, ["capacity", "member_capacity"], 5);
    const generator = armyGet(army, ["generator_level"], 0);
    const slots = armyGet(army, ["raid_slots"], 1);

    const has=key=>Object.hasOwn(army.base.layout,key);
    content.innerHTML = baseTop(army,data)+`
      <div id="army-panel-overview" class="army-panel">
        <div class="army-card">
          <h3>Headquarters · ${armyEscape(rank)}</h3>
          <p>${army.member_count} / ${capacity} members · ${slots} / 8 raid slots · ${army.base.expansions} / ${army.base.cap} expansions used</p>
          <p class="army-muted">A higher rank allows one more base expansion. You must fill your available building plots before expanding.</p>
          <div class="army-actions">
            <button class="army-btn primary" ${army.next_rank?"":"disabled"} onclick="armyUpgrade('rank')">${army.next_rank?"Rank up to "+army.next_rank+" · "+armyNumber(army.rank_cost)+" Treasury Tokens":"Prime · Max rank"}</button>
            <button class="army-btn" ${slots>=8?"disabled":""} onclick="armyUpgrade('raid_slots')">Raid slots ${slots}/8 · ${army.next_slot_cost?armyNumber(army.next_slot_cost)+" Treasury Tokens":"Max"}</button>
          </div>
        </div>
        <div class="army-card">
          <h3>Army identity</h3>
          <label>Army name<input id="cmd-name" class="army-input" maxlength="24" value="${armyEscape(name)}"></label>
          <div class="army-actions">
            <label>Emblem <select id="cmd-badge" class="army-input">${cmdOptions(cmd.badges,cmd.badge)}</select></label>
            <label>Colour <select id="cmd-tint" class="army-input">${cmdOptions(cmd.colors,cmd.tint)}</select></label>
            ${cmdButton("customise",0,"Save identity","primary")}
          </div>
        </div>
      </div>
      <div id="army-panel-members" class="army-panel">
        <div class="army-card">
          <h3>AI applicants</h3>
          <p>Each recruit brings a squad of five. Higher Army ranks attract stronger applicants. Only AI recruits can join your Army.</p>
          ${aiCards(cmd.ai.filter(r=>r.grade<0))}
        </div>
        <div class="army-card">
          <div class="b29Heading"><h3>Active patrols · ${army.member_count} / ${capacity} members</h3>
          <button class="army-btn" onclick="armyUpgrade('capacity')">Upgrade Capacity</button></div>
          <p>Recruits fight hourly and support weekly bosses. Refresh to collect up to 12 hours of patrol earnings. Every five wins grant a level up to 30. Every five wars also grant a level. Elite recruits have 25% more health and attack. Promotions raise raid difficulty and pay.</p>
          ${aiCards(cmd.ai.filter(r=>r.grade>=0))}
        </div>
      </div>
      <div id="army-panel-generator" class="army-panel">
        <div class="army-card">
          <h3>Energon Generator · Level ${generator} / 8</h3>
          <p>Claim ${army.generator_bonus} bonus Energon after your normal hourly reward.</p>
          <div class="army-actions">
            <button class="army-btn primary" onclick="armyClaimGenerator()">Claim Generator</button>
            <button class="army-btn" ${generator>=8?"disabled":""} onclick="armyUpgrade('generator')">${generator>=8?"Max level":"Upgrade Generator · "+armyNumber((generator+1)*1000)+" Treasury Tokens"}</button>
          </div>
        </div>
      </div>
      <div id="army-panel-boss" class="army-panel"><div id="v2-boss-content"></div></div>
      <div id="army-panel-lab" class="army-panel">
        <div class="army-card"><h3>Matrix Laboratory</h3>
          <div style="background:linear-gradient(120deg,#103846,#132038);border:1px solid #367387;border-radius:12px;padding:14px">
            <strong style="color:#73f7db;font-size:19px">◆ Matrix Cores · <span id="core-total"></span></strong>
            <p>Each level 11–15 victory has a 5% chance to drop one core. Spend 3 for one personal reward.</p>
            <div class="army-actions">
              <button class="army-btn" id="core-tokens" disabled onclick="redeemCores('tokens')">2,500 Army Tokens</button>
              <button class="army-btn" id="core-energon" disabled onclick="redeemCores('energon')">2,500 Energon</button>
            </div>
            <div id="core-note" role="status"></div>
          </div>
        </div>
      </div>
      <div id="army-panel-raids" class="army-panel">
        <div class="army-card">
          <h3>Army Raids</h3>
          <div class="army-small">Matrix Cores · <span id="raid-core-total">${data.matrix_cores}</span> · ${has("lab")?'<button class="army-btn" onclick="facility29(&quot;lab&quot;)">Matrix Laboratory</button>':"Build a Matrix Laboratory to exchange cores."}</div>
          <p>Each rarity hits 1.5× as hard as the previous one. Each bot stays in its lane. All lanes lead to the same HQ. On levels 11–15 the HQ fires back at every bot in reach.</p>

          <p class="army-muted">Choose a level and any owned Transformers within your team-slot limit. Deploy them to a lane, clear the defences and destroy the HQ before time runs out.</p>
          <label class="army-label">Raid level (1–15)</label>
          <select class="army-select" id="army-raid-level" onchange="rememberArmyRaidSelection()">
            ${Array.from({length:15},(_,i)=>`<option value="${i+1}">Level ${i+1}${i>=10?" · Matrix Core chance":""}</option>`).join("")}
          </select>
          <label class="army-label" for="raid-mode">Deployment</label>
          <select class="army-select" id="raid-mode" onchange="rememberArmyRaidSelection()">
            <option value="">Manual · Place each bot</option>
            ${[1,2,3,4,5].map(n=>`<option value="${n}">Auto-deploy all · Lane ${n}</option>`).join("")}
          </select>
          <div id="raid-target" class="army-muted"></div>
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

      <div id="army-panel-bossShop" class="army-panel"><div class="army-card" id="bossSupplies"></div></div>
      <div id="army-panel-merchant" class="army-panel">
        <div class="army-card">
          <h3>Army Merchant</h3>
          <p class="army-muted">Choose your personal tokens or your own Army Treasury. A Collector on patrol shortens the stock refresh from 24 to 18 hours.</p>
          <button class="army-btn" onclick="armyLoadMerchant()">Refresh Merchant</button>
          <div id="army-merchant-stock"></div>
          <div id="merchantSupplies"></div>
        </div>
      </div>

      <div id="army-panel-wars" class="army-panel">Loading wars…</div>
      <div id="army-panel-allies" class="army-panel">${alliancePanel(cmd)}</div>
    `;

    restoreArmyRaidSelection();
    raidChoices();
    showCores(data);
    armyTab(armyCurrentTab);
}

function armyTab(name,button=null) {
    if(!armyData?.army?.base)return;
    if(!["base","raids","overview"].includes(name)&&!Object.hasOwn(armyData.army.base.layout,name)){
        armyNotice("Build this facility first.",true);
        name="base";
    }
    armyCurrentTab=name;
    document.querySelectorAll("#page-armies .army-panel").forEach(el=>el.classList.toggle("active",el.id==="army-panel-"+name));
    b29("sub").hidden=name==="base";
    b29("section").textContent=({overview:"Headquarters",members:"Barracks",wars:"Army Wars",allies:"Alliances",lab:"Matrix Laboratory",merchant:"Merchant",generator:"Energon Generator",boss:"Boss Battles",bossShop:"Boss Shop",raids:"Raids"})[name]||"";
    if(name==="base")renderBase();
    else{
        const map=document.getElementById("army-panel-base");
        if(map)map.innerHTML="";
        if(!button)document.querySelector("#page-armies .b29Top")?.scrollIntoView({block:"nearest"});
    }
    if (name === "boss") v2LoadBoss();
    else v2BossStop();
    if (name === "wars") loadWars();
    if(name==="bossShop")loadSupplies("boss");
    if (name === "merchant") armyLoadMerchant();

    if (name === "raids") { armyLoadRaidHistory(); armyResumeRaid(); }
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

async function armyLoadMerchant() {
    const el = document.getElementById("army-merchant-stock");
    if (!el) return;
    el.innerHTML = '<div class="army-empty">Loading Merchant...</div>';

    try {
        loadSupplies("merchant");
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
    const raidTotal=document.getElementById("raid-core-total");
    if(raidTotal)raidTotal.textContent=data.matrix_cores;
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
        const auto_lane=Number(document.getElementById("raid-mode").value)||null;
        const result=await armyRequest("/api/v1/armies/raid","POST",{level,team,auto_lane});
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
'    if (page === "page-armies") openArmyBase();'
)

WEB_PAGE = WEB_PAGE.replace("v1.6", "v1.7").replace("V1.6", "V1.7")


# ============================================================
# V2.0 EXPANSION: worlds, missions, hangars, achievements, bosses
# ============================================================
import asyncio
import logging
from collections import Counter
from datetime import timedelta

# The first two worlds retain their original 20 entries each.
V2_CYBERTRON_BOTS = {
    "Common": ("Hound", "Brawn", "Perceptor", "Kup"),
    "Rare": ("Jetfire", "Springer", "Viewfinder"),
    "Epic": ("Ultra Magnus", "Hot Rod", "Prowl", "Red Alert"),
    "Legendary": ("Ratchet", "Ironhide", "Shockwave", "Soundwave", "Blitzwing"),
    "Mythic": ("Optimus Prime", "Megatron", "Sixshot"),
    "Godly": ("Unicron",)
}
V2_WORLD_NAMES = {1: "Cybertron", 2: "Earth", 3: "Velocitron"}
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
    ("army_join", "Army", "United", "Lead your own Army.", 1, 50, "Ally"),
    ("army_silver", "Army", "Silver Standard", "Be a member of a Silver or higher Army.", 1, 100, "Silver Guard"),
    ("army_gold", "Army", "Golden Standard", "Be a member of a Gold or higher Army.", 1, 200, "Gold Guard"),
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
    if world == 3:
        return list(V30_POOL[rarity])
    if world != 2:
        raise HTTPException(400,"Unknown world.")
    return [name for name in LEGACY_BOTS[rarity] if name not in V2_CYBERTRON_BOTS[rarity]]


EARTH_REQUIRED = frozenset(n for r in BOTS for n in v2_world_pool(2,r))


def draw_capsule(world):
    # The third world has no Godly tier yet. Its 2% goes to the Mythic capsule.
    capsule=weighted_choice(CAPSULE_ODDS)
    if world==3 and capsule=="Godly":
        capsule="Mythic"
    rarity=weighted_choice(CAPSULE_CONTENTS[capsule])
    if world==3 and rarity=="Godly":
        rarity="Mythic"
    return capsule,rarity,secrets.choice(v2_world_pool(world,rarity))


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
    world = con.execute("SELECT selected_world, earth_unlocked, velocitron_unlocked FROM v2_worlds WHERE player_id = %s",
                        (player_id,)).fetchone()
    unlocked = bool(world and world["earth_unlocked"])
    if not unlocked and required.issubset(names):
        con.execute("""
            INSERT INTO v2_worlds (player_id, earth_unlocked) VALUES (%s, TRUE)
            ON CONFLICT (player_id) DO UPDATE SET earth_unlocked = TRUE
        """, (player_id,))
        unlocked = True
    velocity=bool(world and world["velocitron_unlocked"])
    if unlocked and not velocity and (EARTH_REQUIRED.issubset(names) or
            con.execute("SELECT 1 FROM v22_set_rewards WHERE player_id=%s AND set_key='earth'",(player_id,)).fetchone()):
        con.execute("UPDATE v2_worlds SET velocitron_unlocked=TRUE WHERE player_id=%s",(player_id,))
        velocity=True
    v2_save_progress(con, player_id, {
        "collection_25": total, "collection_50": total, "collection_100": total,
        "unique_20": len(names), "unique_40": len(names),
        "mythic": any(r["rarity"] == "Mythic" and r["quantity"] > 0 for r in owned),
        "godly": any(r["rarity"] == "Godly" and r["quantity"] > 0 for r in owned),
        "earth": unlocked
    })
    return {"selected_world": world["selected_world"] if world else 1,
            "earth_unlocked": unlocked, "velocitron_unlocked":velocity, "owned_names": names}


def v2_selected_world(con, player_id):
    row = con.execute("SELECT selected_world, earth_unlocked, velocitron_unlocked FROM v2_worlds WHERE player_id = %s",
                      (player_id,)).fetchone()
    if row and row["velocitron_unlocked"] and row["selected_world"]==3:
        return 3
    return 2 if row and row["earth_unlocked"] and row["selected_world"] == 2 else 1


def v2_world_view(con, player_id):
    state = v2_collection_checkpoint(con, player_id)
    worlds = []
    for world, title in V2_WORLD_NAMES.items():
        catalogue = [{"name": n, "rarity": r, "owned": n in state["owned_names"]}
                     for r in BOTS for n in v2_world_pool(world, r)]
        worlds.append({"id": world, "name": title, "unlocked": (True,state["earth_unlocked"],state["velocitron_unlocked"])[world-1],
                       "catalogue": catalogue, "owned": sum(x["owned"] for x in catalogue)})
    return {"selected_world": state["selected_world"], "worlds": worlds}


class V2WorldRequest(BaseModel):
    world: int = Field(ge=1, le=3, strict=True)


@app.get("/api/v1/worlds")
def v2_worlds(player=Depends(current_player)):
    with db() as con:
        return v2_world_view(con, player["id"])


@app.post("/api/v1/worlds/select")
def v2_select_world(data: V2WorldRequest, player=Depends(current_player)):
    with db() as con:
        state = v2_collection_checkpoint(con, player["id"])
        if data.world==3 and not state["velocitron_unlocked"]:
            raise HTTPException(403,"Complete Earth to unlock Velocitron.")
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
    metrics = Counter({"spins": len(results), {1:"cybertron_spins",2:"earth_spins",3:"velocitron_spins"}[world]: len(results)})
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
    v2_save_progress(con, pid, {"army_join": 1, "army_silver": rank in ARMY_RANKS[1:],
                               "army_gold": rank in ARMY_RANKS[2:]})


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
    earned.extend(racing_badges(con,pid))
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
        FROM v2_army_bosses WHERE (army_id=%s OR id IN (
            SELECT battle_id FROM v2_boss_participation WHERE player_id=%s))
            AND status IN ('victory','defeat')
        ORDER BY id DESC LIMIT 10
    """, (member["army_id"],pid)).fetchall()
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
        need_building(member,"boss")
        now = time.time()
        pending = con.execute("""SELECT b.* FROM v2_army_bosses b JOIN v2_boss_participation p
            ON p.battle_id=b.id WHERE p.player_id=%s AND b.status='running'
            AND b.army_id<>%s FOR UPDATE OF b""",(player["id"],member["army_id"])).fetchone()
        if pending:
            row = v2_finish_boss(con,pending,now)
        else:
            row = v2_boss_current(con, member["army_id"], now)
        return v2_boss_view(con, row, member, player["id"], now)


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
            await asyncio.to_thread(v28_settle)
            await asyncio.to_thread(finish_offline_races)
            if catch_up_at and time.monotonic()>=catch_up_at:
                await asyncio.to_thread(v241_upgrade,"v241_earth_catch_up")
                catch_up_at=None
        except Exception:
            logging.getLogger("uvicorn.error").exception("V2 boss worker failed")
        await asyncio.sleep(60)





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
V29_NAMES = tuple(n for n in V22_CATALOGUE if n not in V30_NAMES)
V22_AUTOBOTS = tuple(n for n in V29_NAMES if n not in V22_DECEPTICONS and n != "Unicron")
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
    ("ultimate", "Ultimate Collector", 5000, V29_NAMES),
    ("race_pair","Speed Planet Rivals",500,("Hot Shot","Override")),
    ("race_rookies","Track Partners",300,("Brakedown","Clocker","Ransack","Crumplezone")),
    ("velocitron","Velocitron Completionist",2500,V30_NAMES),
    ("triple_world","Three Worlds",5000,V22_CATALOGUE),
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


# V2.6. A command always belongs to one player. Recruits never acquire player IDs.
BADGES = ("Star", "Shield", "Bolt", "Crown")
COLORS = ("Ice", "Amber", "Mint", "Violet")
SPECIALTIES = ("Raider", "Defender", "Strategist", "Support", "Collector")
GRADES = ("Soldier", "Officer", "Commander")


def new_command(con, pid, source=None, share=0):
    src = source or {}
    row = con.execute("""
        INSERT INTO armies(name,creator_id,rank,capacity,raid_slots,generator_level,treasury,merchant_stock,merchant_refreshed)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
    """, (f"Command #{pid}", pid, src.get("rank","Bronze"), src.get("capacity",5),
          src.get("raid_slots",1), src.get("generator_level",0), share,
          Jsonb(src.get("merchant_stock",[])), src.get("merchant_refreshed",0))).fetchone()
    aid = row["id"]
    if source:
        con.execute("UPDATE army_members SET army_id=%s,role='Leader' WHERE player_id=%s", (aid,pid))
        con.execute("""INSERT INTO command_origins(player_id,former_army,former_role,share)
                       VALUES (%s,%s,%s,%s)""",(pid,src["id"],src["role"],share))
        # Carry unstarted boss submissions forward. Running encounters finish once
        # on their original ledger, including their original participation checks.
        for old in con.execute("""SELECT b.cycle,b.boss,t.team FROM v2_army_bosses b
            JOIN v2_boss_teams t ON t.battle_id=b.id WHERE b.army_id=%s
            AND t.player_id=%s AND b.status='preparing'""",(src["id"],pid)).fetchall():
            battle = con.execute("""INSERT INTO v2_army_bosses(army_id,cycle,boss)
                  VALUES (%s,%s,%s) RETURNING id""",(aid,old["cycle"],Jsonb(old["boss"]))).fetchone()
            con.execute("INSERT INTO v2_boss_teams VALUES (%s,%s,%s)",(battle["id"],pid,Jsonb(old["team"])))
    else:
        con.execute("INSERT INTO army_members(army_id,player_id,role) VALUES (%s,%s,'Leader')",(aid,pid))
    return aid


@app.on_event("startup")
def command_migration():
    with db() as con:
        con.execute("SELECT pg_advisory_xact_lock(260001)")
        first = con.execute("""INSERT INTO app_migrations(migration_key) VALUES ('v26_commands')
                  ON CONFLICT DO NOTHING RETURNING migration_key""").fetchone()
        if first:
            con.execute("""
                LOCK TABLE players,armies,army_members,army_raid_battles IN ACCESS EXCLUSIVE MODE;
                ALTER TABLE armies ADD COLUMN retired BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN badge TEXT NOT NULL DEFAULT 'Shield', ADD COLUMN tint TEXT NOT NULL DEFAULT 'Ice',
                  ADD UNIQUE(id,creator_id);
                CREATE TABLE command_origins(
                    player_id INTEGER PRIMARY KEY REFERENCES players(id), former_army INTEGER REFERENCES armies(id),
                    former_role TEXT NOT NULL,share INTEGER NOT NULL CHECK(share>=0));
                CREATE TABLE command_ai(
                    id SERIAL PRIMARY KEY, army_id INTEGER NOT NULL REFERENCES armies(id),
                    callsign TEXT NOT NULL, specialty TEXT NOT NULL, grade INTEGER NOT NULL DEFAULT -1,
                    level INTEGER NOT NULL, squad JSONB NOT NULL, last_run DOUBLE PRECISION NOT NULL DEFAULT 0,
                    sorties INTEGER NOT NULL DEFAULT 0, wins INTEGER NOT NULL DEFAULT 0,
                    earned BIGINT NOT NULL DEFAULT 0, report TEXT NOT NULL DEFAULT '',
                    UNIQUE(army_id,callsign), CHECK(grade BETWEEN -1 AND 2));
                CREATE TABLE alliances(
                    id SERIAL PRIMARY KEY, sender INTEGER NOT NULL REFERENCES armies(id),
                    recipient INTEGER NOT NULL REFERENCES armies(id), status TEXT NOT NULL DEFAULT 'pending',
                    CHECK(sender<>recipient));
                CREATE UNIQUE INDEX alliance_pair ON alliances(least(sender,recipient),greatest(sender,recipient))
                  WHERE status IN ('active','pending');
                CREATE TABLE alliance_chat(id BIGSERIAL PRIMARY KEY, link INTEGER NOT NULL REFERENCES alliances(id),
                    author INTEGER REFERENCES armies(id),message TEXT NOT NULL, sent TIMESTAMPTZ DEFAULT now());
                CREATE TABLE alliance_front(link INTEGER REFERENCES alliances(id), cycle TEXT, army INTEGER REFERENCES armies(id),
                    damage INTEGER NOT NULL, PRIMARY KEY(link,cycle,army));
                CREATE TABLE alliance_prizes(army INTEGER REFERENCES armies(id), cycle TEXT,
                    link INTEGER REFERENCES alliances(id), PRIMARY KEY(army,cycle));
            """)
            # Change only the membership FK. Active battles follow their owners.
            fk = con.execute("""SELECT conname FROM pg_constraint WHERE conrelid='army_raid_battles'::regclass
                AND confrelid='army_members'::regclass AND contype='f'""").fetchone()
            if fk:
                from psycopg import sql
                con.execute(sql.SQL("ALTER TABLE army_raid_battles DROP CONSTRAINT {}").format(sql.Identifier(fk["conname"])))
            con.execute("""ALTER TABLE army_raid_battles ADD FOREIGN KEY(army_id,player_id)
                         REFERENCES army_members(army_id,player_id) ON UPDATE CASCADE ON DELETE CASCADE""")
            old = con.execute("""SELECT a.*,m.player_id,m.role FROM armies a JOIN army_members m ON a.id=m.army_id
                                 ORDER BY a.id,(m.role='Leader') DESC,m.player_id""").fetchall()
            groups = {}
            for r in old:
                groups.setdefault(r["id"],[]).append(r)
            con.execute("UPDATE armies SET retired=true")
            for former,rows in groups.items():
                base,extra = divmod(rows[0]["treasury"],len(rows))
                for i,r in enumerate(rows):
                    new_command(con,r["player_id"],r,base+(extra if i==0 else 0))
                con.execute("UPDATE armies SET treasury=0 WHERE id=%s",(former,))
            con.execute("""
                CREATE UNIQUE INDEX command_one_owner ON armies(creator_id) WHERE NOT retired;
                ALTER TABLE army_members ADD UNIQUE(army_id), ADD CHECK(role='Leader'),
                    ADD FOREIGN KEY(army_id,player_id) REFERENCES armies(id,creator_id);
            """)
        for p in con.execute("""SELECT p.id FROM players p LEFT JOIN army_members m ON p.id=m.player_id
                              WHERE m.player_id IS NULL ORDER BY p.id FOR UPDATE OF p""").fetchall():
            new_command(con,p["id"])


def ai_roster(con, aid, active=True):
    return con.execute("""SELECT * FROM command_ai WHERE army_id=%s AND (grade>=0 OR %s)
                          ORDER BY grade DESC,level DESC,id""",(aid,not active)).fetchall()


def recruit(con, member):
    aid = member["army_id"]
    rows = ai_roster(con,aid,False)
    used = {x["callsign"] for x in rows}
    tier = ARMY_RANKS.index(member["rank"])
    for _ in range(3-sum(x["grade"]<0 for x in rows)):
        name = random.choice([n for prefix in ("Beacon","Comet","Delta","Echo","Falcon","Glint","Kite","Nova",
            "Orion","Pulse","Quartz","Rook","Slate","Talon","Vector","Zenith") for n in [prefix+str(i) for i in range(10,20)]
            if n not in used])
        used.add(name)
        pool = [b for k in list(LEGACY_BOTS)[max(0,tier-3):3+tier] for b in LEGACY_BOTS[k]]
        con.execute("""INSERT INTO command_ai(army_id,callsign,specialty,level,squad,elite,personality)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",(aid,name,random.choice(SPECIALTIES),
                       random.randint(1,3)+tier*3,Jsonb(random.sample(pool,5)),random.random()<.05,random.choice(("Steady","Tactical","Bold"))))


def ai_interval(r):
    return 1800 if r["specialty"]=="Raider" else 3600


def settle_recruits(con, member):
    # Caller holds the Army row lock. Resolve up to 12h away, never mint player rewards.
    now = time.time()
    total = 0
    for r in ai_roster(con, member["army_id"]):
        interval = ai_interval(r)
        due = int((now-r["last_run"])//interval)
        if due<1:
            continue
        runs = min(due,43200//interval)
        level = min(15,r["level"]+r["grade"])
        battle = new_raid_battle(level,r["squad"][-5:])
        for i,bot in enumerate(battle["bots"]):
            if r["elite"] or r["level"]>15:
                boost=(1.25 if r["elite"] else 1)*(1+.04*max(0,r["level"]-15))
                bot["hp"]=bot["max_hp"]=round(bot["max_hp"]*boost)
                bot["damage"]*=boost
            if r["specialty"]=="Defender":
                bot["hp"]=bot["max_hp"]=round(bot["max_hp"]*1.3)
            if r["specialty"]=="Strategist":
                bot["damage"]*=1.2
            raid_battle_action(battle,"deploy",i,0)
        advance_raid_battle(battle,battle["last_tick"]+91)
        won = battle["status"]=="victory"
        gain = runs*(5+level*2+r["grade"]*3+(6 if r["specialty"]=="Support" else 0)) if won else 0
        wins = runs if won else 0
        squad = r["squad"]
        if r["specialty"]=="Collector" and wins and len(squad)<10:
            squad = squad+[random.choice([b for b in PROFILE_STATS if b not in squad])]
        con.execute("""UPDATE command_ai SET last_run=%s,sorties=sorties+%s,wins=wins+%s,
            earned=earned+%s,level=least(30,level+((wins+%s)/5-wins/5)),report=%s,squad=%s WHERE id=%s""",
            (r["last_run"]+due*interval,runs,wins,gain,wins,
             f"Level {level} · {wins}/{runs} wins · +{gain} Treasury Tokens",Jsonb(squad),r["id"]))
        total += gain
    if total:
        con.execute("UPDATE armies SET treasury=treasury+%s WHERE id=%s",(total,member["army_id"]))
        member["treasury"]+=total


class CommandAction(BaseModel):
    action: str
    target: int = 0
    text: str = Field(default="",max_length=300)
    badge: str = "Shield"
    tint: str = "Ice"


@app.post("/api/v1/armies/command")
def command_action(data: CommandAction, player=Depends(current_player)):
    with db() as con:
        m = require_army(con,player["id"],lock=True)
        require_army_leader(m)
        aid = m["army_id"]
        action = data.action
        if action!="customise":
            need_building(m,"members" if action in ("accept","reject","dismiss","promote","demote") else "allies")
        if "members" in m["base_layout"]:
            settle_recruits(con,m)
        if action=="customise":
            name = data.text.strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{2,23}",name) and name!=m["name"]:
                raise HTTPException(400,"Use 3–24 letters, numbers, spaces, hyphens or underscores.")
            if data.badge not in owned_emblems(con,player["id"]) or data.tint not in COLORS:
                raise HTTPException(400,"Choose a listed emblem and colour.")
            con.execute("SELECT pg_advisory_xact_lock(hashtext(lower(%s)))",(name,))
            if con.execute("SELECT id FROM armies WHERE lower(name)=lower(%s) AND id<>%s",(name,aid)).fetchone():
                raise HTTPException(409,"That Army name is reserved.")
            con.execute("UPDATE armies SET name=%s,badge=%s,tint=%s WHERE id=%s",(name,data.badge,data.tint,aid))
        elif action in ("accept","reject","dismiss","promote","demote"):
            r = con.execute("SELECT * FROM command_ai WHERE id=%s AND army_id=%s FOR UPDATE",(data.target,aid)).fetchone()
            if not r or (r["grade"]<0)!=(action in ("accept","reject")):
                raise HTTPException(409,"Roster changed. Refresh and try again.")
            if action in ("reject","dismiss"):
                con.execute("DELETE FROM command_ai WHERE id=%s",(r["id"],))
            elif action=="accept":
                if army_member_count(con,aid)>=m["capacity"]:
                    raise HTTPException(409,"No open positions. Upgrade capacity first.")
                con.execute("UPDATE command_ai SET grade=0,last_run=%s WHERE id=%s",(time.time(),r["id"]))
            else:
                grade = r["grade"]+(1 if action=="promote" else -1)
                if grade not in range(3):
                    raise HTTPException(400,"Invalid rank.")
                con.execute("UPDATE command_ai SET grade=%s WHERE id=%s",(grade,r["id"]))
            recruit(con,m)
        else:
            alliance_action(con,m,data)
    return {"message":"Command updated."}


def alliance_hits(con, aid, level):
    # Called only from the once-per-battle victory path. Keep both sides independent.
    con.execute("""INSERT INTO alliance_front(link,cycle,army,damage)
        SELECT id,%s,%s,%s FROM alliances WHERE %s IN (sender,recipient) AND status='active' ORDER BY id
        ON CONFLICT(link,cycle,army) DO UPDATE SET damage=least(100,alliance_front.damage+excluded.damage)""",
        (v2_boss_cycle(),aid,level,aid))


def alliance_action(con,m,data):
    aid = m["army_id"]
    action = data.action
    if action=="invite":
        if aid==data.target or not con.execute("""SELECT id FROM armies WHERE id=%s AND NOT retired""",(data.target,)).fetchone():
            raise HTTPException(400,"Choose another active Army.")
        if not con.execute("""INSERT INTO alliances(sender,recipient) VALUES (%s,%s)
            ON CONFLICT DO NOTHING RETURNING id""",(aid,data.target)).fetchone():
            raise HTTPException(409,"This invitation or Alliance already exists.")
        return
    a = con.execute("""SELECT * FROM alliances WHERE id=%s AND %s IN (sender,recipient)
                    AND status IN ('active','pending') FOR UPDATE""",(data.target,aid)).fetchone()
    if not a:
        raise HTTPException(404,"Alliance unavailable.")
    if action=="end":
        con.execute("UPDATE alliances SET status='closed' WHERE id=%s",(a["id"],))
    elif action=="ally" and a["status"]=="pending" and a["recipient"]==aid:
        con.execute("UPDATE alliances SET status='active' WHERE id=%s",(a["id"],))
    elif a["status"]=="active" and action=="chat" and data.text.strip():
        con.execute("INSERT INTO alliance_chat(link,author,message) VALUES (%s,%s,%s)",(a["id"],aid,data.text.strip()))
    elif a["status"]=="active" and action=="claim":
        cycle = v2_boss_cycle()
        done = con.execute("""SELECT sum(damage) AS total FROM alliance_front WHERE link=%s AND cycle=%s""",
                           (a["id"],cycle)).fetchone()["total"]
        if (done or 0)<200 or not con.execute("""INSERT INTO alliance_prizes(army,cycle,link)
            VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING army""",(aid,cycle,a["id"])).fetchone():
            raise HTTPException(409,"Both sides must finish. Only one reward per Army each week.")
        con.execute("UPDATE armies SET treasury=treasury+500 WHERE id=%s",(aid,))
    else:
        raise HTTPException(403,"This action is unavailable.")


def command_view(con,m):
    aid = m["army_id"]
    cycle = v2_boss_cycle()
    links = con.execute("""SELECT a.id,a.status,a.recipient=%s AS incoming,b.name,b.id AS other,p.username,
        coalesce(f.damage,0) AS mine,coalesce(g.damage,0) AS theirs
        FROM alliances a JOIN armies b ON b.id=CASE WHEN a.sender=%s THEN a.recipient ELSE a.sender END
        JOIN players p ON p.id=b.creator_id
        LEFT JOIN alliance_front f ON f.link=a.id AND f.cycle=%s AND f.army=%s
        LEFT JOIN alliance_front g ON g.link=a.id AND g.cycle=%s AND g.army=b.id
        WHERE %s IN (a.sender,a.recipient) AND a.status IN ('active','pending') ORDER BY a.id""",
        (aid,aid,cycle,aid,cycle,aid)).fetchall()
    if "allies" not in m["base_layout"]:
        links=[]
    for link in links:
        if link["status"]=="active":
            link["messages"] = con.execute("""SELECT p.username,c.message FROM alliance_chat c
                 JOIN armies a ON a.id=c.author JOIN players p ON p.id=a.creator_id
                 WHERE c.link=%s ORDER BY c.id DESC LIMIT 40""",(link["id"],)).fetchall()[::-1]
    others = con.execute("""SELECT a.id,a.name,p.username,a.rank FROM armies a JOIN players p ON p.id=a.creator_id
        WHERE NOT retired AND a.id<>%s AND NOT EXISTS (SELECT 1 FROM alliances l
        WHERE %s IN (l.sender,l.recipient) AND a.id IN (l.sender,l.recipient)
        AND l.status IN ('pending','active')) ORDER BY lower(a.name)""",(aid,aid)).fetchall()
    claimed = con.execute("SELECT 1 FROM alliance_prizes WHERE army=%s AND cycle=%s",(aid,cycle)).fetchone()
    if "allies" not in m["base_layout"]:
        others=[]
    roster = ai_roster(con,aid,False) if "members" in m["base_layout"] else []
    for r in roster:
        r["stats"]=war_unit(dict(r,grade=max(0,r["grade"])))
        r["next"] = max(0,round((r["last_run"]+ai_interval(r)-time.time())/60))
        r["role"] = GRADES[r["grade"]] if r["grade"]>=0 else "Applicant"
    return {"ai":roster,"links":links,"others":others,"cycle":cycle,"claimed":bool(claimed),
            "badge":m["badge"],"tint":m["tint"],"badges":owned_emblems(con,m["player_id"]),"colors":COLORS}

# V2.7 Army Wars
@app.on_event("startup")
def war_migration():
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(270001)")
        if c.execute("""INSERT INTO app_migrations(migration_key) VALUES ('v27_wars')
                      ON CONFLICT DO NOTHING RETURNING migration_key""").fetchone():
            c.execute("""
            ALTER TABLE armies ADD COLUMN formation JSONB, ADD COLUMN defend BOOLEAN NOT NULL DEFAULT false,
              ADD COLUMN trophies INTEGER NOT NULL DEFAULT 0, ADD COLUMN war_wins INTEGER NOT NULL DEFAULT 0,
              ADD COLUMN war_games INTEGER NOT NULL DEFAULT 0, ADD COLUMN pledge INTEGER REFERENCES alliances(id),
              ADD COLUMN helper INTEGER REFERENCES command_ai(id) ON DELETE SET NULL;
            ALTER TABLE command_ai ADD COLUMN elite BOOLEAN NOT NULL DEFAULT false,
              ADD COLUMN personality TEXT NOT NULL DEFAULT 'Bold', ADD COLUMN battles INTEGER NOT NULL DEFAULT 0,
              ADD COLUMN damage BIGINT NOT NULL DEFAULT 0, ADD COLUMN knockouts INTEGER NOT NULL DEFAULT 0;
            UPDATE command_ai SET personality=(ARRAY['Bold','Steady','Tactical'])[1+id%3];
            CREATE TABLE war_duels(id SERIAL PRIMARY KEY, attacker INTEGER REFERENCES armies(id) NOT NULL,
              defender INTEGER REFERENCES armies(id) NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
              expires TIMESTAMPTZ NOT NULL DEFAULT now()+interval '24 hours',
              winner INTEGER REFERENCES armies(id), report JSONB, CHECK(attacker<>defender));
            CREATE UNIQUE INDEX war_pending ON war_duels(least(attacker,defender),greatest(attacker,defender))
              WHERE status='pending';
            CREATE INDEX war_home ON war_duels(attacker,id DESC);
            CREATE INDEX war_away ON war_duels(defender,id DESC);
            """)


class WarOrder(BaseModel):
    action: str
    target: int = Field(default=0, ge=0, le=2147483647)
    helper: int = Field(default=0, ge=0, le=2147483647)
    bots: list[str] = []
    ai: list[int] = []
    defend: bool = False


def war_check(ok, message):
    if not ok:
        raise HTTPException(409,message)


def war_unit(r):
    scale=(1+r["level"]*.065+r["grade"]*.15)*(1.25 if r["elite"] else 1)
    return dict(name=r["callsign"],ai=r["id"],skill=r["personality"],
                hp=round(180*scale*(1.35 if r["personality"]=="Steady" else 1)),
                atk=round(40*scale*(1.25 if r["personality"]=="Bold" else 1)))


def war_team(c,a,formation):
    war_check(formation,"Both commanders need a saved formation.")
    bots,ids=formation["bots"],formation["ai"]
    war_check(len(bots)==len(ids)==3 and any(bots+ids),"Select at least one fighter.")
    owned={x["transformer"]:x["quantity"] for x in c.execute(
        "SELECT transformer,quantity FROM collection WHERE player_id=%s ORDER BY transformer FOR UPDATE",
        (a["creator_id"],)).fetchall()}
    recruits={r["id"]:r for r in ai_roster(c,a["id"])}
    lanes=[[],[],[]]
    for lane,name,i in zip(lanes,bots,ids):
        if name:
            war_check(name in PROFILE_STATS and owned.get(name,0)>=bots.count(name),"Check the copies owned in each formation.")
            strength,speed,intel,armor,power=PROFILE_STATS[name]
            scale=RAID_STRENGTH[rarity_of(name)]
            lane.append(dict(name=name,hp=round((130+armor*6+strength*2)*scale),
                             atk=round((23+power+strength+speed*.5+intel*.5)*scale)))
        if i:
            war_check(i in recruits and ids.count(i)==1,"Select each active recruit only once. Check both formations.")
            lane.append(war_unit(recruits[i]))
    return lanes


def war_backup(c,aid):
    return c.execute("""SELECT r.*,a.name AS ally FROM alliances l JOIN armies a
        ON a.pledge=l.id AND a.id IN(l.sender,l.recipient)
        JOIN command_ai r ON r.id=a.helper AND r.army_id=a.id AND r.grade>=0
        WHERE l.status='active' AND %s IN(l.sender,l.recipient) AND a.id<>%s
        ORDER BY r.level DESC,r.id LIMIT 1""",(aid,aid)).fetchone()


def war_fight(c,armies,duel):
    teams=[]
    for a in armies:
        lanes=war_team(c,a,a["formation"])
        ally=war_backup(c,a["id"])
        if ally:
            unit=war_unit(ally)
            unit["name"]+=" · "+ally["ally"]
            min(lanes,key=lambda lane:sum(u["hp"] for u in lane)).append(unit)
        teams.append(lanes)
    scores=[0,0]
    for pair in zip(*teams):
        for team in pair:
            for u in team:
                u.update(start=u["hp"],dealt=0,kos=0)
        # Simultaneous volleys allow a last hit on both sides.
        for turn in range(60):
            alive=[[u for u in side if u["hp"]>0] for side in pair]
            if not all(alive):
                break
            for side in (0,1):
                for u in alive[side]:
                    target=next((t for t in alive[1-side] if t["hp"]),None)
                    if target:
                        crit=u.get("skill")=="Tactical" and turn%3==0
                        hit=min(target["hp"],u["atk"]*(2 if crit else 1))
                        target["hp"]-=hit
                        u["dealt"]+=hit
                        u["kos"]+=int(not target["hp"])
        hp=[sum(u["hp"] for u in side) for side in pair]
        if hp[0]!=hp[1]:
            scores[int(hp[1]>hp[0])]+=1
        for side in pair:
            for u in side:
                if "ai" in u:
                    c.execute("""UPDATE command_ai SET damage=damage+%s,knockouts=knockouts+%s,
                        battles=battles+1,level=least(30,level+((battles+1)%%5=0)::int) WHERE id=%s""",
                        (u["dealt"],u["kos"],u["ai"]))
    winner=None if scores[0]==scores[1] else armies[int(scores[1]>scores[0])]
    wid=winner["id"] if winner else None
    war_check(c.execute("""UPDATE war_duels SET status='done',report=%s,winner=%s,expires=now()+interval '24 hours'
                WHERE id=%s AND status='pending' RETURNING id""",
                (Jsonb(dict(teams=teams,scores=scores)),wid,duel)).fetchone(),"War already settled.")
    c.execute("UPDATE armies SET war_games=war_games+1 WHERE id IN (%s,%s)",tuple(a["id"] for a in armies))
    if winner:
        c.execute("UPDATE armies SET trophies=trophies+25,war_wins=war_wins+1 WHERE id=%s",(wid,))
        c.execute("UPDATE players SET army_tokens=army_tokens+100 WHERE id=%s",(winner["creator_id"],))
    return {"message":f"{winner['name']} wins! +25 trophies and 100 personal Army Tokens." if winner else "Draw. No rewards."}


@app.post("/api/v1/armies/wars")
def war_action(data: WarOrder,player=Depends(current_player)):
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(270002)")
        m=require_army(c,player["id"])
        require_army_leader(m)
        need_building(m,"wars")
        aid=m["army_id"]
        act=data.action
        target=data.target
        c.execute("UPDATE war_duels SET status='expired' WHERE status='pending' AND expires<=now()")
        if act in ("save","pledge"):
            a=c.execute("SELECT * FROM armies WHERE id=%s FOR UPDATE",(aid,)).fetchone()
            if act=="save":
                form=dict(bots=data.bots,ai=data.ai)
                war_team(c,a,form)
                c.execute("UPDATE armies SET formation=%s,defend=%s WHERE id=%s",(Jsonb(form),data.defend,aid))
                return {"message":"Formation saved."}
            if target:
                war_check(c.execute("""SELECT id FROM alliances WHERE id=%s AND status='active'
                    AND %s IN(sender,recipient)""",(target,aid)).fetchone()
                    and data.helper in [x["id"] for x in ai_roster(c,aid)],"Choose an active ally and recruit.")
            c.execute("UPDATE armies SET pledge=%s,helper=%s WHERE id=%s",(target or None,data.helper if target else None,aid))
            return {"message":"Reinforcements updated."}
        if act=="challenge":
            ids=[aid,target]
        else:
            d=c.execute("SELECT * FROM war_duels WHERE id=%s AND status='pending' FOR UPDATE",(target,)).fetchone()
            war_check(d and aid in (d["attacker"],d["defender"]),"Challenge unavailable.")
            if act=="close":
                c.execute("UPDATE war_duels SET status='closed' WHERE id=%s",(target,))
                return {"message":"Challenge closed."}
            war_check(act=="accept" and d["defender"]==aid,"Only the defender may accept.")
            ids=[d["attacker"],aid]
        rows=c.execute("SELECT * FROM armies WHERE id IN (%s,%s) AND NOT retired ORDER BY id FOR UPDATE",tuple(ids)).fetchall()
        war_check(len(rows)==2,"Select another army.")
        armies=sorted(rows,key=lambda a:ids.index(a["id"]))
        war_check(not c.execute("""SELECT id FROM alliances WHERE status='active' AND %s IN(sender,recipient)
                       AND %s IN(sender,recipient)""",tuple(ids)).fetchone(),"Allies cannot fight each other.")
        if act=="challenge":
            war_team(c,armies[0],armies[0]["formation"])
            war_check(not c.execute("""SELECT id FROM war_duels WHERE attacker IN (%s,%s) AND defender IN (%s,%s)
                AND status IN ('pending','done') AND expires>now()""",tuple(ids*2)).fetchone(),"Challenge pending or on 24h cooldown.")
            target=c.execute("INSERT INTO war_duels(attacker,defender) VALUES(%s,%s) RETURNING id",tuple(ids)).fetchone()["id"]
            if armies[1]["defend"]:
                try:
                    war_team(c,armies[1],armies[1]["formation"])
                except HTTPException:
                    # Trades and dismissals can invalidate a saved defence.
                    c.execute("UPDATE armies SET defend=false WHERE id=%s",(ids[1],))
                    return {"message":"Their lineup changed. Challenge sent for manual acceptance."}
            if not armies[1]["defend"]:
                return {"message":"Challenge sent. They have 24 hours to accept."}
        return war_fight(c,armies,target)


@app.get("/api/v1/armies/wars")
def war_view(player=Depends(current_player)):
    with db() as c:
        member=require_army(c,player["id"])
        need_building(member,"wars")
        aid=member["army_id"]
        a=c.execute("SELECT formation,defend,pledge,helper FROM armies WHERE id=%s",(aid,)).fetchone()
        a["backup"]=war_backup(c,aid)
        a["board"]=c.execute("""SELECT id,name,rank,trophies,war_games,war_wins,defend FROM armies
            WHERE NOT retired ORDER BY trophies DESC,war_wins DESC,id""").fetchall()
        a["pending"]=c.execute("""SELECT id,attacker,defender,ceil(extract(epoch FROM expires-now())/60)::int AS minutes
            FROM war_duels WHERE %s IN(attacker,defender) AND status='pending' AND expires>now() ORDER BY id DESC""",(aid,)).fetchall()
        a["history"]=c.execute("""SELECT id,attacker,defender,winner,report FROM war_duels
            WHERE %s IN(attacker,defender) AND status='done' ORDER BY expires DESC LIMIT 10""",(aid,)).fetchall()
        a["cool"]=c.execute("""SELECT attacker,defender,ceil(extract(epoch FROM expires-now())/60)::int AS minutes
            FROM war_duels WHERE %s IN(attacker,defender) AND status='done' AND expires>now()""",(aid,)).fetchall()
        return a


# V2.8. The database owns the health, clock and rewards. A client only submits its team.
BOSS_TIERS = tuple(dict(name=name,rank=ARMY_RANKS[i],hp=hp,attack=attack,reward=reward)
    for i,(name,hp,attack,reward) in enumerate((
        ("Easy",1800,7,25),("Normal",3800,12,35),("Hard",7200,18,45),
        ("Extreme",11500,28,60),("Nightmare",17000,40,75),("Apocalypse",23000,56,95),
        ("Impossible",31000,75,120),("Prime",42000,100,150))))
SIEGE_LENGTH=60
WORLD_STEPS=((75,10),(50,15),(25,25),(0,50))
SIEGE_SKILLS={"Orbital Warden":"Orbital sweep","Rift Colossus":"Gravity crush",
              "Siege Engine":"Missile storm","Void Titan":"Solar rupture"}


class SiegeOrder(BaseModel):
    action: str = Field(max_length=16)
    team: list[str] = Field(default_factory=list,max_length=8)
    tier: int = Field(default=0,ge=0,le=7)
    target: int = Field(default=0,ge=0,le=2147483647)
    cycle: str
    day: str


def siege_units(c,pid,aid,team):
    war_check(1<=len(team)<=8,"Select one to eight Transformers.")
    for name,n in sorted(Counter(team).items()):
        war_check(name in PROFILE_STATS and bounty_lock_owned(c,pid,name,n),
                  "A team no longer owns enough copies. Update the team or withdraw the invitation.")
    units=[]
    for name in team:
        st,sp,intel,arm,power=PROFILE_STATS[name]
        scale=RAID_STRENGTH[rarity_of(name)]
        hp=round((112+arm+st*.35)*scale)
        units.append(dict(name=name,rarity=rarity_of(name),hp=hp,max_hp=hp,atk=round((st+sp*.4+intel*.4+power)/28*scale)))
    for r in sorted(ai_roster(c,aid),key=lambda a:(-a["level"],-a["grade"],-int(a["elite"]),a["id"]))[:2]:
        u=war_unit(r)
        u.update(max_hp=u["hp"],name="AI · "+u["name"],atk=round(u["atk"]*.34))
        units.append(u)
    return units


def siege_create(c,now,cycle,host=None,tier=0):
    if host:
        b=BOSS_TIERS[tier]
        name=v2_boss_config(cycle)["name"]
        health,attack=b["hp"],b["attack"]
    else:
        name="Void Titan"
        health,attack=180000,40
    boss=dict(name=name,health=health,attack=attack,skill=SIEGE_SKILLS[name])
    created=c.execute("""INSERT INTO v28_battles(cycle,host,tier,boss,hp,tick,status)
                 VALUES (%s,%s,%s,%s,%s,%s,'running') ON CONFLICT DO NOTHING RETURNING *""",
                 (cycle,host,tier,Jsonb(boss),health,now)).fetchone()


    if created:
        return created
    war_check(not host,"This Army already started a battle.")
    return c.execute("SELECT * FROM v28_battles WHERE cycle=%s AND host IS NULL FOR UPDATE",(cycle,)).fetchone()


def siege_world(c,cycle,now):
    return c.execute("SELECT * FROM v28_battles WHERE host IS NULL AND cycle=%s FOR UPDATE",
                     (cycle,)).fetchone() or siege_create(c,now,cycle)


def siege_volley(b,active,tick):
    # Allocate the final volley proportionally, including simultaneous allied shots.
    total=b["boss"]["health"]
    attacks=[]
    for s in active:
        age=tick-s["started"]
        power=sum(u["atk"]*(2 if u.get("skill")=="Tactical" and age%3==1 else 1)
                  for u in s["units"] if u["hp"]>0)
        attacks.append(power)
    damage=sum(attacks)
    absorbed=min(damage,b["drones"])
    b["drones"]-=absorbed
    hit=min(b["hp"],damage-absorbed)
    b["hp"]-=hit
    remaining=hit+absorbed
    for s,amount in zip(active,attacks):
        share=round(remaining*amount/damage) if damage else 0
        s["damage"]+=share
        remaining-=share
        damage-=amount
    if not b["hp"]:
        return
    pct=b["hp"]*100/total
    if pct<=50 and not b["wave"]:
        b.update(wave=True,drones=min(1500,total//16))
    ultimate=pct<=10 and not b["ultimate"]
    if ultimate:
        b["ultimate"]=True
    for s in active:
        living=[u for u in s["units"] if u["hp"]>0]
        if not living:
            continue
        age=tick-s["started"]
        power=b["boss"]["attack"]*(1.65 if pct<=25 else 1)
        selected=(age-1)%len(living)
        for i,u in enumerate(living):
            incoming=power if i==selected else 0
            if pct<=75 and age%5==0:
                kind=b["boss"]["name"]
                if kind=="Orbital Warden":
                    incoming+=power*.48
                elif kind=="Rift Colossus":
                    incoming+=power*2.4 if u is max(living,key=lambda x:x["hp"]) else 0
                elif kind=="Siege Engine":
                    incoming+=power*1.1 if (i+age)%3==0 else 0
                else:
                    incoming+=power*(.4 if i%2 else .65)
            if b["drones"] and i==(selected+1)%len(living):
                incoming+=power*.65
            if ultimate:
                incoming+=power*1.8
            u["hp"]=max(0,u["hp"]-round(incoming))


def siege_pay(c,b,s):
    pid=s["player_id"]
    if b["host"]:
        won=b["status"]=="victory"
        # Negative IDs disambiguate new encounters from existing serial boss IDs.
        changed=c.execute("""UPDATE v2_boss_participation SET status=%s,reward=%s
                   WHERE player_id=%s AND cycle=%s AND battle_id=%s AND status='running' RETURNING player_id""",
                   (b["status"],V2_BOSS_REWARD if won else 0,pid,b["cycle"],-b["id"])).fetchone()
        if not changed:
            return
        if won:
            c.execute("UPDATE players SET army_tokens=army_tokens+%s WHERE id=%s",(V2_BOSS_REWARD,pid))
            v2_save_progress(c,pid,{"boss_win":1})
            s["earned"]=BOSS_TIERS[b["tier"]]["reward"]
        else:
            s["earned"]=5 if s["damage"] else 0
    else:
        s["earned"]=10 if s["damage"] else 0
    c.execute("UPDATE players SET boss_tokens=boss_tokens+%s WHERE id=%s",(s["earned"],pid))


def siege_advance(c,b,now):
    # Caller holds the battle row lock. Settlement of an idle server is bounded to 60 volleys.
    if b["status"]!="running" or now<=b["tick"]:
        return
    rows=c.execute("""SELECT * FROM v28_strikes WHERE encounter=%s AND NOT finished
                  ORDER BY player_id FOR UPDATE""",(b["id"],)).fetchall()
    if not rows:
        if b["host"]:
            c.execute("UPDATE v28_battles SET status='defeat' WHERE id=%s",(b["id"],))
            b["status"]="defeat"
        else:
            b["tick"]=now
        return
    for tick in range(b["tick"]+1,min(now,max(s["started"] for s in rows)+SIEGE_LENGTH)+1):
        active=[s for s in rows if not s["finished"] and s["started"]<tick]
        if active:
            siege_volley(b,active,tick)
        for s in active:
            if not b["hp"] or tick-s["started"]>=SIEGE_LENGTH or not any(u["hp"] for u in s["units"]):
                s["finished"]=True
        if not b["hp"]:
            b["status"]="victory"
            for s in rows:
                s["finished"]=True
            break
        if all(s["finished"] for s in rows):
            break
    if b["host"] and b["hp"] and all(s["finished"] for s in rows):
        b["status"]="defeat"
    for s in rows:
        if b["host"]:
            # Eliminated allies remain eligible until the shared encounter ends.
            s["finished"]=b["status"]!="running"
        if s["finished"]:
            siege_pay(c,b,s)
        c.execute("""UPDATE v28_strikes SET units=%s,damage=%s,finished=%s,earned=%s WHERE id=%s""",
                  (Jsonb(s["units"]),s["damage"],s["finished"],s["earned"],s["id"]))
    if not b["host"]:
        for step,bonus in WORLD_STEPS:
            if b["hp"]*100<=step*b["boss"]["health"]:
                c.execute("""WITH paid AS (
                    INSERT INTO v28_milestones(encounter,player_id,step,amount)
                    SELECT DISTINCT encounter,player_id,%s,%s FROM v28_strikes WHERE encounter=%s AND damage>0
                    ON CONFLICT DO NOTHING RETURNING player_id,amount)
                    UPDATE players p SET boss_tokens=boss_tokens+paid.amount FROM paid WHERE p.id=paid.player_id""",
                    (step,bonus,b["id"]))
    b["tick"]=now
    c.execute("""UPDATE v28_battles SET hp=%(hp)s,status=%(status)s,tick=%(tick)s,drones=%(drones)s,
             wave=%(wave)s,ultimate=%(ultimate)s WHERE id=%(id)s""",b)


def v28_settle():
    with db() as c:
        ids=c.execute("""SELECT DISTINCT encounter FROM v28_strikes WHERE NOT finished ORDER BY encounter""").fetchall()
    for item in ids:
        with db() as c:
            b=c.execute("SELECT * FROM v28_battles WHERE id=%s FOR UPDATE",(item["encounter"],)).fetchone()
            siege_advance(c,b,int(time.time()))


def siege_add(c,b,pid,aid,team,now,day):
    mode="army" if b["host"] else "world"
    units=siege_units(c,pid,aid,team)
    if b["host"]:
        war_check(v2_boss_player_available(c,pid,b["cycle"],now),"One commander is on weekly cooldown.")
        c.execute("""INSERT INTO v2_boss_participation(player_id,cycle,battle_id,army_id,status,started_at)
                 VALUES (%s,%s,%s,%s,'running',%s)""",(pid,b["cycle"],-b["id"],aid,now))
        v2_save_progress(c,pid,{"boss_join":1})
    war_check(c.execute("""INSERT INTO v28_strikes(encounter,player_id,period,mode,units,started)
              VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
              (b["id"],pid,b["cycle"] if b["host"] else day,mode,Jsonb(units),now)).fetchone(),
              "Your attack is already recorded.")
    c.execute("UPDATE players SET siege_team=%s WHERE id=%s",(Jsonb(team),pid))
    c.execute("UPDATE v28_battles SET tick=%s WHERE id=%s",(now,b["id"]))


def siege_invites(c,aid,cycle):
    return c.execute("""SELECT i.*,h.name AS sender,g.name AS recipient,g.creator_id AS guest_pid
        FROM v28_invites i JOIN alliances l ON l.id=i.link AND l.status='active'
        JOIN armies h ON h.id=i.host JOIN armies g ON g.id=i.guest
        WHERE i.cycle=%s AND %s IN(i.host,i.guest) ORDER BY i.guest,i.host""",(cycle,aid)).fetchall()


@app.post("/api/v1/armies/siege")
def siege_order(data: SiegeOrder,player=Depends(current_player)):
    pid=player["id"]
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(280002)")
        m=require_army(c,pid,lock=True)
        need_building(m,"boss")
        aid=m["army_id"]
        now=int(time.time())
        day,cycle=[x[1] for x in v2_periods(now)]
        war_check((day,cycle)==(data.day,data.cycle),"The UTC day has changed. Refresh the encounter.")
        act=data.action
        if act=="save":
            siege_units(c,pid,aid,data.team)
            c.execute("UPDATE players SET siege_team=%s WHERE id=%s",(Jsonb(data.team),pid))
            return {"message":"Team saved."}
        if act=="world":
            b=siege_world(c,cycle,now)
            siege_advance(c,b,now)
            if b["hp"]==0:
                return {"message":"The World Boss was defeated."}
            war_check(not c.execute("""SELECT id FROM v28_strikes WHERE encounter=%s AND player_id=%s AND NOT finished""",
                                    (b["id"],pid)).fetchone(),"Your team is already fighting.")
            siege_add(c,b,pid,aid,data.team,now,day)
            return {"message":"World Boss strike launched."}
        if act in ("withdraw","decline"):
            pair=(aid,data.target) if act=="withdraw" else (data.target,aid)
            c.execute("DELETE FROM v28_invites WHERE host=%s AND guest=%s AND cycle=%s",(*pair,cycle))
            return {"message":"Invitation closed."}
        war_check(v2_boss_player_available(c,pid,cycle,now),"Your weekly Army attempt is on cooldown.")
        invites=siege_invites(c,aid,cycle)
        outgoing=[i for i in invites if i["host"]==aid]
        committed=any(i["guest"]==aid and i["team"] for i in invites)
        war_check(not committed,"Withdraw your accepted invitation before leading another battle.")
        if act=="join":
            war_check(not outgoing,"Cancel your outgoing invitations first.")
            invite=next((i for i in invites if i["host"]==data.target),None)
            war_check(invite and invite["tier"]==data.tier,"Invitation changed. Refresh the encounter.")
            siege_units(c,pid,aid,data.team)
            c.execute("UPDATE v28_invites SET team=%s WHERE guest=%s AND host=%s AND cycle=%s",
                      (Jsonb(data.team),aid,data.target,cycle))
            return {"message":"Team ready. The allied commander starts the battle."}
        war_check(all(i["tier"]==data.tier for i in outgoing),"Cancel invitations before switching difficulty.")
        if act=="invite":
            link=c.execute("""SELECT id FROM alliances WHERE status='active' AND %s IN(sender,recipient)
                   AND %s IN(sender,recipient) FOR UPDATE""",(aid,data.target)).fetchone()
            war_check(link and aid!=data.target,"Choose an active ally.")
            guest=c.execute("SELECT creator_id FROM armies WHERE id=%s",(data.target,)).fetchone()
            war_check(v2_boss_player_available(c,guest["creator_id"],cycle,now),"Your ally is on cooldown.")
            war_check(c.execute("""INSERT INTO v28_invites(host,guest,cycle,link,tier) VALUES(%s,%s,%s,%s,%s)
                ON CONFLICT DO NOTHING RETURNING guest""",(aid,data.target,cycle,link["id"],data.tier)).fetchone(),
                "Invitation already sent.")
            return {"message":"Invitation sent. Refresh to see if your ally is ready."}
        war_check(act=="start","Unknown battle action.")
        b=siege_create(c,now,cycle,aid,data.tier)
        siege_add(c,b,pid,aid,data.team,now,day)
        for ally in outgoing:
            if ally["team"]:
                c.execute("SELECT id FROM armies WHERE id=%s FOR UPDATE",(ally["guest"],))
                war_check(c.execute("SELECT id FROM alliances WHERE id=%s AND status='active' FOR UPDATE",
                            (ally["link"],)).fetchone(),"Alliance changed. Refresh before starting.")
                siege_add(c,b,ally["guest_pid"],ally["guest"],ally["team"],now,day)
                c.execute("DELETE FROM v28_invites WHERE guest=%s AND cycle=%s",(ally["guest"],cycle))
        c.execute("DELETE FROM v28_invites WHERE %s IN (host,guest) AND cycle=%s",(aid,cycle))
        return {"message":"Army encounter started."}



def siege_report(c,b,pid,now):
    siege_advance(c,b,now)
    b["board"]=c.execute("""SELECT p.username,s.player_id,SUM(s.damage) AS damage,SUM(s.earned) AS earned
            FROM v28_strikes s JOIN players p ON p.id=s.player_id WHERE s.encounter=%s
            GROUP BY p.username,s.player_id ORDER BY damage DESC,p.username""",(b["id"],)).fetchall()
    b["me"]=c.execute("""SELECT damage,units,started,finished,period,earned FROM v28_strikes
                  WHERE encounter=%s AND player_id=%s ORDER BY started DESC LIMIT 1""",(b["id"],pid)).fetchone()
    b["active"]=c.execute("SELECT COUNT(*) AS n FROM v28_strikes WHERE encounter=%s AND NOT finished",
                          (b["id"],)).fetchone()["n"]
    if not b["host"]:
        b["grants"]=c.execute("""SELECT step,amount FROM v28_milestones WHERE encounter=%s AND player_id=%s""",
                              (b["id"],pid)).fetchall()
    return b


@app.get("/api/v1/armies/siege")
def siege_view(player=Depends(current_player)):
    pid=player["id"]
    with db() as c:
        m=require_army(c,pid,lock=True)
        need_building(m,"boss")
        aid=m["army_id"]
        now=int(time.time())
        periods=v2_periods(now)
        day,cycle=[x[1] for x in periods]
        # An insert-on-conflict also covers simultaneous first visits after the Monday reset.
        world=siege_report(c,siege_world(c,cycle,now),pid,now)
        latest=c.execute("""SELECT b.* FROM v28_battles b JOIN v28_strikes s ON s.encounter=b.id
              WHERE s.player_id=%s AND b.host IS NOT NULL ORDER BY s.started DESC LIMIT 1 FOR UPDATE OF b""",
              (pid,)).fetchone()
        recent=c.execute("""SELECT started_at,battle_id FROM v2_boss_participation
                            WHERE player_id=%s ORDER BY started_at DESC LIMIT 1""",(pid,)).fetchone()
        cooldown=int(recent["started_at"]+V2_BOSS_COOLDOWN+0.999) if recent else 0
        army=siege_report(c,latest,pid,now) if latest and (latest["cycle"]==cycle or latest["status"]=="running" or cooldown>now) else None
        old=v2_boss_latest(c,aid,now)
        if recent and recent["battle_id"]>0:
            previous=c.execute("SELECT * FROM v2_army_bosses WHERE id=%s FOR UPDATE",(recent["battle_id"],)).fetchone()
            if previous and previous["status"]=="running":
                old=v2_finish_boss(c,previous,now)
        legacy=v2_boss_view(c,old,m,pid,now) if old else None
        invites=siege_invites(c,aid,cycle)
        for x in invites:
            x["ready"]=bool(x.pop("team"))
        wallet=c.execute("SELECT boss_tokens,army_tokens,siege_team FROM players WHERE id=%s",(pid,)).fetchone()
        history=c.execute("""SELECT b.cycle,b.boss->>'name' AS name,b.tier,b.status,s.damage,s.earned
            FROM v28_strikes s JOIN v28_battles b ON b.id=s.encounter
            WHERE s.player_id=%s AND s.finished AND s.mode='army' ORDER BY s.id DESC LIMIT 8""",(pid,)).fetchall()
        return dict(now=now,cycle=cycle,day=day,reset=periods[1][2],army=army,world=world,tiers=BOSS_TIERS,
                    army_name=v2_boss_config(cycle)["name"],milestones=WORLD_STEPS,invites=invites,
                    wallet=wallet,history=history,legacy=legacy,cooldown=cooldown,duration=SIEGE_LENGTH,
                    available=v2_boss_player_available(c,pid,cycle,now),
                    ai=sorted(ai_roster(c,aid),key=lambda a:(-a["level"],-a["grade"],-int(a["elite"]),a["id"]))[:2])



# V2.8 shared encounters, shop and account controls.
@app.on_event("startup")
def v28_migrate():
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(280001)")
        if not c.execute("""INSERT INTO app_migrations(migration_key) VALUES ('v28_siege')
                ON CONFLICT DO NOTHING RETURNING migration_key""").fetchone():
            return
        c.execute("""
        ALTER TABLE players ADD COLUMN boss_tokens INTEGER NOT NULL DEFAULT 0 CHECK(boss_tokens>=0),
            ADD COLUMN elite_tickets INTEGER NOT NULL DEFAULT 0 CHECK(elite_tickets>=0),
            ADD COLUMN supply_version BIGINT NOT NULL DEFAULT 0,
            ADD COLUMN siege_team JSONB NOT NULL DEFAULT '[]', ADD COLUMN emblems JSONB NOT NULL DEFAULT '[]';
        -- A shared result can outlive its owner. Only retired armies may be anonymous.
        ALTER TABLE armies ALTER COLUMN creator_id DROP NOT NULL,
            ADD CONSTRAINT army_has_owner CHECK(retired OR creator_id IS NOT NULL);
        CREATE TABLE v28_battles(
            id SERIAL PRIMARY KEY, cycle TEXT NOT NULL, host INTEGER REFERENCES armies(id),
            tier INTEGER NOT NULL, boss JSONB NOT NULL, hp INTEGER NOT NULL, tick BIGINT NOT NULL,
            status TEXT NOT NULL, drones INTEGER NOT NULL DEFAULT 0, wave BOOLEAN NOT NULL DEFAULT FALSE,
            ultimate BOOLEAN NOT NULL DEFAULT FALSE, UNIQUE(cycle,host));
        CREATE UNIQUE INDEX v28_world ON v28_battles(cycle) WHERE host IS NULL;
        CREATE TABLE v28_strikes(
            id SERIAL PRIMARY KEY, encounter INTEGER NOT NULL REFERENCES v28_battles(id),
            player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
            period TEXT NOT NULL, mode TEXT NOT NULL, units JSONB NOT NULL,
            damage INTEGER NOT NULL DEFAULT 0, started BIGINT NOT NULL, finished BOOLEAN NOT NULL DEFAULT FALSE,
            earned INTEGER NOT NULL DEFAULT 0, UNIQUE(player_id,period,mode));
        CREATE INDEX v28_encounter ON v28_strikes(encounter,finished);
        CREATE TABLE v28_invites(
            host INTEGER REFERENCES armies(id), guest INTEGER REFERENCES armies(id),
            link INTEGER NOT NULL REFERENCES alliances(id), cycle TEXT NOT NULL, tier INTEGER NOT NULL,
            team JSONB, PRIMARY KEY(host,guest,cycle));
        CREATE TABLE v28_milestones(
            encounter INTEGER REFERENCES v28_battles(id),
            player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
            step INTEGER, amount INTEGER NOT NULL, PRIMARY KEY(encounter,player_id,step));
        """)


class DeleteRequest(BaseModel):
    username: str = Field(min_length=3,max_length=20)
    password: str = Field(min_length=8,max_length=128)
    confirmation: str = Field(max_length=10)


@app.post("/api/v1/auth/delete-account")
def delete_account(data: DeleteRequest, request: Request, response: Response, player=Depends(current_player)):
    pid=player["id"]
    if data.confirmation!="DELETE" or data.username!=player["username"]:
        raise HTTPException(400,"Type your exact username and DELETE to confirm.")
    with db() as c:
        auth=c.execute("SELECT password_hash FROM players WHERE id=%s",(pid,)).fetchone()
        if not auth or not verify_password(data.password,auth["password_hash"]):
            raise HTTPException(403,"Incorrect password. No changes made.")
        c.execute("SELECT pg_advisory_xact_lock(270002)")
        c.execute("SELECT pg_advisory_xact_lock(280002)")
        armies=c.execute("SELECT id,name FROM armies WHERE creator_id=%s ORDER BY id FOR UPDATE",(pid,)).fetchall()
        c.execute("SELECT id FROM trade_listings WHERE owner_id=%s ORDER BY id FOR UPDATE",(pid,)).fetchall()
        offers=c.execute("""SELECT o.* FROM trade_offers o JOIN trade_listings l ON l.id=o.listing_id
            WHERE l.owner_id=%s AND o.status='Pending' ORDER BY o.offerer_id,o.id FOR UPDATE OF o""",(pid,)).fetchall()
        for offer in offers:
            for name in trade_offer_bots(offer):
                add_bot(c,offer["offerer_id"],name)
        # Keep opposing armies' trophies, completed operations and alliance reward ledgers.
        c.execute("DELETE FROM army_members WHERE player_id=%s",(pid,))
        c.execute("DELETE FROM command_origins WHERE player_id=%s",(pid,))
        c.execute("UPDATE army_proposals SET approved_by=NULL WHERE approved_by=%s",(pid,))
        for a in armies:
            aid=a["id"]
            c.execute("DELETE FROM v28_invites WHERE %s IN (host,guest)",(aid,))
            c.execute("DELETE FROM alliance_chat WHERE author=%s",(aid,))
            c.execute("UPDATE alliances SET status='closed' WHERE %s IN (sender,recipient)",(aid,))
            c.execute("UPDATE armies SET pledge=NULL,helper=NULL WHERE pledge IN (SELECT id FROM alliances WHERE %s IN(sender,recipient))",(aid,))
            c.execute("UPDATE war_duels SET status='closed' WHERE %s IN(attacker,defender) AND status='pending'",(aid,))
            # Remove the name from any reinforcements in historical war reports.
            for row in c.execute("SELECT id,report FROM war_duels WHERE report IS NOT NULL AND strpos(report::text,%s)>0 FOR UPDATE",(a["name"],)).fetchall():
                for side in row["report"]["teams"]:
                    for lane in side:
                        for unit in lane:
                            if unit["name"].endswith(" · "+a["name"]):
                                unit["name"]="Former ally"
                c.execute("UPDATE war_duels SET report=%s WHERE id=%s",(Jsonb(row["report"]),row["id"]))
            c.execute("DELETE FROM command_ai WHERE army_id=%s",(aid,))
            c.execute("""UPDATE armies SET creator_id=NULL,retired=true,name=%s,treasury=0,formation=NULL,
                defend=false,merchant_stock='[]',helper=NULL,pledge=NULL,rank='Bronze',badge='Shield',tint='Ice',
                trophies=0,war_games=0,war_wins=0,base_layout=DEFAULT,base_expansions=0,base_revision=0 WHERE id=%s""",(f"[retired {aid}]",aid))
        for row in c.execute("SELECT id,combatants FROM v2_army_bosses WHERE combatants @> %s FOR UPDATE",
                             (Jsonb([{"player_id":pid}]),)).fetchall():
            for unit in row["combatants"]:
                if unit["player_id"]==pid:
                    unit.update(username="Former player",player_id=0)
            c.execute("UPDATE v2_army_bosses SET combatants=%s WHERE id=%s",(Jsonb(row["combatants"]),row["id"]))
        # Recheck the session at commit, after taking all locks. Roll back everything on logout.
        if not c.execute("""DELETE FROM players WHERE id=%s AND password_hash=%s AND EXISTS
            (SELECT 1 FROM tokens WHERE player_id=%s AND token_hash=%s AND expires_at>%s) RETURNING id""",
            (pid,auth["password_hash"],pid,token_hash(access_key(request)),time.time())).fetchone():
            raise HTTPException(401,"Sign in again.")
    clear_cookie(request,response)
    return {"message":"Account deleted."}


# SKU, display title, price, shop. All prices, rewards and selections are server-side.
V28_GOODS = {
    "power": ("500 Energon",250,"merchant"),
    "epic": ("Epic capsule",175,"merchant"),
    "legendary": ("Legendary capsule",300,"merchant"),
    "drill": ("Train one recruit +1 level",200,"merchant"),
    "restock": ("Refresh all five offers",125,"merchant"),
    "fuel": ("1,000 Energon",30,"boss"),
    "army": ("500 personal Army Tokens",35,"boss"),
    "core": ("1 Matrix Core",60,"boss"),
    "elite": ("Elite recruitment ticket",80,"boss"),
    "Eclipse": ("☾ Eclipse emblem",100,"boss"),
    "Tempest": ("⚡ Tempest emblem",150,"boss")
}
V28_EMBLEMS=("Eclipse","Tempest")


def owned_emblems(c,pid):
    return BADGES+tuple(c.execute("SELECT emblems FROM players WHERE id=%s",(pid,)).fetchone()["emblems"])


def supply_view(c,pid):
    w=c.execute("""SELECT boss_tokens,army_tokens,elite_tickets,supply_version,emblems,energon,matrix_cores
                     FROM players WHERE id=%s""",(pid,)).fetchone()
    w["world"]=v2_selected_world(c,pid)
    w["world_name"]=V2_WORLD_NAMES[w["world"]]
    w["goods"]=[dict(sku=k,title=t,price=p,shop=s,owned=k in w["emblems"]) for k,(t,p,s) in V28_GOODS.items()]
    return w


class SupplyOrder(BaseModel):
    sku: str = Field(max_length=32)
    version: int = Field(ge=0,le=9223372036854775807,strict=True)
    payment: str = Field(max_length=12)
    target: int = Field(default=0,ge=0,le=2147483647)
    world: int = 0


@app.get("/api/v1/armies/supplies")
def shop_view(player=Depends(current_player)):
    with db() as c:
        m=require_army(c,player["id"])
        allowed=[name for name,key in (("boss","bossShop"),("merchant","merchant")) if key in m["base_layout"]]
        if not allowed:
            raise HTTPException(403,"Build a Merchant or Boss Merchant first.")
        wallet=supply_view(c,player["id"])
        wallet["goods"]=[x for x in wallet["goods"] if x["shop"] in allowed]
        return wallet


@app.post("/api/v1/armies/supplies")
def buy_supply(data: SupplyOrder,player=Depends(current_player)):
    pid=player["id"]
    sku=data.sku
    war_check(sku in V28_GOODS or sku=="redeem","Unknown item.")
    title,price,shop=V28_GOODS.get(sku,("Elite upgrade",1,"ticket"))
    sources={"merchant":("personal","treasury"),"boss":("boss",),"ticket":("ticket",)}
    war_check(data.payment in sources[shop],"Choose the correct currency.")
    with db() as c:
        m=require_army(c,pid,lock=True)
        need_building(m,"merchant" if shop=="merchant" else "bossShop")
        if sku in ("redeem","drill"):
            need_building(m,"members")
        aid=m["army_id"]
        if data.payment=="treasury":
            require_army_spender(m)
        p=c.execute("""SELECT supply_version,emblems FROM players WHERE id=%s FOR UPDATE""",(pid,)).fetchone()
        war_check(p["supply_version"]==data.version,"This order has changed. Refresh before buying again.")
        debit={
            "treasury":"UPDATE armies SET treasury=treasury-%s WHERE id=%s AND treasury>=%s",
            "personal":"UPDATE players SET army_tokens=army_tokens-%s WHERE id=%s AND army_tokens>=%s",
            "boss":"UPDATE players SET boss_tokens=boss_tokens-%s WHERE id=%s AND boss_tokens>=%s",
            "ticket":"UPDATE players SET elite_tickets=elite_tickets-%s WHERE id=%s AND elite_tickets>=%s"
        }[data.payment]
        war_check(c.execute(debit,(price,aid if data.payment=="treasury" else pid,price)).rowcount,"Not enough funds for this purchase.")
        if sku in ("epic","legendary"):
            world=v2_selected_world(c,pid)
            war_check(data.world==world,"Your selected world changed. Refresh the Merchant.")
            bot=secrets.choice(v2_world_pool(world,sku.title()))
            bonus=add_bot(c,pid,bot)
            title=f"{bot} · {sku.title()}"+(f" · +{bonus} set Energon" if bonus else "")
        elif sku=="restock":
            c.execute("UPDATE armies SET merchant_stock=%s,merchant_refreshed=%s WHERE id=%s",
                      (Jsonb(make_merchant_stock(m["rank"])),time.time(),aid))
        elif sku=="drill":
            war_check(c.execute("""UPDATE command_ai SET level=level+1 WHERE army_id=%s AND id=%s
                        AND grade>=0 AND level<30""",(aid,data.target)).rowcount,"Select an active recruit below level 30.")
        elif sku=="redeem":
            war_check(c.execute("""UPDATE command_ai SET elite=true WHERE army_id=%s AND id=%s
                      AND grade=-1 AND NOT elite""",(aid,data.target)).rowcount,"Choose a non-Elite applicant.")
            title="Applicant upgraded to Elite. Accept them in AI recruits"
        elif sku in V28_EMBLEMS:
            war_check(sku not in p["emblems"],"You already own this emblem.")
            c.execute("UPDATE players SET emblems=%s WHERE id=%s",(Jsonb(p["emblems"]+[sku]),pid))
            c.execute("UPDATE armies SET badge=%s WHERE id=%s",(sku,aid))
        else:
            c.execute("""UPDATE players SET energon=energon+%s,army_tokens=army_tokens+%s,
                     matrix_cores=matrix_cores+%s,core_version=core_version+%s,elite_tickets=elite_tickets+%s
                     WHERE id=%s""",({"power":500,"fuel":1000}.get(sku,0),500 if sku=="army" else 0,
                                    int(sku=="core"),int(sku=="core"),int(sku=="elite"),pid))
        c.execute("UPDATE players SET supply_version=supply_version+1 WHERE id=%s",(pid,))
        return {"message":title+".","wallet":supply_view(c,pid)}



# V2.9. Sizes are square footprints in grid tiles. The client only picks a site and a source of funds.
FACILITIES = {
    "hq": ("Headquarters",4,0,"Name your Army and upgrade its rank."),
    "members": ("Barracks",3,0,"Recruit, promote and train AI squads."),
    "merchant": ("Merchant",2,500,"Buy Transformers, capsules and supplies."),
    "generator": ("Energon Generator",2,750,"Start at level 1. Claim extra Energon after your hourly reward."),
    "allies": ("Embassy",2,1500,"Form alliances, chat and take on shared operations."),
    "wars": ("War Room",3,2500,"Set your formation and challenge other armies."),
    "boss": ("Boss Portal",3,5000,"Fight Army and World Bosses with your allies."),
    "bossShop": ("Boss Merchant",2,7500,"Spend Boss Tokens on rewards and emblems."),
    "lab": ("Matrix Laboratory",2,10000,"Exchange three Matrix Cores for a personal reward."),
    "tower": ("Relay Tower",2,0,"A decorative beacon. Tap it to inspect expansion options."),
    "hangar": ("Hangar",3,0,"A shortcut to your personal Transformer display.")
}
BASE_EXTRAS = ("tower","hangar")
BASE_PRICES = (2500,5000,10000,25000,50000,75000,100000,150000)
BASE_PLAN = {"hq":[3,3],"members":[0,0],"merchant":[3,8],"generator":[8,4],
             "allies":[0,4],"wars":[7,0],"boss":[0,7],"bossShop":[7,8],"lab":[4,0]}


@app.on_event("startup")
def base_migration():
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(290001)")
        if not c.execute("""INSERT INTO app_migrations(migration_key) VALUES('v29_bases')
                ON CONFLICT DO NOTHING RETURNING migration_key""").fetchone():
            return
        c.execute("""ALTER TABLE armies
            ADD COLUMN base_layout JSONB NOT NULL DEFAULT '{"hq":[3,3]}'::jsonb,
            ADD COLUMN base_expansions SMALLINT NOT NULL DEFAULT 0 CHECK(base_expansions BETWEEN 0 AND 8),
            ADD COLUMN base_revision BIGINT NOT NULL DEFAULT 0""")
        # Preserve paid upgrades and active operations. Initial stock and unaccepted AI
        # applicants are generated automatically, so neither shows a previous purchase.
        rows=c.execute("""SELECT a.id,
            (a.capacity>5 OR EXISTS(SELECT 1 FROM command_ai r WHERE r.army_id=a.id AND grade>=0)) AS members,
            a.generator_level>0 AS generator,
            EXISTS(SELECT 1 FROM alliances l WHERE a.id IN(l.sender,l.recipient) AND l.status IN('pending','active')) AS allies,
            (a.formation IS NOT NULL OR a.war_games>0 OR EXISTS(SELECT 1 FROM war_duels w WHERE
                 a.id IN(w.attacker,w.defender) AND w.status='pending')) AS wars,
            (p.boss_tokens>0 OR p.siege_team<>'[]' OR EXISTS(SELECT 1 FROM v2_boss_participation v WHERE v.player_id=p.id)
             OR EXISTS(SELECT 1 FROM v28_strikes s WHERE s.player_id=p.id)
             OR EXISTS(SELECT 1 FROM v28_invites i WHERE a.id IN(i.host,i.guest))
             OR EXISTS(SELECT 1 FROM v2_boss_teams t WHERE t.player_id=p.id)) AS boss,
            (p.emblems<>'[]' OR p.elite_tickets>0) AS "bossShop",
            p.core_version>p.matrix_cores AS lab
            FROM armies a JOIN players p ON p.id=a.creator_id WHERE NOT a.retired""").fetchall()
        for row in rows:
            layout={key:pos for key,pos in BASE_PLAN.items() if key=="hq" or row.get(key)}
            if len(layout)>1:
                c.execute("UPDATE armies SET base_layout=%s WHERE id=%s",(Jsonb(layout),row["id"]))


def need_building(member,key):
    if key not in member["base_layout"]:
        raise HTTPException(403,f'Build the {FACILITIES[key][0]} at your Army base first.')


def base_kind(key):
    return key.split("-",1)[0]


def base_cells(layout,skip=None):
    used=set()
    for key,(x,y) in layout.items():
        if key==skip:
            continue
        width=FACILITIES[base_kind(key)][1]
        used.update((i,j) for i in range(x,x+width) for j in range(y,y+width))
    return used


def site_free(used,size,width,x,y):
    return 0<=x<=size-width and 0<=y<=size-width and all(
        (i,j) not in used for i in range(x,x+width) for j in range(y,y+width))


def available_site(used,size,width):
    for y in range(size-width+1):
        for x in range(size-width+1):
            if site_free(used,size,width,x,y):
                return [x,y]
    return None


def base_view(m):
    layout=m["base_layout"]
    count=m["base_expansions"]
    size=10+2*count
    cap=ARMY_RANKS.index(m["rank"])+1
    used=base_cells(layout)
    sites={w:available_site(used,size,w) for w in {v[1] for v in FACILITIES.values()}}
    def suggest_site(key,width):
        preferred=BASE_PLAN.get(key)
        if preferred and site_free(used,size,width,*preferred):
            return preferred
        return sites[width]
    catalog=[dict(key=k,name=name,size=w,cost=price,info=desc,repeat=k in BASE_EXTRAS,site=suggest_site(k,w))
             for k,(name,w,price,desc) in FACILITIES.items()]
    fits=any(f["site"] is not None and (f["repeat"] or f["key"] not in layout) for f in catalog)
    return dict(layout=layout,revision=m["base_revision"],catalog=catalog,size=size,
                used=len(used),expansions=count,cap=cap,fits=fits,can_expand=count<cap and not fits,
                next_cost=BASE_PRICES[count] if count<len(BASE_PRICES) else None)


class BaseOrder(BaseModel):
    action: str = Field(max_length=12)
    key: str = Field(default="",max_length=40)
    revision: int = Field(ge=0,le=9223372036854775807,strict=True)
    x: int = Field(default=-1,ge=-1,le=25,strict=True)
    y: int = Field(default=-1,ge=-1,le=25,strict=True)
    payment: str = Field(default="treasury",max_length=12)


@app.post("/api/v1/armies/base")
def base_order(data: BaseOrder,player=Depends(current_player)):
    pid=player["id"]
    with db() as c:
        m=require_army(c,pid,lock=True)
        require_army_leader(m)
        aid=m["army_id"]
        war_check(data.revision==m["base_revision"],"Your base changed. Refresh before trying again.")
        war_check(data.payment in ("treasury","personal"),"Choose a valid token balance.")
        b=base_view(m)
        layout=b["layout"].copy()
        cost=0
        key,action=data.key,data.action
        level=m["generator_level"]
        count=b["expansions"]
        if action=="expand":
            war_check(count<b["cap"],"Rank up at Headquarters to unlock another expansion.")
            war_check(not b["fits"],"There is still room for a building. Fill the available plots first.")
            cost=b["next_cost"]
            count+=1
            message=f"Base expanded to {10+2*count} × {10+2*count}."
        elif action in ("build","move"):
            moving=action=="move"
            war_check(key in layout if moving else key in FACILITIES,"Unknown building.")
            kind=base_kind(key)
            name,width,price,_=FACILITIES[kind]
            war_check(moving or kind in BASE_EXTRAS or key not in layout,"This building is already on the base.")
            war_check(site_free(base_cells(layout,key if moving else None),b["size"],width,data.x,data.y),
                      "Select an empty plot entirely inside your base.")
            if moving:
                war_check(layout[key]!=[data.x,data.y],"Choose a different plot.")
            else:
                cost=price
                if kind in BASE_EXTRAS:
                    sequence=data.revision+1
                    while f"{kind}-{sequence}" in layout:
                        sequence+=1
                    key=f"{kind}-{sequence}"
                if kind=="generator":
                    level=max(1,level)
            layout[key]=[data.x,data.y]
            message=name+(" moved." if moving else " built.")
        elif action=="remove":
            war_check(key in layout and base_kind(key) in BASE_EXTRAS,"Only free decorative buildings can be removed.")
            del layout[key]
            message="Plot cleared."
        elif action=="organise":
            # All nine permanent buildings fit the original plot in this arrangement.
            layout={k:pos for k,pos in BASE_PLAN.items() if k in layout}
            message="Buildings arranged. Free decorations can be placed again."
        else:
            raise HTTPException(400,"Unknown base action.")
        if cost and data.payment=="personal":
            war_check(c.execute("""UPDATE players SET army_tokens=army_tokens-%s
                         WHERE id=%s AND army_tokens>=%s""",(cost,pid,cost)).rowcount,"Not enough personal Army Tokens.")
        debit=cost if data.payment=="treasury" else 0
        war_check(c.execute("""UPDATE armies SET base_layout=%s,base_expansions=%s,base_revision=base_revision+1,
                treasury=treasury-%s,generator_level=%s WHERE id=%s AND treasury>=%s AND base_revision=%s""",
                (Jsonb(layout),count,debit,level,aid,debit,data.revision)).rowcount,"Not enough Treasury Tokens.")
        return {"message":message}




# V3.0. Install once in the same transaction as the unlock backfill and recipient binding.
@app.on_event("startup")
def v30_migrate():
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(300001)")
        if not c.execute("""INSERT INTO app_migrations(migration_key) VALUES ('v30_velocitron')
                     ON CONFLICT DO NOTHING RETURNING migration_key""").fetchone():
            return
        c.execute("""
            ALTER TABLE v2_worlds DROP CONSTRAINT IF EXISTS v2_worlds_selected_world_check,
                ADD CONSTRAINT v2_worlds_selected_world_check CHECK(selected_world BETWEEN 1 AND 3),
                ADD COLUMN velocitron_unlocked BOOLEAN NOT NULL DEFAULT FALSE;
            CREATE TABLE v30_drivers(
                player_id INTEGER PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
                credits BIGINT NOT NULL DEFAULT 0 CHECK(credits>=0),
                completed INTEGER NOT NULL DEFAULT 0 CHECK(completed BETWEEN 0 AND 10),
                race JSONB, next_start DOUBLE PRECISION NOT NULL DEFAULT 0,
                revision BIGINT NOT NULL DEFAULT 0,
                badge BOOLEAN NOT NULL DEFAULT false,
                shop_day TEXT NOT NULL DEFAULT '', purchases JSONB NOT NULL DEFAULT '{}'
            );
            CREATE TABLE v30_cup(
                player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
                week TEXT NOT NULL, points BIGINT NOT NULL, wins INTEGER NOT NULL, races INTEGER NOT NULL,
                PRIMARY KEY(week,player_id)
            );
            CREATE TABLE v30_recipient(
                singleton BOOLEAN PRIMARY KEY DEFAULT true CHECK(singleton),
                player_id INTEGER UNIQUE REFERENCES players(id) ON DELETE CASCADE
            );
            CREATE TABLE v30_ideas(
                id BIGSERIAL PRIMARY KEY, sender INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
                recipient INTEGER NOT NULL REFERENCES v30_recipient(player_id) ON DELETE CASCADE,
                title TEXT NOT NULL, detail TEXT NOT NULL, submitted DOUBLE PRECISION NOT NULL,
                state TEXT NOT NULL DEFAULT 'New' CHECK(state IN ('New','Reviewed','Accepted','Rejected')),
                revision BIGINT NOT NULL DEFAULT 0
            );
            CREATE INDEX v30_ideas_by_player ON v30_ideas(sender,submitted DESC);
            -- This existing account may only review suggestions. Never look up the name again.
            INSERT INTO v30_recipient(player_id)
                SELECT min(id) FROM players WHERE lower(username)='tfslotsowner' HAVING count(*)=1;
        """)
        # Completed set rewards are permanent, even if copies have since been traded.
        c.execute("""UPDATE v2_worlds w SET velocitron_unlocked=true
            WHERE w.earth_unlocked AND (EXISTS(
                SELECT 1 FROM v22_set_rewards s WHERE s.player_id=w.player_id AND s.set_key='earth'
            ) OR w.player_id IN (
                SELECT player_id FROM collection WHERE quantity>0 AND transformer=ANY(%s)
                GROUP BY player_id HAVING count(DISTINCT transformer)=%s
            ))""",(list(EARTH_REQUIRED),len(EARTH_REQUIRED)))


def idea_owner(c):
    row=c.execute("SELECT player_id FROM v30_recipient WHERE singleton").fetchone()
    return row["player_id"] if row else None


class IdeaSubmission(BaseModel):
    title: str = Field(min_length=1,max_length=80)
    detail: str = Field(min_length=1,max_length=1200)


class IdeaDecision(BaseModel):
    state: str = Field(max_length=10)
    revision: int = Field(ge=0,le=9223372036854775807,strict=True)


def next_idea(c,pid):
    last=c.execute("SELECT max(submitted) AS last FROM v30_ideas WHERE sender=%s",(pid,)).fetchone()["last"]
    return (last+86400) if last else 0


@app.get("/api/v1/ideas")
def idea_status(player=Depends(current_player)):
    with db() as c:
        return {"ready":idea_owner(c) is not None,"next_time":next_idea(c,player["id"]),"now":time.time()}


@app.post("/api/v1/ideas")
def submit_idea(data:IdeaSubmission,player=Depends(current_player)):
    title,detail=data.title.strip(),data.detail.strip()
    if not title or not detail or "\x00" in title+detail:
        raise HTTPException(400,"Write a title and a description.")
    with db() as c:
        pid=player["id"]
        c.execute("SELECT id FROM players WHERE id=%s FOR UPDATE",(pid,))
        target=idea_owner(c)
        if not target:
            raise HTTPException(503,"The suggestions inbox is unavailable. Please try again later.")
        now=time.time()
        if now<next_idea(c,pid):
            raise HTTPException(429,"You can send one suggestion every 24 hours.")
        c.execute("""INSERT INTO v30_ideas(sender,recipient,title,detail,submitted) VALUES (%s,%s,%s,%s,%s)""",
                  (pid,target,title,detail,now))
        return {"next_time":now+86400,"message":"Sent to TFSlotsOwner."}


def review_access(c,pid):
    if idea_owner(c)!=pid:
        raise HTTPException(403,"This inbox is private.")


@app.get("/api/v1/ideas/inbox")
def review_ideas(before:int=0,player=Depends(current_player)):
    pid=player["id"]
    with db() as c:
        review_access(c,pid)
        war_check(0<=before<=9223372036854775807,"Invalid page.")
        items=c.execute("""SELECT i.id,p.username,i.title,i.detail,i.submitted,i.state,i.revision
                 FROM v30_ideas i JOIN players p ON p.id=i.sender
                 WHERE i.recipient=%s AND (%s=0 OR i.id<%s) ORDER BY i.id DESC LIMIT 31""",
                 (pid,before,before)).fetchall()
        return {"items":items[:30],"more":len(items)>30}


@app.post("/api/v1/ideas/inbox/{idea_id}")
def decide_idea(idea_id:int,data:IdeaDecision,player=Depends(current_player)):
    pid=player["id"]
    with db() as c:
        review_access(c,pid)
        war_check(data.state in ("Reviewed","Accepted","Rejected") and 0<idea_id<=9223372036854775807,
                  "Choose a valid status.")
        updated=c.execute("""UPDATE v30_ideas SET state=%s,revision=revision+1
                 WHERE id=%s AND recipient=%s AND revision=%s RETURNING id,state,revision""",
                 (data.state,idea_id,pid,data.revision)).fetchone()
        war_check(updated,"Refresh the inbox before updating this suggestion.")
        return updated



# Each relay leg emphasises one of the existing profile stats.
CIRCUITS = [
    ("First Light",     "SID",23.9),("Copper Dunes",   "DSI",23.0),
    ("Prism Junction",  "ISD",22.1),("Slipstream Bay", "SDI",21.3),
    ("Mirage Valley",   "IDS",20.5),("Blackstone Run", "DIS",19.7),
    ("Orbital Loop",    "SID",19.0),("Ion Narrows",    "IDS",18.3),
    ("Storm Crossing",  "DSI",17.6),("Crown Circuit",  "ISD",16.9)
]
RACE_STORE = {
    "energy":("100 Energon",150,5), "capsule":("Velocitron Capsule",250,4),
    "army":("500 personal Army Tokens",500,2), "epic":("Guaranteed Epic Capsule",1000,2),
    "badge":("Apex Pilot badge",1500,1), "legendary":("Guaranteed Legendary Capsule",3000,1),
    "mythic":("Guaranteed Mythic Capsule",10000,1)
}
RACE_AWARDS=(100,60,30,10)


class RaceOrder(BaseModel):
    action:str=Field(max_length=10)
    revision:int=Field(ge=0,le=9223372036854775807,strict=True)
    track:int=Field(default=1,ge=1,le=10,strict=True)
    team:list[str]=Field(default_factory=list,max_length=3)
    race_id:str=Field(default="",max_length=60)
    sku:str=Field(default="",max_length=20)
    day:str=Field(default="",max_length=20)


def racing_badges(c,pid):
    row=c.execute("SELECT completed,badge FROM v30_drivers WHERE player_id=%s",(pid,)).fetchone()
    badges=[]
    if row and row["completed"]==len(CIRCUITS):
        badges.append(dict(name="Circuit Cup",title="Velocitron Champion"))
    if row and row["badge"]:
        badges.append(dict(name="Racing",title="Apex Pilot"))
    return badges


def racer_stats(name):
    _,s,i,d,_=PROFILE_STATS[name]
    return dict(S=s,I=i,D=d)


def plan_relay(track,team,now):
    _,order,target=CIRCUITS[track-1]
    legs=[]
    for name,axis in zip(team,order):
        stats=racer_stats(name)
        score=.55*stats[axis]+.15*sum(stats.values())
        legs.append(round(12-.063*score,3))
    # Reserve a race identifier and all opponents' splits before the lights turn green.
    rivals=[]
    for name,offset in zip(random.sample(["Solar","Cobalt","Vortex"],3),(0,1.35,2.65)):
        total=target+offset+random.uniform(-.12,.12)
        splits=[random.uniform(.30,.36),random.uniform(.30,.36)]
        rivals.append(dict(name=name,legs=[round(total*x,3) for x in splits+[1-sum(splits)]]))
    return dict(id=secrets.token_hex(16),track=track,team=team,legs=legs,rivals=rivals,start=now+3,
                finish=round(sum(legs),3),nitro=None,result=None)


def nitro(r,now):
    elapsed=now-r["start"]
    war_check(r["nitro"] is None and 0<=elapsed<r["finish"],"Nitro is unavailable.")
    part=elapsed
    for duration in r["legs"]:
        if part<duration:break
        part-=duration
    # Accelerate for two real seconds. Near the line only the usable fraction counts.
    bonus=2.1 if .15<=part/duration<=.60 else 1.05
    r["nitro"]={"at":elapsed,"bonus":bonus}
    left=r["finish"]-elapsed
    r["finish"]=round(elapsed+max(left-bonus,left/(1+bonus/2)),4)


def settle_relay(c,d,now):
    r=d["race"]
    if not r or r["result"] or now<r["start"]+r["finish"]:
        return
    finish_at=r["start"]+r["finish"]
    week=v2_periods(finish_at)[1][1]
    place=1+sum(sum(x["legs"])<r["finish"] for x in r["rivals"])
    points=RACE_AWARDS[place-1]
    first=place==1 and r["track"]==d["completed"]+1
    bonus=1000 if first and r["track"]==len(CIRCUITS) else 0
    if first:d["completed"]+=1
    r["result"]=dict(place=place,credits=points,bonus=bonus,cleared=first)
    d["credits"]+=points+bonus
    d["next_start"]=finish_at+60
    d["revision"]+=1
    c.execute("""INSERT INTO v30_cup(week,player_id,points,wins,races) VALUES (%s,%s,%s,%s,1)
         ON CONFLICT (week,player_id) DO UPDATE SET points=v30_cup.points+EXCLUDED.points,
         wins=v30_cup.wins+EXCLUDED.wins,races=v30_cup.races+1""",
         (week,d["player_id"],points,int(place==1)))


def race_buy(c,d,data,now):
    day=v2_periods(now)[0][1]
    war_check(data.day==day and data.sku in RACE_STORE,"The Merchant has refreshed. Reload before buying.")
    sku,pid=data.sku,d["player_id"]
    title,price,limit=RACE_STORE[sku]
    if d["shop_day"]!=day:
        d.update(shop_day=day,purchases={})
    bought=d["purchases"].get(sku,0)
    war_check(bought<limit,"This item is sold out today.")
    war_check(d["credits"]>=price,"Not enough Racing Credits.")
    if sku=="badge":
        war_check(not d["badge"],"You already have this badge.")
        d["badge"]=True
    elif sku=="energy":
        c.execute("UPDATE players SET energon=energon+100 WHERE id=%s",(pid,))
    elif sku=="army":
        c.execute("UPDATE players SET army_tokens=army_tokens+500 WHERE id=%s",(pid,))
    else:
        if sku=="capsule":
            _,rarity,name=draw_capsule(3)
        else:
            rarity=sku.title()
            name=secrets.choice(V30_POOL[rarity])
        extra=add_bot(c,pid,name)
        title=f"{name} · {rarity}"+(f" · +{extra} set Energon" if extra else "")
    d["purchases"][sku]=bought+1
    d["credits"]-=price
    return f"Received {title}."


def race_snapshot(c,pid,d,now):
    (_,day,reset),(_,week,week_reset)=v2_periods(now)
    goods=[]
    for sku,(title,price,limit) in RACE_STORE.items():
        already=sku=="badge" and d["badge"]
        sold=d["purchases"].get(sku,0) if day==d["shop_day"] else 0
        goods.append(dict(sku=sku,title=title,price=price,owned=already,left=0 if already else limit-sold))
    board=c.execute("""SELECT * FROM (SELECT p.username,w.points,w.wins,w.races,p.id=%s AS mine,
        row_number() over (ORDER BY w.points DESC,w.wins DESC,w.races,w.player_id) AS rank
        FROM v30_cup w JOIN players p ON p.id=w.player_id WHERE w.week=%s) scores WHERE rank<=25 OR mine ORDER BY rank""",(pid,week)).fetchall()
    roster=[dict(name=r["transformer"],rarity=r["rarity"],**racer_stats(r["transformer"]))
            for r in get_collection(c,pid) if r["quantity"]>0 and r["transformer"] in PROFILE_STATS]
    return dict(unlocked=True,now=now,day=day,refresh=reset,week_reset=week_reset,
                roster=roster,tracks=[dict(name=n,order=o) for n,o,_ in CIRCUITS],
                goods=goods,board=board,
                energon=c.execute("SELECT energon FROM players WHERE id=%s",(pid,)).fetchone()["energon"],
                **{k:d[k] for k in ("credits","completed","race","next_start","badge","revision")})


def save_driver(c,d):
    pid=d["player_id"]
    c.execute("""UPDATE v30_drivers SET race=%s,next_start=%s,credits=%s,completed=%s,badge=%s,
             shop_day=%s,purchases=%s,revision=%s WHERE player_id=%s""",
              (Jsonb(d["race"]) if d["race"] else None,d["next_start"],d["credits"],d["completed"],
               d["badge"],d["shop_day"],Jsonb(d["purchases"]),d["revision"],pid))

def finish_offline_races():
    # Keep the weekly standings up to date when a driver leaves during a race.
    with db() as c:
        now=time.time()
        rows=c.execute("""SELECT p.id FROM players p JOIN v30_drivers d ON d.player_id=p.id
            WHERE d.race IS NOT NULL AND d.race->>'result' IS NULL AND
                (d.race->>'start')::float8+(d.race->>'finish')::float8<=%s
            ORDER BY p.id LIMIT 100 FOR UPDATE OF p SKIP LOCKED""",(now,)).fetchall()
        for row in rows:
            d=c.execute("SELECT * FROM v30_drivers WHERE player_id=%s FOR UPDATE",(row["id"],)).fetchone()
            settle_relay(c,d,now)
            save_driver(c,d)


def race_service(pid,data=None):
    with db() as c:
        # Serialise all result settlements and orders for this account, including concurrent tabs.
        c.execute("SELECT id FROM players WHERE id=%s FOR UPDATE",(pid,))
        row=c.execute("SELECT velocitron_unlocked FROM v2_worlds WHERE player_id=%s",(pid,)).fetchone()
        if not row or not row["velocitron_unlocked"]:
            state=v2_collection_checkpoint(c,pid)
            if not state["velocitron_unlocked"]:
                if data:raise HTTPException(403,"Finish Earth to unlock racing.")
                return dict(unlocked=False,earth=len(state["owned_names"] & EARTH_REQUIRED),total=len(EARTH_REQUIRED))
        c.execute("INSERT INTO v30_drivers(player_id) VALUES (%s) ON CONFLICT DO NOTHING",(pid,))
        d=c.execute("SELECT * FROM v30_drivers WHERE player_id=%s FOR UPDATE",(pid,)).fetchone()
        previous=d["revision"]
        note=""
        now=time.time()
        settle_relay(c,d,now)
        if data:
            r=d["race"]
            if data.action=="finish":
                war_check(r and data.race_id==r["id"],"Race changed. Refresh the track.")
                # Early arrivals receive the running race. Only the server clock awards credits.
            else:
                war_check(data.revision==d["revision"],"Race changed. Refresh the track.")
                if data.action=="start":
                    war_check((not r or r["result"]) and now>=d["next_start"],"Wait for the next start.")
                    war_check(data.track<=d["completed"]+1,"Win the previous race first.")
                    owned={row["transformer"] for row in get_collection(c,pid) if row["quantity"]>0}
                    war_check(len(set(data.team))==3 and set(data.team)<=owned and
                              all(n in PROFILE_STATS for n in data.team),"Select three different owned racers.")
                    d["race"]=plan_relay(data.track,data.team,now)
                elif data.action=="nitro":
                    war_check(r and r["id"]==data.race_id and not r["result"],"This race is over.")
                    nitro(r,now)
                elif data.action=="buy":
                    war_check(not r or r["result"],"Finish your race first.")
                    note=race_buy(c,d,data,now)
                else:
                    raise HTTPException(400,"Unknown race action.")
                d["revision"]+=1
        if d["revision"]!=previous:
            save_driver(c,d)
        view=race_snapshot(c,pid,d,now)
        view.update(now=time.time(),notice=note)
        return view


@app.get("/api/v1/racing")
def race_view(player=Depends(current_player)):
    return race_service(player["id"])


@app.post("/api/v1/racing")
def race_order(data:RaceOrder,player=Depends(current_player)):
    return race_service(player["id"],data)



@app.on_event("startup")
async def start_v2_boss_worker():
    app.state.v2_boss_task = asyncio.create_task(v2_boss_worker())
