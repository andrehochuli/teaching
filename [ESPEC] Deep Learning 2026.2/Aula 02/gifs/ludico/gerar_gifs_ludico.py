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
    titulo = "Da imagem ao vetor: o que o flatten faz"
    img = np.array(Image.open(IMAGEM).convert("RGB").resize((32, 32), Image.NEAREST))
    LIN, COL = 21, 14                     # pixel em destaque (na asa amarela)
    nomes_c = ["vermelho (R)", "verde (G)", "azul (B)"]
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
            ax.text((a + b) / 2, y - 0.08, f"1.024 números do {nomes_c[c].split()[0]}", ha="center",
                    va="top", fontsize=11.5, color=cores_c[c], weight="bold")

    def base(ax, texto_fita=True):
        ax.imshow(img, extent=ext_quadrado(ORIG), interpolation="nearest", zorder=3)
        borda(ax, ORIG)
        ax.text(ORIG[0], ORIG[1] + ORIG[2] + 0.15, "Imagem real da CIFAR-10 (avião)",
                fontsize=13, weight="bold", color=TEXTO)
        ax.text(ORIG[0], ORIG[1] - 0.12, "32 × 32 pixels", fontsize=11.5, color=CINZA_ESC, va="top")
        if texto_fita:
            ax.text(FITA[0], FITA[1] + FITA[3] + 0.12, "vetor de entrada da MLP: 3.072 números",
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
                ax.text(q[0] + q[2] / 2, q[1] - 0.15, f"pixel destacado: {img[LIN, COL, c]}",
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
            ax.text(zx0, zy0 - 0.12, f"linha {LIN + 1} (canal vermelho)", fontsize=12, color=TEXTO,
                    va="top")
            ax.text(zx0 + 32 * pz + 0.1, zy0 - 0.12, f"linha {LIN + 2}", fontsize=12, color=TEXTO,
                    va="top")
            ax.text(zx1, zy0 - 0.12, "zoom: 64 números da fita", fontsize=11, color=CINZA_ESC,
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
            ax.text((xa + xb) / 2, zy1 + 1.05, "32 posições de distância", ha="center",
                    fontsize=13, weight="bold", color=LARANJA)
            ax.text(ORIG[0] + ORIG[2] + 0.12, ORIG[1] + ORIG[2] - (LIN + 1.5) * ORIG[2] / 32,
                    "← vizinhos\n    na imagem", fontsize=11.5, color=LARANJA, weight="bold",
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
                ax.text((xa + xb) / 2, yt + 1.0, "1.024 posições", ha="center", fontsize=12.5,
                        weight="bold", color=TEXTO)
            ax.text(8.0, 4.9, "As 3 cores do pixel destacado\nficam espalhadas pela fita",
                    fontsize=13, color=TEXTO, ha="left", va="center", linespacing=1.3)
        if mistura > 0:
            a = suave(mistura)
            q = (10.3, 3.4, 4.2)
            ax.imshow(embaralhada, extent=ext_quadrado(q), interpolation="nearest", alpha=a, zorder=3)
            borda(ax, q)
            ax.text(q[0], q[1] + q[2] + 0.15, "Mesmos pixels, embaralhados", fontsize=13,
                    weight="bold", color=TEXTO, alpha=a)
            ax.text(7.65, 5.5, "=", fontsize=44, ha="center", va="center", color=VERMELHO, alpha=a)
            ax.text(7.65, 4.65, "para a MLP, é o\nmesmo problema", fontsize=12.5, ha="center",
                    va="top", color=VERMELHO, weight="bold", alpha=a, linespacing=1.2)
        legenda(fig, texto)
        if cod:
            codigo(fig, "nn.Flatten()   # (N, 3, 32, 32) → (N, 3072)", y=0.31)

    c0 = ("Uma foto real da CIFAR-10: um avião em 32 × 32 pixels. Para o computador, a imagem é "
          "uma tabela de números.")
    c1 = ("Cada pixel tem 3 valores de 0 a 255: vermelho, verde e azul. São 3 canais com 1.024 "
          "pixels cada, ou seja, 3.072 números.")
    c2 = ("Uma MLP só recebe um vetor. O flatten enfileira as linhas de cada canal, uma depois "
          "da outra: R, depois G, depois B.")
    c3 = ("No vetor, vizinhos se afastam: o pixel logo abaixo, que encosta no destacado na "
          "imagem, fica 32 posições adiante.")
    c4 = ("E as 3 cores do mesmo pixel ficam a 1.024 posições umas das outras. A informação de "
          "quem é vizinho de quem não está mais no formato dos dados.")
    c5 = ("Se embaralharmos as posições (sempre do mesmo jeito em todas as imagens), a MLP "
          "aprende igual. Para ela, a estrutura espacial se perdeu.")
    c6 = ("É por isso que a MLP sofre com imagens. A convolução, no fim da aula, usa justamente "
          "a vizinhança entre os pixels.")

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
        fig.text(rects[0][0], rects[0][1] + rects[0][3] + 0.01, "1 característica", fontsize=15,
                 weight="bold", color=TEXTO)
        info(fig, 0, "10 caixas", f"~{N // DIV} exemplos por caixa")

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
        fig.text(rects[1][0], rects[1][1] + rects[1][3] + 0.01, "2 características", fontsize=15,
                 weight="bold", color=TEXTO)
        if prog >= 1:
            _, occ = celulas(2)
            info(fig, 1, "10 × 10 = 100 caixas", f"{100 - occ}% das caixas vazias")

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
        fig.text(rects[2][0] + 0.02, rects[1][1] + rects[1][3] + 0.01, "3 características",
                 fontsize=15, weight="bold", color=TEXTO)
        if prog >= 1:
            _, occ = celulas(3)
            info(fig, 2, "10 × 10 × 10 = 1.000 caixas", f"{round(100 * (1000 - occ) / 1000)}% das caixas vazias")

    def cena_paineis(texto, p2=None, p3=None, azim=-60):
        fig = rec.novo()
        cabecalho(fig, titulo)
        fig.text(0.045, 0.835, f"Os mesmos {N} exemplos de treino, com cada eixo dividido em 10 faixas",
                 fontsize=13, color=CINZA_ESC)
        painel_1d(fig)
        if p2 is not None:
            painel_2d(fig, p2)
        if p3 is not None:
            painel_3d(fig, p3, azim)
        legenda(fig, texto)

    tabela = [("1", "10"), ("2", "100"), ("3", "1.000"), ("10", "10.000.000.000 (10 bilhões)"),
              ("100", "10¹⁰⁰ (mais que os átomos do universo)"),
              ("3.072  (CIFAR-10 achatada)", "10³⁰⁷²")]

    def cena_tabela(n, texto, destaque=False):
        fig = rec.novo()
        cabecalho(fig, titulo)
        ax = tela(fig)
        x1, x2 = 0.9, 6.6
        ax.text(x1, 7.55, "características (dimensões)", fontsize=14, weight="bold", color=CINZA_ESC)
        ax.text(x2, 7.55, "caixas para cobrir o espaço (10 faixas por eixo)", fontsize=14,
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
            ax.text(x2, 2.45, "imagens de treino na CIFAR-10:  50.000", fontsize=17, va="center",
                    color=AZUL, weight="bold")
        legenda(fig, texto)

    k0 = ("100 exemplos e 1 característica: com o eixo dividido em 10 faixas, cada faixa tem uns "
          "10 exemplos. Dá para aprender o que acontece em cada região.")
    k1 = ("Com 2 características são 10 × 10 = 100 caixas para os mesmos 100 exemplos: cerca de "
          "1 por caixa, e várias já ficam vazias.")
    k2 = ("Com 3, são 1.000 caixas e quase todas ficam vazias. Um exemplo novo raramente tem um "
          "exemplo de treino por perto para comparar.")
    k3 = ("Cada característica a mais multiplica o número de caixas por 10. Os dados não "
          "acompanham: o espaço fica vazio. Essa é a maldição da dimensionalidade.")
    k4 = ("A CIFAR-10 achatada tem 3.072 dimensões e só 50.000 imagens. Não dá para cobrir o "
          "espaço: o modelo precisa aproveitar padrões e estrutura dos dados.")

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
    ax.text(0.2, -0.45, "mínimo", color=VERDE, fontsize=12, weight="bold", zorder=6)
    ax.set_xlim(*XLIM)
    ax.set_ylim(*YLIM)
    ax.set_xticks([])
    ax.set_yticks([])
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(True)
    for e in ax.spines.values():
        e.set_color(CINZA)
    ax.set_xlabel("peso 1", labelpad=4)
    ax.set_ylabel("peso 2", labelpad=4)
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
    ax.set_xlabel("passo")
    ax.set_title("perda", loc="left", fontsize=14)
    ax.set_yticks([0, 2, 4, 6])
    if len(series) > 1:
        ax.legend(loc="upper right", handlelength=1.2)
    return ax


def gif_sgd(rec):
    h = otimizar("sgd", lr=0.05)
    titulo = "SGD: descendo a superfície de perda"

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
            fig.text(0.705, 0.835, "→ direção do mini-lote", color=VERMELHO, fontsize=12.5,
                     weight="bold")
            fig.text(0.705, 0.79, "⇢ direção com todos os dados", color=CINZA_ESC, fontsize=12.5)
        legenda(fig, texto)
        if cod:
            codigo(fig, "SGD(params, lr=0.01)")

    t0 = ("Treinar é descer esta superfície: cada ponto é uma combinação de pesos e a altura é "
          "a perda. Queremos chegar ao ponto mais baixo.")
    t1 = ("SGD: mede a inclinação (gradiente) em um mini-lote de 128 imagens e dá um passo "
          "morro abaixo. Tamanho do passo = lr × gradiente.")
    t2 = ("Cada mini-lote é só uma amostra dos dados, então a direção é aproximada e o "
          "caminho treme. É o \"estocástico\" do SGD.")
    t3 = ("No fundo do vale a inclinação é pequena, os passos ficam pequenos e o progresso "
          "fica lento.")
    t4 = ("O SGD funciona, mas pode ser lento: depois de 45 passos ainda está longe do mínimo. "
          "Momentum e Adam aceleram essa descida.")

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
    titulo = "Momentum: a bola pesada ganha velocidade"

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
                ax.text(*(p + vel + np.array([0.05, 0.25])), "velocidade", color=LARANJA,
                        fontsize=12, weight="bold", zorder=9)
        painel_perda(fig, [(hs, CINZA_ESC, "SGD"), (hm, VERMELHO, "momentum")], f)
        legenda(fig, texto)
        if cod:
            codigo(fig, "SGD(params, lr=0.01, momentum=0.9)")

    t0 = ("Mesmo ponto de partida e mesmo lr. Cinza: SGD comum. Vermelho: SGD com momentum.")
    t1 = ("Momentum guarda uma velocidade: velocidade = 0,9 × velocidade anterior + gradiente "
          "atual. O passo segue a velocidade, não só a inclinação de agora.")
    t2 = ("No fundo do vale a direção se repete passo após passo: a velocidade acumula e a bola "
          "anda muito mais rápido que o SGD.")
    t3 = ("Como uma bola pesada, ela pode passar um pouco do ponto e voltar, mas chega ao "
          "mínimo bem antes.")
    t4 = ("Mesmos 45 passos: o SGD ainda está no meio do vale e o momentum já está perto do "
          "mínimo. Na prática, quase sempre se usa momentum = 0,9.")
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
    titulo = "Adam: um passo sob medida para cada peso"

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
        axb.set_xticklabels(["peso 1\n(vale plano)", "peso 2\n(parede íngreme)"], fontsize=12)
        axb.set_ylim(0, 0.32)
        axb.set_yticks([])
        axb.set_title("tamanho do passo", loc="left", fontsize=14)
        legenda(fig, texto)
        if cod:
            codigo(fig, "Adam(params, lr=0.001)")

    t0 = ("O vale é íngreme na direção do peso 2 e quase plano na do peso 1. Com um único lr, "
          "um peso anda demais e o outro de menos.")
    t1 = ("Adam ajusta o passo de cada peso: divide o gradiente pelo seu tamanho típico. "
          "Peso com gradiente pequeno ganha passo maior; com gradiente grande, passo menor.")
    t2 = ("Veja as barras: no SGD o passo do peso 1 é minúsculo; no Adam os dois pesos andam "
          "com passos parecidos, por isso ele atravessa o vale.")
    t3 = ("Adam = momentum + passo adaptativo para cada peso. É o ponto de partida mais comum: "
          "funciona bem sem muito ajuste de lr.")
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
    titulo = "Vanishing gradient: o erro que desaparece"
    xs = [2.6 + 1.32 * k for k in range(10)]         # entrada, camadas 1..8, perda
    linhas = {"sig": 5.45, "relu": 2.6}
    fator = {"sig": 0.25, "relu": 1.0}
    cor = {"sig": VERMELHO, "relu": VERDE}
    nome = {"sig": "Sigmoid", "relu": "ReLU"}
    sub = {"sig": "× 0,25 por\ncamada", "relu": "× 1 por\ncamada"}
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
                ax.text(x, y, "erro", ha="center", va="center", fontsize=12, color="white",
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
        ax.text(xs[9] - 0.2, 7.62, "← backpropagation: o erro volta da perda até a entrada",
                ha="right", fontsize=12.5, color=CINZA_ESC, style="italic")
        desenhar_linha(ax, "sig", p_sig)
        if mostrar_relu:
            desenhar_linha(ax, "relu", p_relu)
        for rot in ("sig", "relu"):
            ax.text(0.35, linhas[rot] + 1.05, "barra = sinal\nque chega", fontsize=10.5,
                    color=CINZA_ESC, va="center", linespacing=1.2)
        legenda(fig, texto)

    t0 = ("Rede com 8 camadas ocultas. No treino, o erro sai da perda e volta camada por camada "
          "(backpropagation). Cada camada só aprende com o sinal que chega até ela.")
    t1 = ("Com sigmoid, cada camada multiplica o sinal por no máximo 0,25, que é a maior "
          "inclinação da sigmoid. A cada camada o sinal fica 4 vezes menor.")
    t2 = ("Na 1ª camada chega 0,25⁸ ≈ 1/65.000 do sinal: as primeiras camadas praticamente não "
          "aprendem. Isso é o vanishing gradient (gradiente que desaparece).")
    t3 = ("Com ReLU, a inclinação é 1 nos neurônios ativos: o sinal chega inteiro até as "
          "primeiras camadas e todas aprendem.")
    t4 = ("No notebook, mesma rede de 8 camadas, 10 épocas: sigmoid 10,6% de acurácia (chute, "
          "10 classes) e ReLU 50,9%.")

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
    titulo = "Sigmoid × ReLU: quanto gradiente passa?"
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
                a1.text(-4.25, 0.62, "plana", ha="center", fontsize=11.5, color=VERMELHO)
                a1.text(4.25, 0.32, "plana", ha="center", fontsize=11.5, color=VERMELHO)
            else:
                for ax_ in (a1, a2):
                    ax_.axvspan(-6, 0, color=VERMELHO_CLARO, alpha=0.7, lw=0)
                a1.text(-3, 2.6, "desligado", ha="center", fontsize=11.5, color=VERMELHO)
            a1.plot(xg, f(xg), color=cor, lw=3)
            a1.set_xlim(-6, 6)
            a1.set_title(nome, color=cor, fontsize=19, loc="left")
            a1.set_xticklabels([])
            if nome == "Sigmoid":
                a1.set_ylim(-0.08, 1.12)
                a1.set_yticks([0, 0.5, 1])
                a1.set_yticklabels(["0", "0,5", "1"])
                a1.text(-5.7, 0.98, "saída entre 0 e 1", fontsize=11, color=CINZA_ESC)
            else:
                a1.set_ylim(-0.5, 6.4)
                a1.set_yticks([0, 3, 6])
                a1.text(-5.7, 5.3, "max(0, x)", fontsize=11, color=CINZA_ESC)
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
            a2.set_xlabel("entrada do neurônio (x)", fontsize=12.5, labelpad=2)
            if nome == "Sigmoid":
                a1.set_ylabel("saída", fontsize=13)
                a2.set_ylabel("inclinação", fontsize=13)
        legenda(fig, texto)

    def texto_para(x):
        if x < -2.5:
            return ("Entrada muito negativa: a sigmoid fica plana (inclinação ≈ 0) e a ReLU "
                    "desliga (inclinação 0).")
        if x < 0.01:
            return ("Perto de 0 a sigmoid tem sua maior inclinação, e mesmo assim é só 0,25. "
                    "Cada camada sigmoid deixa passar no máximo 1/4 do gradiente.")
        if x <= 2.5:
            return ("Entrada positiva: a ReLU passa o gradiente inteiro (inclinação 1), não "
                    "importa o tamanho de x.")
        return ("A sigmoid satura de novo e o gradiente some; a ReLU continua com inclinação 1.")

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
    quadro(1.5, "Por isso a ReLU é o padrão nas camadas ocultas: simples e não apaga o "
                "gradiente. Cuidado: um neurônio que só recebe x < 0 fica \"morto\".")
    rec.gravar(4.5, poster=True)


# ============================================================================
# 8. Batch normalization
# ============================================================================
def gif_batchnorm(rec):
    titulo = "Batch Normalization: padronizar dentro da rede"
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
        rotulos = ["1  subtrai a média do lote", "2  divide pelo desvio do lote",
                   "3  × γ + β (aprendidos)"]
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
            ax.text(canto[0], 0.96, f"média  {br(mu_t, 1)}\ndesvio {br(sd, 1)}",
                    transform=ax.transAxes, ha=canto[1], va="top", fontsize=12.5, color=TEXTO,
                    linespacing=1.35)
        if cod:
            codigo(fig, "nn.Linear(n_in, n) → nn.BatchNorm1d(n) → nn.ReLU()", y=0.75, x=0.045,
                   ha="left")
        else:
            fig.text(0.045, 0.75, "Valores que chegam a um neurônio de cada camada, em um lote de "
                     "128 imagens", fontsize=12, color=CINZA_ESC, va="center")
        if rotulo_passo:
            fig.text(0.975, 0.75, rotulo_passo, ha="right", va="center", fontsize=12.5,
                     color=CINZA_ESC, weight="bold")
        legenda(fig, texto)

    t0 = ("Sem BatchNorm: cada camada recebe valores em escalas diferentes, e essas escalas "
          "mudam a cada passo de treino. A camada seguinte persegue um alvo que se move.")
    t1 = "Passo 1: subtrai a média do lote. Todas as distribuições ficam centradas em 0."
    t2 = ("Passo 2: divide pelo desvio padrão do lote. Todas ficam com a mesma largura "
          "(desvio 1), como padronizar os dados de entrada.")
    t3 = ("Passo 3: multiplica por γ e soma β, dois números que a rede aprende. Ela escolhe a "
          "escala e a posição que forem melhores para cada neurônio.")
    t4 = ("Com BatchNorm, mesmo com o lote mudando a cada passo, cada camada recebe valores "
          "numa faixa estável. O treino fica mais rápido e mais estável.")

    passos = 7
    for p in range(passos):
        d = lote(p)
        quadro(d, None, t0, f"passo de treino {p + 1}")
        rec.gravar(0.55 if p else 1.5)
    d = lote(passos - 1)
    for etapa_ini, texto in [(0, t1), (1, t2), (2, t3)]:
        for k in range(26):
            quadro(d, etapa_ini + k / 25, texto, f"passo de treino {passos}")
            rec.gravar()
        quadro(d, etapa_ini + 1.0, texto, f"passo de treino {passos}")
        rec.gravar(1.6)
    for p in range(passos, passos + 7):
        quadro(lote(p), 3, t4, f"passo de treino {p + 1}", cod=True)
        rec.gravar(0.55)
    quadro(lote(passos + 7), 3, t4, f"passo de treino {passos + 8}", cod=True)
    rec.gravar(2.5, poster=True)


# ============================================================================
# 9. Dropout
# ============================================================================
def gif_dropout(rec):
    titulo = "Dropout: desligar neurônios ao acaso no treino"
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
        ax.text(12.3, 3.95, "ligado", va="center", fontsize=12)
        ax.add_patch(Circle((13.55, 3.95), 0.2, fc="white", ec=VERMELHO, lw=1.6, ls="--"))
        d = 0.12
        ax.plot([13.55 - d, 13.55 + d], [3.95 - d, 3.95 + d], color=VERMELHO, lw=2)
        ax.plot([13.55 - d, 13.55 + d], [3.95 + d, 3.95 - d], color=VERMELHO, lw=2)
        ax.text(13.9, 3.95, "desligado", va="center", fontsize=12)
        legenda(fig, texto)
        return fig

    t1 = ("No treino, a cada passo (a cada lote), cada neurônio oculto é desligado ao acaso "
          "com probabilidade p = 0,4. No passo seguinte, o sorteio é outro.")
    t2 = ("Nenhum neurônio pode contar com um colega específico, porque ele pode faltar. O "
          "conhecimento se espalha pela rede e ela decora menos o treino.")
    t3 = ("Na avaliação (model.eval()), todos os neurônios ficam ligados. No PyTorch: "
          "nn.Dropout(p) logo depois da ativação, e o resto é automático.")

    n_passos = 6
    for s in range(n_passos):
        masc = sortear()
        desligados = sum((~m).sum() for m in masc)
        painel = (f"Treino · passo {s + 1}", f"p = 0,4\n{desligados} de 12 ocultos\ndesligados neste passo",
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
    painel = ("Avaliação", "model.eval()\ntodos os neurônios\nligados", VERDE)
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
    titulo = "Weight decay (L2): pesos menores, curva suave"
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

    log_min, log_bom, log_max = -9.0, -0.5, 2.0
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
                label="validação (pontos novos)")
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
        for v, r, ha, c in [(log_min, "nenhum", "left", CINZA_ESC), (log_bom, "bom", "center", VERDE),
                            (log_max, "forte", "right", CINZA_ESC)]:
            axs.text(v, -2.3, r, ha=ha, va="top", fontsize=11.5, color=c,
                     weight="bold" if r == "bom" else "normal")
        fig.text(0.66, 0.785, "força do weight decay (λ)", fontsize=13.5, weight="bold", color=TEXTO)
        # pesos
        axb = fig.add_axes((0.66, 0.41, 0.31, 0.15))
        axb.bar(np.arange(1, grau + 1), np.abs(w[1:]), color=VERMELHO, width=0.7)
        axb.set_ylim(0, w_max * 1.05)
        axb.set_xticks([])
        axb.set_yticks([])
        axb.set_title("tamanho de cada peso", loc="left", fontsize=13.5)
        # erros
        fig.text(0.66, 0.335, f"erro no treino:      {br(etr, 2)}", fontsize=13, color=AZUL,
                 weight="bold")
        fig.text(0.66, 0.29, f"erro na validação: {br(eva, 2)}", fontsize=13, color=LARANJA,
                 weight="bold")
        legenda(fig, texto)
        if cod:
            codigo(fig, "AdamW(params, lr=1e-3, weight_decay=1.0)", y=0.2)

    t0 = ("Sem weight decay: pesos enormes desenham uma curva nervosa que passa perto de todos os "
          "pontos de treino, mas erra os pontos novos. A rede decorou o ruído.")
    t1 = ("Weight decay soma à perda uma penalidade pelo tamanho dos pesos (λ × soma dos pesos²). "
          "A cada passo, todos os pesos encolhem um pouco.")
    t2 = ("Pesos pequenos dão uma curva suave: erra um pouco mais no treino, mas acerta melhor "
          "os pontos novos. É isso que queremos.")
    t3 = ("Forte demais: os pesos vão a zero e a curva fica rasa, sem aprender o padrão "
          "(underfitting). λ é mais um hiperparâmetro para ajustar.")
    t4 = ("Weight decay = regularização L2: penaliza pesos grandes para a rede não decorar. "
          "No PyTorch é um parâmetro do otimizador.")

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
    titulo = "Early stopping: parar na hora certa"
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
        ax.set_ylabel("perda")
        ax.set_yticks([0, 1, 2])
        if fantasma > 0:
            m = parou + int(round(fantasma * (E - parou)))
            ax.plot(ep[parou - 1: m], treino[parou - 1: m], color=AZUL, lw=2, ls="--", alpha=0.45)
            ax.plot(ep[parou - 1: m], validacao[parou - 1: m], color=VERMELHO, lw=2, ls="--",
                    alpha=0.45)
            if fantasma > 0.6:
                ax.text(24, 1.2, "se continuasse:\noverfitting", ha="center", va="center",
                        fontsize=12, color=CINZA_ESC, style="italic")
        if n > 0:
            ax.plot(ep[:n], treino[:n], color=AZUL, lw=3, label="treino")
            ax.plot(ep[:n], validacao[:n], color=VERMELHO, lw=3, label="validação")
            ax.plot(ep[n - 1], treino[n - 1], "o", color=AZUL, ms=7)
            ax.plot(ep[n - 1], validacao[n - 1], "o", color=VERMELHO, ms=7)
            melhor, mep, sem, _ = estado[n - 1]
            ax.axvline(mep, color=VERDE, lw=2, ls="--", alpha=0.8)
            ax.plot(mep, melhor, marker="*", ms=22, color=VERDE, mec="white", mew=1.5, zorder=5)
            ax.text(mep + 0.3, 0.12, "melhor época", color=VERDE, fontsize=12, weight="bold")
            if parou is not None and n >= parou:
                ax.axvline(parou, color=VERMELHO, lw=2.5, alpha=0.8)
                ax.text(parou + 0.3, 2.38, "PAROU", color=VERMELHO, fontsize=14, weight="bold")
        if n > 0:
            ax.legend(loc="lower left", handlelength=1.5)
        if restaurar:
            mep, melhor = estado[parou - 1][1], estado[parou - 1][0]
            ax.add_patch(FancyArrowPatch((parou - 0.2, 1.9), (mep + 0.3, melhor + 0.12),
                                         connectionstyle="arc3,rad=0.35", arrowstyle="-|>",
                                         mutation_scale=20, color=VERDE, lw=2.5))
            ax.text(parou - 0.4, 2.1, "restaura\nos pesos", color=VERDE, fontsize=12.5,
                    weight="bold", ha="right", va="center", linespacing=1.15)
        # painel da paciência
        xp = 0.69
        fig.text(xp, 0.795, f"Época {n}" if n else "Época 0", fontsize=21, weight="bold", color=TEXTO)
        if n > 0:
            melhor, mep, sem, melhorou = estado[n - 1]
            fig.text(xp, 0.72, f"melhor validação: {br(melhor, 2)}", fontsize=13.5, color=TEXTO)
            fig.text(xp, 0.675, f"(época {mep}, pesos guardados)", fontsize=12, color=CINZA_ESC)
        else:
            sem, melhorou = 0, False
        fig.text(xp, 0.58, f"Paciência: {sem} de {paciencia}", fontsize=15, weight="bold",
                 color=VERMELHO if sem else TEXTO)
        for k in range(paciencia):
            cheio = k < sem
            fig.add_artist(FancyBboxPatch((xp + k * 0.055, 0.475), 0.045, 0.075,
                                          transform=fig.transFigure,
                                          boxstyle="round,pad=0,rounding_size=0.008",
                                          fc=VERMELHO if cheio else "white",
                                          ec=VERMELHO if cheio else CINZA, lw=1.8))
        fig.text(xp, 0.42, "épocas seguidas sem melhorar", fontsize=11.5, color=CINZA_ESC)
        if n > 0 and melhorou:
            fig.text(xp, 0.33, "✓ melhorou: guarda os pesos\n   e zera a contagem", fontsize=13,
                     color=VERDE, weight="bold", va="center", linespacing=1.3)
        elif n > 0 and sem < paciencia:
            fig.text(xp, 0.33, "✗ não melhorou: +1", fontsize=13, color=VERMELHO, weight="bold",
                     va="center")
        elif n > 0:
            fig.text(xp, 0.33, "■ paciência esgotada: para", fontsize=13, color=VERMELHO,
                     weight="bold", va="center")
        legenda(fig, texto)
        if cod:
            codigo(fig, "treinar(..., paciencia=5)", y=0.245, x=0.69, ha="left")

    t0 = ("A cada época medimos a perda no treino e na validação (imagens que a rede não usa "
          "para aprender). É a validação que diz se a rede está generalizando.")
    t1 = ("Validação melhorou: guardamos uma cópia dos pesos e zeramos a contagem. Não "
          "melhorou: a contagem de paciência sobe.")
    t2 = ("A validação parou de melhorar enquanto o treino segue caindo: a rede começou a "
          "decorar. Paciência = 5 épocas seguidas sem melhorar.")
    t3 = (f"Paciência esgotada na época {parou}: o treino para e voltamos aos pesos guardados "
          f"da época {estado[parou - 1][1]}, a melhor na validação.")
    t4 = ("Se continuasse, o treino seguiria caindo e a validação subindo (overfitting). "
          "Early stopping economiza tempo e evita decorar.")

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
                ax.text(0.12, -0.32, "fundo\ndo vale", color=VERDE, fontsize=10, weight="bold",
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
            txt_perda = "fora do mapa" if perda > 30 else f"altura: {br(perda, 2)}"
            fig.text(0.675, y0 + 0.022, f"{params}   ·   {txt_perda}", fontsize=11, color=CINZA_ESC,
                     va="center")
        if mostrar_cod and cod:
            codigo(fig, cod, y=0.868, x=0.045, ha="left")
        else:
            fig.text(0.645, 0.868, f"passo {min(int(np.floor(f)), PASSOS_VALE)} de {PASSOS_VALE}",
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
        ("SGD", "passada fixa, sente só o chão de agora:\nbate de parede em parede",
         "lr = 0,19", CINZA_ESC, trajetoria("sgd", 0.19)),
        ("Momentum", "embalo de bola rolando: alisa o\ncaminho e passa um pouco do fundo",
         "lr = 0,04 · β = 0,9", AZUL, trajetoria("momentum", 0.04)),
        ("Adam", "embalo + passada sob medida em cada\ndireção: curta na parede, longa no fundo",
         "lr = 0,12", VERMELHO, trajetoria("adam", 0.12)),
    ]
    roteiro = [
        (0, "Três trilheiros descem o mesmo vale estreito, à noite e com neblina: cada um só sente "
            "a inclinação do chão onde pisa.", None),
        (13, "SGD dá passadas do mesmo tamanho na direção da descida. Como o vale é estreito, bate "
             "de uma parede na outra (zigue-zague) e avança pouco.", 0),
        (26, "Momentum leva embalo: os zigue-zagues se cancelam e a direção do fundo do vale se "
             "acumula. Anda mais rápido, mas passa um pouco do fundo.", 1),
        (99, "Adam também tem embalo e ainda ajusta a passada em cada direção: curta na parede "
             "íngreme, longa no fundo quase plano.", 2),
    ]
    final = ("Mesmo número de passos: momentum e Adam chegam ao fundo do vale, e o SGD ainda está "
             "no meio do caminho. Cada um com o seu lr (veja o próximo GIF).")
    gif_faixas(rec, "SGD × momentum × Adam: descendo o vale", faixas, roteiro, final,
               cod="SGD(...)  ·  SGD(..., momentum=0.9)  ·  Adam(...)")


def gif_lr_momentum(rec):
    faixas = [
        ("SGD", "lr que funciona bem para o SGD\n(zigue-zague, mas desce)", "lr = 0,19",
         CINZA_ESC, trajetoria("sgd", 0.19)),
        ("Momentum, mesmo lr", "embalo demais: atravessa o vale de\num lado para o outro e passa do fundo",
         "lr = 0,19 · β = 0,9", LARANJA, trajetoria("momentum", 0.19)),
        ("Momentum, lr menor", "embalo sob controle: caminho liso e\nchega ao fundo antes do SGD",
         "lr = 0,04 · β = 0,9", AZUL, trajetoria("momentum", 0.04)),
    ]
    roteiro = [
        (0, "Momentum soma as passadas anteriores. Com β = 0,9, numa direção constante a passada "
            "efetiva fica uns 10× maior: lr\u00a0/\u00a0(1\u00a0−\u00a00,9)\u00a0=\u00a010\u00a0×\u00a0lr.", None),
        (16, "Com o mesmo lr que funcionava no SGD, o momentum ganha embalo demais: atravessa o "
             "vale de parede a parede e passa muito do fundo.", 1),
        (99, "Reduzindo o lr (aqui ~5× menor), o embalo fica sob controle: o caminho fica liso e ele "
             "chega ao fundo antes do SGD.", 2),
    ]
    final = ("Regra prática: ao aumentar o momentum, diminua o lr. A passada efetiva é "
             "lr\u00a0/\u00a0(1\u00a0−\u00a0β), então β\u00a0=\u00a00,9 multiplica a passada por ~10.")
    gif_faixas(rec, "Learning rate × momentum", faixas, roteiro, final,
               cod="SGD(params, lr=0.01, momentum=0.9)")


# ============================================================================
# 13. Learning rate: baixa, boa e alta
# ============================================================================
def gif_learning_rate(rec):
    titulo = "Learning rate: o tamanho da passada"
    w0, passos = -1.6, 12
    casos = [("lr baixa", 0.02, LARANJA, "quase não sai do lugar"),
             ("lr boa", 0.3, VERDE, "chega ao fundo em poucos passos"),
             ("lr alta", 1.08, VERMELHO, "pula o vale e diverge")]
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
            fig.text(0.975, 0.86, f"passo {min(int(np.floor(f)), passos)} de {passos}", ha="right",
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
                ax.text(0, 11.6, "saiu do gráfico!\na perda explodiu", ha="center", va="center",
                        fontsize=12.5, color=VERMELHO, weight="bold", zorder=8,
                        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="none", alpha=0.9))
            ax.set_xlim(-LIM, LIM)
            ax.set_ylim(-0.4, 14)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
            ax.set_xlabel("peso", fontsize=12)
            if k == 0:
                ax.text(-LIM + 0.1, 13.3, "perda", fontsize=11.5, color=CINZA_ESC, va="top")
            fig.text(0.045 + k * 0.322, 0.8, f"{nome}  ({br(lr, 2)})", fontsize=16, weight="bold",
                     color=cor, va="center")
            if veredito:
                fig.text(0.045 + k * 0.322 + 0.145, 0.215, verd, ha="center", fontsize=13,
                         weight="bold", color=cor)
        legenda(fig, texto)
        if cod:
            codigo(fig, "Adam(params, lr=0.001)  ·  SGD(params, lr=0.01)", y=0.868)

    t0 = ("O lr é o tamanho da passada: passo = lr × inclinação. Mesmo vale e mesmo ponto de "
          "partida, com três valores de lr.")
    t1 = ("lr baixa: passos minúsculos. lr boa: desce firme até o fundo. lr alta: passa do fundo, "
          "e cada pulo fica maior que o anterior.")
    t2 = ("lr baixa demais desperdiça épocas; lr alta demais faz a perda explodir (aparece como "
          "nan no treino). O lr é o hiperparâmetro mais importante.")
    t3 = ("Na prática, teste algumas ordens de grandeza (0,1, 0,01, 0,001) e escolha pela curva de "
          "perda. Para o Adam, 0,001 é um bom começo.")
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
