import os, re, sys, warnings, logging; os.environ.setdefault("HF_HUB_DISABLE_XET", "1"); warnings.filterwarnings("ignore")
from ruaccent import RUAccent; logging.disable(logging.WARNING); a = RUAccent()
a.load(omograph_model_size="turbo3.1", use_dictionary=True, tiny_mode=False); out = a.process_all(sys.stdin.read())
sys.stdout.write(re.sub(r"\+(\w)", "\\1\u0301", out) if sys.argv[1:2] != ["plus"] else out)
