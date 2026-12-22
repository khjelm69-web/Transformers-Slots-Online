import os
import time
import random
import secrets
import hashlib
import hmac

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field


# ============================================================
# TRANSFORMERS SLOTS ONLINE V1.2
# ============================================================

app = FastAPI(title="Transformers Slots Online")
security = HTTPBearer()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is missing.")

RESET_KEY = "v1_2_test_account_reset"

HOURLY_REWARD = 100
HOURLY_SECONDS = 3600
SPIN_COST = 50
QUIZ_REWARD = 50


# ============================================================
# TRANSFORMER DATA
# ============================================================

BOTS = {
    "Common": [
        "Hound", "Brawn", "Blaster", "Perceptor", "Kup"
    ],
    "Rare": [
        "Sideswipe", "Jetfire", "Springer",
        "Skywarp", "Thundercracker"
    ],
    "Epic": [
        "Wheeljack", "Arcee", "Ultra Magnus",
        "Hot Rod", "Prowl"
    ],
    "Legendary": [
        "Ratchet", "Ironhide", "Shockwave",
        "Jazz", "Soundwave"
    ],
    "Mythic": [
        "Optimus Prime", "Megatron", "Bumblebee",
        "Starscream", "Grimlock"
    ],
    "Godly": [
        "Unicron"
    ]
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
    "Basic": {
        "Common": 100
    },
    "Rare": {
        "Common": 70,
        "Rare": 30
    },
    "Epic": {
        "Common": 20,
        "Rare": 50,
        "Epic": 30
    },
    "Legendary": {
        "Rare": 20,
        "Epic": 50,
        "Legendary": 30
    },
    "Mythic": {
        "Legendary": 30,
        "Mythic": 60,
        "Godly": 10
    },
    "Godly": {
        "Legendary": 10,
        "Mythic": 60,
        "Godly": 30
    }
}

