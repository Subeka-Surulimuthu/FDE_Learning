import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2


def load_database_url():
    env_file = Path(__file__).resolve().parent / '.env'

    if not env_file.exists():
        raise FileNotFoundError(f'Database environment file not found: {env_file}')

    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip())

    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        raise ValueError('DATABASE_URL is missing from .env.')

    return database_url


def get_connection():
    """Create and return a PostgreSQL connection to fde_db."""
    return psycopg2.connect(load_database_url())


@contextmanager
def get_cursor():
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == '__main__':
    with get_cursor() as cursor:
        cursor.execute(
            'SELECT current_database(), current_user, version();'
        )
        print(cursor.fetchone())