---
name: yt-dlp
description: Download video or audio from YouTube and other sites with yt-dlp. Use for a video, mp3, subtitles, thumbnail, video info or playlist from a link.
---
# yt-dlp

yt-dlp (from GitHub) and ffmpeg are installed in every session by the environment setup script.
If `yt-dlp` is missing or outdated: `pip install -q -U "yt-dlp[default] @ git+https://github.com/yt-dlp/yt-dlp.git"`

Save files to /home/user/downloads, then send them to the user with SendUserFile.

Common commands:
- Best video+audio as mp4: `yt-dlp -f "bv*+ba/b" --merge-output-format mp4 -P /home/user/downloads -o "%(title)s.%(ext)s" URL`
- Limit quality: `-f "bv*[height<=720]+ba/b[height<=720]"`
- Audio only, mp3: `yt-dlp -x --audio-format mp3 --audio-quality 0 -P /home/user/downloads URL`
- Subtitles only: `yt-dlp --skip-download --write-subs --write-auto-subs --sub-langs "ru,en" --convert-subs srt URL`
- Info without downloading: `yt-dlp -J URL` (JSON) or `yt-dlp -F URL` (list formats)
- Thumbnail: `--write-thumbnail --skip-download`
- Clip a fragment: `--download-sections "*00:01:00-00:02:30"`
- Playlist: `--yes-playlist`; one video from a playlist link: `--no-playlist`

Notes:
- Extractor errors: update yt-dlp with the pip command above.
- `--js-runtimes node` is set in ~/.config/yt-dlp/config (YouTube needs a JS runtime).
- YouTube from a cloud session usually fails: "HTTP Error 403" on video data or "Sign in to confirm you're not a bot".
  Cause: YouTube binds video links to one IP, and the session's outgoing IP changes between requests; cloud IPs
  also get the bot check. Retries and other clients do not help. Tell the user and offer: run yt-dlp on their own
  computer (attach it via Remote Control) or upload the video file to the session, then continue (e.g. AutoClip
  on the local file). Metadata, subtitles (`--skip-download --write-subs`) and thumbnails may still work.
- A 403 from the agent proxy ("no rule or network setting allows this host") is different: the host is not allowed
  by the environment's network settings; tell the user which host.
- Download only content the user has the right to download.
