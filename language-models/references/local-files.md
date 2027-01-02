# A file on the user's computer, on the hosted server

The hosted Sonilo MCP server takes URLs, not file paths. To use a local file,
upload it first with `create_upload_url`, a free tool that only the hosted
server has. You need to be able to run a shell command.

1. Say that the file will be uploaded to temporary storage on the user's Sonilo
   account. Upload only files the user named.
2. Call `create_upload_url(filename, size_bytes)` with the file's name and its
   exact size in bytes. It takes video, audio, images (`.jpg`, `.jpeg`, `.png`,
   `.webp`), `.srt` and `.vtt`, up to the account's `max_upload_size_mb`.
3. PUT the raw bytes to the returned `upload_url`:
   `curl -T <path> "<upload_url>"`. A body of any other size is refused with
   403, and the URL expires after `expires_in_seconds`.
4. Pass the returned `file_url` wherever a tool takes a URL: `video_url`,
   `voice_url`, `music_url`, `first_frame_url`, an entry in `image_urls` or
   `reference_image_urls`, or a `subtitles` value.

`upload_url` is a credential for that one upload. Do not show it to the user.
The uploaded file is removed after 7 days.

If `create_upload_url` is not connected, or you cannot run a shell command, ask
for a public https URL. For music, sound effects, dubbing and subtitles, the
`sonilo` CLI and the SDKs read local files themselves; they do not make videos
or images.
