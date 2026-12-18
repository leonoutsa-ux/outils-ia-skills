#!/usr/bin/env python3
"""Rend une vidéo plus fluide en inventant les images intermédiaires (RIFE).

  video_fluide.py clip.mp4                 -> double les images par seconde (16 -> 32)
  video_fluide.py clip.mp4 --fois 4        -> 4 fois plus d'images (16 -> 64)
  video_fluide.py clip.mp4 --ralenti 2     -> ralenti x2 sans saccades (même fluidité)
  video_fluide.py clip.mp4 --ips 60        -> vise 60 images/s

Modèle : RIFE v4 (ECCV 2022, Megvii), licence MIT, tourne sur le processeur.
Les changements de plan sont détectés : on n'invente pas d'image entre deux plans.
Le son est gardé (étiré en ralenti, avec la même hauteur).
Contrôle : --verifier retire une image sur deux, la réinvente et la compare à la vraie.
"""
import argparse, json, os, subprocess, sys, time

import numpy as np

DOSSIER = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/rife"
HF = "https://huggingface.co/TensorForger/RIFE-safetensors/resolve/main/"


# --- Réseau RIFE v4 (IFNet), repris du code MIT de hzwer/ECCV2022-RIFE, en float32 pour le processeur ---
def _reseau():
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    def conv(i, o, k=3, s=1, p=1):
        return nn.Sequential(nn.Conv2d(i, o, k, s, p, bias=True), nn.PReLU(o))

    class IFBlock(nn.Module):
        def __init__(self, i, c=90):
            super().__init__()
            self.conv0 = nn.Sequential(conv(i, c // 2, 3, 2, 1), conv(c // 2, c, 3, 2, 1))
            for n in range(4):
                setattr(self, f"convblock{n}", nn.Sequential(conv(c, c), conv(c, c)))
            self.conv1 = nn.Sequential(nn.ConvTranspose2d(c, c // 2, 4, 2, 1), nn.PReLU(c // 2),
                                       nn.ConvTranspose2d(c // 2, 4, 4, 2, 1))
            self.conv2 = nn.Sequential(nn.ConvTranspose2d(c, c // 2, 4, 2, 1), nn.PReLU(c // 2),
                                       nn.ConvTranspose2d(c // 2, 1, 4, 2, 1))

        def forward(self, x, flow, scale=1):
            x = F.interpolate(x, scale_factor=1.0 / scale, mode="bilinear", align_corners=False)
            flow = F.interpolate(flow, scale_factor=1.0 / scale, mode="bilinear", align_corners=False) / scale
            f = self.conv0(torch.cat((x, flow), 1))
            for n in range(4):
                f = getattr(self, f"convblock{n}")(f) + f
            flow = F.interpolate(self.conv1(f), scale_factor=scale, mode="bilinear", align_corners=False) * scale
            mask = F.interpolate(self.conv2(f), scale_factor=scale, mode="bilinear", align_corners=False)
            return flow, mask

    def warp(img, flow):
        b, _, h, w = flow.shape
        gx = torch.linspace(-1.0, 1.0, w).view(1, 1, 1, w).expand(b, -1, h, -1)
        gy = torch.linspace(-1.0, 1.0, h).view(1, 1, h, 1).expand(b, -1, -1, w)
        g = torch.cat([gx, gy], 1)
        fl = torch.cat([flow[:, 0:1] / ((img.shape[3] - 1.0) / 2.0), flow[:, 1:2] / ((img.shape[2] - 1.0) / 2.0)], 1)
        return F.grid_sample(img, (g + fl).permute(0, 2, 3, 1), mode="bilinear", padding_mode="border",
                             align_corners=True)

    class IFNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.block0 = IFBlock(11)
            self.block1 = IFBlock(11)
            self.block2 = IFBlock(11)
            self.block_tea = IFBlock(14)

        def forward(self, img0, img1, echelles=(4, 2, 1)):
            flow = img0[:, :1].repeat(1, 4, 1, 1) * 0
            mask = img0[:, :1] * 0
            w0, w1 = img0, img1
            for i, blk in enumerate((self.block0, self.block1, self.block2)):
                f0, m0 = blk(torch.cat((w0, w1, mask), 1), flow, scale=echelles[i])
                f1, m1 = blk(torch.cat((w1, w0, -mask), 1), torch.cat((flow[:, 2:4], flow[:, :2]), 1),
                             scale=echelles[i])
                flow = flow + (f0 + torch.cat((f1[:, 2:4], f1[:, :2]), 1)) / 2
                mask = mask + (m0 - m1) / 2
                w0, w1 = warp(img0, flow[:, :2]), warp(img1, flow[:, 2:4])
            m = torch.sigmoid(mask)
            return w0 * m + w1 * (1 - m)

    return IFNet


def charger():
    import torch
    from safetensors.torch import load_file
    os.makedirs(DOSSIER, exist_ok=True)
    for f in ("flownet.safetensors", "LICENSE"):
        c = os.path.join(DOSSIER, f)
        if not os.path.exists(c):
            import urllib.request
            urllib.request.urlretrieve(HF + f, c + ".part")
            os.rename(c + ".part", c)
    m = _reseau()()
    m.load_state_dict(load_file(os.path.join(DOSSIER, "flownet.safetensors")))
    torch.set_num_threads(os.cpu_count() or 4)
    return m.eval()


def infos(chemin):
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", chemin],
                                  capture_output=True, text=True, check=True).stdout)
    v = next(s for s in r["streams"] if s["codec_type"] == "video")
    n, d = v["r_frame_rate"].split("/")
    son = any(s["codec_type"] == "audio" for s in r["streams"])
    return int(v["width"]), int(v["height"]), float(n) / float(d), son, float(r["format"].get("duration", 0))


def images(chemin, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", chemin, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    taille = w * h * 3
    while True:
        b = p.stdout.read(taille)
        if len(b) < taille:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


class Inventeur:
    def __init__(self, modele, w, h, echelle=1.0):
        self.m, self.w, self.h = modele, w, h
        # Grandes images : on calcule le mouvement à plus basse résolution (plus rapide, aussi net).
        self.ech = (8, 4, 2) if echelle < 1 else (4, 2, 1)
        self.ph = ((h - 1) // 64 + 1) * 64
        self.pw = ((w - 1) // 64 + 1) * 64

    def tenseur(self, img):
        import torch
        import torch.nn.functional as F
        t = torch.from_numpy(img.copy()).permute(2, 0, 1)[None].float() / 255
        return F.pad(t, (0, self.pw - self.w, 0, self.ph - self.h), mode="replicate")

    def milieu(self, a, b):
        import torch
        with torch.no_grad():
            return self.m(a, b, self.ech)

    def entre(self, a, b, n):
        """Renvoie n-1 images entre a et b (n = 2, 4, 8...) par divisions successives."""
        if n <= 1:
            return []
        m = self.milieu(a, b)
        return self.entre(a, m, n // 2) + [m] + self.entre(m, b, n // 2)

    def image(self, t):
        return (t[0, :, :self.h, :self.w].clamp(0, 1).permute(1, 2, 0).numpy() * 255 + 0.5).astype(np.uint8)


def changement_de_plan(a, b):
    pa = a[::8, ::8].astype(np.int16)
    pb = b[::8, ::8].astype(np.int16)
    diff = np.abs(pa - pb).mean()
    ha = np.histogram(pa, 32, (0, 256))[0] / pa.size
    hb = np.histogram(pb, 32, (0, 256))[0] / pb.size
    return diff > 45 or np.abs(ha - hb).sum() > 0.9


def rendre_fluide(entree, sortie, fois=2, ralenti=1.0, ips=None, qualite=18, modele=None):
    w, h, fr, son, duree = infos(entree)
    if ips:
        fois = 1
        while fr * fois / ralenti < ips - 0.5:
            fois *= 2
    fois = max(1, int(fois))
    if fois & (fois - 1):
        sys.exit("--fois doit valoir 2, 4 ou 8.")
    modele = modele or charger()
    inv = Inventeur(modele, w, h, echelle=0.5 if w * h > 1280 * 720 else 1.0)
    ips_sortie = fr * fois / ralenti
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", f"{ips_sortie:.6f}", "-i", "-"]
    if son:
        filtre = []
        r = ralenti
        while r > 2.0:
            filtre.append("atempo=0.5")
            r /= 2
        if abs(r - 1) > 1e-3:
            filtre.append(f"atempo={1 / r:.6f}")
        cmd += ["-i", entree, "-map", "0:v", "-map", "1:a"] + (["-af", ",".join(filtre)] if filtre else [])
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-crf", str(qualite), "-preset", "medium", "-pix_fmt", "yuv420p", "-shortest",
            "-movflags", "+faststart", sortie]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    prec = prec_t = None
    n_in = coupes = 0
    for img in images(entree, w, h):
        t = inv.tenseur(img)
        if prec is not None:
            if fois > 1:
                if changement_de_plan(prec, img):
                    coupes += 1
                    milieux = [prec] * (fois - 1)
                else:
                    milieux = [inv.image(x) for x in inv.entre(prec_t, t, fois)]
                for m in milieux:
                    enc.stdin.write(np.ascontiguousarray(m).tobytes())
        enc.stdin.write(img.tobytes())
        prec, prec_t = img, t
        n_in += 1
        if n_in % 20 == 0:
            print(f"  {n_in} images lues ({time.time() - t0:.0f} s)", flush=True)
    enc.stdin.close()
    enc.wait()
    return {"entree": entree, "sortie": sortie, "taille": f"{w}x{h}", "ips_avant": round(fr, 2),
            "ips_apres": round(ips_sortie, 2), "images_avant": n_in, "images_apres": (n_in - 1) * fois + 1,
            "changements_de_plan": coupes, "temps_s": round(time.time() - t0, 1)}


def psnr(a, b):
    e = np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2)
    return 99.0 if e == 0 else 10 * np.log10(255 ** 2 / e)


def verifier(entree, modele=None, maxi=40):
    """Retire une image sur deux, la réinvente, compare à la vraie (et à un simple fondu)."""
    w, h, *_ = infos(entree)
    modele = modele or charger()
    inv = Inventeur(modele, w, h, echelle=0.5 if w * h > 1280 * 720 else 1.0)
    vues = list(images(entree, w, h))[: 2 * maxi + 1]
    rife, fondu = [], []
    for i in range(0, len(vues) - 2, 2):
        a, vraie, b = vues[i], vues[i + 1], vues[i + 2]
        if changement_de_plan(a, b):
            continue
        m = inv.image(inv.milieu(inv.tenseur(a), inv.tenseur(b)))
        rife.append(psnr(m, vraie))
        fondu.append(psnr(((a.astype(np.uint16) + b) // 2).astype(np.uint8), vraie))
    return {"images_testees": len(rife), "rife_db": round(float(np.mean(rife)), 2),
            "fondu_db": round(float(np.mean(fondu)), 2), "gain_db": round(float(np.mean(rife) - np.mean(fondu)), 2)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--fois", type=int, default=2, help="2, 4 ou 8 fois plus d'images")
    p.add_argument("--ralenti", type=float, default=1.0)
    p.add_argument("--ips", type=float, help="images par seconde visées (choisit --fois)")
    p.add_argument("--sortie")
    p.add_argument("--verifier", action="store_true", help="mesure la qualité des images inventées")
    p.add_argument("--sans-regard", action="store_true")
    a = p.parse_args()
    modele = charger()
    if a.verifier:
        print(json.dumps(verifier(a.video, modele), ensure_ascii=False))
        return
    base = os.path.splitext(a.video)[0]
    sortie = a.sortie or (f"{base}_ralenti{a.ralenti:g}.mp4" if a.ralenti != 1 else f"{base}_fluide.mp4")
    r = rendre_fluide(a.video, sortie, a.fois, a.ralenti, a.ips, modele=modele)
    print(f"{r['ips_avant']} -> {r['ips_apres']} images/s, {r['images_avant']} -> {r['images_apres']} images, "
          f"{r['changements_de_plan']} changement(s) de plan, {r['temps_s']} s")
    if not a.sans_regard:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "regarder.py"),
                            sortie], timeout=900)
        except Exception as e:
            print("Regard non fait :", e)
    print("Vidéo :", sortie)


if __name__ == "__main__":
    main()
