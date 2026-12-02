"""Wait until Oracle XE 21c and Redis TCP ports accept connections."""

import os
import socket
import sys
import time


def wait_for_tcp(host: str, port: int, timeout_seconds: int = 120, interval: float = 2.0) -> None:
    """Poll host:port until reachable or raise TimeoutError."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=2.0):
                print(f"[wait_for_db] Ready: {host}:{port}", flush=True)
                return
        except OSError:
            print(f"[wait_for_db] Waiting for {host}:{port}...", flush=True)
            time.sleep(interval)
    raise TimeoutError(f"Timed out waiting for {host}:{port} after {timeout_seconds}s")


def main() -> int:
    oracle_host = os.getenv("ORACLE_HOST", "oracle-xe")
    oracle_port = int(os.getenv("ORACLE_PORT", "1521"))
    redis_host = os.getenv("REDIS_HOST", "redis")
    redis_port = int(os.getenv("REDIS_PORT", "6379"))
    timeout = int(os.getenv("WAIT_FOR_DB_TIMEOUT", "180"))

    wait_for_tcp(redis_host, redis_port, timeout_seconds=min(timeout, 60))
    wait_for_tcp(oracle_host, oracle_port, timeout_seconds=timeout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
