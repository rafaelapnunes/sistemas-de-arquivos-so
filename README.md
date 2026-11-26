<h1 align="center">Sistemas de Arquivos</h1>

<p align="center">
  <strong>Google File System por dentro e ext4 contra FAT32 medidos com o IOzone.</strong><br>
  Trabalho 3 da disciplina de Sistemas Operacionais: estudo de um sistema de arquivos distribuído e avaliação de desempenho de E/S.
</p>

<p align="center">
  <a href=".python-version"><img src="https://img.shields.io/badge/Python-3.13-2B6CB0?style=for-the-badge&amp;logo=python&amp;logoColor=white&amp;labelColor=1A365D" alt="Python 3.13"></a>
  <a href="requirements.txt"><img src="https://img.shields.io/badge/matplotlib-3.11.2-2B6CB0?style=for-the-badge&amp;labelColor=1A365D" alt="matplotlib 3.11.2"></a>
  <a href="requirements.txt"><img src="https://img.shields.io/badge/pytest-9.2.0-2B6CB0?style=for-the-badge&amp;logo=pytest&amp;logoColor=white&amp;labelColor=1A365D" alt="pytest 9.2.0"></a>
  <br>
  <a href="scripts/install_iozone.sh"><img src="https://img.shields.io/badge/IOzone-3.511-2B6CB0?style=for-the-badge&amp;labelColor=1A365D" alt="IOzone 3.511"></a>
  <a href="iozone_bench/plan.py"><img src="https://img.shields.io/badge/avalia%C3%A7%C3%A3o-ext4%20x%20FAT32-2B6CB0?style=for-the-badge&amp;labelColor=1A365D" alt="avaliação ext4 x FAT32"></a>
  <a href="https://research.google/pubs/the-google-file-system/"><img src="https://img.shields.io/badge/estudo-Google%20File%20System-2B6CB0?style=for-the-badge&amp;labelColor=1A365D" alt="estudo Google File System"></a>
</p>

<p align="center">
  <a href="#sobre-o-projeto">Sobre</a> ·
  <a href="#parte-1">Parte 1</a> ·
  <a href="#parte-2">Parte 2</a> ·
  <a href="#abordagem">Abordagem</a> ·
  <a href="#base-implementada">Base implementada</a> ·
  <a href="#tecnologias">Tecnologias</a> ·
  <a href="#como-executar">Como executar</a> ·
  <a href="#documentação">Documentação</a> ·
  <a href="#autora">Autora</a>
</p>

## Sobre o projeto

Trabalho 3 da disciplina de Sistemas Operacionais, feito individualmente. O enunciado tem duas partes: estudar um sistema de arquivos fora do comum (de máquina virtual, distribuído ou paralelo) e avaliar o desempenho de entrada e saída de dois sistemas de arquivos com a ferramenta IOzone. O enunciado completo está em [docs/ENUNCIADO.md](docs/ENUNCIADO.md).

## Parte 1

O sistema estudado é o **Google File System (GFS)**, descrito por Ghemawat, Gobioff e Leung no SOSP 2003. O enunciado pede uma apresentação de 8 slides e um texto de cerca de 4 páginas, com ilustrações, sobre características, estrutura, funcionamento e desempenho. O GFS foi escolhido porque o artigo original cobre exatamente esses quatro pontos numa fonte única e oficial, com medições próprias; NFS, NTFS, FAT, ReiserFS, ext3 e ext4 não são aceitos pelo enunciado.

## Parte 2

O objetivo é medir a vazão de E/S de dois sistemas de arquivos com o IOzone, usando pelo menos três testes. Os sistemas avaliados são **ext4** e **FAT32**, e os testes são os três primeiros do IOzone:

| Teste (`-i`) | Relatórios do IOzone | O que mede |
| --- | --- | --- |
| 0 | escrita e reescrita | escrita sequencial de um arquivo novo e de um já existente |
| 1 | leitura e releitura | leitura sequencial intensiva |
| 2 | leitura e escrita aleatórias | acesso a posições sorteadas do arquivo |

