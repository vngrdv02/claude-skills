# claude-skills

My setup for Claude Code cloud sessions. The environment's setup script clones this repo and runs `install.sh`.

- `skills/` — my own skills, copied to `~/.claude/skills`:
  - `yt-dlp` — download video/audio
  - `video-to-social` — chain: yt-dlp → AutoClip → Postiz
  - `lisp-check` — run AutoLISP without AutoCAD and draw the result (`tools/lisp-check`)
- `install.sh` — installs these skills, skills from other repos (humanizer, last30days, docx/pdf/pptx/xlsx,
  ui-ux-pro-max, marketingskills, superpowers, autoclip, postiz), yt-dlp, AutoClip, Postiz CLI and Russian TTS.
- `tools/lisp-check/` — lisp-check: velisp runner, AutoCAD stubs (prelude.lsp), DXF/PNG drawing.
- `tts/` — TTS commands `say`, `clone-say`, `clone-ref`.

To add a skill: put a folder with `SKILL.md` in `skills/`, or add a line for a GitHub repo in `install.sh`.
