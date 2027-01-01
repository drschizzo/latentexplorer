"""Mesure prompt -> image sur le Neural Engine et sur le GPU."""
import sys, time
from pathlib import Path

import torch
from tiny_image_gen.sample import Generator

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from latent.chemins import MODELE  # noqa: E402

p="a red fox in fresh snow, soft morning light"
for dev in (None,"mps"):
    g=Generator.load(MODELE,device=dev); g([p]); g([p])
    def t(f,n=25):
        r=[]
        for i in range(n):
            s=time.perf_counter(); f(i); r.append((time.perf_counter()-s)*1e3)
        r.sort(); return f"{r[n//2]:.1f} ms (max {r[-1]:.1f})"
    print(type(g.model).__name__, "complet", t(lambda i:g([p],seed=i)))
    ids,m=g.tokenize([p]); kv=g.model.encode_text(ids,m)
    from tiny_image_gen import flow
    def im(b):
        k=type(kv)(*(x.expand(b,*x.shape[1:]) for x in kv))
        return lambda i: g.decode(flow.sample(g.model,torch.randn(b,128,16,16).to(g.device,g.dtype),k,levels=g.sampling["levels"])).cpu()
    for b in (1,4,8): im(b)(0); print("  image seule, lot",b,t(im(b),12))
