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

Cada rodada usa um arquivo de 256 MB e três tamanhos de registro (4 KB, 64 KB e 1 MB). A saída do IOzone é em kB/s (linha "Output is in kBytes/sec" de cada saída bruta). Os mesmos testes rodam em dois cenários, que só diferem no uso do cache de páginas:

| Cenário | Opções | O que mede |
| --- | --- | --- |
| `direct` | `-I` (O_DIRECT) | o caminho até o disco, sem o cache de páginas; o WSL desta máquina tem 3,7 GiB de RAM, então sem `-I` um arquivo de 256 MB seria lido da memória |
| `cached` | `-e` (fsync no tempo) | o uso comum, com cache: a escrita só termina quando o `fsync` confirma os dados no disco, que é onde journaling e alocação pesam; leitura e releitura vêm do cache |

## Abordagem

Os dois sistemas de arquivos ficam em imagens de 2 GiB do mesmo tamanho, criadas no mesmo disco do WSL 2 e montadas como dispositivos loop com O_DIRECT, de modo que só o sistema de arquivos muda entre as medições: o disco, o kernel e o cache são os mesmos. Um script em Python roda o IOzone, valida cada saída antes de aceitá-la e grava a saída bruta; outro agrega as repetições e gera as tabelas e os gráficos.

| Camada | Módulo | O que faz |
| --- | --- | --- |
| Plano | [`iozone_bench/plan.py`](iozone_bench/plan.py) | Testes, tamanhos, O_DIRECT, fsync, repetições, os cenários e o registro dos sistemas de arquivos (pontos de montagem) |
| Execução | [`iozone_bench/runner.py`](iozone_bench/runner.py) | Monta a linha de comando, intercala os sistemas, exige o ponto de montagem e grava `results/<cenário>/raw/<fs>/run-NNN.txt` sem sobrescrever |
| Ambiente da rodada | [`iozone_bench/environment.py`](iozone_bench/environment.py) | Lê kernel, montagem e o modo DIO do loop para o `run-NNN.meta.json` |
| Validação | [`iozone_bench/parser.py`](iozone_bench/parser.py) | Lê a saída do `-R` e confere unidade, O_DIRECT e fsync contra o plano, combinações do plano e a concordância entre a tabela legível e o bloco Excel |
| Análise | [`iozone_bench/analysis.py`](iozone_bench/analysis.py) | Média e desvio padrão por combinação e razão ext4 / FAT32 |
| Estatística | [`iozone_bench/stats.py`](iozone_bench/stats.py) | Intervalo de confiança de 95% da razão (Welch sobre o log da razão) |
| Gráficos | [`iozone_bench/plots.py`](iozone_bench/plots.py) | Uma figura por teste (barras com eixo log, mostra o efeito do registro) e a figura da razão com intervalo (mostra a diferença entre os sistemas) |
| Ambiente | [`scripts/filesystems.sh`](scripts/filesystems.sh), [`scripts/install_iozone.sh`](scripts/install_iozone.sh) | Cria e monta as imagens; baixa, confere o SHA-256 e compila o IOzone |

Decisões que afetam os números: cada `scripts/filesystems.sh up` recria as duas imagens pré-alocadas, e o ext4 é formatado sem inicialização preguiçosa, para não haver escrita em segundo plano durante a medição. As rodadas são intercaladas (ext4, FAT32, ext4, ...) para que variações do host ao longo do tempo não favoreçam um dos dois; são 5 por sistema e cenário. Uma diferença entre os dois só é tratada como real quando o intervalo de confiança de 95% da razão não contém 1 (coluna `difere` do `comparison.csv`). Uma saída que falha na validação é guardada como `run-NNN.invalid.txt` e fica fora da análise. No FAT32, a primeira escrita do arquivo não é direta mesmo com `-I`: o `fat_direct_IO` do kernel (`fs/fat/inode.c`) devolve 0 quando a escrita aumenta o arquivo, e o kernel completa a operação pelo cache; reescrita e escrita aleatória, sobre o arquivo já existente, são diretas.

## Base implementada

O código da Parte 2 está pronto e testado: 67 testes passam (`pytest`, cerca de 10 s), com duas saídas reais do IOzone em [`tests/fixtures/`](tests/fixtures/) (uma por cenário) como menor caso conhecido. Os dois cenários têm 5 rodadas válidas por sistema de arquivos, intercaladas, com tabelas em `results/<cenário>/summary.csv` e `comparison.csv` e figuras em `results/<cenário>/figures/`.

