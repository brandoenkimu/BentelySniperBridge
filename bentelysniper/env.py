"""Load a local .env file into the environment, if python-dotenv is installed.

Real environment variables always win, so settings made in Vercel's dashboard
are never overridden by a stray file.
"""
from pathlib import Path


def load_env(path):
    try:
        from dotenv import load_dotenv
    except ImportError:
        return False
    path = Path(path)
    if not path.is_file():
        return False
    return load_dotenv(path, override=False)