Cada rodada usa um arquivo de 256 MB e três tamanhos de registro (4 KB, 64 KB e 1 MB), com a opção `-I` (O_DIRECT) para medir o disco e não o cache de páginas; o WSL desta máquina tem 3,7 GiB de RAM, então um arquivo menor que a memória seria lido do cache. A saída do IOzone é em kB/s (linha "Output is in kBytes/sec" de cada saída bruta).

## Abordagem

Os dois sistemas de arquivos ficam em imagens de 2 GiB do mesmo tamanho, criadas no mesmo disco do WSL 2 e montadas como dispositivos loop com O_DIRECT, de modo que só o sistema de arquivos muda entre as medições: o disco, o kernel e o cache são os mesmos. Um script em Python roda o IOzone, valida cada saída antes de aceitá-la e grava a saída bruta; outro agrega as repetições e gera as tabelas e os gráficos.

| Camada | Módulo | O que faz |
| --- | --- | --- |
| Plano | [`iozone_bench/plan.py`](iozone_bench/plan.py) | Testes, tamanhos, O_DIRECT, repetições e o registro dos sistemas de arquivos (pontos de montagem) |
| Execução | [`iozone_bench/runner.py`](iozone_bench/runner.py) | Monta a linha de comando, exige o ponto de montagem e grava `results/raw/<fs>/run-NNN.txt` sem sobrescrever |
| Validação | [`iozone_bench/parser.py`](iozone_bench/parser.py) | Lê a saída do `-R` e confere unidade, O_DIRECT, combinações do plano e a concordância entre a tabela legível e o bloco Excel |
| Análise | [`iozone_bench/analysis.py`](iozone_bench/analysis.py) | Média e desvio padrão por combinação e razão ext4 / FAT32 |
| Gráficos | [`iozone_bench/plots.py`](iozone_bench/plots.py) | Uma figura por teste, barras agrupadas com eixo logarítmico |
| Ambiente | [`scripts/filesystems.sh`](scripts/filesystems.sh), [`scripts/install_iozone.sh`](scripts/install_iozone.sh) | Cria e monta as imagens; baixa, confere o SHA-256 e compila o IOzone |

Decisões que afetam os números: cada `scripts/filesystems.sh up` recria as duas imagens pré-alocadas, e o ext4 é formatado sem inicialização preguiçosa, para não haver escrita em segundo plano durante a medição. As rodadas são intercaladas (ext4, FAT32, ext4, ...) para que variações do host ao longo do tempo não favoreçam um dos dois. Uma saída que falha na validação é guardada como `run-NNN.invalid.txt` e fica fora da análise.

## Base implementada

O código da Parte 2 está pronto e testado: 30 testes passam (`pytest`, cerca de 10 s), com uma saída real do IOzone em [`tests/fixtures/`](tests/fixtures/) como menor caso conhecido. A rodada registrada em [`results/`](results/) tem 3 rodadas válidas por sistema de arquivos, intercaladas; cada rodada levou de 150 a 190 s e as seis juntas, 1024 s (17 min). Nessa rodada o tamanho do registro pesa muito mais que o sistema de arquivos (com 1 MB a leitura sequencial fica entre 600 e 630 MiB/s nos dois, contra 15 a 17 MiB/s com 4 KB), e a razão ext4 / FAT32 fica entre 0,71 e 1,16, muitas vezes dentro de um desvio padrão; os números estão em [`results/summary.csv`](results/summary.csv) e [`results/comparison.csv`](results/comparison.csv) e as figuras em [`results/figures/`](results/figures/). Em desenvolvimento: o texto e a apresentação sobre o GFS (Parte 1) e a análise escrita dos resultados da Parte 2.

## Tecnologias

