# Aula 02 – Treinando Redes Neurais: da MLP à CNN

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/andrehochuli/teaching/blob/main/%5BESPEC%5D%20Deep%20Learning%202026.2/Aula%2002/Aula_02_MLP_e_CNN.ipynb)

## Plano da aula

Uma aula prática, com um só problema do começo ao fim: classificar as imagens do CIFAR-10. O foco está nos **problemas e nas soluções**, com teoria leve.

**Parte 1 – Os problemas de uma rede profunda (MLP com o CIFAR em vetor).** O overfitting e o vanishing discutidos no Tópico 01 acontecendo na tela. Ir crescendo a rede (o começo é uma revisão rápida) e, a cada passo, analisar o que ajuda a treinar em menos tempo ou a evitar overfitting: otimizadores, taxa de aprendizado, tamanho do lote, BatchNorm, early stopping, dropout, weight decay e aumento de dados. Uma linha do tempo mostra que são essas as ferramentas que fizeram o *deep* decolar por volta de 2012. Termina no teto da MLP: com os pixels embaralhados, ela aprende o mesmo, porque nunca usou a vizinhança; e mais camadas quase não mudaram o resultado. A profundidade compensa quando cada camada constrói sobre a anterior, como na CNN.

**Parte 2 – CNN (última hora).** Os kernels de filtro que os alunos já viram em Visão Computacional (média, Gaussiano, Sobel) viram **pesos aprendidos durante o treino**. Primeira CNN, as ferramentas da Parte 1 aplicadas a ela e a visualização dos kernels aprendidos.

## Roteiro

| Notebook | Slides | Conteúdo |
|---|---|---|
| 0–2 | 1–6 | CIFAR-10, a imagem como vetor, PyTorch em 5 minutos, o placar |
| 3–4 | 7–9 | regressão logística; crescendo a rede (revisão rápida); rede profunda demais |
| 5 | 10–13 | otimizadores, taxa de aprendizado, tamanho do lote, BatchNorm |
| 6 | 14–17 | overfitting; early stopping, dropout, weight decay, aumento de dados; por que o *deep* decolou por volta de 2012 |
| 7 | 18–19 | o teto da MLP: pixels embaralhados; profundidade: quando compensa? |
| 8–9 | 20–24 | kernels de Visão Computacional; `nn.Conv2d`; localidade e compartilhamento de pesos; pooling |
| 10–13 | 25–27 | primeira CNN; CNN com as ferramentas da Parte 1; kernels e mapas aprendidos; pixels embaralhados na CNN |
| 14–15 | 28–30 | placar final (teste), resumo e "Para refletir" |

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `Aula_02_MLP_e_CNN.ipynb` | notebook da prática, todo em PyTorch (Colab com GPU T4) |
| `Aula02_Treinando_Redes_1_Aluno.ipynb` | versão do aluno: funções e preparação dos dados prontas, células dos experimentos em branco (o código é liberado durante a aula) e os GIFs da pasta `gifs/` |
| `slides/aula02.tex` | slides em Beamer, no padrão do template |
| `slides/aula02.pdf` | slides compilados |
| `slides/figures/` | figuras e tabelas usadas nos slides (resultados de uma execução de referência) |

## Como executar o notebook

- **Colab:** *Ambiente de execução → Alterar o tipo de ambiente de execução → T4 GPU*. O CIFAR-10 (~170 MB) é baixado na primeira execução e fica inteiro na memória da GPU, então cada época leva poucos segundos.
- **Sem GPU:** reduza `N_TREINO` na seção 1 (por exemplo, `10_000`).
- O código não é parametrizado de propósito: cada célula escreve a rede com `nn.Sequential`, e a ideia é ir trocando camadas, otimizador e hiperparâmetros na própria célula.

## Compilar os slides

```bash
cd slides && latexmk -pdf aula02.tex
```

Os números citados nos slides vêm de `slides/figures/numeros.tex`, gerado a partir da execução de referência. Os logos da capa (`figures/PUCPR_transparent.png` e `figures/ppgia.png`, os mesmos do template) entram automaticamente se estiverem na pasta `figures/`.
