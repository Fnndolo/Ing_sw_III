"""Load the DropFlow demo dataset into the configured backend (Oracle in Docker).

    python scripts/seed_demo.py            # idempotent: does nothing if already loaded
    python scripts/seed_demo.py --strict   # exit 1 on errors instead of only warning

Creates missing demo merchants/users (normally already inserted by
baseDatos/seeds/dev_users.sql) and ~100 orders of the last 21 days for tienda-cali-01.
It runs in the API container before uvicorn (docker-compose.yml); failures only print a
warning so the API still starts. Reset everything with: docker compose down -v
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.adapters.demo.demo_seed import (  # noqa: E402
    DEMO_TENANT_ID,
    ensure_demo_accounts,
    seed_demo_orders,
)
from app.adapters.security.scrypt_password_hasher import ScryptPasswordHasher  # noqa: E402
from app.config import Settings  # noqa: E402
from app.main import build_persistence  # noqa: E402


def run(settings: Settings) -> int:
    persistence = build_persistence(settings)
    users_created = ensure_demo_accounts(
        persistence.tenants, persistence.users, ScryptPasswordHasher()
    )
    orders_created = seed_demo_orders(persistence.orders)
    if orders_created:
        print(
            f"[seed_demo] {orders_created} demo orders and {users_created} users loaded "
            f"for {DEMO_TENANT_ID}.",
            flush=True,
        )
    else:
        print("[seed_demo] skip: the demo dataset is already loaded.", flush=True)
    return orders_created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--strict", action="store_true", help="exit 1 if seeding fails")
    args = parser.parse_args(argv)
    try:
        run(Settings())
    except Exception as exc:  # noqa: BLE001 - never block the API start on demo data
        print(f"[seed_demo] WARNING: demo data not loaded: {exc}", flush=True)
        return 1 if args.strict else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
