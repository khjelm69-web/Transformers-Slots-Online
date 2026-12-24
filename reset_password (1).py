"""Private owner-only utility for Transformers Slots Online.

Run manually using the database credentials. Never expose this as a web route.
The game app and database schema do not need to be changed.
"""
import getpass
import hashlib
import os
import secrets
import sys


def hash_password(password):
    """Use the exact password format and scrypt settings in main.py."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode(), salt=salt, n=16384, r=8, p=1
    )
    return salt.hex() + ":" + digest.hex()


def reset_account(con, username, confirm):
    # Case-insensitive lookup matches the game's login behavior.
    # Lock the exact account before changing its password.
    matches = con.execute("""
        SELECT id, username FROM players
        WHERE LOWER(username) = LOWER(%s)
        FOR UPDATE
    """, (username,)).fetchall()
    if len(matches) != 1:
        if not matches:
            print("No account with that username was found.")
        else:
            print("Multiple matches found. Nothing was changed.")
        return None

    player = matches[0]
    if not confirm(player["username"]):
        print("Cancelled. Nothing was changed.")
        return None

    # Generate a high-entropy password, never a predictable default.
    password = secrets.token_urlsafe(24)
    con.execute("""
        UPDATE players SET password_hash = %s WHERE id = %s
    """, (hash_password(password), player["id"]))
    # Invalidate old sessions for that account only.
    con.execute("DELETE FROM tokens WHERE player_id = %s", (player["id"],))
    return player["username"], password


def main():
    try:
        import psycopg
        from psycopg.rows import dict_row
        from psycopg.conninfo import conninfo_to_dict
    except ImportError:
        print('Install the database driver first: python -m pip install "psycopg[binary]"')
        return 1

    print("Transformers Slots Online - private account password reset")
    username = input("Enter the player's username: ").strip()
    if not username:
        print("Username is required.")
        return 1

    database_url = os.environ.get("DATABASE_URL")
    external = not database_url
    if external:
        database_url = getpass.getpass("Paste the database External Database URL (hidden): ").strip()
    if not database_url:
        print("Database URL is required.")
        return 1

    def confirm(actual):
        print(f"Account found: {actual}")
        print("Confirm only after verifying that the requester owns this account.")
        return input("Type the account's exact username to reset it: ").strip() == actual

    try:
        # For an externally supplied URL, require TLS unless stricter TLS
        # verification was already specified. A Render environment URL is reused as-is.
        options = {"row_factory": dict_row, "connect_timeout": 15}
        if external:
            mode = conninfo_to_dict(database_url).get("sslmode")
            if mode not in ("require", "verify-ca", "verify-full"):
                options["sslmode"] = "require"
        with psycopg.connect(database_url, **options) as con:
            result = reset_account(con, username, confirm)
        # Only disclose the new password after the transaction has committed.
    except (psycopg.Error, ValueError, OSError):
        print("The database connection or update failed. No new password was issued.")
        print("Check your database URL and access settings before retrying.")
        return 1

    if result is None:
        return 1
    actual, password = result
    print("\nPassword reset complete.")
    print(f"Username: {actual}")
    print(f"New password: {password}")
    print("Share the new password privately with the verified account owner.")
    print("Only this account's password and login sessions were changed.")
    return 0


def reset_from_render_environment(con, username, password, request_id):
    """Run one verified owner request once, in the same DB transaction."""
    matches = con.execute("""
        SELECT id, username FROM players
        WHERE LOWER(username) = LOWER(%s)
        FOR UPDATE
    """, (username,)).fetchall()
    if len(matches) != 1:
        return "Account not found or ambiguous. No password changed."

    # A dedicated migration key makes repeat deploys/restarts harmless.
    # The existing game reset key is never read or modified.
    marker = "owner_password_reset:" + request_id
    inserted = con.execute("""
        INSERT INTO app_migrations (migration_key)
        VALUES (%s)
        ON CONFLICT (migration_key) DO NOTHING
        RETURNING migration_key
    """, (marker,)).fetchone()
    if not inserted:
        return "This password reset request has already been processed."

    player_id = matches[0]["id"]
    con.execute("""
        UPDATE players SET password_hash = %s WHERE id = %s
    """, (hash_password(password), player_id))
    con.execute("DELETE FROM tokens WHERE player_id = %s", (player_id,))
    return "Password reset complete. Old login sessions revoked."


def render_reset():
    """Read a one-time request from private Render environment variables."""
    username = os.environ.get("RESET_ACCOUNT_USERNAME", "").strip()
    password = os.environ.get("RESET_ACCOUNT_PASSWORD", "")
    request_id = os.environ.get("RESET_ACCOUNT_REQUEST_ID", "").strip()
    if not any((username, password, request_id)):
        return 0
    if not all((username, password, request_id)):
        print("Password reset skipped: all three RESET_ACCOUNT variables are required.")
        return 1
    if not (12 <= len(password) <= 128 and len(request_id) <= 100):
        print("Password reset skipped: use a password of 12–128 characters and a short unique request ID.")
        return 1
    if not os.environ.get("DATABASE_URL"):
        print("Password reset skipped: DATABASE_URL is missing.")
        return 1
    try:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row,
                             connect_timeout=15) as con:
            message = reset_from_render_environment(con, username, password, request_id)
        print(message)
        return 0
    except Exception:
        # Do not print credentials or the new password to Render logs.
        print("Password reset failed. Check the database connection and settings.")
        return 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--render-reset"]:
        sys.exit(render_reset())
    sys.exit(main())
