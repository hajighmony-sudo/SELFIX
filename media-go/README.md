# SELFIX Go Media Worker

Optional Go sidecar for bounded video-to-Telegram-Video-Note transcoding.

- `GET /health` reports service health.
- `POST /v1/video-note` accepts a multipart `file` and returns a square H.264 MP4.
- Bearer authentication is mandatory.
- Upload and output are capped at 100 MiB; source duration is capped at 60 seconds.
- Temporary files are removed after each request.
- FFmpeg and ffprobe are required in the runtime image.

Set `MEDIA_WORKER_TOKEN` to a long random secret. The Python service uses `MEDIA_GO_URL` and `MEDIA_GO_TOKEN` to call this worker. If those settings are absent, Python keeps using its local FFmpeg implementation.

The worker is optional and intended for Docker/self-hosted deployments; Cloudflare Workers cannot run this persistent FFmpeg process.
