"""Beginner-friendly Python client for the Django Bookmarks REST API."""

import argparse
import getpass
import os
import sys

import requests
from dotenv import load_dotenv


def parse_args():
    parser = argparse.ArgumentParser(description='Interact with the Bookmarks REST API.')
    parser.add_argument(
        '--base-url',
        default=os.getenv('BOOKMARKS_API_URL', 'http://127.0.0.1:8000'),
        help='API base URL (or set BOOKMARKS_API_URL env var). Default: http://127.0.0.1:8000',
    )
    parser.add_argument(
        '--username',
        default=os.getenv('BOOKMARKS_USERNAME'),
        help='Username for API authentication (or set BOOKMARKS_USERNAME env var).',
    )
    parser.add_argument(
        '--password',
        default=os.getenv('BOOKMARKS_PASSWORD'),
        help='Password for API authentication (or set BOOKMARKS_PASSWORD env var).',
    )
    return parser.parse_args()


def format_error(response):
    try:
        return response.json()
    except ValueError:
        return response.text


def authenticate(session, base_url, username, password):
    """Log in at POST /api/auth/token/ and attach the Token header to the session."""
    url = f'{base_url}/api/auth/token/'
    response = session.post(
        url,
        json={'username': username, 'password': password},
        timeout=10,
    )
    if response.status_code in (400, 401):
        raise PermissionError(f'Authentication failed ({response.status_code}): {format_error(response)}')
    response.raise_for_status()

    token = response.json().get('token')
    if not token:
        raise RuntimeError('Authentication succeeded but no token was returned.')

    session.headers.update({'Authorization': f'Token {token}'})
    print('Authenticated successfully.')


def create_bookmark(session, base_url, title, url, tags=''):
    """Create a bookmark via POST /api/bookmarks/ and return the response."""
    endpoint = f'{base_url}/api/bookmarks/'
    payload = {'title': title, 'url': url, 'tags': tags}
    response = session.post(endpoint, json=payload, timeout=10)

    if response.status_code == 401:
        raise PermissionError(f'Unauthorized ({response.status_code}): {format_error(response)}')
    if response.status_code == 400:
        print(f'Validation error for "{url}": {format_error(response)}')
        return None

    response.raise_for_status()
    bookmark = response.json()
    print(f'Created bookmark #{bookmark["id"]}: {bookmark["title"]} -> {bookmark["url"]}')
    return bookmark


def fetch_bookmarks(session, base_url, tag=None):
    """Fetch all bookmarks (following pagination), optionally filtered by tag."""
    url = f'{base_url}/api/bookmarks/'
    params = {'tag': tag} if tag else None
    bookmarks = []

    while url:
        response = session.get(url, params=params, timeout=10)
        if response.status_code == 401:
            raise PermissionError(f'Unauthorized ({response.status_code}): {format_error(response)}')
        response.raise_for_status()

        data = response.json()
        bookmarks.extend(data.get('results', []))
        url = data.get('next')
        params = None  # Query params are already included in `next`

    return bookmarks


def print_bookmarks(heading, bookmarks):
    print(f'\n--- {heading} ({len(bookmarks)}) ---')
    if not bookmarks:
        print('No bookmarks found.')
        return
    for bm in bookmarks:
        tags = bm.get('tags') or 'none'
        print(f'[{bm["id"]}] {bm["title"]} | {bm["url"]} | tags: {tags}')


def main():
    load_dotenv()
    args = parse_args()
    base_url = args.base_url.rstrip('/')

    username = args.username or input('Username: ').strip()
    password = args.password or getpass.getpass('Password: ')

    session = requests.Session()

    try:
        # 1. Authenticate and store token
        authenticate(session, base_url, username, password)

        # 2. Create two bookmarks
        print('\nCreating two bookmarks...')
        create_bookmark(
            session,
            base_url,
            title='Django Documentation',
            url='https://docs.djangoproject.com/',
            tags='python,django',
        )
        create_bookmark(
            session,
            base_url,
            title='Requests Documentation',
            url='https://requests.readthedocs.io/',
            tags='python,http',
        )

        # 3. Fetch and display all bookmarks
        all_bookmarks = fetch_bookmarks(session, base_url)
        print_bookmarks('All Bookmarks', all_bookmarks)

        # 4. Fetch bookmarks filtered by tag
        python_bookmarks = fetch_bookmarks(session, base_url, tag='python')
        print_bookmarks('Bookmarks Tagged "python"', python_bookmarks)

        # 5. Send an invalid URL and display the handled validation error
        print('\nSending invalid URL to verify validation...')
        create_bookmark(
            session,
            base_url,
            title='Invalid FTP Bookmark',
            url='ftp://invalid.example.com/file',
            tags='invalid',
        )

    except requests.exceptions.ConnectionError:
        print(f'Connection error: Could not reach the API at {base_url}. Is the server running?', file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.Timeout:
        print(f'Timeout error: Request to {base_url} timed out.', file=sys.stderr)
        sys.exit(1)
    except PermissionError as exc:
        print(f'Authentication error: {exc}', file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.HTTPError as exc:
        if exc.response is not None:
            status_code = exc.response.status_code
            detail = format_error(exc.response)
        else:
            status_code = 'unknown'
            detail = str(exc)
        print(f'HTTP error ({status_code}): {detail}', file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as exc:
        print(f'Request failed: {exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
