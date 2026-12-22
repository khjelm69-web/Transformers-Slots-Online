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
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field


# ==========================================
# TRANSFORMERS SLOTS - ONLINE SERVER V1.0
# No admin accounts or special privileges
# ==========================================

app = FastAPI(title="Transformers Slots Online API")
security = HTTPBearer()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is missing.")

HOURLY_REWARD = 100
HOURLY_SECONDS = 3600
SPIN_COST = 50
QUIZ_REWARD = 50

RARITIES = ["Common", "Rare", "Epic", "Legendary", "Mythic", "Godly"]

BOTS = {
    "Common": ["Hound", "Brawn", "Blaster", "Perceptor", "Kup"],
    "Rare": ["Sideswipe", "Jetfire", "Springer", "Skywarp", "Thundercracker"],
    "Epic": ["Wheeljack", "Arcee", "Ultra Magnus", "Hot Rod", "Prowl"],
    "Legendary": ["Ratchet", "Ironhide", "Shockwave", "Jazz", "Soundwave"],
    "Mythic": ["Optimus Prime", "Megatron", "Bumblebee", "Starscream", "Grimlock"],
    "Godly": ["Unicron"]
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
    "Basic": {"Common": 100},
    "Rare": {"Common": 70, "Rare": 30},
    "Epic": {"Common": 20, "Rare": 50, "Epic": 30},
    "Legendary": {"Rare": 20, "Epic": 50, "Legendary": 30},
    "Mythic": {"Legendary": 30, "Mythic": 60, "Godly": 10},
    "Godly": {"Legendary": 10, "Mythic": 60, "Godly": 30}
}

