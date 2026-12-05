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
- The network is limited by the environment allowlist. A 403 from the agent proxy
  ("no rule or network setting allows this host") means the site's host is not allowed: tell the user which host.
- YouTube needs youtube.com, www.youtube.com, m.youtube.com, youtubei.googleapis.com, i.ytimg.com
  and the wildcard *.googlevideo.com. Wildcards are added only in the environment settings on claude.ai.
- Download only content the user has the right to download.
