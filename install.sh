#!/bin/bash
# Sets up a Claude Code cloud session: skills, yt-dlp, AutoClip, Postiz CLI, Russian TTS.
# Run by the environment's setup script: bash install.sh <path to this repo>. Safe to run again.
R="$(cd "${1:-$(dirname "$0")}" && pwd)"
S="$HOME/.claude/skills"; mkdir -p "$S" /home/user/downloads

# --- my own skills (skills/ in this repo) ---
for d in "$R"/skills/*/; do n=$(basename "$d"); rm -rf "${S:?}/$n"; cp -r "$d" "$S/$n"; done

# --- skills from other GitHub repos ---
clone() { git clone -q --depth 1 "https://github.com/$1.git" "$2" || { echo "$1 clone failed, continuing"; return 1; }; }
[ -d "$S/humanizer" ] || clone blader/humanizer "$S/humanizer"
[ -d "$S/last30days" ] || clone mvanhorn/last30days-skill "$S/last30days"
tmp=$(mktemp -d)
if clone anthropics/skills "$tmp/skills"; then
  for s in docx pdf pptx xlsx; do [ -d "$tmp/skills/skills/$s" ] && [ ! -d "$S/$s" ] && cp -r "$tmp/skills/skills/$s" "$S/$s"; done
fi
if clone nextlevelbuilder/ui-ux-pro-max-skill "$tmp/uiux"; then
  src=$(find "$tmp/uiux" -type f -name SKILL.md -path '*ui-ux-pro-max*' -not -path '*/.git/*' | head -1 | xargs -r dirname)
  if [ -n "$src" ] && [ ! -d "$S/ui-ux-pro-max" ]; then cp -rL "$src" "$S/ui-ux-pro-max"; fi
fi
if clone coreyhaines31/marketingskills "$tmp/mkt"; then
  find "$tmp/mkt" -type f -name SKILL.md -not -path '*/.git/*' | while read -r f; do
    d=$(dirname "$f"); n=$(basename "$d"); [ -d "$S/$n" ] || cp -rL "$d" "$S/$n"; done
fi

# --- superpowers (obra/superpowers): dev workflow skills; drop the plugin prefix in their cross-references ---
if clone obra/superpowers "$tmp/sp"; then
  for d in "$tmp"/sp/skills/*/; do n=$(basename "$d"); [ -d "$S/$n" ] && continue
    cp -r "$d" "$S/$n"; grep -rlZ 'superpowers:' "$S/$n" | xargs -0 -r sed -i 's/superpowers:\([a-z-]\)/\1/g'; done
fi

# --- AutoClip (own venv: it pins an older yt-dlp) + skill ---
if clone zhouxiaoka/autoclip "$tmp/ac"; then
  [ -d "$S/autoclip" ] || cp -r "$tmp/ac/skills/autoclip" "$S/autoclip"
  [ -x /opt/autoclip/bin/autoclip ] || { python3 -m venv /opt/autoclip && /opt/autoclip/bin/pip install -q "$tmp/ac" faster-whisper; } \
    || echo "autoclip install failed, continuing"
  ln -sf /opt/autoclip/bin/autoclip /opt/autoclip/bin/autoclip-mcp /usr/local/bin/
fi

# --- Postiz CLI + skill ---
if clone gitroomhq/postiz-agent "$tmp/pz"; then [ -d "$S/postiz" ] || cp -r "$tmp/pz/skills/postiz" "$S/postiz"; fi
npm install -g postiz >/dev/null 2>&1 || echo "postiz cli install failed, continuing"
rm -rf "$tmp"

# --- yt-dlp from GitHub ---
pip install -q -U "yt-dlp[default] @ git+https://github.com/yt-dlp/yt-dlp.git" || echo "yt-dlp install failed, continuing"
mkdir -p "$HOME/.config/yt-dlp"; echo "--js-runtimes node" > "$HOME/.config/yt-dlp/config"  # YouTube JS challenges

# --- lisp-check: run AutoLISP in velisp (ten0s/velisp, pinned tag) + draw the result with ezdxf ---
L="$R/tools/lisp-check"
if [ ! -f /opt/velisp/src/main.js ] && git clone -q --depth 1 --branch 0.8.0 https://github.com/ten0s/velisp.git /opt/velisp; then
  cp "$L/velisp-package.json" /opt/velisp/package.json; mkdir -p /opt/velisp/stub; cp -r "$L/stub-node-gtk" /opt/velisp/stub/node-gtk
  (cd /opt/velisp && npm install -q --ignore-scripts --no-audit --no-fund >/dev/null) || echo "velisp deps failed, continuing"
fi
pip install -q ezdxf matplotlib || echo "ezdxf install failed, continuing"
mkdir -p /opt/lisp-check && cp "$L/lisp_check.py" "$L/prelude.lsp" /opt/lisp-check/
ln -sf /opt/lisp-check/lisp_check.py /usr/local/bin/lisp-check; chmod +x /opt/lisp-check/lisp_check.py

# --- TTS: Piper, RHVoice, RUAccent, F5-TTS (ESpeech) voice cloning ---
T="${TTS_DIR:-$HOME/tts}"; B="${TTS_BIN:-/usr/local/bin}"; export HF_HUB_DISABLE_XET=1
mkdir -p "$T/voices" "$T/espeech" "$T/refs" "$B"
{ apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq rhvoice rhvoice-russian; } >/dev/null || echo "rhvoice failed"
grep -q '^stress_marker=+' /etc/RHVoice/RHVoice.conf 2>/dev/null || echo 'stress_marker=+' >> /etc/RHVoice/RHVoice.conf
[ -d "$T/venv" ] || { python3 -m venv "$T/venv" && "$T/venv/bin/pip" install -q piper-tts ruaccent; }
[ -d "$T/f5" ] || { python3 -m venv "$T/f5" && "$T/f5/bin/pip" install -q f5-tts ruaccent; }
[ -f "$T/voices/ru-irinia-medium.onnx" ] || curl -sSL https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-ru-irinia-medium.tar.gz | tar xz -C "$T/voices"
"$T/venv/bin/python" -m piper.download_voices --download-dir "$T/voices" ru_RU-{denis,dmitri,ruslan}-medium >/dev/null 2>&1 || echo "piper voices failed"
for f in espeech_tts_rlv2.pt vocab.txt; do
  [ -s "$T/espeech/$f" ] || curl -sSL -o "$T/espeech/$f" "https://huggingface.co/ESpeech/ESpeech-TTS-1_RL-V2/resolve/main/$f"
done
cp "$R/tts/voice2.txt" "$T/refs/voice2.txt"
cp "$R/tts/accent.py" "$R/tts/clone_say.py" "$T/"
for f in say clone-say clone-ref; do sed "s#@T@#$T#" "$R/tts/$f" > "$B/$f"; chmod +x "$B/$f"; done
