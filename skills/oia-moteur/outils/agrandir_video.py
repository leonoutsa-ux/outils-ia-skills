#!/usr/bin/env python3
"""Agrandit une vidéo (plus nette, plus grande) image par image avec Real-ESRGAN.

  agrandir_video.py clip.mp4                  -> 2 fois plus grand (ex. 540x960 -> 1080x1920)
  agrandir_video.py clip.mp4 --hauteur 1920   -> vise une hauteur précise (Shorts : 1920)
  agrandir_video.py clip.mp4 --modele video   -> modèle vidéo (plus rapide, plus piqué) au lieu du modèle photo (défaut, le plus fidèle)

Modèles : realesr-animevideov3 (vidéo, rapide) et realesr-general-x4v3 (photo), licence BSD-3, processeur.
Le son est gardé. Contrôle : --verifier réduit une vidéo, la réagrandit et la compare à l'originale
(contre un simple agrandissement classique).
"""
import argparse, json, os, subprocess, sys, time, urllib.request

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.environ.get("OIA_MODELES", os.environ.get("OIA", os.path.expanduser("~/oia")) + "/modeles") + "/realesrgan"
BASE = "https://github.com/xinntao/Real-ESRGAN/releases/download/"
MODELES = {"video": "v0.2.5.0/realesr-animevideov3.pth", "photo": "v0.2.5.0/realesr-general-x4v3.pth"}


def charger(nom="video"):
    import torch
    from spandrel import ModelLoader
    c = os.path.join(DOSSIER, os.path.basename(MODELES[nom]))
    if not os.path.exists(c):
        os.makedirs(DOSSIER, exist_ok=True)
        urllib.request.urlretrieve(BASE + MODELES[nom], c + ".part")
        os.rename(c + ".part", c)
    torch.set_num_threads(os.cpu_count() or 4)
    return ModelLoader().load_from_file(c).model.eval()


def agrandir_image(m, img, tuile=360, marge=12):
    """img uint8 HxWx3 -> uint8 (4H)x(4W)x3, par tuiles pour tenir en mémoire."""
    import torch
    x = torch.from_numpy(img).permute(2, 0, 1)[None].float() / 255
    _, _, h, w = x.shape
    out = torch.zeros(1, 3, h * 4, w * 4)
    with torch.no_grad():
        for y in range(0, h, tuile):
            for xx in range(0, w, tuile):
                ya, yb = max(0, y - marge), min(h, y + tuile + marge)
                xa, xb = max(0, xx - marge), min(w, xx + tuile + marge)
                r = m(x[:, :, ya:yb, xa:xb]).clamp(0, 1)
                oy, ox = (y - ya) * 4, (xx - xa) * 4
                hh, ww = min(tuile, h - y) * 4, min(tuile, w - xx) * 4
                out[:, :, y * 4:y * 4 + hh, xx * 4:xx * 4 + ww] = r[:, :, oy:oy + hh, ox:ox + ww]
    return (out[0].permute(1, 2, 0).numpy() * 255 + 0.5).astype(np.uint8)


def infos(chemin):
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", chemin],
                                  capture_output=True, text=True, check=True).stdout)
    v = next(s for s in r["streams"] if s["codec_type"] == "video")
    n, d = v["r_frame_rate"].split("/")
    return int(v["width"]), int(v["height"]), float(n) / float(d), any(s["codec_type"] == "audio" for s in r["streams"])


def lire_images(chemin, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", chemin, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def agrandir_video(entree, sortie, facteur=2.0, hauteur=None, modele="photo", m=None, force=0.4):
    import cv2
    w, h, ips, son = infos(entree)
    if hauteur:
        facteur = hauteur / h
    W, H = int(round(w * facteur / 2)) * 2, int(round(h * facteur / 2)) * 2
    m = m or charger(modele)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{ips:.6f}",
           "-i", "-"]
    if son:
        cmd += ["-i", entree, "-map", "0:v", "-map", "1:a", "-c:a", "copy"]
    cmd += ["-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-shortest",
            "-movflags", "+faststart", sortie]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0, n = time.time(), 0
    for img in lire_images(entree, w, h):
        g = agrandir_image(m, img)
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_AREA)
        if force < 1:
            doux = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
            g = cv2.addWeighted(g, force, doux, 1 - force, 0)
        enc.stdin.write(g.tobytes())
        n += 1
        if n % 10 == 0:
            print(f"  {n} images ({time.time() - t0:.0f} s)", flush=True)
    enc.stdin.close()
    enc.wait()
    return {"avant": f"{w}x{h}", "apres": f"{W}x{H}", "images": n, "temps_s": round(time.time() - t0, 1),
            "sortie": sortie}


def verifier(entree, modele="photo", maxi=12, force=0.4):
    """Réduit chaque image par 2, la réagrandit, compare à l'originale (PSNR et netteté)."""
    import cv2
    w, h, *_ = infos(entree)
    m = charger(modele)
    ia, bic, net_ia, net_bic, net_vrai = [], [], [], [], []
    for i, img in enumerate(lire_images(entree, w, h)):
        if i >= maxi * 4:
            break
        if i % 4:
            continue
        petit = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        a = cv2.resize(agrandir_image(m, petit), (w, h), interpolation=cv2.INTER_AREA)
        b = cv2.resize(petit, (w, h), interpolation=cv2.INTER_CUBIC)
        a = cv2.addWeighted(a, force, b, 1 - force, 0) if force < 1 else a
        for liste, x in ((ia, a), (bic, b)):
            e = np.mean((x.astype(np.float32) - img) ** 2)
            liste.append(10 * np.log10(255 ** 2 / max(e, 1e-6)))
        g = lambda x: cv2.Laplacian(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), cv2.CV_64F).var()
        net_ia.append(g(a)); net_bic.append(g(b)); net_vrai.append(g(img))
    return {"images": len(ia), "ia_db": round(float(np.mean(ia)), 2), "classique_db": round(float(np.mean(bic)), 2),
            "nettete_ia_pct_de_l_original": round(100 * float(np.mean(net_ia) / np.mean(net_vrai)), 1),
            "nettete_classique_pct": round(100 * float(np.mean(net_bic) / np.mean(net_vrai)), 1)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--facteur", type=float, default=2.0)
    p.add_argument("--hauteur", type=int)
    p.add_argument("--modele", default="photo", choices=list(MODELES))
    p.add_argument("--force", type=float, default=0.4, help="part de l'IA mêlée à un agrandissement doux (0,4 = la plus fidèle et aussi nette que l'original ; 1 = IA seule, très piquée)")
    p.add_argument("--sortie")
    p.add_argument("--verifier", action="store_true")
    p.add_argument("--sans-regard", action="store_true")
    a = p.parse_args()
    if a.verifier:
        print(json.dumps(verifier(a.video, a.modele, force=a.force), ensure_ascii=False))
        return
    sortie = a.sortie or os.path.splitext(a.video)[0] + "_agrandie.mp4"
    r = agrandir_video(a.video, sortie, a.facteur, a.hauteur, a.modele, force=a.force)
    print(f"{r['avant']} -> {r['apres']}, {r['images']} images en {r['temps_s']} s")
    if not a.sans_regard:
        subprocess.run([sys.executable, os.path.join(ICI, "regarder.py"), sortie], timeout=900)
    print("Vidéo :", sortie)


if __name__ == "__main__":
    main()
