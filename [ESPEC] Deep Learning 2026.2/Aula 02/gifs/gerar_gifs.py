#!/usr/bin/env python3
"""
Gera os GIFs explicativos da Aula 2 (Especialização em Deep Learning).

Um GIF por tópico, em 960x540 (16:9), com as cores dos slides:
    01_imagem_para_vetor.gif        imagem real da CIFAR-10, 3 canais e flatten
    02_maldicao_dimensionalidade.gif   o espaço fica vazio quando a dimensão cresce
    03_sgd.gif                      SGD: descer a superfície de perda com mini-lotes
    04_momentum.gif                 SGD x SGD + momentum
    05_adam.gif                     SGD x momentum x Adam (passo adaptativo por peso)
    06_vanishing_gradient.gif       o sinal de erro some com sigmoid, não com ReLU
    07_sigmoid_vs_relu.gif          curvas e inclinações lado a lado
    08_batchnorm.gif                padronizar cada camada a cada lote
    09_dropout.gif                  neurônios desligados ao acaso em cada passo
    10_weight_decay.gif             regularização L2: pesos menores, curva mais suave
    11_early_stopping.gif           parar quando a validação para de melhorar
    12_sgd_momentum_adam_lado_a_lado.gif  os três descendo o mesmo vale estreito
    13_learning_rate.gif            lr baixa, boa e alta
    14_learning_rate_e_momentum.gif momentum alto pede lr menor

O GIF 01 usa amostra_cifar10.png (imagem nº 44 do conjunto de teste da
CIFAR-10), que deve ficar na mesma pasta deste script.

Esta é a versão com termos técnicos. A versão anterior, com analogias (trilheiro,
bola rolando etc.), está em ludico/, com o seu próprio script gerar_gifs_ludico.py.

Para cada GIF também sai um PNG (o quadro mais representativo) em png/, útil
para a versão em PDF dos slides, onde GIF não anima.

Uso:
    python gerar_gifs.py                 # gera todos na pasta deste script
    python gerar_gifs.py sgd adam        # só alguns (nomes abaixo)
    python gerar_gifs.py --saida pasta --fps 20 --mp4

Nomes aceitos: flatten maldicao sgd momentum adam vanishing sigmoid_relu
               batchnorm dropout weight_decay early_stopping lado_a_lado
               learning_rate lr_momentum

Requisitos: numpy, matplotlib. Com ffmpeg no PATH os GIFs ficam menores e
mais nítidos; sem ffmpeg o script usa o Pillow (vem com o matplotlib).
"""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
import textwrap

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

# ----------------------------------------------------------------------------
# Identidade visual (a mesma dos slides)
# ----------------------------------------------------------------------------
VERMELHO = "#E74C3C"   # RGB 231,76,60: faixa vermelha dos slides
CINZA = "#BDC3C7"      # RGB 189,195,199: rodapé dos slides
TEXTO = "#2C3E50"
CINZA_ESC = "#7F8C8D"
AZUL = "#2980B9"
VERDE = "#27AE60"
LARANJA = "#E67E22"
CAIXA = "#F4F6F7"
VERMELHO_CLARO = "#FADBD8"

LARG, ALT, DPI = 9.6, 5.4, 100      # 960 x 540 px
FPS = 20
CHARS_LINHA = 80                    # quebra automática das legendas


def configurar_estilo():
    nomes = {f.name for f in font_manager.fontManager.ttflist}
    preferidas = [f for f in ("Inter", "Lato", "Open Sans", "Liberation Sans") if f in nomes]
    plt.rcParams.update({
        "font.family": preferidas + ["DejaVu Sans"],
        "font.size": 14,
        "text.color": TEXTO,
        "axes.edgecolor": CINZA_ESC,
        "axes.labelcolor": TEXTO,
        "axes.titlecolor": TEXTO,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlesize": 16,
        "axes.titleweight": "bold",
        "axes.labelsize": 14,
        "xtick.color": CINZA_ESC,
        "ytick.color": CINZA_ESC,
        "xtick.labelsize": 12,
        "ytick.labelsize": 12,
        "legend.fontsize": 12,
        "legend.frameon": False,
    })


def br(v, casas=2):
    """Número com vírgula decimal."""
    return f"{v:.{casas}f}".replace(".", ",")


# ----------------------------------------------------------------------------
# Elementos comuns de cada quadro
# ----------------------------------------------------------------------------
def cabecalho(fig, titulo):
    fig.add_artist(Rectangle((0.025, 0.902), 0.007, 0.07, transform=fig.transFigure,
                             color=VERMELHO, lw=0))
    fig.text(0.045, 0.937, titulo, fontsize=22, weight="bold", color=TEXTO, va="center")
    fig.text(0.975, 0.937, "Deep Learning · Aula 2", fontsize=11, color=CINZA_ESC,
             va="center", ha="right")


def legenda(fig, texto, cor=VERMELHO):
    y0, h = 0.022, 0.138
    fig.add_artist(FancyBboxPatch((0.025, y0), 0.95, h, transform=fig.transFigure,
                                  boxstyle="round,pad=0,rounding_size=0.012",
                                  facecolor=CAIXA, edgecolor=cor, lw=1.6))
    fig.add_artist(Rectangle((0.025, y0 + 0.012), 0.006, h - 0.024, transform=fig.transFigure,
                             color=cor, lw=0))
    # mantém fórmulas inteiras na mesma linha: espaços ao redor de operadores viram não separáveis
    texto = re.sub(r"(?<=[←−+=/<>≤≥≈×·∇|])\s|\s(?=[←−+=/<>≤≥≈×·∇|])", "\u00a0", texto)
    texto = re.sub(r"(?<=\s[α-ωθ])\s", "\u00a0", texto)
    linhas = "\n".join(textwrap.fill(p, CHARS_LINHA) for p in texto.split("\n"))
    if linhas.count("\n") > 1:
        print(f"    aviso: legenda com mais de 2 linhas: {texto[:60]}...")
    fig.text(0.045, y0 + h / 2, linhas, fontsize=15, color=TEXTO, va="center", ha="left",
             linespacing=1.4)


def codigo(fig, texto, y=0.872, x=0.975, ha="right"):
    """Etiqueta com uma linha de código PyTorch."""
    fig.text(x, y, texto, ha=ha, va="center", fontsize=12.5, color=AZUL,
             family=["JetBrains Mono", "DejaVu Sans Mono"],
             bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=AZUL, lw=1.2))


def tela(fig):
    """Eixo que cobre a figura toda, em unidades 16 x 9 (1 unidade = 60 px)."""
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    return ax


def suave(t):
    """Interpolação suave (ease in-out) entre 0 e 1."""
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------
# Gravação dos quadros e montagem do GIF
# ----------------------------------------------------------------------------
class Gravador:
    def __init__(self, nome, pasta, fps=FPS, mp4=False):
        self.nome, self.pasta, self.fps, self.mp4 = nome, pasta, fps, mp4
        self.tmp = tempfile.mkdtemp(prefix=f"gif_{nome}_")
        self.quadros = []          # [(png, repetições)]
        self.poster = None
        self.fig = plt.figure(figsize=(LARG, ALT), dpi=DPI)

    def novo(self):
        self.fig.clf()
        return self.fig

    def gravar(self, segundos=None, repetir=1, poster=False):
        if segundos is not None:
            repetir = max(1, int(round(segundos * self.fps)))
        caminho = os.path.join(self.tmp, f"u{len(self.quadros):05d}.png")
        self.fig.savefig(caminho, dpi=DPI, facecolor="white")
        self.quadros.append((caminho, repetir))
        if poster:
            self.poster = caminho

    def salvar(self):
        plt.close(self.fig)
        os.makedirs(self.pasta, exist_ok=True)
        os.makedirs(os.path.join(self.pasta, "png"), exist_ok=True)
        destino = os.path.join(self.pasta, f"{self.nome}.gif")
        seq = os.path.join(self.tmp, "seq")
        os.makedirs(seq)
        k = 0
        for caminho, rep in self.quadros:
            for _ in range(rep):
                alvo = os.path.join(seq, f"q{k:05d}.png")
                try:
                    os.link(caminho, alvo)
                except OSError:
                    shutil.copy(caminho, alvo)
                k += 1
        entrada = os.path.join(seq, "q%05d.png")
        if shutil.which("ffmpeg"):
            filtro = ("split[a][b];[a]palettegen=max_colors=200:stats_mode=full[p];"
                      "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(self.fps),
                            "-i", entrada, "-filter_complex", filtro, "-loop", "0", destino],
                           check=True)
            if self.mp4:
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(self.fps),
                                "-i", entrada, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                                "-crf", "20", os.path.join(self.pasta, f"{self.nome}.mp4")],
                               check=True)
        else:
            from PIL import Image
            imgs = [Image.open(c).convert("RGB").quantize(colors=200, method=Image.Quantize.MEDIANCUT)
                    for c, _ in self.quadros]
            duracoes = [int(1000 * rep / self.fps) for _, rep in self.quadros]
            imgs[0].save(destino, save_all=True, append_images=imgs[1:], duration=duracoes,
                         loop=0, optimize=True)
        poster = self.poster or self.quadros[-1][0]
        shutil.copy(poster, os.path.join(self.pasta, "png", f"{self.nome}.png"))
        shutil.rmtree(self.tmp, ignore_errors=True)
        total = sum(r for _, r in self.quadros) / self.fps
        tam = os.path.getsize(destino) / 1e6
        print(f"  {destino}  ({total:.1f} s, {tam:.1f} MB)")


# ============================================================================
# 1. Da imagem ao vetor (flatten)
# ============================================================================
PASTA_SCRIPT = os.path.dirname(os.path.abspath(__file__))
IMAGEM = os.path.join(PASTA_SCRIPT, "amostra_cifar10.png")   # CIFAR-10, teste nº 44 (avião)


