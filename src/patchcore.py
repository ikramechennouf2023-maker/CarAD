"""
PatchCore (Roth et al., CVPR 2022) : détection et localisation d'anomalies
en n'apprenant QUE sur des images normales.

Idée :
  1. Un CNN pré-entraîné sur ImageNet (Wide-ResNet-50) transforme chaque petite zone
     de l'image (« patch ») en un vecteur de caractéristiques.
  2. On garde les vecteurs de toutes les zones des voitures SAINES dans une « banque mémoire »
     (réduite par un coreset pour aller vite).
  3. Pour une nouvelle image, chaque zone est comparée à la banque :
     loin de tout ce qu'on a vu  →  zone anormale (rayure, bosse…).
"""
import numpy as np
import torch
import torch.nn.functional as F
import torchvision
from torchvision.transforms.functional import gaussian_blur

MOYENNE = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
ECART = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


class PatchCore:
    def __init__(self, device=None, ratio_coreset=0.1, dim=1024, poids_imagenet=True, sigma=4):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        poids = torchvision.models.Wide_ResNet50_2_Weights.IMAGENET1K_V1 if poids_imagenet else None
        cnn = torchvision.models.wide_resnet50_2(weights=poids)
        cnn.layer4 = torch.nn.Identity()      # couches inutiles pour PatchCore :
        cnn.fc = torch.nn.Identity()          # on les enlève (≈ 2/3 de mémoire en moins)
        self.cnn = cnn.eval().to(self.device)
        self.ratio = ratio_coreset
        self.dim = dim
        self.sigma = sigma
        self.banque = None

    @torch.no_grad()
    def caracteristiques(self, images):
        """images : (N, H, W, 3) uint8  →  (N, h, w, dim) avec h = H/8."""
        x = torch.from_numpy(np.ascontiguousarray(images)).permute(0, 3, 1, 2).float().div(255).to(self.device)
        x = (x - MOYENNE.to(self.device)) / ECART.to(self.device)
        n = self.cnn
        x = n.maxpool(n.relu(n.bn1(n.conv1(x))))
        f2 = n.layer2(n.layer1(x))            # détails fins  (512 canaux, 1/8)
        f3 = n.layer3(f2)                     # formes plus larges (1024 canaux, 1/16)
        f2 = F.avg_pool2d(f2, 3, 1, 1)        # chaque zone regarde aussi ses voisines
        f3 = F.avg_pool2d(f3, 3, 1, 1)
        f3 = F.interpolate(f3, size=f2.shape[-2:], mode="bilinear", align_corners=False)
        f = torch.cat([f2, f3], 1)            # (N, 1536, h, w)
        N, C, h, w = f.shape
        f = f.permute(0, 2, 3, 1).reshape(-1, 1, C)
        f = F.adaptive_avg_pool1d(f, self.dim).reshape(N, h, w, self.dim)   # 1536 → 1024
        return f

    @torch.no_grad()
    def _coreset(self, X, n, graine=0):
        """Sélection gloutonne « k-center » : garde n vecteurs qui couvrent au mieux toute la banque."""
        g = torch.Generator().manual_seed(graine)
        proj = torch.randn(X.shape[1], 128, generator=g) / 128 ** 0.5
        Z = (X @ proj).to(self.device)        # projection aléatoire pour aller plus vite
        choisis = [int(torch.randint(len(Z), (1,), generator=g))]
        dist = torch.linalg.norm(Z - Z[choisis[0]], dim=1)
        for _ in range(n - 1):
            i = int(torch.argmax(dist))
            choisis.append(i)
            dist = torch.minimum(dist, torch.linalg.norm(Z - Z[i], dim=1))
        return X[choisis]

    @torch.no_grad()
    def entrainer(self, images, batch=8):
        morceaux = [self.caracteristiques(images[i:i + batch]).reshape(-1, self.dim).cpu()
                    for i in range(0, len(images), batch)]
        X = torch.cat(morceaux)
        n = max(1, int(len(X) * self.ratio))
        self.banque = self._coreset(X, n).to(self.device)
        return {"zones_vues": len(X), "zones_gardees": n}

    @torch.no_grad()
    def reduire(self, n):
        """Garde seulement n zones de la banque (pour une application plus légère)."""
        if n < len(self.banque):
            self.banque = self._coreset(self.banque.cpu(), n).to(self.device)

    def exporter(self, chemin, **infos):
        """Enregistre la banque (en float16) + les infos de la vue (boîte, seuils…)."""
        torch.save({"banque": self.banque.half().cpu(), **infos}, chemin)

    def utiliser(self, modele):
        """Charge la banque d'une vue exportée (dictionnaire lu avec torch.load)."""
        self.banque = modele["banque"].float().to(self.device)

    @torch.no_grad()
    def predire(self, images, batch=8):
        """Renvoie (cartes d'anomalie (N, H, W), scores d'image (N,))."""
        H, W = images.shape[1:3]
        cartes = []
        for i in range(0, len(images), batch):
            f = self.caracteristiques(images[i:i + batch])
            B, h, w, D = f.shape
            q = f.reshape(-1, D)
            d = torch.cat([torch.cdist(q[j:j + 4096], self.banque).min(1).values for j in range(0, len(q), 4096)])
            c = d.reshape(B, 1, h, w)
            c = F.interpolate(c, size=(H, W), mode="bilinear", align_corners=False)
            k = 2 * int(4 * self.sigma) + 1
            c = gaussian_blur(c, kernel_size=[k, k], sigma=[self.sigma, self.sigma])
            cartes.append(c[:, 0].cpu())
        cartes = torch.cat(cartes).numpy()
        scores = cartes.reshape(len(cartes), -1).max(1)
        return cartes, scores
