---
name: video-to-social
description: Pipeline from a long video to scheduled social posts - download with yt-dlp, cut clips with AutoClip, publish or schedule with Postiz. Use when the user gives a video link or file and wants shorts/clips posted or scheduled to social networks.
---
# Video → clips → social posts

Chain of three skills: **yt-dlp** (download) → **autoclip** (clips, covers, captions) → **postiz** (publish/schedule).
Read the yt-dlp, autoclip and postiz skills for details of each step. Work dir: /home/user/clips.

## 0. Ask once, up front
Platforms (youtube_shorts, tiktok, instagram_reels, ...), number of clips (default 3), clip style (`autoclip` styles,
default `classic`), language of titles/captions (same as the video), and when to post (now / schedule / draft).
Default to **draft** in Postiz unless the user clearly said to publish.

## 1. Download (yt-dlp)
`yt-dlp -f "bv*[height<=1080]+ba/b" --merge-output-format mp4 -P /home/user/clips -o "%(id)s.%(ext)s" URL`
Use the absolute path of the file. A local file skips this step. YouTube often fails from cloud sessions (see yt-dlp skill): then ask the user to upload the file.

## 2. Clips (AutoClip, zero-API-key mode: you pick the moments)
1. `autoclip ingest /home/user/clips/<file>.mp4 --name <short-name>` → JSON with `project_id`, `srt_path`, transcript.
2. Read the transcript (open `srt_path` if `transcript_truncated`). Pick the strongest self-contained moments,
   15–60 s each, starting and ending on sentence boundaries. Write /home/user/clips/plan.json:
   `{"clips":[{"title":"...","start":12.0,"end":48.5,"hook":"...","cover_title":"...","caption":"...","tags":["..."]}],`
   ` "platforms":["youtube_shorts","tiktok"],"template":"classic"}` (start/end in seconds, at most 20 clips).
3. `autoclip render <project_id> --plan /home/user/clips/plan.json` → JSON `outputs[]`: `platform`, `video_path`,
   `cover_path`, `kit_path`, `post` {title, caption, tags}.
4. Send 1–2 clips to the user with SendUserFile and show the list (title, platform, length) before posting.
If AutoClip has an LLM key configured, `autoclip produce <file> --platform ... --json` does steps 1–3 by itself.

## 3. Post (Postiz)
1. `postiz auth:status`. Not authenticated → ask the user for their Postiz API key (Settings → Public API in Postiz);
   it is read from `POSTIZ_API_KEY`. Never print the key.
2. `postiz integrations:list` → map each AutoClip platform to an integration id (youtube_shorts → youtube,
   tiktok → tiktok, instagram_reels → instagram). Run `postiz integrations:settings <id>` and follow its rules.
3. For each output: `URL=$(postiz upload <video_path> | jq -r '.path')`, then
   `postiz posts:create -c "<caption + #tags>" -m "$URL" -s "<ISO date>" -t draft -i "<integration id>" --settings '<json>'`
   YouTube: `{"title":"<post.title>","type":"public","tags":[{"value":"x","label":"x"}]}`.
   TikTok: `{"privacy_level":"PUBLIC_TO_EVERYONE","duet":true,"stitch":true,"content_posting_method":"DIRECT_POST"}`.
   Spread scheduled posts (e.g. one per day) unless the user gave times.
4. Report a table: clip, platform, Postiz post id, status (draft/scheduled), date.

Download and repost only content the user has the rights to.