def gif_flatten(rec):
    from PIL import Image
    titulo = "Flatten: tensor 3 × 32 × 32 → vetor de 3.072"
    img = np.array(Image.open(IMAGEM).convert("RGB").resize((32, 32), Image.NEAREST))
    LIN, COL = 21, 14                     # pixel em destaque (na asa amarela)
    nomes_c = ["canal R (c = 0)", "canal G (c = 1)", "canal B (c = 2)"]
    cores_c = ["#C0392B", "#1E8449", "#1F618D"]

    def tingida(c, a=1.0):
        t = np.zeros(img.shape)
        t[..., c] = img[..., c] / 255
        return (1 - a) * img / 255 + a * t

    # vetor na ordem do PyTorch (C, H, W): 1.024 do R, depois G, depois B
    cor_vetor = np.zeros((3072, 3))
    for c in range(3):
        cor_vetor[c * 1024:(c + 1) * 1024, c] = img[..., c].ravel() / 255
    perm = np.random.default_rng(0).permutation(3072)
    valores = np.concatenate([img[..., c].ravel() for c in range(3)])
    embaralhada = np.stack([valores[perm][c * 1024:(c + 1) * 1024].reshape(32, 32)
                            for c in range(3)], axis=-1).astype(np.uint8)

    ORIG = (0.5, 3.4, 4.2)                                # x0, y0, lado
    CANAIS = [(5.6 + k * 3.35, 4.3, 3.0) for k in range(3)]
    FITA = (0.5, 1.95, 15.0, 0.5)                         # x0, y0, largura, altura
    el = FITA[2] / 3072                                   # largura de um número na fita

    def x_fita(i):
        return FITA[0] + i * el

    def ext_quadrado(q):
        x0, y0, s = q
        return (x0, x0 + s, y0, y0 + s)

    def caixa_pixel(ax, q, lin, col, cor, lw=2.5):
        x0, y0, s = q
        p = s / 32
        ax.add_patch(Rectangle((x0 + col * p, y0 + s - (lin + 1) * p), p, p, fc="none", ec=cor,
                               lw=lw, zorder=10))

    def borda(ax, q, cor=CINZA):
        x0, y0, s = q
        ax.add_patch(Rectangle((x0, y0), s, s, fc="none", ec=cor, lw=1.2, zorder=9))

    def fita(ax, cores, ate=3072):
        ax.add_patch(Rectangle((FITA[0], FITA[1]), FITA[2], FITA[3], fc="#F2F3F4", ec=CINZA, lw=1))
        if ate > 0:
            ax.imshow(cores[None, :ate], extent=(FITA[0], x_fita(ate), FITA[1], FITA[1] + FITA[3]),
                      aspect="auto", interpolation="antialiased", zorder=2)

    def chaves(ax):
        for c in range(3):
            a, b = x_fita(c * 1024) + 0.05, x_fita((c + 1) * 1024) - 0.05
            y = FITA[1] - 0.12
            ax.plot([a, a, b, b], [y + 0.07, y, y, y + 0.07], color=cores_c[c], lw=1.8)
            ax.text((a + b) / 2, y - 0.08, f"índices {c * 1024:,}–{(c + 1) * 1024 - 1:,} (canal {'RGB'[c]})".replace(",", "."), ha="center",
                    va="top", fontsize=11.5, color=cores_c[c], weight="bold")

    def base(ax, texto_fita=True):
        ax.imshow(img, extent=ext_quadrado(ORIG), interpolation="nearest", zorder=3)
        borda(ax, ORIG)
        ax.text(ORIG[0], ORIG[1] + ORIG[2] + 0.15, "Amostra da CIFAR-10 (classe: avião)",
                fontsize=13, weight="bold", color=TEXTO)
        ax.text(ORIG[0], ORIG[1] - 0.12, "tensor 3 × 32 × 32 (C × H × W)", fontsize=11.5, color=CINZA_ESC, va="top")
        if texto_fita:
            ax.text(FITA[0], FITA[1] + FITA[3] + 0.12, "vetor de entrada x ∈ ℝ³⁰⁷² (ordem C, H, W)",
                    fontsize=12, color=TEXTO, weight="bold")

    def quadro(texto, split=None, linhas=None, destaque=False, zoom=False, arcos=False,
               mistura=0.0, cod=False, mostra_fita=True):
        fig = rec.novo()
        ax = tela(fig)
        cabecalho(fig, titulo)
        base(ax, texto_fita=mostra_fita and (linhas is not None or mistura > 0))
        # canais: separando (split 0..1) ou já separados
        if split is not None and mistura == 0:
            a = suave(split)
            for c, q in enumerate(CANAIS):
                x0 = ORIG[0] + a * (q[0] - ORIG[0])
                y0 = ORIG[1] + a * (q[1] - ORIG[1])
                s = ORIG[2] + a * (q[2] - ORIG[2])
                if linhas is None:
                    ax.imshow(tingida(c, a), extent=(x0, x0 + s, y0, y0 + s), interpolation="nearest",
                              zorder=4 + c)
                if a > 0.95:
                    borda(ax, q, cores_c[c])
                    ax.text(q[0], q[1] + q[2] + 0.12, nomes_c[c], fontsize=13, weight="bold",
                            color=cores_c[c])
        # linhas voando para a fita
        if linhas is not None:
            p_lin = CANAIS[0][2] / 32
            for c, q in enumerate(CANAIS):
                for r in range(32):
                    prog = suave((linhas - 1.6 * r) / 9)
                    src = (q[0], q[0] + q[2], q[1] + q[2] - (r + 1) * p_lin, q[1] + q[2] - r * p_lin)
                    k = c * 32 + r
                    dst = (x_fita(k * 32), x_fita((k + 1) * 32), FITA[1], FITA[1] + FITA[3])
                    xa = src[0] + prog * (dst[0] - src[0])
                    xb = src[1] + prog * (dst[1] - src[1])
                    yc = (src[2] + src[3]) / 2 + prog * ((dst[2] + dst[3]) / 2 - (src[2] + src[3]) / 2)
                    hh = (src[3] - src[2]) + prog ** 4 * ((dst[3] - dst[2]) - (src[3] - src[2]))
                    e = [xa, xb, yc - hh / 2, yc + hh / 2]
                    faixa = tingida(c)[r:r + 1]
                    ax.imshow(faixa, extent=e, aspect="auto", interpolation="nearest",
                              zorder=6 if 0 < prog < 1 else 4)
            ax.add_patch(Rectangle((FITA[0], FITA[1]), FITA[2], FITA[3], fc="#F2F3F4", ec=CINZA,
                                   lw=1, zorder=1))
        elif mistura > 0 or zoom or arcos:
            cores = cor_vetor if mistura == 0 else cor_vetor[perm]
            fita(ax, cores)
        if destaque:
            caixa_pixel(ax, ORIG, LIN, COL, TEXTO)
            for c, q in enumerate(CANAIS):
                caixa_pixel(ax, q, LIN, COL, TEXTO, lw=2)
                ax.text(q[0] + q[2] / 2, q[1] - 0.15, f"x[{c}, {LIN}, {COL}] = {img[LIN, COL, c]}",
                        ha="center", va="top", fontsize=12, color=cores_c[c], weight="bold")
        if linhas is not None and linhas > 1.6 * 31 + 9:
            chaves(ax)
        if zoom or arcos:
            chaves(ax)
            caixa_pixel(ax, ORIG, LIN, COL, TEXTO)
            caixa_pixel(ax, ORIG, LIN + 1, COL, LARANJA)
        if zoom:
            i0 = LIN * 32                       # linhas LIN e LIN+1 do canal vermelho
            zx0, zx1, zy0, zy1 = 6.6, 15.5, 4.7, 5.3
            pz = (zx1 - zx0) / 64
            ax.imshow(tingida(0)[LIN:LIN + 2].reshape(1, 64, 3), extent=(zx0, zx1, zy0, zy1),
                      aspect="auto", interpolation="nearest", zorder=4)
            ax.add_patch(Rectangle((zx0, zy0), zx1 - zx0, zy1 - zy0, fc="none", ec=CINZA_ESC, lw=1))
            for j in range(1, 64):
                ax.plot([zx0 + j * pz] * 2, [zy0, zy1], color="white", lw=0.6, alpha=0.6, zorder=5)
            ax.plot([zx0 + 32 * pz] * 2, [zy0 - 0.15, zy1 + 0.15], color=TEXTO, lw=2, zorder=6)
            ax.text(zx0, zy0 - 0.12, f"canal R, linha h = {LIN}", fontsize=12, color=TEXTO,
                    va="top")
            ax.text(zx0 + 32 * pz + 0.1, zy0 - 0.12, f"h = {LIN + 1}", fontsize=12, color=TEXTO,
                    va="top")
            ax.text(zx1, zy0 - 0.12, f"zoom: índices {LIN * 32}–{LIN * 32 + 63}", fontsize=11, color=CINZA_ESC,
                    va="top", ha="right")
            # ligação do zoom com a fita
            a, b = x_fita(i0), x_fita(i0 + 64)
            ax.add_patch(Rectangle((a, FITA[1] - 0.04), b - a, FITA[3] + 0.08, fc="none",
                                   ec=TEXTO, lw=1.5, zorder=8))
            ax.plot([b, zx0], [FITA[1] + FITA[3] + 0.04, zy0], color=CINZA_ESC, lw=1, ls=":", zorder=1)
            ax.plot([b, zx1], [FITA[1] + FITA[3] + 0.04, zy0], color=CINZA_ESC, lw=1, ls=":", zorder=1)
            xa = zx0 + (COL + 0.5) * pz
            xb = zx0 + (32 + COL + 0.5) * pz
            ax.add_patch(Rectangle((xa - pz / 2, zy0), pz, zy1 - zy0, fc="none", ec=TEXTO, lw=2.5,
                                   zorder=7))
            ax.add_patch(Rectangle((xb - pz / 2, zy0), pz, zy1 - zy0, fc="none", ec=LARANJA, lw=2.5,
                                   zorder=7))
            ax.add_patch(FancyArrowPatch((xa, zy1 + 0.05), (xb, zy1 + 0.05),
                                         connectionstyle="arc3,rad=-0.35", arrowstyle="<|-|>",
                                         mutation_scale=14, color=LARANJA, lw=2, zorder=8))
            ax.text((xa + xb) / 2, zy1 + 1.05, "Δi = 32 (= W)", ha="center",
                    fontsize=13, weight="bold", color=LARANJA)
            ax.text(ORIG[0] + ORIG[2] + 0.12, ORIG[1] + ORIG[2] - (LIN + 1.5) * ORIG[2] / 32,
                    "← (h, w) e\n    (h+1, w)", fontsize=11.5, color=LARANJA, weight="bold",
                    va="center", linespacing=1.2)
        if arcos:
            idx = [c * 1024 + LIN * 32 + COL for c in range(3)]
            yt = FITA[1] + FITA[3]
            for c, i in enumerate(idx):
                ax.plot([x_fita(i)] * 2, [FITA[1] - 0.05, yt + 0.05], color=TEXTO, lw=2.2, zorder=8)
                ax.plot(x_fita(i), yt + 0.12, marker="v", ms=9, color=cores_c[c], zorder=9)
            for c in range(2):
                xa, xb = x_fita(idx[c]), x_fita(idx[c + 1])
                ax.add_patch(FancyArrowPatch((xa, yt + 0.2), (xb, yt + 0.2),
                                             connectionstyle="arc3,rad=-0.18", arrowstyle="<|-|>",
                                             mutation_scale=14, color=TEXTO, lw=1.8, zorder=8))
                ax.text((xa + xb) / 2, yt + 1.0, "Δi = 1.024 (= H × W)", ha="center", fontsize=12.5,
                        weight="bold", color=TEXTO)
            ax.text(8.0, 4.9, "índice no vetor:\ni = c·1024 + h·32 + w",
                    fontsize=13, color=TEXTO, ha="left", va="center", linespacing=1.3)
        if mistura > 0:
            a = suave(mistura)
            q = (10.3, 3.4, 4.2)
            ax.imshow(embaralhada, extent=ext_quadrado(q), interpolation="nearest", alpha=a, zorder=3)
            borda(ax, q)
            ax.text(q[0], q[1] + q[2] + 0.15, "Permutação fixa dos 3.072 índices", fontsize=13,
                    weight="bold", color=TEXTO, alpha=a)
            ax.text(7.65, 5.5, "=", fontsize=44, ha="center", va="center", color=VERMELHO, alpha=a)
            ax.text(7.65, 4.65, "para uma MLP:\nproblema equivalente", fontsize=12.5, ha="center",
                    va="top", color=VERMELHO, weight="bold", alpha=a, linespacing=1.2)
        legenda(fig, texto)
        if cod:
            codigo(fig, "nn.Flatten()   # (N, 3, 32, 32) → (N, 3072)", y=0.31)

    c0 = ('Amostra da CIFAR-10: tensor com 3 canais × 32 × 32 pixels e valores inteiros de 0 a '
          '255 (normalizados antes do treino).')
    c1 = ("Cada canal (R, G, B) é uma matriz 32 × 32. O pixel (h, w) = "
          f"({LIN}, {COL}) é o vetor ({img[LIN, COL, 0]}, {img[LIN, COL, 1]}, {img[LIN, COL, 2]}), "
          "um amarelo.")
    c2 = ('nn.Flatten() concatena as linhas de cada canal na ordem C, H, W: o tensor 3 × 32 × 32 '
          'vira um vetor x ∈ ℝ³⁰⁷², a entrada da MLP.')
    c3 = ('Índice no vetor: i = c·1024 + h·32 + w. Pixels vizinhos na vertical, (h, w) e (h+1, w), '
          'ficam a 32 posições de distância.')
    c4 = ('Os 3 canais do mesmo pixel ficam a 1.024 posições entre si. A topologia 2D (quem é '
          'vizinho de quem) não está codificada na entrada da MLP.')
    c5 = ('A MLP não tem viés indutivo espacial: aplicando a mesma permutação fixa aos índices de '
          'todas as amostras, o problema de aprendizado é equivalente.')
    c6 = ('Falta à MLP o viés de localidade. A convolução explora a correlação entre pixels vizinhos '
          'e compartilha os mesmos pesos em todas as posições.')

    quadro(c0)
    rec.gravar(3)
    for k in range(25):
        quadro(c1, split=k / 24)
        rec.gravar()
    quadro(c1, split=1)
    rec.gravar(1.0)
    quadro(c1, split=1, destaque=True)
    rec.gravar(3.5)
    total = int(1.6 * 31 + 10)
    for f in range(0, total + 1):
        quadro(c2, split=1, linhas=f)
        rec.gravar()
    quadro(c2, split=1, linhas=total + 1)
    rec.gravar(2.5)
    quadro(c3, zoom=True)
    rec.gravar(4.5)
    quadro(c4, arcos=True)
    rec.gravar(4.5, poster=True)
    for k in range(1, 21):
        quadro(c5, mistura=k / 20)
        rec.gravar()
    quadro(c5, mistura=1)
    rec.gravar(4)
    quadro(c6, mistura=1, cod=True)
    rec.gravar(4.5)


