# QA guide

Start the server with `agent-containers serve` (open the `8080` URL it prints) or `docker compose up` (`http://localhost:8080`).

## Login

- URL: `/accounts/login/`
- Email: `a@a.com`
- Password: `a`

The first start on a database runs `manage.py setup`, which seeds this admin and users `user@a.com` / `a`, `user@b.com` / `b`, `user@c.com` / `c`.

## Seeded channels

Signed in as `a@a.com`, `/channels/#/my-channels` lists:

- **Published Channel** — published; Topic 1 holds a video, document, audio, HTML5 app and exercises.
- **Ricecooker Channel** — the same tree, staged for review.
- **Imported Channel** — one topic imported from Published Channel.
- **Empty Channel** — owned by `user@c.com`; `a@a.com` has a pending invitation to edit it.

## Checks

- The page's JS bundles load, and the console shows no errors.
- Sign-in as `a@a.com` lands on the channel list.
- In a channel's editor, upload a file: it finishes uploading and its preview plays or shows.
- Publish that channel: the progress reaches 100%.
