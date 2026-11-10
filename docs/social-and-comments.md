# Social sharing and release comments

Each public release has a discussion at `/works/work-<id>`. The **Discussion** link in catalog rows and **Share & discuss** link in the media viewer open it. The release page offers Facebook, X, Telegram, WhatsApp, and a copy-link action. Share targets use the configured public `VITE_FRONTEND_URL`, so Android does not expose its local origin. The existing share icon still uses the device share sheet where available.

Comments are public to read. Signed-in listeners and creators can post up to 1,000 characters and remove their own comments. Staff can remove comments in Django Admin or through the API. Comment text is displayed as plain text. Unpublished releases do not expose their comments. Deleting a work or account removes its comments.

The API limits each account to five new comments per minute and returns 429 when that limit is reached. Comment responses use `Cache-Control: no-store` because the `isOwn` field depends on the reader's token.

## Deployment

The frontend points at `https://prasim.pythonanywhere.com/graphql/` and `https://ethio-underground.vercel.app/` by default. Keep `VITE_API_URL` and `VITE_FRONTEND_URL` on those public HTTPS addresses for production builds. Local HTTP settings apply only in development mode.

On PythonAnywhere, back up the production database, pull the updated repository, and run the migration in the server's virtual environment before reloading the web app:

```sh
cd apps/api
python manage.py showmigrations catalog
python manage.py migrate
python manage.py check --deploy
```

Confirm the PythonAnywhere environment sets `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS=prasim.pythonanywhere.com`, `FRONTEND_URL=https://ethio-underground.vercel.app`, and a `WEB_ORIGINS` list containing the public frontend and `https://localhost` for Android. Retain the existing `MEDIA_ROOT` so published files remain accessible. The existing deployment procedure for these settings is in [the PythonAnywhere runbook](pythonanywhere-media-update.md).

After reloading the API, verify a published work's comments endpoint and a GraphQL POST. Then deploy the updated web build and open a release's **Discussion** link in the public frontend. Pushing `main` may deploy the Vercel frontend before PythonAnywhere is reloaded; the discussion panel will show an error until the new API is live. No new environment variables or third-party API keys are required. Social links open each platform's sharing page; they do not publish on behalf of the user.

## API

All endpoints are under the configured API origin. `GET` is public; write requests use `Authorization: Token <token>`. JSON responses include an `error` string on failure.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/works/<id>/comments/?page=1` | Newest first, 20 per page; returns `comments`, `page`, `total`, `hasMore`. |
| `POST` | `/works/<id>/comments/` | JSON `{ "body": "..." }`; returns `{ "comment": ... }` with status 201. |
| `DELETE` | `/works/<id>/comments/<comment_id>/` | Author or staff only; returns `{ "deleted": true }`. |

Each comment has `id`, `body`, `createdAt`, `author` (display name), and `isOwn`. `isOwn` is true for the author or staff when a valid token is supplied on GET. The UI uses that field to show **Remove**. The server checks ownership again on DELETE. A hidden or missing work returns 404; unauthenticated writes return 401; another user's deletion returns 403; empty or oversized comments return 400.

## Checks

```powershell
apps/api/venv-underground/Scripts/python.exe apps/api/manage.py test catalog.test_comments --noinput
npm run test --workspace apps/web
npm run build --workspace apps/web
```