| Parte | Tecnologias | Uso no projeto |
| --- | --- | --- |
| Linguagem | **Python 3.13** | Execução, validação, análise e gráficos. Configuração em [.python-version](.python-version). |
| Gráficos | **matplotlib 3.11.2** | Figuras de `results/figures/`. Versão em [requirements.txt](requirements.txt). |
| Testes | **pytest 9.2.0** | Testes de `tests/`. Versão em [requirements.txt](requirements.txt); configuração em [pytest.ini](pytest.ini). |
| Benchmark | **IOzone 3.511** | Medição de E/S, compilado do código-fonte oficial pelo [scripts/install_iozone.sh](scripts/install_iozone.sh). |
| Ambiente | **WSL 2 com Debian 13**, **dosfstools** | Linux onde rodam o IOzone e as imagens ext4 e FAT32 (`mkfs.vfat` vem do dosfstools). |

As dependências Python estão em [requirements.txt](requirements.txt); o resto da biblioteca usada é a padrão.

## Como executar

Pré-requisitos: Windows com WSL 2 e Debian, Python 3.13 no Debian, `gcc`, `make` e `curl`. Todos os comandos rodam **dentro do WSL**, a partir da raiz do repositório.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
scripts/install_iozone.sh
sudo apt install dosfstools
sudo scripts/filesystems.sh up
```

O `install_iozone.sh` instala o executável em `~/.local/bin/iozone`; se essa pasta não estiver no PATH, aponte a variável `IOZONE` para ele ou use a opção `--iozone` do `run_benchmark.py`. No fim do `filesystems.sh up`, a coluna DIO do `losetup` deve mostrar `1` nas duas imagens.

| Comando | O que faz | Saída |
| --- | --- | --- |
| `python run_benchmark.py ext4` | Roda o plano no ext4 (3 rodadas por padrão; `--repetitions N` muda) | `results/raw/ext4/run-NNN.txt` |
| `python run_benchmark.py fat32` | Roda o plano no FAT32 | `results/raw/fat32/run-NNN.txt` |
| `python analyze_results.py` | Valida todas as rodadas, agrega e desenha | `results/summary.csv`, `results/comparison.csv`, `results/figures/teste-<n>.png` |
| `python -m pytest` | Roda os testes | resultado no terminal |
| `sudo scripts/filesystems.sh down` | Desmonta as imagens | nenhuma |

Cada rodada levou de 2,5 a 3 min na rodada registrada, e o terminal fica parado enquanto o IOzone trabalha. Para intercalar os sistemas de arquivos como na rodada registrada, rode `run_benchmark.py` com `--repetitions 1` alternando ext4 e FAT32. Nenhuma saída bruta é sobrescrita: uma rodada nova recebe o próximo número livre, então apague à mão as rodadas que não devem entrar na análise. O `analyze_results.py` recusa rodadas que não batem com o plano de `iozone_bench/plan.py`; se o plano mudar, as rodadas antigas precisam sair de `results/raw/`.

### Estrutura do repositório

```
.
├── docs/
│   └── ENUNCIADO.md        enunciado do trabalho
├── iozone_bench/           pacote: plano, execução, validação, análise e gráficos
├── results/
│   ├── raw/<fs>/           saídas brutas do IOzone (run-NNN.txt), nunca sobrescritas
│   ├── figures/            gráficos gerados pelo analyze_results.py
│   ├── summary.csv         média e desvio por sistema, operação e registro
│   └── comparison.csv      razão ext4 / FAT32
├── scripts/
│   ├── filesystems.sh      cria, monta e desmonta as imagens ext4 e FAT32 (sudo)
│   └── install_iozone.sh   baixa, confere e compila o IOzone 3.511
├── tests/                  testes e a saída real do IOzone usada como fixture
├── analyze_results.py      agrega as rodadas e gera tabelas e gráficos
├── run_benchmark.py        roda o IOzone num sistema de arquivos
├── requirements.txt        dependências Python
└── .python-version         versão do Python
```

## Documentação

- [Enunciado do trabalho](docs/ENUNCIADO.md)
- [IOzone: site oficial e documentação](https://www.iozone.org/)
- [The Google File System (Ghemawat, Gobioff e Leung, SOSP 2003)](https://research.google/pubs/the-google-file-system/)

## Autora

| Nome |
| --- |
| Rafaela Pacheco Nunes |
