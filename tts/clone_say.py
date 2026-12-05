import os, sys, time, warnings, logging; os.environ.setdefault("HF_HUB_DISABLE_XET", "1"); warnings.filterwarnings("ignore")
import torch, soundfile as sf; from ruaccent import RUAccent; from f5_tts.model import DiT
from f5_tts.infer.utils_infer import infer_process, load_model, load_vocoder, preprocess_ref_audio_text
logging.disable(logging.WARNING); torch.set_num_threads(os.cpu_count()); D = os.path.dirname(os.path.abspath(__file__))
text, out = sys.argv[1], sys.argv[2]; ref_wav = sys.argv[3] if len(sys.argv) > 3 else f"{D}/refs/voice2.wav"
ref_txt = open(sys.argv[4] if len(sys.argv) > 4 else f"{D}/refs/voice2.txt").read().strip()
acc = RUAccent(); acc.load(omograph_model_size="turbo3.1", use_dictionary=True, tiny_mode=False)
fix = lambda t: t if "+" in t else acc.process_all(t); text, ref_txt = fix(text), fix(ref_txt); print("Текст:", text, flush=True)
cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)
model = load_model(DiT, cfg, f"{D}/espeech/espeech_tts_rlv2.pt", vocab_file=f"{D}/espeech/vocab.txt", device="cpu")
voc = load_vocoder(device="cpu"); ra, rt = preprocess_ref_audio_text(ref_wav, ref_txt); t0 = time.time()
nfe, speed = int(os.environ.get("NFE", "32")), float(os.environ.get("SPEED", "1.0"))
wav, sr, _ = infer_process(ra, rt, text, model, voc, nfe_step=nfe, speed=speed, device="cpu")
sf.write(out, wav, sr); print(f"Saved: {out} ({len(wav)/sr:.1f} c аудио за {time.time()-t0:.0f} c)")
