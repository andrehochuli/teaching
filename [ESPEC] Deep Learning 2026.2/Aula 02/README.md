# Aula 02 – Redes Profundas: Profundidade, Capacidade e Treinamento

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/andrehochuli/teaching/blob/main/%5BESPEC%5D%20Deep%20Learning%202026.2/Aula%2002/Aula_02_Redes_Profundas.ipynb)

## Plano da aula

Toda análise da Aula 2 roda em CIFAR-10 e HIGGS lado a lado, e kernels, convoluções e aprendizado de características vão para a Aula 3. Com o tempo redistribuído, a Aula 2 fica assim:

**Abertura (10 min):** as 6 questões. Apresentar os dois casos: CIFAR-10 (dado bruto, 3072-D) e HIGGS (tabular, 28-D), e o placar de acurácia, parâmetros e tempo que vai sendo preenchido ao longo da aula.

**Bloco 1 – Profundidade × largura (teoria 25 + prática 45 min):** baseline (logística e XGBoost no HIGGS), seguido de MLPs larga × profunda com o mesmo orçamento de parâmetros. No HIGGS, as features brutas × as manuais.

**Bloco 2 – Capacidade e generalização (teoria 25 + prática 40 min):** curvas de treino e validação, overfitting (mais forte no CIFAR), regularização e o experimento de rótulos aleatórios.

**Bloco 3 – Treinando redes profundas (teoria 25 + prática 45 min):** PyTorch, a MLP de 20 camadas e a caixa de ferramentas (ReLU, He, BN, residual, Adam), aplicadas aos dois datasets.

**Fechamento – O teto da MLP (25 min):** placar final. No HIGGS, a profundidade aprendeu as features dos físicos. No CIFAR, a MLP travou em ~60% mesmo com tudo. Linear probe nas camadas mostra o que a rede aprendeu e onde ela falha. Então vem o "Para refletir" e o gancho: "E se a rede aprendesse kernels?", que abre a Aula 3.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `Aula_02_Redes_Profundas.ipynb` | notebook da prática (Colab com GPU T4) |
| `slides/aula02.tex` | slides em Beamer, no padrão do template |
| `slides/aula02.pdf` | slides compilados |
| `slides/figures/` | figuras e tabelas de resultados usadas nos slides |

## Como executar o notebook

- **Colab:** *Ambiente de execução → Alterar o tipo de ambiente de execução → GPU T4*. Sem GPU, o notebook usa automaticamente versões menores dos experimentos.
- **CIFAR-10:** baixado do site oficial na primeira execução (~170 MB).
- **HIGGS:** o arquivo completo da UCI tem 11 milhões de linhas (2,6 GB). O notebook lê o `.gz` em fluxo e para nas primeiras 1,2 milhão de linhas (~300 MB baixados), guardando um cache local (`higgs_1200000.npz`).
- Dependências: PyTorch, scikit-learn, XGBoost, pandas e matplotlib (todas já vêm no Colab).

## Compilar os slides

```bash
cd slides && latexmk -pdf aula02.tex
```

Os logos da capa (`figures/PUCPR_transparent.png` e `figures/ppgia.png`, os mesmos do template) entram automaticamente se estiverem na pasta `figures/`.
