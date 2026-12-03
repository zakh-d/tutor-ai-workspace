"""Check migration credentials and wait for a read-only database connection."""

import os
import sys
from time import monotonic, sleep
from urllib.parse import quote, unquote, urlsplit

from sqlalchemy import create_engine, text
from sqlalchemy.exc import ArgumentError, SQLAlchemyError


def main() -> int:
    url = os.environ.get('DATABASE_URL')
    if not url:
        print('Migration DATABASE_URL is required', file=sys.stderr)
        return 1
    try:
        password = urlsplit(url).password or ''
        if quote(unquote(password), safe='') != password:
            print('Migration URL password must be percent-encoded', file=sys.stderr)
            return 1
        engine = create_engine(url, connect_args={'connect_timeout': 3})
    except (ValueError, ArgumentError):
        print('Invalid migration DATABASE_URL', file=sys.stderr)
        return 1

    deadline = monotonic() + 120
    last_error = 'unknown'
    while monotonic() < deadline:
        try:
            with engine.connect() as connection:
                connection.execute(text('SELECT 1'))
        except SQLAlchemyError as error:
            last_error = type(error).__name__
            sleep(min(3, max(0, deadline - monotonic())))
        else:
            print('Migration database connection verified')
            return 0
    print(f'Migration database connection unavailable: {last_error}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