No cenário [`direct`](results/direct/), o tamanho do registro pesa muito mais que o sistema de arquivos (leitura sequencial de 600 a 640 MiB/s com 1 MB nos dois, contra 15 a 16 MiB/s com 4 KB), e só 1 das 18 razões ext4 / FAT32 tem intervalo de 95% sem o 1: a leitura aleatória com 4 KB, 0,91 (0,825 a 0,998), no limite e a favor do FAT32. As rodadas 1 a 3 e 4 e 5 vêm de duas montagens diferentes das imagens; na segunda, a escrita de um arquivo novo com 64 KB e 1 MB caiu de 57 a 118 MiB/s para 26 a 33 MiB/s nos dois sistemas ao mesmo tempo, o que alarga os intervalos da escrita mas não favorece nenhum dos dois, porque as rodadas são intercaladas.

No cenário [`cached`](results/cached/), a única diferença com intervalo sem o 1 é a escrita de um arquivo novo com 4 KB: 108 MiB/s no ext4 contra 67 MiB/s no FAT32, razão 1,60 (1,06 a 2,42); com 1 MB a razão é 1,36 (0,96 a 1,92). Na reescrita, sobre blocos já alocados, os dois empatam (razões de 0,88 a 1,01). As leituras (sequenciais e aleatórias) vêm do cache de páginas, com médias entre 2,4 e 6 GiB/s, variação alta e nenhuma diferença significativa entre os sistemas.

Em desenvolvimento: o texto e a apresentação sobre o GFS (Parte 1) e a análise escrita dos resultados da Parte 2.

## Tecnologias

| Parte | Tecnologias | Uso no projeto |
| --- | --- | --- |
| Linguagem | **Python 3.13** | Execução, validação, análise e gráficos. Configuração em [.python-version](.python-version). |
| Gráficos | **matplotlib 3.11.2** | Figuras de `results/<cenário>/figures/`. Versão em [requirements.txt](requirements.txt). |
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
| `python run_benchmark.py ext4 fat32` | Roda o cenário `direct` nos dois, intercalados (5 rodadas por sistema; `--repetitions N` muda) | `results/direct/raw/<fs>/run-NNN.txt` e `run-NNN.meta.json` |
| `python run_benchmark.py ext4 fat32 --scenario cached` | Roda o cenário `cached` nos dois, intercalados | `results/cached/raw/<fs>/run-NNN.txt` e `run-NNN.meta.json` |
| `python analyze_results.py` | Valida as rodadas de cada cenário, agrega e desenha | em `results/<cenário>/`: `summary.csv`, `comparison.csv`, `figures/teste-<n>.png`, `figures/razao.png` |
| `python -m pytest` | Roda os testes | resultado no terminal |
| `sudo scripts/filesystems.sh down` | Desmonta as imagens | nenhuma |

Cada rodada do cenário `direct` leva cerca de 3,5 min (de 197 a 212 s nas rodadas 4 e 5) e cada rodada do `cached`, de 21 a 31 s; o terminal fica parado enquanto o IOzone trabalha. A duração de cada rodada fica no `elapsed_s` do `run-NNN.meta.json`, junto com o horário de início, a linha de comando, o kernel, as opções de montagem e a coluna DIO do loop (as rodadas 1 a 3 do `direct` são anteriores aos metadados). Nenhuma saída bruta é sobrescrita: uma rodada nova recebe o próximo número livre, então apague à mão as rodadas que não devem entrar na análise. O `analyze_results.py` recusa rodadas que não batem com o plano do cenário em `iozone_bench/plan.py`; se o plano mudar, as rodadas antigas precisam sair de `results/<cenário>/raw/`.

### Estrutura do repositório

```
.
├── docs/
│   └── ENUNCIADO.md        enunciado do trabalho
├── iozone_bench/           pacote: plano, execução, ambiente, validação, análise, estatística e gráficos
├── results/
│   └── <cenário>/          direct ou cached
│       ├── raw/<fs>/       saídas brutas (run-NNN.txt) e metadados (run-NNN.meta.json), nunca sobrescritos
│       ├── figures/        teste-<n>.png e razao.png, gerados pelo analyze_results.py
│       ├── summary.csv     média e desvio por sistema, operação e registro
│       └── comparison.csv  razão ext4 / FAT32 com intervalo de confiança de 95%
├── scripts/
│   ├── filesystems.sh      cria, monta e desmonta as imagens ext4 e FAT32 (sudo)
│   └── install_iozone.sh   baixa, confere e compila o IOzone 3.511
├── tests/                  testes e a saída real do IOzone usada como fixture
├── analyze_results.py      agrega as rodadas e gera tabelas e gráficos
├── run_benchmark.py        roda o IOzone nos sistemas de arquivos, intercalados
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
