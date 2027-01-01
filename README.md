# MoreOres+ Central

MoreOres+ Central is a Django-backed community hub with an issue tracker, feature suggestions, feature polls, news, a wiki, and persistent user accounts.

## Start locally

Use Python 3.12 or newer. From this folder:

1. Create a virtual environment with: python -m venv .venv
2. Activate it, then install dependencies with: python -m pip install -r requirements.txt
3. Create the database tables with: python manage.py migrate
4. On Windows, double-click `start-local.bat` to start the server. Leave its window open while using the site. Or start it manually with: python manage.py runserver 127.0.0.1:8000
5. Open http://127.0.0.1:8000 and create the first account.

The first registered account becomes the tracker administrator. Later sign-ups are regular accounts. Admins can manage tickets and suggestions, create up to four active polls, and publish updates. Polls require a signed-in account; each account can vote in one poll and revise its choice there.

The local server binds only to this computer. In local development, the first account automatically becomes administrator. For a public deployment, configure a private DJANGO_FIRST_ADMIN_SETUP_CODE before opening sign-ups; the first person with that code becomes administrator. Remove the setup code after creating the account.

## Ticket behavior

- Tickets receive IDs in the form FAB-version-number or NEO-version-number. The number increments separately for each loader and version.
- Fabric and NeoForge are the supported loader tags.
- Version accepts typed numeric versions and suggests 1.21.6 through 26.3.
- Guests can file tickets and comments. Registered accounts are attached to their submissions.
- Descriptions support headings, ordered and unordered lists, bold, italic, and inline code.
- Up to five image, text, log, or zip files can be attached, each up to 10 MB.
- The header theme switch follows the system appearance on first visit and remembers a manual light or dark choice in that browser.

## Community pages

- The header links to the Issue Tracker, Polls, Feature Suggestions, News & Updates, Wiki, and the official Discord server.
- Feature suggestions, feature polls, and news posts have community discussion threads. Signed-in users and guests can comment.
- Feature suggestions support file attachments on posts and comments.
- Issue and suggestion comments accept up to five image, text, log, or zip files, each up to 10 MB.
- The Wiki overview links to eight individual guides for gemstones, machines, blocks and energy, equipment, combat, villagers, loot, and in-game announcements. Each guide has a database-backed summary and a separate search-indexable URL. Admins can update page titles, summaries, and content in Django admin at `/admin/`.
- Google sign-in links to the existing administrator when Google reports a verified email address matching that admin account.

## Before public deployment

The included runserver command is for local development. Before public use, configure a unique DJANGO_SECRET_KEY, DJANGO_DEBUG=0, DJANGO_ALLOWED_HOSTS, HTTPS, a production WSGI server, and durable database and file storage. The settings file currently uses SQLite and local disk storage; change those settings for a hosted deployment. Follow Django's deployment checklist. Uploaded files are user-provided content; the app restricts extensions and size and serves them as downloads.

The login flow uses Django's password hashing, session, CSRF, and permission systems. Email verification, password reset email, and login throttling need mail and deployment configuration before a public launch.

## Wiki and advertising deployment

Run `python manage.py migrate` against the deployed database after restoring database access. Migration 0019 splits the existing guide; migration 0020 adds per-guide summaries and updates the published page slugs to the eight current Wiki URLs.

The four 160x600 ad slots are in `tracker/templates/tracker/base.html`. Paste each Adsterra banner snippet into its labeled slot. The rails appear at widths of 1413px and above and are omitted on authentication pages. After CSS changes, run `python manage.py collectstatic --noinput` for the Vercel static files.