QUIZ = [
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
        "question": "Which Transformer is known as the Wrecker?",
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


# ==========================================
# DATABASE
# ==========================================

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def setup_database():
    with db() as con:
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
            CREATE TABLE IF NOT EXISTS trades (
                id SERIAL PRIMARY KEY,
                owner_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
                offered TEXT NOT NULL,
                requested TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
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


@app.on_event("startup")
def startup():
    setup_database()


# ==========================================
# PASSWORDS AND LOGIN
# ==========================================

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
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)

        actual = hashlib.scrypt(
            password.encode(),
            salt=salt,
            n=16384,
            r=8,
            p=1
        )

        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_player(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    with db() as con:
        row = con.execute("""
            SELECT players.id, players.username, players.energon,
                   players.last_hourly, players.last_quiz,
                   players.showcase
            FROM tokens
            JOIN players ON players.id = tokens.player_id
            WHERE tokens.token_hash = %s
              AND tokens.expires_at > %s
        """, (token_hash(token), time.time())).fetchone()

    if not row:
        raise HTTPException(401, "Invalid or expired login. Please log in again.")

    return row


class AccountRequest(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=8, max_length=128)


class QuizSubmit(BaseModel):
    session_id: str
    answers: list[int] = Field(min_length=5, max_length=5)


class TradeRequest(BaseModel):
    offered: str
    requested: str


class TradeAction(BaseModel):
    trade_id: int


class ShowcaseRequest(BaseModel):
    transformer: str


# ==========================================
# ACCOUNT ROUTES
# ==========================================

@app.post("/api/v1/auth/register")
def register(data: AccountRequest):
    username = data.username.strip()

    if not username or not username.replace("_", "").isalnum():
        raise HTTPException(400, "Username can only contain letters, numbers and underscores.")

    if len(username) < 3:
        raise HTTPException(400, "Username must have at least 3 characters.")

    with db() as con:
        existing = con.execute(
            "SELECT id FROM players WHERE LOWER(username) = LOWER(%s)",
            (username,)
        ).fetchone()

        if existing:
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

        if not player or not verify_password(data.password, player["password_hash"]):
            raise HTTPException(401, "Incorrect username or password.")

        token = secrets.token_urlsafe(32)

        con.execute("""
            INSERT INTO tokens (token_hash, player_id, expires_at)
            VALUES (%s, %s, %s)
        """, (token_hash(token), player["id"], time.time() + 30 * 86400))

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
        con.execute(
            "DELETE FROM tokens WHERE token_hash = %s",
            (token_hash(credentials.credentials),)
        )
    return {"message": "Logged out"}


@app.get("/api/v1/player/me")
def me(player=Depends(current_player)):
    return dict(player)


# ==========================================
# COLLECTION
# ==========================================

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


def owns(con, player_id, transformer):
    row = con.execute("""
        SELECT quantity FROM collection
        WHERE player_id = %s AND transformer = %s
    """, (player_id, transformer)).fetchone()

    return row and row["quantity"] > 0


def add_bot(con, player_id, transformer, rarity):
    con.execute("""
        INSERT INTO collection (player_id, transformer, rarity, quantity)
        VALUES (%s, %s, %s, 1)
        ON CONFLICT (player_id, transformer)
        DO UPDATE SET quantity = collection.quantity + 1
    """, (player_id, transformer, rarity))


def remove_bot(con, player_id, transformer):
    row = con.execute("""
        SELECT quantity FROM collection
        WHERE player_id = %s AND transformer = %s
        FOR UPDATE
    """, (player_id, transformer)).fetchone()

    if not row:
        return False

    if row["quantity"] <= 1:
        con.execute("""
            DELETE FROM collection
            WHERE player_id = %s AND transformer = %s
        """, (player_id, transformer))
    else:
        con.execute("""
            UPDATE collection SET quantity = quantity - 1
            WHERE player_id = %s AND transformer = %s
        """, (player_id, transformer))

    return True


@app.get("/api/v1/player/collection")
def collection(player=Depends(current_player)):
    with db() as con:
        items = get_collection(con, player["id"])

    return {"collection": items}


# ==========================================
# HOURLY ENERGON
# ==========================================

@app.post("/api/v1/game/hourly")
def hourly(player=Depends(current_player)):
    now = time.time()

    with db() as con:
        row = con.execute("""
            SELECT energon, last_hourly FROM players
            WHERE id = %s FOR UPDATE
        """, (player["id"],)).fetchone()

        remaining = HOURLY_SECONDS - (now - row["last_hourly"])

        if remaining > 0:
            raise HTTPException(
                400,
                f"Next reward available in {int(remaining)} seconds."
            )

        con.execute("""
            UPDATE players
            SET energon = energon + %s, last_hourly = %s
            WHERE id = %s
        """, (HOURLY_REWARD, now, player["id"]))

        balance = row["energon"] + HOURLY_REWARD

    return {
        "reward": HOURLY_REWARD,
        "energon": balance
    }


# ==========================================
# SLOTS AND CAPSULES
# ==========================================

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
            SELECT energon FROM players
            WHERE id = %s FOR UPDATE
        """, (player["id"],)).fetchone()

        if row["energon"] < SPIN_COST:
            raise HTTPException(400, "Not enough Energon.")

        capsule = weighted_choice(CAPSULE_ODDS)
        rarity = weighted_choice(CAPSULE_CONTENTS[capsule])
        transformer = random.choice(BOTS[rarity])

        con.execute("""
            UPDATE players SET energon = energon - %s
            WHERE id = %s
        """, (SPIN_COST, player["id"]))

        add_bot(con, player["id"], transformer, rarity)

        balance = row["energon"] - SPIN_COST

        item = con.execute("""
            SELECT quantity FROM collection
            WHERE player_id = %s AND transformer = %s
        """, (player["id"], transformer)).fetchone()

    return {
        "capsule": capsule,
        "transformer": transformer,
        "rarity": rarity,
        "quantity": item["quantity"],
        "energon": balance
    }


# ==========================================
# DAILY QUIZ
# ==========================================

@app.post("/api/v1/quiz/start")
def quiz_start(player=Depends(current_player)):
    questions = random.sample(QUIZ, 5)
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

    public_questions = [
        {
            "question": q["question"],
            "options": q["options"]
        }
        for q in questions
    ]

    return {
        "session_id": session_id,
        "questions": public_questions
    }


@app.post("/api/v1/quiz/submit")
def quiz_submit(data: QuizSubmit, player=Depends(current_player)):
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
            SELECT last_quiz, energon FROM players
            WHERE id = %s FOR UPDATE
        """, (player["id"],)).fetchone()

        rewarded = False

        if correct == 5 and str(row["last_quiz"]) != today:
            con.execute("""
                UPDATE players
                SET energon = energon + %s, last_quiz = CURRENT_DATE
                WHERE id = %s
            """, (QUIZ_REWARD, player["id"]))
            rewarded = True

        balance = row["energon"] + (QUIZ_REWARD if rewarded else 0)

    return {
        "correct": correct,
        "total": 5,
        "rewarded": rewarded,
        "reward": QUIZ_REWARD if rewarded else 0,
        "energon": balance
    }


# ==========================================
# TRADING
# ==========================================

@app.get("/api/v1/trades")
def list_trades(player=Depends(current_player)):
    with db() as con:
        rows = con.execute("""
            SELECT trades.id, players.username AS owner,
                   trades.offered, trades.requested, trades.status
            FROM trades
            JOIN players ON players.id = trades.owner_id
            WHERE trades.status = 'Open'
            ORDER BY trades.created_at DESC
        """).fetchall()

    return {"trades": rows}


@app.post("/api/v1/trades")
def create_trade(data: TradeRequest, player=Depends(current_player)):
    if data.offered == data.requested:
        raise HTTPException(400, "Choose two different Transformers.")

    with db() as con:
        if not owns(con, player["id"], data.offered):
            raise HTTPException(400, "You don't own the Transformer you're offering.")

        con.execute("""
            INSERT INTO trades (owner_id, offered, requested)
            VALUES (%s, %s, %s)
        """, (player["id"], data.offered, data.requested))

    return {"message": "Trade posted."}


@app.post("/api/v1/trades/accept")
def accept_trade(data: TradeAction, player=Depends(current_player)):
    with db() as con:
        trade = con.execute("""
            SELECT * FROM trades
            WHERE id = %s AND status = 'Open'
            FOR UPDATE
        """, (data.trade_id,)).fetchone()

        if not trade:
            raise HTTPException(404, "Trade not found or already completed.")

        if trade["owner_id"] == player["id"]:
            raise HTTPException(400, "You cannot accept your own trade.")

        if not owns(con, player["id"], trade["requested"]):
            raise HTTPException(400, "You don't own the requested Transformer.")

        if not owns(con, trade["owner_id"], trade["offered"]):
            raise HTTPException(400, "The trade owner no longer has their offered Transformer.")

        remove_bot(con, player["id"], trade["requested"])
        remove_bot(con, trade["owner_id"], trade["offered"])

        requested_rarity = con.execute("""
            SELECT rarity FROM collection
            WHERE player_id = %s AND transformer = %s
        """, (player["id"], trade["requested"])).fetchone()

        offered_rarity = con.execute("""
            SELECT rarity FROM collection
            WHERE player_id = %s AND transformer = %s
        """, (trade["owner_id"], trade["offered"])).fetchone()

        # Rarities are fixed by the game roster.
        def find_rarity(name):
            for r, names in BOTS.items():
                if name in names:
                    return r
            return "Common"

        add_bot(con, player["id"], trade["offered"], find_rarity(trade["offered"]))
        add_bot(con, trade["owner_id"], trade["requested"], find_rarity(trade["requested"]))

        con.execute("""
            UPDATE trades SET status = 'Completed'
            WHERE id = %s
        """, (data.trade_id,))

    return {"message": "Trade completed."}


@app.post("/api/v1/trades/cancel")
def cancel_trade(data: TradeAction, player=Depends(current_player)):
    with db() as con:
        result = con.execute("""
            UPDATE trades SET status = 'Cancelled'
            WHERE id = %s AND owner_id = %s AND status = 'Open'
        """, (data.trade_id, player["id"]))

        if result.rowcount == 0:
            raise HTTPException(404, "Your open trade wasn't found.")

    return {"message": "Trade cancelled."}


# ==========================================
# LEADERBOARDS
# ==========================================

@app.get("/api/v1/leaderboards")
def leaderboards(player=Depends(current_player)):
    with db() as con:
        rows = con.execute("""
            SELECT players.username,
                   players.energon,
                   COALESCE(SUM(collection.quantity), 0) AS total_transformers
            FROM players
            LEFT JOIN collection ON collection.player_id = players.id
            GROUP BY players.id
            ORDER BY total_transformers DESC, players.energon DESC
            LIMIT 100
        """).fetchall()

    return {"leaderboard": rows}


# ==========================================
# SHOWCASES
# ==========================================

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


@app.get("/")
def home():
    return {
        "game": "Transformers Slots Online",
        "status": "online",
        "version": "1.0"
    }


@app.get("/health")
def health():
    with db() as con:
        con.execute("SELECT 1")

    return {"status": "healthy"}