QUIZ = [
    
    {
        "question": "What is Optimus Prime's faction?",
        "options": ["Autobots", "Decepticons", "Maximals"],
        "answer": 0
    },
    {
        "question": "Who is the leader of the Decepticons in the original G1 series?",
        "options": ["Soundwave", "Megatron", "Starscream"],
        "answer": 1
    },
    {
        "question": "What vehicle does Bumblebee traditionally transform into in G1?",
        "options": ["Motorcycle", "Truck", "Volkswagen Beetle"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known for being a scientist?",
        "options": ["Perceptor", "Brawn", "Hound"],
        "answer": 0
    },
    {
        "question": "Who is Megatron's ambitious second-in-command in G1?",
        "options": ["Shockwave", "Starscream", "Thundercracker"],
        "answer": 1
    },
    {
        "question": "What is Soundwave famous for?",
        "options": ["Being a medic", "Building weapons", "Communicating and deploying cassette minions"],
        "answer": 2
    },
    {
        "question": "Which Autobot is known for being a medic?",
        "options": ["Ratchet", "Jazz", "Ironhide"],
        "answer": 0
    },
    {
        "question": "Which Transformer is famous for his powerful strength?",
        "options": ["Wheeljack", "Brawn", "Cliffjumper"],
        "answer": 1
    },
    {
        "question": "What is the name of Optimus Prime's home planet?",
        "options": ["Cybertron", "Earth", "Velocitron"],
        "answer": 0
    },
    {
        "question": "Which Transformer is known for inventing unusual gadgets?",
        "options": ["Hound", "Prowl", "Wheeljack"],
        "answer": 2
    },
    {
        "question": "What is the name of the Dinobot leader?",
        "options": ["Grimlock", "Sludge", "Snarl"],
        "answer": 0
    },
    {
        "question": "Which Dinobot transforms into a triceratops?",
        "options": ["Swoop", "Slag", "Grimlock"],
        "answer": 1
    },
    {
        "question": "Which Dinobot transforms into a pteranodon?",
        "options": ["Snarl", "Sludge", "Swoop"],
        "answer": 2
    },
    {
        "question": "What is the combined form of the Constructicons?",
        "options": ["Devastator", "Bruticus", "Menasor"],
        "answer": 0
    },
    {
        "question": "Which group combines to form Bruticus?",
        "options": ["Constructicons", "Combaticons", "Stunticons"],
        "answer": 1
    },
    {
        "question": "Which group combines to form Menasor?",
        "options": ["Protectobots", "Aerialbots", "Stunticons"],
        "answer": 2
    },
    {
        "question": "What is the combined form of the Aerialbots?",
        "options": ["Superion", "Defensor", "Computron"],
        "answer": 0
    },
    {
        "question": "Which Transformer is known for his blue and red truck form?",
        "options": ["Ironhide", "Optimus Prime", "Ultra Magnus"],
        "answer": 1
    },
    {
        "question": "Which Autobot is known for his racing car alternate mode?",
        "options": ["Jazz", "Ratchet", "Blaster"],
        "answer": 0
    },
    {
        "question": "Which Decepticon transforms into a satellite in some versions?",
        "options": ["Megatron", "Brawl", "Soundwave"],
        "answer": 2
    },
    {
        "question": "Who is the leader of the Maximals in Beast Wars?",
        "options": ["Optimus Primal", "Cheetor", "Rhinox"],
        "answer": 0
    },
    {
        "question": "What animal does Cheetor transform into?",
        "options": ["Gorilla", "Cheetah", "Rhinoceros"],
        "answer": 1
    },
    {
        "question": "What animal does Rhinox transform into?",
        "options": ["Tiger", "Eagle", "Rhinoceros"],
        "answer": 2
    },
    {
        "question": "What animal does Optimus Primal transform into?",
        "options": ["Gorilla", "Wolf", "Lion"],
        "answer": 0
    },
    {
        "question": "Who leads the Predacons in Beast Wars?",
        "options": ["Terrorsaur", "Megatron", "Waspinator"],
        "answer": 1
    },
    {
        "question": "What animal does Dinobot transform into?",
        "options": ["Crocodile", "Eagle", "Velociraptor"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known as the Autobot City commander?",
        "options": ["Ultra Magnus", "Bumblebee", "Hound"],
        "answer": 0
    },
    {
        "question": "What is the name of the ancient giant Transformer who eats planets?",
        "options": ["Primus", "Unicron", "Omega Supreme"],
        "answer": 1
    },
    {
        "question": "Who is often described as the creator of the Transformers in many continuities?",
        "options": ["Megatron", "Quintessa", "Primus"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known for transforming into a cassette player?",
        "options": ["Soundwave", "Shockwave", "Blitzwing"],
        "answer": 0
    },
    {
        "question": "Which cassette minion is a robotic jaguar?",
        "options": ["Rumble", "Ravage", "Laserbeak"],
        "answer": 1
    },
    {
        "question": "Which cassette minion transforms into a robotic bird?",
        "options": ["Frenzy", "Rumble", "Laserbeak"],
        "answer": 2
    },
    {
        "question": "Which Autobot transforms into a Porsche 935 in G1?",
        "options": ["Jazz", "Sideswipe", "Tracks"],
        "answer": 0
    },
    {
        "question": "Which Autobot is known for being a skilled strategist?",
        "options": ["Brawn", "Prowl", "Cliffjumper"],
        "answer": 1
    },
    {
        "question": "Which Transformer is famous for his teleportation ability in G1?",
        "options": ["Ironhide", "Hound", "Skywarp"],
        "answer": 2
    },
    {
        "question": "Which Decepticon is known for his logical and scientific personality?",
        "options": ["Shockwave", "Starscream", "Rumble"],
        "answer": 0
QUIZ = [
    {
        "question": "What is Optimus Prime's faction?",
        "options": ["Autobots", "Decepticons", "Maximals"],
        "answer": 0
    },
    {
        "question": "Who is the leader of the Decepticons in the original G1 series?",
        "options": ["Soundwave", "Megatron", "Starscream"],
        "answer": 1
    },
    {
        "question": "What vehicle does Bumblebee traditionally transform into in G1?",
        "options": ["Motorcycle", "Truck", "Volkswagen Beetle"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known for being a scientist?",
        "options": ["Perceptor", "Brawn", "Hound"],
        "answer": 0
    },
    {
        "question": "Who is Megatron's ambitious second-in-command in G1?",
        "options": ["Shockwave", "Starscream", "Thundercracker"],
        "answer": 1
    },
    {
        "question": "What is Soundwave famous for?",
        "options": ["Being a medic", "Building weapons", "Communicating and deploying cassette minions"],
        "answer": 2
    },
    {
        "question": "Which Autobot is known for being a medic?",
        "options": ["Ratchet", "Jazz", "Ironhide"],
        "answer": 0
    },
    {
        "question": "Which Transformer is famous for his powerful strength?",
        "options": ["Wheeljack", "Brawn", "Cliffjumper"],
        "answer": 1
    },
    {
        "question": "What is the name of Optimus Prime's home planet?",
        "options": ["Cybertron", "Earth", "Velocitron"],
        "answer": 0
    },
    {
        "question": "Which Transformer is known for inventing unusual gadgets?",
        "options": ["Hound", "Prowl", "Wheeljack"],
        "answer": 2
    },
    {
        "question": "What is the name of the Dinobot leader?",
        "options": ["Grimlock", "Sludge", "Snarl"],
        "answer": 0
    },
    {
        "question": "Which Dinobot transforms into a triceratops?",
        "options": ["Swoop", "Slag", "Grimlock"],
        "answer": 1
    },
    {
        "question": "Which Dinobot transforms into a pteranodon?",
        "options": ["Snarl", "Sludge", "Swoop"],
        "answer": 2
    },
    {
        "question": "What is the combined form of the Constructicons?",
        "options": ["Devastator", "Bruticus", "Menasor"],
        "answer": 0
    },
    {
        "question": "Which group combines to form Bruticus?",
        "options": ["Constructicons", "Combaticons", "Stunticons"],
        "answer": 1
    },
    {
        "question": "Which group combines to form Menasor?",
        "options": ["Protectobots", "Aerialbots", "Stunticons"],
        "answer": 2
    },
    {
        "question": "What is the combined form of the Aerialbots?",
        "options": ["Superion", "Defensor", "Computron"],
        "answer": 0
    },
    {
        "question": "Which Transformer is known for his blue and red truck form?",
        "options": ["Ironhide", "Optimus Prime", "Ultra Magnus"],
        "answer": 1
    },
    {
        "question": "Which Autobot is known for his racing car alternate mode?",
        "options": ["Jazz", "Ratchet", "Blaster"],
        "answer": 0
    },
    {
        "question": "Which Decepticon transforms into a satellite in some versions?",
        "options": ["Megatron", "Brawl", "Soundwave"],
        "answer": 2
    },
    {
        "question": "Who is the leader of the Maximals in Beast Wars?",
        "options": ["Optimus Primal", "Cheetor", "Rhinox"],
        "answer": 0
    },
    {
        "question": "What animal does Cheetor transform into?",
        "options": ["Gorilla", "Cheetah", "Rhinoceros"],
        "answer": 1
    },
    {
        "question": "What animal does Rhinox transform into?",
        "options": ["Tiger", "Eagle", "Rhinoceros"],
        "answer": 2
    },
    {
        "question": "What animal does Optimus Primal transform into?",
        "options": ["Gorilla", "Wolf", "Lion"],
        "answer": 0
    },
    {
        "question": "Who leads the Predacons in Beast Wars?",
        "options": ["Terrorsaur", "Megatron", "Waspinator"],
        "answer": 1
    },
    {
        "question": "What animal does Dinobot transform into?",
        "options": ["Crocodile", "Eagle", "Velociraptor"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known as the Autobot City commander?",
        "options": ["Ultra Magnus", "Bumblebee", "Hound"],
        "answer": 0
    },
    {
        "question": "What is the name of the ancient giant Transformer who eats planets?",
        "options": ["Primus", "Unicron", "Omega Supreme"],
        "answer": 1
    },
    {
        "question": "Who is often described as the creator of the Transformers in many continuities?",
        "options": ["Megatron", "Quintessa", "Primus"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known for transforming into a cassette player?",
        "options": ["Soundwave", "Shockwave", "Blitzwing"],
        "answer": 0
    },
    {
        "question": "Which cassette minion is a robotic jaguar?",
        "options": ["Rumble", "Ravage", "Laserbeak"],
        "answer": 1
    },
    {
        "question": "Which cassette minion transforms into a robotic bird?",
        "options": ["Frenzy", "Rumble", "Laserbeak"],
        "answer": 2
    },
    {
        "question": "Which Autobot transforms into a Porsche 935 in G1?",
        "options": ["Jazz", "Sideswipe", "Tracks"],
        "answer": 0
    },
    {
        "question": "Which Autobot is known for being a skilled strategist?",
        "options": ["Brawn", "Prowl", "Cliffjumper"],
        "answer": 1
    },
    {
        "question": "Which Transformer is famous for his teleportation ability in G1?",
        "options": ["Ironhide", "Hound", "Skywarp"],
        "answer": 2
    },
    {
        "question": "Which Decepticon is known for his logical and scientific personality?",
        "options": ["Shockwave", "Starscream", "Rumble"],
        "answer": 0
    },
    {
        "question": "Which Autobot transforms into a pickup truck?",
        "options": ["Bumblebee", "Gears", "Jazz"],
        "answer": 1
    },
    {
        "question": "Which Autobot is known for being a construction engineer?",
        "options": ["Jazz", "Prowl", "Hoist"],
        "answer": 2
    },
    {
        "question": "Which Transformer transforms into a helicopter in G1?",
        "options": ["Springer", "Brawn", "Perceptor"],
        "answer": 0
    },
    {
        "question": "Which Autobot is known for having a triple-changer form?",
        "options": ["Blaster", "Springer", "Hound"],
        "answer": 1
    },
    {
        "question": "What are Transformers' home-world inhabitants commonly called?",
        "options": ["Cybertronians", "Terrans", "Quintessons"],
        "answer": 0
    },
    {
        "question": "Which Transformer becomes the Autobot Matrix bearer after Optimus Prime in the 1986 movie?",
        "options": ["Hot Rod", "Kup", "Blurr"],
        "answer": 0
    },
    {
        "question": "What does Hot Rod become after receiving the Matrix?",
        "options": ["Rodimus Prime", "Ultra Magnus", "Galvatron"],
        "answer": 0
    },
    {
        "question": "Who is the Decepticon created from Megatron in the 1986 movie?",
        "options": ["Cyclonus", "Galvatron", "Scourge"],
        "answer": 1
    },
    {
        "question": "Which Transformer is known for speaking very quickly?",
        "options": ["Blurr", "Kup", "Ironhide"],
        "answer": 0
    },
    {
        "question": "Which Autobot is known for telling old stories?",
        "options": ["Jazz", "Kup", "Prowl"],
        "answer": 1
    },
    {
        "question": "Which Autobot transforms into a giant city?",
        "options": ["Metroplex", "Trypticon", "Omega Supreme"],
        "answer": 0
    },
    {
        "question": "Which giant Decepticon transforms into a city?",
        "options": ["Metroplex", "Fortress Maximus", "Trypticon"],
        "answer": 2
    },
    {
        "question": "Which Transformer is known for being a powerful Autobot warrior and commander?",
        "options": ["Ultra Magnus", "Waspinator", "Ravage"],
        "answer": 0
    },
    {
        "question": "Which Decepticon transforms into a tank and a jet?",
        "options": ["Starscream", "Blitzwing", "Soundwave"],
        "answer": 1
    },
    {
        "question": "What is Optimus Prime's faction?",
        "options": ["Autobot", "Decepticon", "Maximal"],
        "answer": 0
    },
    {
        "question": "Who is usually the leader of the Decepticons?",
        "options": ["Bumblebee", "Megatron", "Ratchet"],
        "answer": 1
    },
    {
        "question": "What is Bumblebee commonly known for transforming into?",
        "options": ["A car", "A plane", "A truck"],
        "answer": 0
    },
    {
        "question": "Which Transformer is a medic?",
        "options": ["Starscream", "Ratchet", "Soundwave"],
        "answer": 1
    },
    {
        "question": "Which character is a Dinobot?",
        "options": ["Grimlock", "Jazz", "Hound"],
        "answer": 0
    },
    {
        "question": "Who is associated with the cassette minions?",
        "options": ["Soundwave", "Ironhide", "Kup"],
        "answer": 0
    },
    {
        "question": "Which character is known for being a scientist?",
        "options": ["Shockwave", "Brawn", "Sideswipe"],
        "answer": 0
    },
    {
        "question": "What faction does Starscream belong to?",
        "options": ["Autobot", "Decepticon", "Maximal"],
        "answer": 1
    },
    {
        "question": "Which Transformer is known as a Wrecker?",
        "options": ["Springer", "Perceptor", "Blaster"],
        "answer": 0
    },
    {
        "question": "Who is the leader of the Autobots?",
        "options": ["Megatron", "Optimus Prime", "Unicron"],
        "answer": 1
    },
    {
        "question": "Which character is known for transforming into a cassette player?",
        "options": ["Soundwave", "Arcee", "Prowl"],
        "answer": 0
    },
    {
        "question": "Which Transformer is a giant planet-sized threat?",
        "options": ["Unicron", "Kup", "Brawn"],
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

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_trade_listings_status
        ON trade_listings(status)
    """)

    con.execute("""
        CREATE INDEX IF NOT EXISTS idx_trade_offers_listing
        ON trade_offers(listing_id)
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

        if not reset_done:

            # FIRST V1.2 STARTUP ONLY.
            # Remove all old test accounts and their game data.
            # Keep the database and migration marker table.

            con.execute("DROP TABLE IF EXISTS trade_offers CASCADE")
            con.execute("DROP TABLE IF EXISTS trade_listings CASCADE")
            con.execute("DROP TABLE IF EXISTS trades CASCADE")
            con.execute("DROP TABLE IF EXISTS quiz_sessions CASCADE")
            con.execute("DROP TABLE IF EXISTS tokens CASCADE")
            con.execute("DROP TABLE IF EXISTS collection CASCADE")
            con.execute("DROP TABLE IF EXISTS players CASCADE")

            create_tables(con)

            con.execute("""
                INSERT INTO app_migrations(migration_key)
                VALUES (%s)
            """, (RESET_KEY,))

        else:
            # Normal startup: preserve existing accounts.
            create_tables(con)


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
    transformer: str


class ShowcaseRequest(BaseModel):
    transformer: str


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


def add_bot(con, player_id, transformer):

    rarity = rarity_of(transformer)

    if not rarity:
        raise HTTPException(400, "Unknown Transformer.")

    con.execute("""
        INSERT INTO collection (
            player_id,
            transformer,
            rarity,
            quantity
        )
        VALUES (%s, %s, %s, 1)
        ON CONFLICT (player_id, transformer)
        DO UPDATE SET quantity = collection.quantity + 1
    """, (
        player_id,
        transformer,
        rarity
    ))


def remove_bot(con, player_id, transformer):

    row = con.execute("""
        SELECT quantity
        FROM collection
        WHERE player_id = %s
        AND transformer = %s
        FOR UPDATE
    """, (
        player_id,
        transformer
    )).fetchone()

    if not row:
        return False

    if row["quantity"] <= 1:

        con.execute("""
            DELETE FROM collection
            WHERE player_id = %s
            AND transformer = %s
        """, (
            player_id,
            transformer
        ))

    else:

        con.execute("""
            UPDATE collection
            SET quantity = quantity - 1
            WHERE player_id = %s
            AND transformer = %s
        """, (
            player_id,
            transformer
        ))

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
        """, (
            username,
            hash_password(data.password)
        )).fetchone()

    return {
        "message": "Account created",
        "player": player
    }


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
            raise HTTPException(
                401,
                "Incorrect username or password."
            )

        token = secrets.token_urlsafe(32)

        con.execute("""
            INSERT INTO tokens (
                token_hash,
                player_id,
                expires_at
            )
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

    return {"collection": items}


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

        remaining = HOURLY_SECONDS - (
            now - row["last_hourly"]
        )

        if remaining > 0:
            raise HTTPException(
                400,
                f"Next reward available in {int(remaining)} seconds."
            )

        balance = row["energon"] + HOURLY_REWARD

        con.execute("""
            UPDATE players
            SET energon = %s,
                last_hourly = %s
            WHERE id = %s
        """, (
            balance,
            now,
            player["id"]
        ))

    return {
        "reward": HOURLY_REWARD,
        "energon": balance
    }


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

        rarity = weighted_choice(
            CAPSULE_CONTENTS[capsule]
        )

        transformer = random.choice(BOTS[rarity])

        balance = row["energon"] - SPIN_COST

        con.execute("""
            UPDATE players
            SET energon = %s
            WHERE id = %s
        """, (
            balance,
            player["id"]
        ))

        add_bot(con, player["id"], transformer)

        item = con.execute("""
            SELECT quantity
            FROM collection
            WHERE player_id = %s
            AND transformer = %s
        """, (
            player["id"],
            transformer
        )).fetchone()

    return {
        "capsule": capsule,
        "transformer": transformer,
        "rarity": rarity,
        "quantity": item["quantity"],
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
            INSERT INTO quiz_sessions (
                id,
                player_id,
                questions,
                created_at
            )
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
            WHERE id = %s
            AND player_id = %s
        """, (
            data.session_id,
            player["id"]
        )).fetchone()

        if not session:
            raise HTTPException(404, "Quiz session not found.")

        if time.time() - session["created_at"] > 3600:
            raise HTTPException(400, "Quiz session expired.")

        questions = session["questions"]

        correct = sum(
            1
            for i, q in enumerate(questions)
            if data.answers[i] == q["answer"]
        )

        today = time.strftime("%Y-%m-%d", time.gmtime())

        row = con.execute("""
            SELECT last_quiz, energon
            FROM players
            WHERE id = %s
            FOR UPDATE
        """, (player["id"],)).fetchone()

        rewarded = (
            correct == 5
            and str(row["last_quiz"]) != today
        )

        balance = row["energon"]

        if rewarded:

            balance += QUIZ_REWARD

            con.execute("""
                UPDATE players
                SET energon = %s,
                    last_quiz = CURRENT_DATE
                WHERE id = %s
            """, (
                balance,
                player["id"]
            ))

        con.execute("""
            DELETE FROM quiz_sessions
            WHERE id = %s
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

        if not owns(con, player["id"], data.transformer):
            raise HTTPException(
                400,
                "You don't own that Transformer."
            )

        remove_bot(
            con,
            player["id"],
            data.transformer
        )

        listing = con.execute("""
            INSERT INTO trade_listings (
                owner_id,
                transformer
            )
            VALUES (%s, %s)
            RETURNING id
        """, (
            player["id"],
            data.transformer
        )).fetchone()

    return {
        "message": "Your Transformer has been listed for trade.",
        "listing_id": listing["id"]
    }


@app.get("/api/v1/trades/listings")
def list_listings(player=Depends(current_player)):

    with db() as con:

        rows = con.execute("""
            SELECT
                l.id,
                l.transformer,
                l.created_at,
                p.username AS owner
            FROM trade_listings l
            JOIN players p ON p.id = l.owner_id
            WHERE l.status = 'Open'
            AND l.owner_id <> %s
            ORDER BY l.created_at DESC
        """, (player["id"],)).fetchall()

        mine = con.execute("""
            SELECT
                id,
                transformer,
                created_at,
                status
            FROM trade_listings
            WHERE owner_id = %s
            AND status = 'Open'
            ORDER BY created_at DESC
        """, (player["id"],)).fetchall()

    return {
        "listings": rows,
        "my_listings": mine
    }


@app.post("/api/v1/trades/listings/{listing_id}/offers")
def make_offer(
    listing_id: int,
    data: OfferRequest,
    player=Depends(current_player)
):

    if not rarity_of(data.transformer):
        raise HTTPException(400, "Choose a valid Transformer.")

    with db() as con:

        listing = con.execute("""
            SELECT id, owner_id, status
            FROM trade_listings
            WHERE id = %s
            FOR UPDATE
        """, (listing_id,)).fetchone()

        if not listing or listing["status"] != "Open":
            raise HTTPException(
                404,
                "This listing is no longer available."
            )

        if listing["owner_id"] == player["id"]:
            raise HTTPException(
                400,
                "You cannot make an offer on your own listing."
            )

        if not owns(con, player["id"], data.transformer):
            raise HTTPException(
                400,
                "You don't own the Transformer you're offering."
            )

        pending = con.execute("""
            SELECT id
            FROM trade_offers
            WHERE listing_id = %s
            AND offerer_id = %s
            AND status = 'Pending'
        """, (
            listing_id,
            player["id"]
        )).fetchone()

        if pending:
            raise HTTPException(
                409,
                "You already have a pending offer on this listing."
            )

        # Reserve the offered Transformer.
        remove_bot(
            con,
            player["id"],
            data.transformer
        )

        offer = con.execute("""
            INSERT INTO trade_offers (
                listing_id,
                offerer_id,
                transformer
            )
            VALUES (%s, %s, %s)
            RETURNING id
        """, (
            listing_id,
            player["id"],
            data.transformer
        )).fetchone()

    return {
        "message": "Your offer has been sent.",
        "offer_id": offer["id"]
    }


@app.get("/api/v1/trades/my-offers")
def my_offers(player=Depends(current_player)):

    with db() as con:

        rows = con.execute("""
            SELECT
                o.id AS offer_id,
                o.transformer,
                o.status,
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
            SELECT
                o.id AS offer_id,
                o.transformer AS offered_transformer,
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
def accept_offer(
    offer_id: int,
    player=Depends(current_player)
):

    with db() as con:

        offer = con.execute("""
            SELECT
                o.id,
                o.listing_id,
                o.offerer_id,
                o.transformer,
                o.status,
                l.owner_id,
                l.transformer AS listed_transformer,
                l.status AS listing_status
            FROM trade_offers o
            JOIN trade_listings l ON l.id = o.listing_id
            WHERE o.id = %s
            FOR UPDATE OF o, l
        """, (offer_id,)).fetchone()

        if not offer or offer["owner_id"] != player["id"]:
            raise HTTPException(404, "Incoming offer not found.")

        if (
            offer["status"] != "Pending"
            or offer["listing_status"] != "Open"
        ):
            raise HTTPException(
                400,
                "This offer is no longer available."
            )

        # Complete the exchange.
        add_bot(
            con,
            player["id"],
            offer["transformer"]
        )

        add_bot(
            con,
            offer["offerer_id"],
            offer["listed_transformer"]
        )

        con.execute("""
            UPDATE trade_listings
            SET status = 'Completed'
            WHERE id = %s
        """, (offer["listing_id"],))

        con.execute("""
            UPDATE trade_offers
            SET status = 'Accepted'
            WHERE id = %s
        """, (offer_id,))

        # Return every other pending offer's reserved Transformer.
        other_offers = con.execute("""
            SELECT id, offerer_id, transformer
            FROM trade_offers
            WHERE listing_id = %s
            AND id <> %s
            AND status = 'Pending'
            FOR UPDATE
        """, (
            offer["listing_id"],
            offer_id
        )).fetchall()

        for other in other_offers:

            add_bot(
                con,
                other["offerer_id"],
                other["transformer"]
            )

            con.execute("""
                UPDATE trade_offers
                SET status = 'Returned'
                WHERE id = %s
            """, (other["id"],))

    return {
        "message": "Offer accepted. The trade is complete."
    }


@app.post("/api/v1/trades/offers/{offer_id}/decline")
def decline_offer(
    offer_id: int,
    player=Depends(current_player)
):

    with db() as con:

        offer = con.execute("""
            SELECT
                o.id,
                o.listing_id,
                o.offerer_id,
                o.transformer,
                o.status,
                l.owner_id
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
            raise HTTPException(
                404,
                "Pending incoming offer not found."
            )

        con.execute("""
            UPDATE trade_offers
            SET status = 'Declined'
            WHERE id = %s
        """, (offer_id,))

        # Return the reserved Transformer to the person who offered it.
        add_bot(
            con,
            offer["offerer_id"],
            offer["transformer"]
        )

    return {
        "message": "Offer declined. The offered Transformer has been returned."
    }


@app.post("/api/v1/trades/listings/{listing_id}/cancel")
def cancel_listing(
    listing_id: int,
    player=Depends(current_player)
):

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
            raise HTTPException(
                404,
                "Your open listing wasn't found."
            )

        con.execute("""
            UPDATE trade_listings
            SET status = 'Cancelled'
            WHERE id = %s
        """, (listing_id,))

        # Return the listed Transformer.
        add_bot(
            con,
            player["id"],
            listing["transformer"]
        )

        # Return all pending offers.
        pending = con.execute("""
            SELECT id, offerer_id, transformer
            FROM trade_offers
            WHERE listing_id = %s
            AND status = 'Pending'
            FOR UPDATE
        """, (listing_id,)).fetchall()

        for offer in pending:

            add_bot(
                con,
                offer["offerer_id"],
                offer["transformer"]
            )

            con.execute("""
                UPDATE trade_offers
                SET status = 'Returned'
                WHERE id = %s
            """, (offer["id"],))

    return {
        "message": "Listing cancelled. Reserved Transformers have been returned."
    }


# ============================================================
# LEADERBOARDS
# ============================================================

@app.get("/api/v1/leaderboards")
def leaderboards(player=Depends(current_player)):

    with db() as con:

        rows = con.execute("""
            SELECT
                p.username,
                p.energon,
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
def set_showcase(
    data: ShowcaseRequest,
    player=Depends(current_player)
):

    with db() as con:

        if not owns(con, player["id"], data.transformer):
            raise HTTPException(
                400,
                "You don't own that Transformer."
            )

        con.execute("""
            UPDATE players
            SET showcase = %s
            WHERE id = %s
        """, (
            data.transformer,
            player["id"]
        ))

    return {
        "message": "Showcase updated.",
        "transformer": data.transformer
    }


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
@media(max-width:600px){
header h1{font-size:21px}
main{padding:10px}
.panel{padding:15px}
nav{padding:8px}
nav button{padding:10px 13px;font-size:14px}
.stat{width:calc(50% - 15px);min-width:0}
table{font-size:13px}
th,td{padding:8px 5px}
}
</style>
</head>

<body>

<header>
<h1>TRANSFORMERS SLOTS</h1>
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
<button onclick="showPage('leaderboards',this)">Leaderboards</button>
<button onclick="showPage('showcases',this)">Showcases</button>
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

<div class="stat">
Your Energon
<strong id="homeEnergon">0</strong>
</div>

<div class="stat">
Collection
<strong id="homeCollection">0</strong>
</div>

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


<section id="spin" class="panel">

<h2>Energon Slots</h2>
<p>Each spin costs 50 Energon.</p>

<div class="result">
<h3>CAPSULE MACHINE</h3>
<p>Ready to roll?</p>
<button id="spinButton" onclick="spin()">SPIN — 50 ENERGON</button>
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
<p class="muted">All Transformers currently owned.</p>
<button onclick="loadCollection()">Refresh collection</button>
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

</main>

<footer>Transformers Slots Online</footer>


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

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}


function clearMessage() {

    document.getElementById("message").style.display = "none";

}


async function api(path, method="GET", body=null) {

    const headers = {};

    if (token) {
        headers.Authorization = "Bearer " + token;
    }

    if (body !== null) {
        headers["Content-Type"] = "application/json";
    }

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

        throw Error(data.detail || "Something went wrong.");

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

    if (button) {
        button.classList.add("active");
    }

    clearMessage();

    if (page === "collection") loadCollection();

    if (page === "trading") {
        loadCollection().then(loadTrading);
    }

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

        const d = await api(
            "/auth/login",
            "POST",
            {username, password}
        );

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

        await api(
            "/auth/register",
            "POST",
            {username, password}
        );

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

    try {
        await api("/auth/logout", "POST", {});
    } catch (e) {}

    token = "";
    currentUsername = "";

    localStorage.removeItem("transformers_token");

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


async function loadCollection() {

    try {

        const d = await api("/player/collection");

        currentCollection = d.collection || [];

        document.getElementById("homeCollection").textContent =
            currentCollection.reduce((s, x) => s + x.quantity, 0);

        const l = document.getElementById("collectionList");

        if (l) {

            l.innerHTML = currentCollection.length
                ? currentCollection.map(x => `
                    <div class="card">
                        <strong>${escapeHTML(x.transformer)}</strong>
                        — ${escapeHTML(x.rarity)}
                        <p>Quantity: ${x.quantity}</p>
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

        const s = document.querySelector(
            `input[name="q${i}"]:checked`
        );

        if (!s) {
            return message("Answer all five questions first.");
        }

        answers.push(Number(s.value));

    }

    try {

        const d = await api(
            "/quiz/submit",
            "POST",
            {
                session_id: quizSession,
                answers
            }
        );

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


async function createListing() {

    const transformer = document.getElementById("listingChoice").value;

    if (!transformer) {
        return message("You need a Transformer in your collection.");
    }

    if (!confirm(
        "List " + transformer +
        " for trade? One copy will be reserved until the listing is completed or cancelled."
    )) return;

    try {

        const d = await api(
            "/trades/listings",
            "POST",
            {transformer}
        );

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {

        message(e.message);

    }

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
                        <p>
                            Wants offers for:
                            <strong>${escapeHTML(x.transformer)}</strong>
                        </p>

                        <label>Your offered Transformer</label>

                        <select id="offerChoice${x.id}">
                            ${currentCollection.map(c => `
                                <option value="${escapeHTML(c.transformer)}">
                                    ${escapeHTML(c.transformer)}
                                    (${escapeHTML(c.rarity)})
                                    x${c.quantity}
                                </option>
                            `).join("")}
                        </select>

                        <button
                            onclick="makeOffer(${x.id})"
                            ${currentCollection.length ? "" : "disabled"}
                        >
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
                            <strong>${escapeHTML(x.offered_transformer)}</strong>
                            for your
                            <strong>${escapeHTML(x.listed_transformer)}</strong>
                            (Listing #${x.listing_id})
                        </p>

                        <button onclick="acceptOffer(${x.offer_id})">
                            Accept Offer
                        </button>

                        <button
                            class="danger"
                            onclick="declineOffer(${x.offer_id})"
                        >
                            Decline
                        </button>
                    </div>
                `).join("")
                : "<p>No incoming offers.</p>";


        document.getElementById("sentOffers").innerHTML =
            s.offers.length
                ? s.offers.map(x => `
                    <div class="card">
                        <p>
                            You offered
                            <strong>${escapeHTML(x.transformer)}</strong>
                            for
                            ${escapeHTML(x.listing_transformer)}
                            from
                            ${escapeHTML(x.listing_owner)}.
                        </p>

                        <p>Status: ${escapeHTML(x.status)}</p>
                    </div>
                `).join("")
                : "<p>You haven't sent any offers.</p>";


        document.getElementById("myListings").innerHTML =
            d.my_listings.length
                ? d.my_listings.map(x => `
                    <div class="card">
                        <p>
                            Listing #${x.id}:
                            ${escapeHTML(x.transformer)}
                        </p>

                        <button
                            class="danger"
                            onclick="cancelListing(${x.id})"
                        >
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

    if (!s || !s.value) {
        return message("Choose a Transformer to offer.");
    }

    if (!confirm(
        "Offer " + s.value +
        "? One copy will be reserved until the offer is accepted, declined, or the listing is cancelled."
    )) return;

    try {

        const d = await api(
            `/trades/listings/${id}/offers`,
            "POST",
            {transformer: s.value}
        );

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {

        message(e.message);

    }

}


async function acceptOffer(id) {

    if (!confirm(
        "Accept this offer? The two Transformers will be exchanged."
    )) return;

    try {

        const d = await api(
            `/trades/offers/${id}/accept`,
            "POST",
            {}
        );

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {

        message(e.message);

    }

}


async function declineOffer(id) {

    if (!confirm(
        "Decline this offer? The offered Transformer will be returned."
    )) return;

    try {

        const d = await api(
            `/trades/offers/${id}/decline`,
            "POST",
            {}
        );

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

        const d = await api(
            `/trades/listings/${id}/cancel`,
            "POST",
            {}
        );

        message(d.message);

        await loadCollection();
        await loadTrading();

    } catch (e) {

        message(e.message);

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


async function setShowcase() {

    const transformer = document.getElementById("showcaseChoice").value;

    if (!transformer) {
        return message("Choose a Transformer first.");
    }

    try {

        const d = await api(
            "/showcases",
            "POST",
            {transformer}
        );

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


startApp();

</script>

</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(WEB_PAGE)


@app.get("/health")
def health():

    with db() as con:
        con.execute("SELECT 1")

    return {"status": "healthy"}