# ============================================================================
# 2. Maldição da dimensionalidade
# ============================================================================
def gif_maldicao(rec):
    titulo = "Maldição da dimensionalidade"
    rng = np.random.default_rng(4)
    N, DIV = 100, 10
    P = rng.random((N, 3))

    def celulas(d):
        idx = np.minimum((P[:, :d] * DIV).astype(int), DIV - 1)
        return idx, len({tuple(r) for r in idx})

    rects = [(0.045, 0.30, 0.27, 0.44), (0.37, 0.30, 0.27, 0.44), (0.675, 0.27, 0.31, 0.50)]

    def info(fig, j, linha1, linha2):
        x = rects[j][0] + rects[j][2] / 2
        fig.text(x, 0.235, linha1, ha="center", fontsize=13.5, weight="bold", color=TEXTO)
        fig.text(x, 0.19, linha2, ha="center", fontsize=12.5, color=VERMELHO, weight="bold")

    def painel_1d(fig):
        ax = fig.add_axes(rects[0])
        idx, _ = celulas(1)
        cont = np.bincount(idx[:, 0], minlength=DIV)
        for i in range(DIV):
            ax.add_patch(Rectangle((i / DIV, -0.12), 1 / DIV, 0.24,
                                   fc=VERMELHO_CLARO if cont[i] else "white", ec=CINZA_ESC, lw=1))
        jit = np.random.default_rng(1).uniform(-0.09, 0.09, N)
        ax.plot(P[:, 0], jit, "o", ms=5, color=VERMELHO, mec="white", mew=0.6)
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.32, 0.32)
        ax.axis("off")
        fig.text(rects[0][0], rects[0][1] + rects[0][3] + 0.01, "d = 1", fontsize=15,
                 weight="bold", color=TEXTO)
        info(fig, 0, "10 células", f"~{N // DIV} amostras por célula")

    def painel_2d(fig, prog):
        ax = fig.add_axes(rects[1])
        a = suave(prog)
        y = 0.5 + a * (P[:, 1] - 0.5)
        if prog >= 1:
            idx, occ = celulas(2)
            for (i, j) in {tuple(r) for r in idx}:
                ax.add_patch(Rectangle((i / DIV, j / DIV), 1 / DIV, 1 / DIV, fc=VERMELHO_CLARO,
                                       ec="none"))
        for k in range(DIV + 1):
            ax.plot([k / DIV] * 2, [0, 1], color=CINZA, lw=0.8)
            ax.plot([0, 1], [k / DIV] * 2, color=CINZA, lw=0.8)
        ax.plot(P[:, 0], y, "o", ms=5, color=VERMELHO, mec="white", mew=0.6)
        ax.set_xlim(-0.01, 1.01)
        ax.set_ylim(-0.01, 1.01)
        ax.set_aspect("equal")
        ax.axis("off")
        fig.text(rects[1][0], rects[1][1] + rects[1][3] + 0.01, "d = 2", fontsize=15,
                 weight="bold", color=TEXTO)
        if prog >= 1:
            _, occ = celulas(2)
            info(fig, 1, "10² = 100 células", f"{100 - occ}% vazias")

    def painel_3d(fig, prog, azim):
        ax = fig.add_axes(rects[2], projection="3d")
        a = suave(prog)
        z = a * P[:, 2]
        for eixo in (ax.xaxis, ax.yaxis, ax.zaxis):
            eixo.set_pane_color((1, 1, 1, 0))
            eixo.line.set_color((1, 1, 1, 0))
        ax.grid(False)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_zticks([])
        for k in range(DIV + 1):
            ax.plot([k / DIV] * 2, [0, 1], [0, 0], color=CINZA, lw=0.6)
            ax.plot([0, 1], [k / DIV] * 2, [0, 0], color=CINZA, lw=0.6)
        if prog > 0:
            for k in range(DIV + 1):
                ax.plot([0, 0], [k / DIV] * 2, [0, a], color=CINZA, lw=0.5, alpha=0.7)
                ax.plot([0, 0], [0, 1], [k / DIV * a] * 2, color=CINZA, lw=0.5, alpha=0.7)
                ax.plot([k / DIV] * 2, [1, 1], [0, a], color=CINZA, lw=0.5, alpha=0.7)
                ax.plot([0, 1], [1, 1], [k / DIV * a] * 2, color=CINZA, lw=0.5, alpha=0.7)
        ax.scatter(P[:, 0], P[:, 1], z, s=22, c=VERMELHO, depthshade=False, edgecolors="white",
                   linewidths=0.5)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_zlim(0, 1)
        ax.set_box_aspect((1, 1, 1), zoom=1.05)
        ax.view_init(elev=22, azim=azim)
        fig.text(rects[2][0] + 0.02, rects[1][1] + rects[1][3] + 0.01, "d = 3",
                 fontsize=15, weight="bold", color=TEXTO)
        if prog >= 1:
            _, occ = celulas(3)
            info(fig, 2, "10³ = 1.000 células", f"{round(100 * (1000 - occ) / 1000)}% vazias")

    def cena_paineis(texto, p2=None, p3=None, azim=-60):
        fig = rec.novo()
        cabecalho(fig, titulo)
        fig.text(0.045, 0.835, f"N = {N} amostras uniformes em [0, 1]ᵈ, cada eixo discretizado em 10 intervalos",
                 fontsize=13, color=CINZA_ESC)
        painel_1d(fig)
        if p2 is not None:
            painel_2d(fig, p2)
        if p3 is not None:
            painel_3d(fig, p3, azim)
        legenda(fig, texto)

    tabela = [("1", "10"), ("2", "100"), ("3", "1.000"), ("10", "10.000.000.000 (10 bilhões)"),
              ("100", "10¹⁰⁰ (> ~10⁸⁰ átomos do universo)"),
              ("3.072  (CIFAR-10 vetorizada)", "10³⁰⁷²")]

    def cena_tabela(n, texto, destaque=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = tela(fig)
        x1, x2 = 0.9, 6.6
        ax.text(x1, 7.55, "dimensão d", fontsize=14, weight="bold", color=CINZA_ESC)
        ax.text(x2, 7.55, "células da grade (10 intervalos por eixo): 10ᵈ", fontsize=14,
                weight="bold", color=CINZA_ESC)
        ax.plot([x1, 15.2], [7.35, 7.35], color=CINZA, lw=1.5)
        for k, (d, c) in enumerate(tabela[:n]):
            y = 6.85 - k * 0.68
            ultimo = k == len(tabela) - 1
            cor = VERMELHO if ultimo else TEXTO
            if ultimo and destaque:
                ax.add_patch(FancyBboxPatch((x1 - 0.2, y - 0.3), 14.5, 0.6,
                                            boxstyle="round,pad=0,rounding_size=0.1",
                                            fc=VERMELHO_CLARO, ec="none"))
            ax.text(x1, y, d, fontsize=17, va="center", color=cor, weight="bold" if ultimo else "normal")
            ax.text(x2, y, c, fontsize=17, va="center", color=cor, weight="bold")
        if destaque:
            ax.text(x2, 2.45, "amostras de treino na CIFAR-10:  N = 50.000", fontsize=17, va="center",
                    color=AZUL, weight="bold")
        legenda(fig, texto)

    vazias2 = 100 - celulas(2)[1]
    vazias3 = round(100 * (1000 - celulas(3)[1]) / 1000)
    k0 = ("d = 1: com 10 intervalos, ~10 amostras por célula. A densidade de dados basta para "
          "estimar o comportamento da função em cada região.")
    k1 = ("d = 2: 10² = 100 células para as mesmas 100 amostras. A densidade cai para ~1 amostra "
          f"por célula e {vazias2}% das células ficam vazias.")
    k2 = (f"d = 3: 10³ = 1.000 células, {vazias3}% vazias. Um ponto de teste raramente tem um "
          "vizinho de treino próximo: métodos locais (ex.: k-NN) degradam.")
    k3 = ('O volume cresce exponencialmente (10ᵈ células) com N fixo: a densidade amostral cai como '
          'N / 10ᵈ. Essa é a maldição da dimensionalidade.')
    k4 = ('A CIFAR-10 vetorizada tem d = 3.072 e N = 50.000. Generalizar exige vieses indutivos '
          '(estrutura dos dados) e representações de menor dimensão.')

    cena_paineis(k0)
    rec.gravar(4)
    for k in range(21):
        cena_paineis(k1, p2=k / 20)
        rec.gravar()
    cena_paineis(k1, p2=1)
    rec.gravar(3.5)
    for k in range(26):
        cena_paineis(k2, p2=1, p3=k / 25)
        rec.gravar()
    for k in range(40):
        cena_paineis(k2, p2=1, p3=1, azim=-60 + k * 0.6)
        rec.gravar()
    cena_paineis(k2, p2=1, p3=1, azim=-36)
    rec.gravar(2.5, poster=True)
    for n in range(1, len(tabela) + 1):
        cena_tabela(n, k3)
        rec.gravar(1.0 if n < len(tabela) else 2.5)
    cena_tabela(len(tabela), k4, destaque=True)
    rec.gravar(5)


# ============================================================================
# 3-5. Otimizadores na mesma superfície de perda (um vale comprido)
# ============================================================================
A_VALE, B_VALE = 0.25, 5.0          # curvatura: suave no peso 1, íngreme no peso 2
INICIO = (-4.8, 0.9)
XLIM, YLIM = (-5.6, 2.2), (-1.75, 1.75)
PASSOS = 45


def perda_vale(w1, w2):
    return 0.5 * (A_VALE * w1 ** 2 + B_VALE * w2 ** 2)


def otimizar(metodo, lr, beta=0.9, passos=PASSOS, ruido=0.15, semente=3):
    """Simula o otimizador com gradiente de mini-lote (gradiente verdadeiro + ruído)."""
    rng = np.random.default_rng(semente)
    w = np.array(INICIO, float)
    v, m, s = np.zeros(2), np.zeros(2), np.zeros(2)
    hist = {"w": [w.copy()], "g": [], "g_real": [], "v": [np.zeros(2)]}
    for t in range(1, passos + 1):
        g_real = np.array([A_VALE * w[0], B_VALE * w[1]])
        g = g_real + ruido * rng.normal(size=2) * np.array([1.0, 3.0])
        if metodo == "sgd":
            passo = lr * g
        elif metodo == "momentum":
            v = beta * v + g
            passo = lr * v
        elif metodo == "adam":
            m = 0.9 * m + 0.1 * g
            s = 0.999 * s + 0.001 * g * g
            passo = lr * (m / (1 - 0.9 ** t)) / (np.sqrt(s / (1 - 0.999 ** t)) + 1e-8)
            v = m
        w = w - passo
        hist["w"].append(w.copy())
        hist["g"].append(g)
        hist["g_real"].append(g_real)
        hist["v"].append(v.copy())
    hist = {k: np.array(val) for k, val in hist.items()}
    hist["perda"] = perda_vale(hist["w"][:, 0], hist["w"][:, 1])
    return hist


_MAPA_TERRENO = LinearSegmentedColormap.from_list("terreno", ["#FFFFFF", "#EEF1F2", "#A9B4B8"])
_GRADE = None


def superficie(fig, rect=(0.05, 0.215, 0.6, 0.62)):
    global _GRADE
    if _GRADE is None:
        X, Y = np.meshgrid(np.linspace(*XLIM, 300), np.linspace(*YLIM, 200))
        _GRADE = (X, Y, perda_vale(X, Y))
    X, Y, Z = _GRADE
    ax = fig.add_axes(rect)
    niveis = [0, 0.05, 0.2, 0.45, 0.8, 1.25, 1.8, 2.5, 3.3, 4.2, 5.2, 6.4, 7.8, 9.4, 12]
    ax.contourf(X, Y, Z, levels=niveis, cmap=_MAPA_TERRENO, extend="max")
    ax.contour(X, Y, Z, levels=niveis[1:], colors=CINZA_ESC, linewidths=0.6, alpha=0.45)
    ax.plot(0, 0, marker="*", ms=22, color=VERDE, mec="white", mew=1.5, zorder=6)
    ax.text(0.2, -0.45, "θ*", color=VERDE, fontsize=13, weight="bold", zorder=6)
    ax.set_xlim(*XLIM)
    ax.set_ylim(*YLIM)
    ax.set_xticks([])
    ax.set_yticks([])
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(True)
    for e in ax.spines.values():
        e.set_color(CINZA)
    ax.set_xlabel("θ₁", labelpad=4)
    ax.set_ylabel("θ₂", labelpad=4)
    return ax


def posicao(hist, f):
    """Posição interpolada no passo fracionário f."""
    i = int(np.floor(f))
    if i >= len(hist["w"]) - 1:
        return hist["w"][-1]
    a = f - i
    return (1 - a) * hist["w"][i] + a * hist["w"][i + 1]


def bola(ax, hist, f, cor, rotulo=None, rastro=True, tam=15):
    p = posicao(hist, f)
    i = int(np.floor(f))
    if rastro:
        pts = np.vstack([hist["w"][: i + 1], p])
        ax.plot(pts[:, 0], pts[:, 1], "-", color=cor, lw=1.8, alpha=0.75, zorder=4)
        ax.plot(hist["w"][: i + 1, 0], hist["w"][: i + 1, 1], "o", color=cor, ms=3.5,
                alpha=0.75, zorder=4)
    ax.plot(*p, "o", ms=tam, color=cor, mec="white", mew=2, zorder=7)
    if rotulo:
        ax.text(p[0], p[1] + 0.38, rotulo, color=cor, fontsize=12, weight="bold",
                ha="center", zorder=8)
    return p


def seta(ax, origem, vetor, cor, comp=0.9, estilo="-", lw=2.6, z=8):
    n = np.linalg.norm(vetor)
    if n < 1e-9:
        return
    d = vetor / n * comp
    ax.add_patch(FancyArrowPatch(tuple(origem), tuple(origem + d), arrowstyle="-|>",
                                 mutation_scale=18, color=cor, lw=lw, linestyle=estilo, zorder=z))


def painel_perda(fig, series, f, rect=(0.72, 0.30, 0.25, 0.42)):
    """series: lista de (hist, cor, rótulo)."""
    ax = fig.add_axes(rect)
    ymax = max(h["perda"][0] for h, _, _ in series) * 1.05
    for h, cor, rot in series:
        n = int(np.floor(f)) + 1
        ax.plot(np.arange(n), h["perda"][:n], color=cor, lw=2.4, label=rot)
        ax.plot(n - 1, h["perda"][n - 1], "o", color=cor, ms=6)
    ax.set_xlim(0, PASSOS)
    ax.set_ylim(0, ymax)
    ax.set_xlabel("iteração")
    ax.set_title("perda L(θ)", loc="left", fontsize=14)
    ax.set_yticks([0, 2, 4, 6])
    if len(series) > 1:
        ax.legend(loc="upper right", handlelength=1.2)
    return ax


def gif_sgd(rec):
    h = otimizar("sgd", lr=0.05)
    titulo = "SGD: gradiente descendente estocástico"

    def quadro(f, texto, mostrar_setas=True, cod=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = superficie(fig)
        p = bola(ax, h, f, VERMELHO)
        i = int(np.floor(f))
        if mostrar_setas and i < PASSOS:
            seta(ax, p, -h["g_real"][i], CINZA_ESC, estilo="--", lw=2)
            seta(ax, p, -h["g"][i], VERMELHO)
        painel_perda(fig, [(h, VERMELHO, "SGD")], f)
        if mostrar_setas:
            fig.text(0.705, 0.835, "→ −∇L estimado no mini-batch", color=VERMELHO, fontsize=12.5,
                     weight="bold")
            fig.text(0.705, 0.79, "⇢ −∇L com o conjunto completo", color=CINZA_ESC, fontsize=12.5)
        legenda(fig, texto)
        if cod:
            codigo(fig, "SGD(params, lr=0.01)")

    t0 = ('Superfície de perda L(θ) sobre dois parâmetros, θ₁ e θ₂. O objetivo da otimização é '
          'chegar ao mínimo θ*.')
    t1 = ('SGD: a cada iteração estima o gradiente em um mini-batch (B = 128) e atualiza '
          'θ ← θ − η ∇L(θ), onde η é a taxa de aprendizado.')
    t2 = ('O gradiente do mini-batch é um estimador ruidoso (e não viesado) do gradiente completo: '
          'a trajetória oscila em torno da direção de máxima descida.')
    t3 = ('Superfície mal condicionada: no eixo de baixa curvatura o gradiente é pequeno, então os '
          'passos são curtos e a convergência é lenta.')
    t4 = ('Após 45 iterações o SGD ainda está longe de θ*. Momentum e Adam aceleram a '
          'convergência nesse tipo de superfície.')

    quadro(0, t0, mostrar_setas=False)
    rec.gravar(2.5)
    for i in range(PASSOS):
        if i < 4:
            quadro(i, t1)
            rec.gravar(0.7)
            for k in range(1, 6):
                quadro(i + k / 6, t1)
                rec.gravar()
        else:
            texto = t2 if i < 16 else t3
            for k in range(3):
                quadro(i + k / 3, texto)
                rec.gravar()
    quadro(PASSOS, t4, mostrar_setas=False, cod=True)
    rec.gravar(4, poster=True)


def gif_momentum(rec):
    hs = otimizar("sgd", lr=0.05)
    hm = otimizar("momentum", lr=0.05, beta=0.9)
    titulo = "Momentum (método heavy ball)"

    def quadro(f, texto, cod=False, rotulos=True):
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = superficie(fig)
        bola(ax, hs, f, CINZA_ESC, "SGD" if rotulos else None, tam=13)
        p = bola(ax, hm, f, VERMELHO, None)
        i = min(int(np.floor(f)), PASSOS)
        vel = -hm["v"][i] * 0.05 * 2.5          # deslocamento por passo, ampliado
        nv = np.linalg.norm(vel)
        if nv > 1.2:
            vel = vel / nv * 1.2
        if nv > 0.05:
            ax.add_patch(FancyArrowPatch(tuple(p), tuple(p + vel), arrowstyle="-|>",
                                         mutation_scale=18, color=LARANJA, lw=3, zorder=8))
            if rotulos and i < 14:
                ax.text(*(p + vel + np.array([0.05, 0.25])), "−v (velocidade)", color=LARANJA,
                        fontsize=12, weight="bold", zorder=9)
        painel_perda(fig, [(hs, CINZA_ESC, "SGD"), (hm, VERMELHO, "momentum")], f)
        legenda(fig, texto)
        if cod:
            codigo(fig, "SGD(params, lr=0.01, momentum=0.9)")

    t0 = ('Mesmo ponto inicial e mesma η. Cinza: SGD. Vermelho: SGD com momentum (β = 0,9).')
    t1 = ('Momentum mantém uma média exponencial dos gradientes: v ← β v + ∇L(θ) e θ ← θ − η v.')
    t2 = ('Componentes do gradiente com sinal consistente se acumulam (passo efetivo ≈ η / (1 − β)); '
          'componentes que alternam de sinal se cancelam.')
    t3 = ('A dinâmica tem inércia: a trajetória pode ultrapassar o mínimo (overshoot) e oscilar, '
          'mas converge em menos iterações.')
    t4 = ('Mesmas 45 iterações: o SGD ainda está no meio do vale e o momentum já está perto de θ*. '
          'Valor usual: β = 0,9.')
    quadro(0, t0)
    rec.gravar(2.5)
    for i in range(PASSOS):
        texto = t1 if i < 10 else (t2 if i < 22 else t3)
        for k in range(3):
            quadro(i + k / 3, texto)
            rec.gravar()
    quadro(PASSOS, t4, cod=True)
    rec.gravar(4, poster=True)


def gif_adam(rec):
    hs = otimizar("sgd", lr=0.05)
    hm = otimizar("momentum", lr=0.05, beta=0.9)
    ha = otimizar("adam", lr=0.15)
    titulo = "Adam: passo adaptativo por parâmetro"

    def tamanho_passo(h, f):
        i = int(np.clip(np.floor(f), 1, PASSOS))
        ini = max(0, i - 3)
        d = np.abs(np.diff(h["w"][ini: i + 1], axis=0))
        return d.mean(axis=0)

    def quadro(f, texto, cod=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = superficie(fig)
        bola(ax, hs, f, CINZA_ESC, "SGD", tam=12)
        bola(ax, hm, f, AZUL, None, tam=12)
        bola(ax, ha, f, VERMELHO, None)
        fig.text(0.07, 0.80, "● SGD", color=CINZA_ESC, fontsize=12, weight="bold")
        fig.text(0.15, 0.80, "● momentum", color=AZUL, fontsize=12, weight="bold")
        fig.text(0.29, 0.80, "● Adam", color=VERMELHO, fontsize=12, weight="bold")
        # barras: tamanho do passo em cada peso
        axb = fig.add_axes((0.72, 0.30, 0.25, 0.47))
        larg = 0.36
        for j, (h, cor, rot) in enumerate([(hs, CINZA_ESC, "SGD"), (ha, VERMELHO, "Adam")]):
            tp = tamanho_passo(h, f) if f >= 1 else np.zeros(2)
            axb.bar(np.arange(2) + (j - 0.5) * larg, tp, width=larg * 0.9, color=cor, label=rot)
        axb.legend(loc="upper right", handlelength=1.0)
        axb.set_xticks([0, 1])
        axb.set_xticklabels(["θ₁\ncurvatura baixa", "θ₂\ncurvatura alta"], fontsize=12)
        axb.set_ylim(0, 0.32)
        axb.set_yticks([])
        axb.set_title("|Δθ| por iteração", loc="left", fontsize=14)
        legenda(fig, texto)
        if cod:
            codigo(fig, "Adam(params, lr=0.001)")

    t0 = ('Curvaturas muito diferentes em θ₁ e θ₂ (mal condicionamento): com uma única η, um '
          'parâmetro avança demais e o outro de menos.')
    t1 = ('Adam: m ← β₁m + (1−β₁)g (1º momento), s ← β₂s + (1−β₂)g² (2º momento) e '
          'θ ← θ − η m / (√s + ε), com correção de viés.')
    t2 = ('Dividir por √s normaliza a escala do gradiente de cada parâmetro: o passo |Δθ| fica '
          'parecido nos dois eixos, independentemente da curvatura.')
    t3 = ('Adam = momentum (1º momento) + passo adaptativo por parâmetro (2º momento). Valores '
          'padrão: η = 10⁻³, β₁ = 0,9, β₂ = 0,999.')
    quadro(0, t0)
    rec.gravar(3)
    for i in range(PASSOS):
        texto = t0 if i < 6 else (t1 if i < 20 else t2)
        for k in range(3):
            quadro(i + k / 3, texto)
            rec.gravar()
    quadro(PASSOS, t3, cod=True)
    rec.gravar(4, poster=True)


# ============================================================================
# 6. Vanishing gradient
# ============================================================================
def gif_vanishing(rec):
    titulo = "Vanishing gradient"
    xs = [2.6 + 1.32 * k for k in range(10)]         # entrada, camadas 1..8, perda
    linhas = {"sig": 5.45, "relu": 2.6}
    fator = {"sig": 0.25, "relu": 1.0}
    cor = {"sig": VERMELHO, "relu": VERDE}
    nome = {"sig": "Sigmoid", "relu": "ReLU"}
    sub = {"sig": "σ′(z) ≤ 0,25\npor camada", "relu": "ReLU′(z) = 1\n(se z > 0)"}
    fr_sig = ["1/4", "1/16", "1/64", "1/256", "1/1.024", "1/4.096", "1/16.384", "1/65.536"]
    H_BARRA = 1.0

    def sinal(rot, camada):        # camada 1..8 recebe fator^(9-camada)
        return fator[rot] ** (9 - camada)

    def desenhar_linha(ax, rot, progresso):
        """progresso: posição do pulso, de 9 (perda) até 0 (entrada); None = não começou."""
        y = linhas[rot]
        c = cor[rot]
        ax.text(0.35, y + 0.15, nome[rot], fontsize=19, weight="bold", color=c, va="bottom")
        ax.text(0.35, y + 0.05, sub[rot], fontsize=11.5, color=CINZA_ESC, va="top", linespacing=1.3)
        ax.plot([xs[0], xs[-1]], [y, y], color=CINZA, lw=2, zorder=1)
        for k, x in enumerate(xs):
            if k == 0:
                ax.add_patch(FancyBboxPatch((x - 0.38, y - 0.38), 0.76, 0.76,
                                            boxstyle="round,pad=0,rounding_size=0.12",
                                            fc="white", ec=CINZA_ESC, lw=2, zorder=3))
                ax.text(x, y, "x", ha="center", va="center", fontsize=15, color=CINZA_ESC, zorder=4)
                ax.text(x, y - 0.62, "entrada", ha="center", va="top", fontsize=11, color=CINZA_ESC)
                continue
            if k == 9:
                ax.add_patch(FancyBboxPatch((x - 0.42, y - 0.38), 0.84, 0.76,
                                            boxstyle="round,pad=0,rounding_size=0.12",
                                            fc=VERMELHO, ec=VERMELHO, lw=2, zorder=3))
                ax.text(x, y, "L", ha="center", va="center", fontsize=12, color="white",
                        weight="bold", zorder=4)
                ax.text(x, y - 0.62, "perda", ha="center", va="top", fontsize=11, color=CINZA_ESC)
                ax.add_patch(Rectangle((x - 0.2, y + 0.5), 0.4, H_BARRA, fc=VERMELHO, ec="none"))
                ax.text(x, y + 0.55 + H_BARRA, "1", ha="center", va="bottom", fontsize=12,
                        weight="bold", color=VERMELHO)
                continue
            recebido = progresso is not None and progresso <= k
            s = sinal(rot, k)
            intens = s if recebido else 0.0
            fc = matplotlib.colors.to_rgba(c, 0.12 + 0.88 * intens) if recebido else "white"
            ax.add_patch(Circle((x, y), 0.36, fc=fc, ec=c if recebido else CINZA_ESC, lw=2, zorder=3))
            ax.text(x, y, str(k), ha="center", va="center", fontsize=13, zorder=4,
                    color="white" if (recebido and intens > 0.5) else TEXTO, weight="bold")
            if k == 1:
                ax.text(x, y - 0.62, "1ª camada", ha="center", va="top", fontsize=11, color=CINZA_ESC)
            if k == 8:
                ax.text(x, y - 0.62, "8ª camada", ha="center", va="top", fontsize=11, color=CINZA_ESC)
            # barra do gradiente recebido
            ax.add_patch(Rectangle((x - 0.2, y + 0.5), 0.4, H_BARRA, fc="none", ec=CINZA, lw=1,
                                   ls=":"))
            if recebido:
                ax.add_patch(Rectangle((x - 0.2, y + 0.5), 0.4, H_BARRA * s, fc=c, ec="none"))
                rotulo = fr_sig[8 - k] if rot == "sig" else "1"
                ax.text(x, y + 0.55 + H_BARRA, rotulo, ha="center", va="bottom",
                        fontsize=11 if len(rotulo) > 5 else 12, weight="bold", color=c)
        # pulso
        if progresso is not None and progresso > 0:
            xp = np.interp(progresso, np.arange(10), xs)
            forca = 1.0 if progresso >= 9 else fator[rot] ** (9 - progresso)
            r = 0.08 + 0.2 * np.sqrt(forca)
            ax.add_patch(Circle((xp, y), r * 1.9, fc=c, alpha=0.25, ec="none", zorder=5))
            ax.add_patch(Circle((xp, y), r, fc=c, ec="white", lw=1.5, zorder=6))

    def quadro(p_sig, p_relu, texto, mostrar_relu=True):
        fig = rec.novo()
        ax = tela(fig)
        cabecalho(fig, titulo)
        ax.text(xs[9] - 0.2, 7.62, "← backpropagation (regra da cadeia): da perda até a entrada",
                ha="right", fontsize=12.5, color=CINZA_ESC, style="italic")
        desenhar_linha(ax, "sig", p_sig)
        if mostrar_relu:
            desenhar_linha(ax, "relu", p_relu)
        for rot in ("sig", "relu"):
            ax.text(0.35, linhas[rot] + 1.05, "barra = |gradiente|\nrecebido", fontsize=10.5,
                    color=CINZA_ESC, va="center", linespacing=1.2)
        legenda(fig, texto)

    t0 = ('MLP com 8 camadas ocultas. Na backpropagation, a regra da cadeia multiplica o gradiente '
          'pela derivada da ativação em cada camada.')
    t1 = ('A derivada da sigmoid é σ′(z) = σ(z)(1 − σ(z)) ≤ 0,25: cada camada sigmoid reduz a '
          'magnitude do gradiente por um fator de pelo menos 4.')
    t2 = ('Na 1ª camada chega no máximo 0,25⁸ ≈ 1,5 × 10⁻⁵ do gradiente: as camadas iniciais quase '
          'não são atualizadas. Isso é o vanishing gradient.')
    t3 = ('A ReLU tem derivada 1 para z > 0: o gradiente se propaga sem atenuação pelas unidades '
          'ativas, e todas as camadas são atualizadas.')
    t4 = ('No notebook (8 camadas ocultas, 10 épocas): sigmoid 10,6% de acurácia, nível do acaso '
          'para 10 classes, contra 50,9% com ReLU.')

    quadro(None, None, t0)
    rec.gravar(3.5)
    n = 70
    for j in range(n + 1):
        quadro(9 - 9 * j / n, None, t1)
        rec.gravar()
    quadro(0, None, t2)
    rec.gravar(4)
    for j in range(n + 1):
        quadro(0, 9 - 9 * j / n, t3)
        rec.gravar()
    quadro(0, 0, t3)
    rec.gravar(1.5)
    quadro(0, 0, t4)
    rec.gravar(4.5, poster=True)


# ============================================================================
# 7. Sigmoid x ReLU
# ============================================================================
def gif_sigmoid_relu(rec):
    titulo = "Sigmoid × ReLU: derivada e fluxo do gradiente"
    xg = np.linspace(-6, 6, 400)

    def sig(x):
        return 1 / (1 + np.exp(-x))

    def dsig(x):
        return sig(x) * (1 - sig(x))

    def relu(x):
        return np.maximum(0, x)

    def drelu(x):
        return (np.asarray(x) > 0).astype(float)

    def quadro(x0, texto):
        fig = rec.novo()
        cabecalho(fig, titulo)
        cols = [(0.085, "Sigmoid", sig, dsig, AZUL), (0.575, "ReLU", relu, drelu, VERMELHO)]
        for xpos, nome, f, df, cor in cols:
            a1 = fig.add_axes((xpos, 0.565, 0.375, 0.25))
            a2 = fig.add_axes((xpos, 0.285, 0.375, 0.2))
            # zonas
            if nome == "Sigmoid":
                for (a, b) in [(-6, -2.5), (2.5, 6)]:
                    for ax_ in (a1, a2):
                        ax_.axvspan(a, b, color=VERMELHO_CLARO, alpha=0.7, lw=0)
                a1.text(-4.25, 0.62, "saturação", ha="center", fontsize=11.5, color=VERMELHO)
                a1.text(4.25, 0.32, "saturação", ha="center", fontsize=11.5, color=VERMELHO)
            else:
                for ax_ in (a1, a2):
                    ax_.axvspan(-6, 0, color=VERMELHO_CLARO, alpha=0.7, lw=0)
                a1.text(-3, 2.6, "inativa (z < 0)", ha="center", fontsize=11.5, color=VERMELHO)
            a1.plot(xg, f(xg), color=cor, lw=3)
            a1.set_xlim(-6, 6)
            a1.set_title(nome, color=cor, fontsize=19, loc="left")
            a1.set_xticklabels([])
            if nome == "Sigmoid":
                a1.set_ylim(-0.08, 1.12)
                a1.set_yticks([0, 0.5, 1])
                a1.set_yticklabels(["0", "0,5", "1"])
                a1.text(-5.7, 0.98, "σ(z) = 1 / (1 + e⁻ᶻ)", fontsize=11, color=CINZA_ESC)
            else:
                a1.set_ylim(-0.5, 6.4)
                a1.set_yticks([0, 3, 6])
                a1.text(-5.7, 5.3, "ReLU(z) = max(0, z)", fontsize=11, color=CINZA_ESC)
            # tangente
            y0 = f(np.array([x0]))[0]
            m = df(np.array([x0]))[0]
            dx = 1.4 if nome == "Sigmoid" else 1.2
            a1.plot([x0 - dx, x0 + dx], [y0 - m * dx, y0 + m * dx], color=TEXTO, lw=2, ls="--")
            a1.plot(x0, y0, "o", ms=12, color=cor, mec="white", mew=2, zorder=5)
            # inclinação
            a2.plot(xg, df(xg), color=cor, lw=2.2, alpha=0.9)
            a2.plot([x0, x0], [0, m], color=cor, lw=7, solid_capstyle="butt", alpha=0.55)
            a2.plot(x0, m, "o", ms=11, color=cor, mec="white", mew=2, zorder=5)
            a2.text(x0 + (0.35 if x0 < 3.5 else -0.35), m + 0.12, br(m, 2),
                    ha="left" if x0 < 3.5 else "right", va="bottom", fontsize=17, weight="bold",
                    color=cor)
            a2.set_xlim(-6, 6)
            a2.set_ylim(-0.08, 1.38)
            a2.set_yticks([0, 0.25, 1])
            a2.set_yticklabels(["0", "0,25", "1"])
            a2.axhline(0.25, color=CINZA, lw=1, ls=":")
            a2.set_xlabel("pré-ativação z", fontsize=12.5, labelpad=2)
            if nome == "Sigmoid":
                a1.set_ylabel("ativação", fontsize=13)
                a2.set_ylabel("derivada", fontsize=13)
        legenda(fig, texto)

    def texto_para(x):
        if x < -2.5:
            return ("z muito negativo: a sigmoid satura (σ′ ≈ 0) e a ReLU está inativa (derivada 0). "
                    "Praticamente nenhum gradiente passa.")
        if x < 0.01:
            return ("Em z = 0 a sigmoid tem derivada máxima, σ′(0) = 0,25. Logo, cada camada sigmoid "
                    "atenua o gradiente por um fator de pelo menos 4.")
        if x <= 2.5:
            return ("Para z > 0 a derivada da ReLU é 1: o gradiente passa sem atenuação, "
                    "independentemente da magnitude de z.")
        return ("z muito positivo: a sigmoid satura de novo (σ′ → 0); a ReLU mantém derivada 1 e "
                "não satura.")

    traj = []
    traj += [(-5.2, 1.5)]
    traj += [(x, None) for x in np.linspace(-5.2, 0, 55)[1:]]
    traj += [(0.0, 2.5)]
    traj += [(x, None) for x in np.linspace(0, 1.5, 22)[1:]]
    traj += [(1.5, 2.0)]
    traj += [(x, None) for x in np.linspace(1.5, 5.2, 40)[1:]]
    traj += [(5.2, 2.0)]
    for x, hold in traj:
        quadro(x, texto_para(x))
        rec.gravar(hold if hold else None)
    quadro(1.5, "ReLU é o padrão em camadas ocultas: barata e não satura para z > 0. Limitação: "
                "unidades com z < 0 em todas as entradas param de aprender.")
    rec.gravar(4.5, poster=True)


# ============================================================================
# 8. Batch normalization
# ============================================================================
def gif_batchnorm(rec):
    titulo = "Batch Normalization (BN)"
    base = [(5.0, 1.0), (-5.0, 2.5), (2.0, 4.0)]          # média e desvio de cada camada
    gamas_betas = [(1.3, 0.6), (0.8, -0.4), (1.1, 0.0)]
    nomes = ["Camada 2", "Camada 5", "Camada 8"]
    cores = [VERMELHO, LARANJA, AZUL]
    bins = np.arange(-14, 14.01, 0.5)
    N = 128

    def lote(passo):
        """Valores que chegam em cada camada para um lote, no passo de treino dado."""
        r = np.random.default_rng(100 + passo)
        out = []
        for j, (m, s) in enumerate(base):
            dm = 1.6 * np.sin(0.9 * passo + 2 * j) if passo > 0 else 0
            ds = 1 + 0.25 * np.sin(1.3 * passo + j) if passo > 0 else 1
            out.append(m + dm + s * ds * r.normal(size=N))
        return out

    def transformar(x, etapa, j):
        """etapa: 0 = cru; 0..1 subtrai média; 1..2 divide desvio; 2..3 aplica gama/beta."""
        mu, sd = x.mean(), x.std()
        a = suave(etapa)
        b = suave(etapa - 1)
        c = suave(etapa - 2)
        y = x - a * mu
        y = y / (1 + b * (sd - 1))
        g, bt = gamas_betas[j]
        return y * (1 + c * (g - 1)) + c * bt

    def indicador(fig, etapa):
        rotulos = ["1  $x-\\mu_B$", "2  $z=(x-\\mu_B)/\\sigma_B$", "3  $y=\\gamma z+\\beta$"]
        x0 = 0.045
        fig.text(x0, 0.83, "BatchNorm:", fontsize=13.5, weight="bold", color=TEXTO, va="center")
        larg = 0.265
        for k, r in enumerate(rotulos):
            xk = 0.17 + k * (larg + 0.012)
            if etapa is None or etapa < k:
                fc, ec, tc = "white", CINZA, CINZA_ESC
            elif etapa < k + 1:
                fc, ec, tc = VERMELHO, VERMELHO, "white"
            else:
                fc, ec, tc = VERMELHO_CLARO, VERMELHO_CLARO, VERMELHO
            fig.add_artist(FancyBboxPatch((xk, 0.80), larg, 0.06, transform=fig.transFigure,
                                          boxstyle="round,pad=0,rounding_size=0.01",
                                          fc=fc, ec=ec, lw=1.4))
            fig.text(xk + larg / 2, 0.83, r, ha="center", va="center", fontsize=12.5,
                     color=tc, weight="bold")

    def quadro(dados, etapa, texto, rotulo_passo=None, cod=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        indicador(fig, etapa)
        for j in range(3):
            ax = fig.add_axes((0.045 + j * 0.32, 0.27, 0.29, 0.39))
            x = dados[j] if etapa is None else transformar(dados[j], min(etapa, 3), j)
            cont, _ = np.histogram(x, bins=bins)
            ax.bar(bins[:-1] + 0.25, cont, width=0.46, color=cores[j], alpha=0.85)
            mu, sd = x.mean(), x.std()
            ax.axvspan(mu - sd, mu + sd, color=CINZA, alpha=0.3, lw=0)
            ax.axvline(mu, color=TEXTO, lw=2)
            ax.axvline(0, color=CINZA_ESC, lw=1, ls=":")
            ax.set_xlim(-14, 14)
            ax.set_ylim(0, 36)
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
            ax.set_xticks([-10, -5, 0, 5, 10])
            ax.set_title(nomes[j], loc="left", color=cores[j], fontsize=15)
            mu_t = 0.0 if abs(mu) < 0.05 else mu
            canto = (0.97, "right") if mu < -1 else (0.03, "left")
            ax.text(canto[0], 0.96, f"μ = {br(mu_t, 1)}\nσ = {br(sd, 1)}",
                    transform=ax.transAxes, ha=canto[1], va="top", fontsize=12.5, color=TEXTO,
                    linespacing=1.35)
        if cod:
            codigo(fig, "nn.Linear(n_in, n) → nn.BatchNorm1d(n) → nn.ReLU()", y=0.75, x=0.045,
                   ha="left")
        else:
            fig.text(0.045, 0.75, "Pré-ativações de uma unidade de cada camada em um mini-batch "
                     "(B = 128)", fontsize=12, color=CINZA_ESC, va="center")
        if rotulo_passo:
            fig.text(0.975, 0.75, rotulo_passo, ha="right", va="center", fontsize=12.5,
                     color=CINZA_ESC, weight="bold")
        legenda(fig, texto)

    t0 = ('Sem BN, as pré-ativações de cada camada têm escala própria e a distribuição muda a cada '
          'iteração, conforme os pesos anteriores são atualizados.')
    t1 = ('1) Centraliza com a média do mini-batch: $x-\\mu_B$. Todas as distribuições passam a ter '
          'média 0.')
    t2 = ('2) Divide pelo desvio padrão do mini-batch: $z=(x-\\mu_B)/\\sqrt{\\sigma_B^2+\\epsilon}$. Média 0 '
          'e variância 1.')
    t3 = ('3) Transformação afim aprendida: y = γ·z + β. A rede pode recuperar a escala e o '
          'deslocamento ótimos para cada unidade.')
    t4 = ('Com BN, cada camada recebe entradas numa faixa estável: permite η maior e convergência '
          'mais rápida. Na inferência, μ e σ vêm de médias móveis.')

    passos = 7
    for p in range(passos):
        d = lote(p)
        quadro(d, None, t0, f"iteração {p + 1}")
        rec.gravar(0.55 if p else 1.5)
    d = lote(passos - 1)
    for etapa_ini, texto in [(0, t1), (1, t2), (2, t3)]:
        for k in range(26):
            quadro(d, etapa_ini + k / 25, texto, f"iteração {passos}")
            rec.gravar()
        quadro(d, etapa_ini + 1.0, texto, f"iteração {passos}")
        rec.gravar(1.6)
    for p in range(passos, passos + 7):
        quadro(lote(p), 3, t4, f"iteração {p + 1}", cod=True)
        rec.gravar(0.55)
    quadro(lote(passos + 7), 3, t4, f"iteração {passos + 8}", cod=True)
    rec.gravar(2.5, poster=True)


# ============================================================================
# 9. Dropout
# ============================================================================
def gif_dropout(rec):
    titulo = "Dropout: máscara aleatória no treino"
    rng = np.random.default_rng(11)
    camadas = [4, 6, 6, 3]
    xs = [1.5, 4.4, 7.3, 10.2]
    yc, esp = 4.75, 0.92
    pos = [[(xs[l], yc + (n - 1) / 2 * esp - i * esp) for i in range(n)]
           for l, n in enumerate(camadas)]
    p_drop = 0.4
    R = 0.3

    def sortear():
        masc = [np.ones(camadas[0], bool)]
        for n in camadas[1:3]:
            while True:
                m = rng.random(n) > p_drop
                if 2 <= m.sum() <= n - 1:
                    break
            masc.append(m)
        masc.append(np.ones(camadas[3], bool))
        return masc

    def quadro(masc, onda, texto, painel):
        """onda: 0..3 posição da propagação (camada a camada); None = sem onda."""
        fig = rec.novo()
        ax = tela(fig)
        cabecalho(fig, titulo)
        # conexões
        for l in range(3):
            aceso = onda is not None and onda >= l + 1
            parcial = onda is not None and l < onda < l + 1
            for i, (x1, y1) in enumerate(pos[l]):
                for j, (x2, y2) in enumerate(pos[l + 1]):
                    ativo = masc[l][i] and masc[l + 1][j]
                    if not ativo:
                        continue
                    if aceso:
                        ax.plot([x1, x2], [y1, y2], color=VERMELHO, lw=1.3, alpha=0.55, zorder=1)
                    elif parcial:
                        a = onda - l
                        ax.plot([x1, x2], [y1, y2], color=CINZA, lw=1, zorder=1)
                        ax.plot([x1, x1 + a * (x2 - x1)], [y1, y1 + a * (y2 - y1)],
                                color=VERMELHO, lw=1.3, alpha=0.55, zorder=1)
                    else:
                        ax.plot([x1, x2], [y1, y2], color=CINZA, lw=1, zorder=1)
        # neurônios
        cores_camada = [CINZA_ESC, TEXTO, TEXTO, AZUL]
        for l, camada in enumerate(pos):
            for i, (x, y) in enumerate(camada):
                if masc[l][i]:
                    aceso = onda is not None and onda >= l
                    fc = "#D5D8DC" if l in (1, 2) else ("#EAECEE" if l == 0 else "#AED6F1")
                    if aceso and l in (1, 2):
                        fc = "#F5B7B1"
                    ax.add_patch(Circle((x, y), R, fc=fc, ec=cores_camada[l], lw=2, zorder=3))
                else:
                    ax.add_patch(Circle((x, y), R, fc="white", ec=VERMELHO, lw=2, ls="--", zorder=3))
                    d = R * 0.6
                    ax.plot([x - d, x + d], [y - d, y + d], color=VERMELHO, lw=2.6, zorder=4)
                    ax.plot([x - d, x + d], [y + d, y - d], color=VERMELHO, lw=2.6, zorder=4)
        for x, r in zip(xs, ["entrada", "oculta 1", "oculta 2", "saída"]):
            ax.text(x, 1.72, r, ha="center", fontsize=12.5, color=CINZA_ESC)
        # painel lateral
        modo, sub, cor_modo = painel
        ax.add_patch(FancyBboxPatch((11.4, 3.0), 4.15, 4.4, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc="white", ec=cor_modo, lw=2))
        ax.text(13.475, 6.75, modo, ha="center", fontsize=18, weight="bold", color=cor_modo)
        ax.text(13.475, 6.15, sub, ha="center", va="top", fontsize=13, color=TEXTO, linespacing=1.4)
        # legenda dos símbolos
        ax.add_patch(Circle((11.95, 3.95), 0.2, fc="#D5D8DC", ec=TEXTO, lw=1.6))
        ax.text(12.3, 3.95, "ativa", va="center", fontsize=12)
        ax.add_patch(Circle((13.55, 3.95), 0.2, fc="white", ec=VERMELHO, lw=1.6, ls="--"))
        d = 0.12
        ax.plot([13.55 - d, 13.55 + d], [3.95 - d, 3.95 + d], color=VERMELHO, lw=2)
        ax.plot([13.55 - d, 13.55 + d], [3.95 + d, 3.95 - d], color=VERMELHO, lw=2)
        ax.text(13.9, 3.95, "zerada", va="center", fontsize=12)
        legenda(fig, texto)
        return fig

    t1 = ('Treino: a cada iteração, uma máscara de Bernoulli zera cada unidade oculta com '
          'probabilidade p = 0,4 (máscara nova a cada mini-batch).')
    t2 = ('As ativações restantes são escaladas por 1/(1 − p). Isso reduz a co-adaptação entre '
          'unidades e funciona como um ensemble implícito de sub-redes.')
    t3 = ('Inferência (model.eval()): sem máscara, todas as unidades ativas. No PyTorch: '
          'nn.Dropout(p) após a ativação.')

    n_passos = 6
    for s in range(n_passos):
        masc = sortear()
        desligados = sum((~m).sum() for m in masc)
        painel = (f"Treino · iteração {s + 1}", f"p = 0,4\n{desligados} de 12 unidades\nzeradas nesta iteração",
                  VERMELHO)
        texto = t1 if s < 3 else t2
        quadro(masc, None, texto, painel)
        rec.gravar(0.6 if s else 1.6)
        for k in range(1, 13):
            quadro(masc, 3 * k / 12, texto, painel)
            rec.gravar()
        quadro(masc, 3, texto, painel)
        rec.gravar(0.4)
    todos = [np.ones(n, bool) for n in camadas]
    painel = ("Inferência", "model.eval()\nsem máscara:\ntodas as unidades ativas", VERDE)
    quadro(todos, None, t3, painel)
    rec.gravar(0.8)
    for k in range(1, 13):
        quadro(todos, 3 * k / 12, t3, painel)
        rec.gravar()
    quadro(todos, 3, t3, painel)
    rec.gravar(4, poster=True)


# ============================================================================
# 10. Weight decay (regularização L2)
# ============================================================================
def gif_weight_decay(rec):
    titulo = "Weight decay (regularização L2)"
    rng = np.random.default_rng(5)
    grau = 13

    def alvo(x):
        return np.sin(2.6 * x) + 0.3 * x

    x_tr = np.sort(np.concatenate([np.linspace(-0.95, 0.95, 14) + rng.normal(0, 0.03, 14)]))
    y_tr = alvo(x_tr) + rng.normal(0, 0.28, x_tr.size)
    x_va = np.sort(rng.uniform(-0.95, 0.95, 14))
    y_va = alvo(x_va) + rng.normal(0, 0.28, x_va.size)
    xg = np.linspace(-1, 1, 400)

    def feats(x):
        return np.polynomial.legendre.legvander(x, grau)

    Ftr, Fva, Fg = feats(x_tr), feats(x_va), feats(xg)

    def ajustar(lam):
        P = np.eye(grau + 1)
        P[0, 0] = 0                      # não penaliza o viés
        w = np.linalg.solve(Ftr.T @ Ftr + lam * P + 1e-12 * np.eye(grau + 1), Ftr.T @ y_tr)
        return w

    log_min, log_bom, log_max = -9.0, -0.5, 3.0
    w_max = np.abs(ajustar(10 ** log_min)[1:]).max()

    def quadro(loglam, texto, cod=False):
        lam = 10 ** loglam
        w = ajustar(lam)
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = fig.add_axes((0.065, 0.245, 0.53, 0.6))
        ax.plot(xg, Fg @ w, color=VERMELHO, lw=3, zorder=3, label="modelo")
        ax.plot(x_tr, y_tr, "o", ms=9, color=AZUL, mec="white", mew=1.5, zorder=4, label="treino")
        ax.plot(x_va, y_va, "o", ms=9, mfc="white", mec=LARANJA, mew=2.2, zorder=4,
                label="validação")
        ax.set_xlim(-1.02, 1.02)
        ax.set_ylim(-2.3, 2.3)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.legend(loc="upper left", ncol=3, fontsize=11.5, handlelength=1.4, columnspacing=1.0,
                  borderaxespad=0.1)
        etr = np.mean((Ftr @ w - y_tr) ** 2)
        eva = np.mean((Fva @ w - y_va) ** 2)
        # régua da força do weight decay
        axs = fig.add_axes((0.66, 0.70, 0.31, 0.05))
        axs.set_xlim(log_min, log_max)
        axs.set_ylim(-1, 1)
        axs.axis("off")
        axs.plot([log_min, log_max], [0, 0], color=CINZA, lw=6, solid_capstyle="round")
        axs.plot([log_min, loglam], [0, 0], color=VERMELHO, lw=6, solid_capstyle="round")
        axs.plot(loglam, 0, "o", ms=17, color=VERMELHO, mec="white", mew=2.5)
        for v, r, ha, c in [(log_min, "λ ≈ 0", "left", CINZA_ESC), (log_bom, "ótimo", "center", VERDE),
                            (log_max, "λ alto", "right", CINZA_ESC)]:
            axs.text(v, -2.3, r, ha=ha, va="top", fontsize=11.5, color=c,
                     weight="bold" if r == "ótimo" else "normal")
        fig.text(0.66, 0.785, "coeficiente de regularização λ", fontsize=13.5, weight="bold", color=TEXTO)
        # pesos
        axb = fig.add_axes((0.66, 0.41, 0.31, 0.15))
        axb.bar(np.arange(1, grau + 1), np.abs(w[1:]), color=VERMELHO, width=0.7)
        axb.set_ylim(0, w_max * 1.05)
        axb.set_xticks([])
        axb.set_yticks([])
        axb.set_title("|w| de cada coeficiente", loc="left", fontsize=13.5)
        # erros
        fig.text(0.66, 0.335, f"MSE treino:       {br(etr, 2)}", fontsize=13, color=AZUL,
                 weight="bold")
        fig.text(0.66, 0.29, f"MSE validação: {br(eva, 2)}", fontsize=13, color=LARANJA,
                 weight="bold")
        legenda(fig, texto)
        if cod:
            codigo(fig, "AdamW(params, lr=1e-3, weight_decay=1.0)", y=0.2)

    t0 = ('λ ≈ 0: um polinômio de grau 13 com coeficientes grandes interpola o ruído do treino '
          '(MSE de treino ≈ 0) e generaliza mal. É overfitting.')
    t1 = ('Weight decay minimiza L(w) + λ‖w‖². O gradiente ganha o termo 2λw, que encolhe todos os '
          'pesos a cada atualização.')
    t2 = ('λ adequado: coeficientes menores e função mais suave (menor variância). O erro de treino '
          'sobe um pouco e o de validação cai.')
    t3 = ('λ alto demais: os pesos tendem a zero e o modelo fica simples demais (alto viés), '
          'ou seja, underfitting. λ é escolhido na validação.')
    t4 = ('Controla o equilíbrio entre viés e variância. No PyTorch é o argumento weight_decay; o '
          'AdamW aplica o decaimento desacoplado do gradiente.')

    quadro(log_min, t0)
    rec.gravar(3.5)
    for v in np.linspace(log_min, log_bom, 60)[1:]:
        quadro(v, t1)
        rec.gravar()
    quadro(log_bom, t2)
    rec.gravar(3.5)
    for v in np.linspace(log_bom, log_max, 40)[1:]:
        quadro(v, t3)
        rec.gravar()
    quadro(log_max, t3)
    rec.gravar(3)
    for v in np.linspace(log_max, log_bom, 30)[1:]:
        quadro(v, t4)
        rec.gravar()
    quadro(log_bom, t4, cod=True)
    rec.gravar(4, poster=True)


# ============================================================================
# 11. Early stopping
# ============================================================================
def gif_early_stopping(rec):
    titulo = "Early stopping"
    E = 30
    ep = np.arange(1, E + 1)
    rng = np.random.default_rng(2)
    treino = 2.05 * np.exp(-(ep - 1) / 6.5) + 0.22 + rng.normal(0, 0.012, E)
    validacao = 1.42 + 0.78 * np.exp(-(ep - 1) / 2.6) + 0.0016 * np.maximum(0, ep - 8) ** 2
    validacao += np.array([0, 0, 0, 0, 0.0, 0.05, -0.01, 0.0, -0.035, 0.02,
                           0.0, 0.03, 0.01, 0.04, 0.02] + [0] * 15)
    validacao += rng.normal(0, 0.01, E) * (ep > 15)
    paciencia = 5

    # simula o early stopping
    estado = []
    melhor, melhor_ep, sem = np.inf, 0, 0
    parou = None
    for e in range(E):
        melhorou = validacao[e] < melhor
        if melhorou:
            melhor, melhor_ep, sem = validacao[e], e + 1, 0
        else:
            sem += 1
        estado.append((melhor, melhor_ep, sem, melhorou))
        if sem >= paciencia:
            parou = e + 1
            break
    assert parou is not None

    def quadro(n, texto, fantasma=0.0, restaurar=False, cod=False):
        """n: épocas já treinadas; fantasma: 0..1 quanto do resto mostrar."""
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = fig.add_axes((0.075, 0.275, 0.56, 0.565))
        ax.set_xlim(0, E + 0.5)
        ax.set_ylim(0, 2.6)
        ax.set_xlabel("época")
        ax.set_ylabel("perda L")
        ax.set_yticks([0, 1, 2])
        if fantasma > 0:
            m = parou + int(round(fantasma * (E - parou)))
            ax.plot(ep[parou - 1: m], treino[parou - 1: m], color=AZUL, lw=2, ls="--", alpha=0.45)
            ax.plot(ep[parou - 1: m], validacao[parou - 1: m], color=VERMELHO, lw=2, ls="--",
                    alpha=0.45)
            if fantasma > 0.6:
                ax.text(24, 1.2, "sem early stopping:\noverfitting", ha="center", va="center",
                        fontsize=12, color=CINZA_ESC, style="italic")
        if n > 0:
            ax.plot(ep[:n], treino[:n], color=AZUL, lw=3, label="$L_{treino}$")
            ax.plot(ep[:n], validacao[:n], color=VERMELHO, lw=3, label="$L_{val}$")
            ax.plot(ep[n - 1], treino[n - 1], "o", color=AZUL, ms=7)
            ax.plot(ep[n - 1], validacao[n - 1], "o", color=VERMELHO, ms=7)
            melhor, mep, sem, _ = estado[n - 1]
            ax.axvline(mep, color=VERDE, lw=2, ls="--", alpha=0.8)
            ax.plot(mep, melhor, marker="*", ms=22, color=VERDE, mec="white", mew=1.5, zorder=5)
            ax.text(mep + 0.3, 0.12, "melhor época", color=VERDE, fontsize=12, weight="bold")
            if parou is not None and n >= parou:
                ax.axvline(parou, color=VERMELHO, lw=2.5, alpha=0.8)
                ax.text(parou + 0.3, 2.38, "parada", color=VERMELHO, fontsize=14, weight="bold")
        if n > 0:
            ax.legend(loc="lower left", handlelength=1.5)
        if restaurar:
            mep, melhor = estado[parou - 1][1], estado[parou - 1][0]
            ax.add_patch(FancyArrowPatch((parou - 0.2, 1.9), (mep + 0.3, melhor + 0.12),
                                         connectionstyle="arc3,rad=0.35", arrowstyle="-|>",
                                         mutation_scale=20, color=VERDE, lw=2.5))
            ax.text(parou - 0.4, 2.1, "restaura\ncheckpoint", color=VERDE, fontsize=12.5,
                    weight="bold", ha="right", va="center", linespacing=1.15)
        # painel da paciência
        xp = 0.69
        fig.text(xp, 0.795, f"Época {n}" if n else "Época 0", fontsize=21, weight="bold", color=TEXTO)
        if n > 0:
            melhor, mep, sem, melhorou = estado[n - 1]
            fig.text(xp, 0.72, f"menor $L_{{val}}$: {br(melhor, 2)}", fontsize=13.5, color=TEXTO)
            fig.text(xp, 0.675, f"(época {mep}, checkpoint salvo)", fontsize=12, color=CINZA_ESC)
        else:
            sem, melhorou = 0, False
        fig.text(xp, 0.58, f"Paciência: {sem}/{paciencia}", fontsize=15, weight="bold",
                 color=VERMELHO if sem else TEXTO)
        for k in range(paciencia):
            cheio = k < sem
            fig.add_artist(FancyBboxPatch((xp + k * 0.055, 0.475), 0.045, 0.075,
                                          transform=fig.transFigure,
                                          boxstyle="round,pad=0,rounding_size=0.008",
                                          fc=VERMELHO if cheio else "white",
                                          ec=VERMELHO if cheio else CINZA, lw=1.8))
        fig.text(xp, 0.42, "épocas consecutivas sem melhora", fontsize=11.5, color=CINZA_ESC)
        if n > 0 and melhorou:
            fig.text(xp, 0.33, "✓ $L_{val}$ melhorou: salva\n   checkpoint, zera contador", fontsize=13,
                     color=VERDE, weight="bold", va="center", linespacing=1.3)
        elif n > 0 and sem < paciencia:
            fig.text(xp, 0.33, "✗ sem melhora: contador +1", fontsize=13, color=VERMELHO, weight="bold",
                     va="center")
        elif n > 0:
            fig.text(xp, 0.33, "■ paciência esgotada: parada", fontsize=13, color=VERMELHO,
                     weight="bold", va="center")
        legenda(fig, texto)
        if cod:
            codigo(fig, "treinar(..., paciencia=5)", y=0.245, x=0.69, ha="left")

    t0 = ('A cada época avaliamos a perda de treino e a de validação (dados fora do ajuste dos '
          'pesos), que estima o erro de generalização.')
    t1 = ('Se $L_{val}$ melhora, salvamos um checkpoint dos pesos e zeramos o contador; se não '
          'melhora, o contador de paciência aumenta.')
    t2 = ('$L_{val}$ estagnou enquanto $L_{treino}$ continua caindo: início de overfitting. Critério: '
          'parar após 5 épocas consecutivas sem melhora.')
    t3 = (f"Paciência esgotada na época {parou}: o treino é interrompido e restauramos o "
          f"checkpoint da época {estado[parou - 1][1]}, com a menor $L_{{val}}$.")
    t4 = ('Sem early stopping, $L_{treino}$ continuaria caindo e $L_{val}$ subindo (overfitting). Atua '
          'como regularização e economiza computação.')

    quadro(0, t0)
    rec.gravar(2.5)
    melhor_ep_final = estado[parou - 1][1]
    for n in range(1, parou + 1):
        texto = t0 if n <= 3 else (t1 if n <= melhor_ep_final else t2)
        quadro(n, texto)
        rec.gravar(0.55 if n <= 3 else 0.9)
    quadro(parou, t3)
    rec.gravar(2.0)
    quadro(parou, t3, restaurar=True)
    rec.gravar(2.5)
    for k in range(1, 31):
        quadro(parou, t4, fantasma=k / 30, restaurar=True)
        rec.gravar()
    quadro(parou, t4, fantasma=1.0, restaurar=True, cod=True)
    rec.gravar(4.5, poster=True)


# ============================================================================
# 12 e 14. Vale estreito com trilheiros lado a lado (uma faixa por otimizador)
# ============================================================================
VALE = dict(a=0.1, b=10.0, inicio=(-4.5, 1.0), xlim=(-5.0, 1.6), ylim=(-1.45, 1.45))
PASSOS_VALE = 50
_MAPA_TRILHA = LinearSegmentedColormap.from_list("trilha", ["#F3F8EE", "#DDE9CF", "#CDBE9C", "#B59F7A"])


def trajetoria(metodo, lr, beta=0.9, passos=PASSOS_VALE, ruido=0.05, semente=0):
    """Mesmo modelo de otimizar(), no vale estreito VALE (sem zigue-zague escondido)."""
    a, b = VALE["a"], VALE["b"]
    rng = np.random.default_rng(semente)
    w = np.array(VALE["inicio"], float)
    v, m, s = np.zeros(2), np.zeros(2), np.zeros(2)
    ws = [w.copy()]
    for t in range(1, passos + 1):
        g = np.array([a * w[0], b * w[1]]) + ruido * rng.normal(size=2) * np.array([1.0, 3.0])
        if metodo == "sgd":
            passo = lr * g
        elif metodo == "momentum":
            v = beta * v + g
            passo = lr * v
        else:
            m = 0.9 * m + 0.1 * g
            s = 0.999 * s + 0.001 * g * g
            passo = lr * (m / (1 - 0.9 ** t)) / (np.sqrt(s / (1 - 0.999 ** t)) + 1e-8)
        w = w - passo
        ws.append(w.copy())
    ws = np.array(ws)
    return {"w": ws, "perda": 0.5 * (a * ws[:, 0] ** 2 + b * ws[:, 1] ** 2)}


_GRADE_VALE = None


def mapa_trilha(fig, rect):
    global _GRADE_VALE
    if _GRADE_VALE is None:
        X, Y = np.meshgrid(np.linspace(*VALE["xlim"], 300), np.linspace(*VALE["ylim"], 120))
        _GRADE_VALE = (X, Y, 0.5 * (VALE["a"] * X ** 2 + VALE["b"] * Y ** 2))
    X, Y, Z = _GRADE_VALE
    ax = fig.add_axes(rect)
    niveis = [0, 0.1, 0.3, 0.6, 1.0, 1.6, 2.4, 3.4, 4.6, 6.0, 8.0, 11.0]
    ax.contourf(X, Y, Z, levels=niveis, cmap=_MAPA_TRILHA, extend="max")
    ax.contour(X, Y, Z, levels=niveis[1:], colors="#8D7B5F", linewidths=0.6, alpha=0.55)
    ax.plot(0, 0, marker="*", ms=17, color=VERDE, mec="white", mew=1.2, zorder=6)
    ax.set_xlim(*VALE["xlim"])
    ax.set_ylim(*VALE["ylim"])
    ax.set_xticks([])
    ax.set_yticks([])
    for e in ax.spines.values():
        e.set_visible(True)
        e.set_color(CINZA)
    return ax


def trilheiro(ax, h, f, cor):
    i = int(np.floor(f))
    n = len(h["w"]) - 1
    if i >= n:
        p = h["w"][-1]
    else:
        a = f - i
        p = (1 - a) * h["w"][i] + a * h["w"][i + 1]
    pts = np.vstack([h["w"][: i + 1], p])
    ax.plot(pts[:, 0], pts[:, 1], "--", color=cor, lw=1.6, alpha=0.85, zorder=4, clip_on=True)
    ax.plot(h["w"][: i + 1, 0], h["w"][: i + 1, 1], "o", color=cor, ms=3, alpha=0.8, zorder=4)
    ax.plot(*p, "o", ms=13, color=cor, mec="white", mew=2, zorder=7, clip_on=True)
    return p


def gif_faixas(rec, titulo, faixas, roteiro, final, cod=None, subtitulo=None):
    """faixas: [(nome, descrição, parâmetros, cor, hist)]; roteiro: [(até_passo, texto, faixa ativa)]."""
    alturas = [0.655, 0.425, 0.195]
    H = 0.19

    def quadro(f, texto, ativa, mostrar_cod=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        if subtitulo:
            fig.text(0.045, 0.868, subtitulo, fontsize=12, color=CINZA_ESC, va="center")
        for k, (nome, desc, params, cor, h) in enumerate(faixas):
            y0 = alturas[k]
            ax = mapa_trilha(fig, (0.045, y0, 0.6, H))
            trilheiro(ax, h, f, cor)
            if k == 0:
                ax.text(0.12, -0.32, "θ*", color=VERDE, fontsize=12, weight="bold",
                        va="top", linespacing=1.1)
            destaque = ativa == k
            if destaque:
                fig.add_artist(FancyBboxPatch((0.66, y0), 0.315, H, transform=fig.transFigure,
                                              boxstyle="round,pad=0,rounding_size=0.01",
                                              fc=matplotlib.colors.to_rgba(cor, 0.1), ec=cor, lw=1.6))
            fig.text(0.675, y0 + H - 0.03, nome, fontsize=15.5, weight="bold", color=cor, va="center")
            fig.text(0.675, y0 + H - 0.065, desc, fontsize=11, color=TEXTO, va="top", linespacing=1.3)
            i = min(int(np.floor(f)), len(h["perda"]) - 1)
            perda = h["perda"][i]
            txt_perda = "divergiu" if perda > 30 else f"L(θ) = {br(perda, 2)}"
            fig.text(0.675, y0 + 0.022, f"{params}   ·   {txt_perda}", fontsize=11, color=CINZA_ESC,
                     va="center")
        if mostrar_cod and cod:
            codigo(fig, cod, y=0.868, x=0.045, ha="left")
        else:
            fig.text(0.645, 0.868, f"iteração {min(int(np.floor(f)), PASSOS_VALE)} de {PASSOS_VALE}",
                     fontsize=12, color=CINZA_ESC, ha="right", va="center", weight="bold")
        legenda(fig, texto)

    intro_texto, intro_ativa = roteiro[0][1], roteiro[0][2]
    quadro(0, intro_texto, intro_ativa)
    rec.gravar(3.5)
    for i in range(PASSOS_VALE):
        texto, ativa = next((t, a) for ate, t, a in roteiro[1:] if i < ate)
        for k in range(4):
            quadro(i + k / 4, texto, ativa)
            rec.gravar()
    quadro(PASSOS_VALE, final, None, mostrar_cod=True)
    rec.gravar(5, poster=True)


def gif_lado_a_lado(rec):
    faixas = [
        ("SGD", "θ ← θ − η ∇L\npasso proporcional ao gradiente local",
         "η = 0,19", CINZA_ESC, trajetoria("sgd", 0.19)),
        ("SGD + momentum", "v ← βv + ∇L ;  θ ← θ − η v\nmédia exponencial dos gradientes",
         "η = 0,04 · β = 0,9", AZUL, trajetoria("momentum", 0.04)),
        ("Adam", "θ ← θ − η m / (√s + ε)\npasso normalizado por parâmetro",
         "η = 0,12", VERMELHO, trajetoria("adam", 0.12)),
    ]
    roteiro = [
        (0, "Mesma superfície mal condicionada (curvatura alta em θ₂, baixa em θ₁), mesmo ponto "
            "inicial e 50 iterações para cada otimizador.", None),
        (13, "SGD: com η perto do limite de estabilidade no eixo de alta curvatura, oscila entre as "
             "paredes e avança devagar no eixo de baixa curvatura.", 0),
        (26, "Momentum: na média exponencial, componentes que alternam de sinal se cancelam e a "
             "direção consistente se acumula, com algum overshoot.", 1),
        (99, "Adam: normaliza o passo de cada parâmetro por √s e avança com passo comparável nos "
             "dois eixos, independentemente da curvatura.", 2),
    ]
    final = ("Após 50 iterações, momentum e Adam estão perto de θ* e o SGD ainda está longe. Cada "
             "otimizador usa a sua η (ver o GIF de η × momentum).")
    gif_faixas(rec, "SGD × momentum × Adam (mesma superfície)", faixas, roteiro, final,
               cod="SGD(...)  ·  SGD(..., momentum=0.9)  ·  Adam(...)")


def gif_lr_momentum(rec):
    faixas = [
        ("SGD", "η estável para o SGD neste problema\n(oscila no eixo íngreme, mas converge)",
         "η = 0,19", CINZA_ESC, trajetoria("sgd", 0.19)),
        ("SGD + momentum, mesma η", "passo efetivo ≈ η / (1 − β) = 10η:\nultrapassa o mínimo repetidamente",
         "η = 0,19 · β = 0,9", LARANJA, trajetoria("momentum", 0.19)),
        ("SGD + momentum, η menor", "η ~5× menor compensa o acúmulo:\ntrajetória suave, converge rápido",
         "η = 0,04 · β = 0,9", AZUL, trajetoria("momentum", 0.04)),
    ]
    roteiro = [
        (0, "Com momentum, numa direção constante a velocidade converge para v = ∇L\u00a0/\u00a0(1\u00a0−\u00a0β): "
            "o passo efetivo é η\u00a0/\u00a0(1\u00a0−\u00a0β), 10× maior com β = 0,9.", None),
        (16, "Mantendo a η do SGD, o passo efetivo fica grande demais no eixo íngreme: a trajetória "
             "oscila entre as paredes com overshoot.", 1),
        (99, "Reduzindo η (aqui ~5×), o passo efetivo volta a uma faixa estável: menos oscilação e "
             "convergência mais rápida que o SGD.", 2),
    ]
    final = ("η e β devem ser ajustados juntos: ao aumentar β, reduza η. Configuração usual para "
             "SGD com momentum: lr=0.01, momentum=0.9.")
    gif_faixas(rec, "Taxa de aprendizado (η) × momentum (β)", faixas, roteiro, final,
               cod="SGD(params, lr=0.01, momentum=0.9)")


# ============================================================================
# 13. Learning rate: baixa, boa e alta
# ============================================================================
def gif_learning_rate(rec):
    titulo = "Taxa de aprendizado (η)"
    w0, passos = -1.6, 12
    casos = [("η baixa", 0.02, LARANJA, "convergência lenta"),
             ("η adequada", 0.3, VERDE, "convergência rápida"),
             ("η alta", 1.08, VERMELHO, "divergência")]
    LIM = 3.6
    trajs = []
    for _, lr, _, _ in casos:
        w = [w0]
        for _ in range(passos):
            w.append(w[-1] - lr * 2 * w[-1])      # perda = w², inclinação = 2w
        trajs.append(np.array(w))
    xg = np.linspace(-LIM, LIM, 300)

    def pos(ws, f):
        i = int(np.floor(f))
        if i >= len(ws) - 1:
            return ws[-1], ws[-1] ** 2
        s = f - i
        a, b = ws[i], ws[i + 1]
        x = a + s * (b - a)
        h = 0.04 + 0.2 * abs(b - a)
        y = a * a + s * (b * b - a * a) + 4 * h * s * (1 - s)
        return x, y

    def arco(ax, a, b, cor):
        s = np.linspace(0, 1, 30)
        h = 0.04 + 0.2 * abs(b - a)
        ax.plot(a + s * (b - a), a * a + s * (b * b - a * a) + 4 * h * s * (1 - s), color=cor, lw=1.3,
                ls="--", alpha=0.6, zorder=3)

    def quadro(f, texto, veredito=False, cod=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        if not cod:
            fig.text(0.975, 0.86, f"iteração {min(int(np.floor(f)), passos)} de {passos}", ha="right",
                     fontsize=12.5, color=CINZA_ESC, weight="bold")
        for k, ((nome, lr, cor, verd), ws) in enumerate(zip(casos, trajs)):
            ax = fig.add_axes((0.045 + k * 0.322, 0.29, 0.29, 0.48))
            ax.fill_between(xg, xg ** 2, 14, color="#EEF3E8", zorder=0)
            ax.plot(xg, xg ** 2, color="#8D7B5F", lw=3, zorder=2)
            ax.plot(0, 0, marker="*", ms=17, color=VERDE, mec="white", mew=1.2, zorder=5)
            i = int(np.floor(f))
            for j in range(min(i, passos)):
                arco(ax, ws[j], ws[j + 1], cor)
            for j in range(min(i, passos) + 1):
                if abs(ws[j]) <= LIM:
                    ax.plot(ws[j], ws[j] ** 2, "o", ms=4, color=cor, alpha=0.7, zorder=4)
            x, y = pos(ws, f)
            fora = abs(x) > LIM or y > 13.5
            if not fora:
                ax.plot(x, y, "o", ms=14, color=cor, mec="white", mew=2, zorder=6)
            else:
                ax.text(0, 11.6, "divergiu:\nL(θ) → ∞", ha="center", va="center",
                        fontsize=12.5, color=VERMELHO, weight="bold", zorder=8,
                        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.9))
            ax.set_xlim(-LIM, LIM)
            ax.set_ylim(-0.4, 14)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
            ax.set_xlabel("θ", fontsize=13)
            if k == 0:
                ax.text(-LIM + 0.1, 13.3, "L(θ) = θ²", fontsize=11.5, color=CINZA_ESC, va="top")
            fig.text(0.045 + k * 0.322, 0.8, f"{nome}  ({br(lr, 2)})", fontsize=16, weight="bold",
                     color=cor, va="center")
            if veredito:
                fig.text(0.045 + k * 0.322 + 0.145, 0.215, verd, ha="center", fontsize=13,
                         weight="bold", color=cor)
        legenda(fig, texto)
        if cod:
            codigo(fig, "Adam(params, lr=0.001)  ·  SGD(params, lr=0.01)", y=0.868)

    t0 = ('Perda quadrática L(θ) = θ², com gradiente 2θ. A atualização é θ ← θ − η·2θ = '
          '(1 − 2η)·θ. Mesmo θ inicial, três valores de η.')
    t1 = ('Converge se |1 − 2η| < 1, isto é, 0 < η < 1. η = 0,02: fator 0,96, lento. η = 0,3: '
          'fator 0,4, rápido. η = 1,08: fator −1,16, diverge.')
    t2 = ('η grande demais faz a perda divergir (inf ou nan no treino); η pequena demais '
          'desperdiça iterações. η é o hiperparâmetro mais sensível.')
    t3 = ('Na prática: busca em escala logarítmica (10⁻¹, 10⁻², 10⁻³), escolhendo pela curva de '
          'perda. Para o Adam, η = 10⁻³ é o ponto de partida.')
    quadro(0, t0)
    rec.gravar(3.5)
    for i in range(passos):
        for k in range(7):
            quadro(i + k / 7, t1)
            rec.gravar()
    quadro(passos, t1, veredito=True)
    rec.gravar(1.5)
    quadro(passos, t2, veredito=True)
    rec.gravar(4.5, poster=True)
    quadro(passos, t3, veredito=True, cod=True)
    rec.gravar(4.5)


# ----------------------------------------------------------------------------
GIFS = {
    "flatten": ("01_imagem_para_vetor", gif_flatten),
    "maldicao": ("02_maldicao_dimensionalidade", gif_maldicao),
    "sgd": ("03_sgd", gif_sgd),
    "momentum": ("04_momentum", gif_momentum),
    "adam": ("05_adam", gif_adam),
    "vanishing": ("06_vanishing_gradient", gif_vanishing),
    "sigmoid_relu": ("07_sigmoid_vs_relu", gif_sigmoid_relu),
    "batchnorm": ("08_batchnorm", gif_batchnorm),
    "dropout": ("09_dropout", gif_dropout),
    "weight_decay": ("10_weight_decay", gif_weight_decay),
    "early_stopping": ("11_early_stopping", gif_early_stopping),
    "lado_a_lado": ("12_sgd_momentum_adam_lado_a_lado", gif_lado_a_lado),
    "learning_rate": ("13_learning_rate", gif_learning_rate),
    "lr_momentum": ("14_learning_rate_e_momentum", gif_lr_momentum),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("quais", nargs="*", help="quais GIFs gerar (padrão: todos)")
    ap.add_argument("--saida", default=PASTA_SCRIPT, help="pasta de saída")
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--mp4", action="store_true", help="gera também .mp4 (precisa de ffmpeg)")
    args = ap.parse_args()
    configurar_estilo()
    quais = args.quais or list(GIFS)
    for q in quais:
        if q not in GIFS:
            raise SystemExit(f"GIF desconhecido: {q}. Opções: {', '.join(GIFS)}")
        nome, funcao = GIFS[q]
        print(f"Gerando {nome} ...")
        rec = Gravador(nome, args.saida, args.fps, args.mp4)
        funcao(rec)
        rec.salvar()


if __name__ == "__main__":
    main()
