<h1 align="center">Sistemas de Arquivos</h1>

<p align="center">
  <strong>Google File System por dentro e ext4 contra FAT32 medidos com o IOzone.</strong><br>
  Trabalho 3 da disciplina de Sistemas Operacionais: estudo de um sistema de arquivos distribuído e avaliação de desempenho de E/S.
</p>

<p align="center">
  <a href=".python-version"><img src="https://img.shields.io/badge/Python-3.13-2B6CB0?style=for-the-badge&amp;logo=python&amp;logoColor=white&amp;labelColor=1A365D" alt="Python 3.13"></a>
  <a href="requirements.txt"><img src="https://img.shields.io/badge/matplotlib-3.11.2-2B6CB0?style=for-the-badge&amp;labelColor=1A365D" alt="matplotlib 3.11.2"></a>
  <a href="requirements.txt"><img src="https://img.shields.io/badge/markdown-3.11.4-2B6CB0?style=for-the-badge&amp;labelColor=1A365D" alt="markdown 3.11.4"></a>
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

| Entrega | Arquivo | Fonte |
| --- | --- | --- |
| Texto (5 páginas, 3 figuras e 2 tabelas) | [docs/PARTE1_GFS.pdf](docs/PARTE1_GFS.pdf) | [docs/PARTE1_GFS.md](docs/PARTE1_GFS.md) |
| Apresentação (8 slides) | [docs/SLIDES_PARTE1.pdf](docs/SLIDES_PARTE1.pdf) | [docs/slides/parte1.html](docs/slides/parte1.html) |

As figuras ficam em [docs/figuras/](docs/figuras/): a arquitetura e o fluxo de escrita foram redesenhados em SVG a partir das Figuras 1 e 2 do artigo, e o gráfico dos micro-benchmarks é gerado por [scripts/gfs_figures.py](scripts/gfs_figures.py) com os números da seção 6.1. Todos os números do texto e dos slides vêm do artigo.

## Parte 2

O objetivo é medir a vazão de E/S de dois sistemas de arquivos com o IOzone, usando pelo menos três testes. Os sistemas avaliados são **ext4** e **FAT32**, e os testes são os três primeiros do IOzone:

| Teste (`-i`) | Relatórios do IOzone | O que mede |
| --- | --- | --- |
| 0 | escrita e reescrita | escrita sequencial de um arquivo novo e de um já existente |
| 1 | leitura e releitura | leitura sequencial intensiva |
| 2 | leitura e escrita aleatórias | acesso a posições sorteadas do arquivo |

Cada rodada usa três tamanhos de registro (4 KB, 64 KB e 1 MB) e um arquivo de 64 MB no pen drive (256 MB na bancada antiga, `wsl-loop`; ver [Abordagem](#abordagem)). A saída do IOzone é em kB/s (linha "Output is in kBytes/sec" de cada saída bruta). Os mesmos testes rodam em dois cenários, que só diferem no uso do cache de páginas:

| Cenário | Opções | O que mede |
| --- | --- | --- |
| `direct` | `-I` (O_DIRECT) | o caminho até o disco, sem o cache de páginas; o WSL desta máquina tem 3,7 GiB de RAM, então sem `-I` o arquivo de teste seria lido da memória |
| `cached` | `-e` (fsync no tempo) | o uso comum, com cache: a escrita só termina quando o `fsync` confirma os dados no disco, que é onde journaling e alocação pesam; leitura e releitura vêm do cache |

## Abordagem

Os dois sistemas de arquivos ficam em duas partições de 2 GiB do mesmo pen drive USB (SanDisk Cruzer Blade de 16 GB, ligado em USB 2.0 a 480 Mbit/s), passado do Windows ao WSL 2 pelo usbipd-win e montado direto no Linux, de modo que só o sistema de arquivos muda entre as medições: o disco, o kernel e o cache são os mesmos. Essa é a bancada `pendrive`. As medições anteriores, com os dois sistemas em imagens loop de 2 GiB no disco virtual do WSL (um SSD NVMe), ficaram como bancada `wsl-loop` para comparação. Um script em Python roda o IOzone, valida cada saída antes de aceitá-la e grava a saída bruta; outro agrega as repetições e gera as tabelas e os gráficos.

| Bancada | Onde ficam ext4 e FAT32 | Arquivo de teste | Resultados |
| --- | --- | --- | --- |
| `pendrive` | partições 1 (ext4) e 2 (FAT32) do pen drive, montadas direto | 64 MB | [`results/pendrive/`](results/pendrive/) |
| `wsl-loop` | imagens loop com O_DIRECT no disco virtual do WSL | 256 MB | [`results/wsl-loop/`](results/wsl-loop/) |
| `pendrive-invertido` (controle) | partições 1 (FAT32) e 2 (ext4) do pen drive, só o teste de escrita (`-i 0`) | 64 MB | [`results/pendrive-invertido/`](results/pendrive-invertido/) |

| Camada | Módulo | O que faz |
| --- | --- | --- |
| Plano | [`iozone_bench/plan.py`](iozone_bench/plan.py) | Testes, tamanhos, O_DIRECT, fsync, repetições, os cenários, as bancadas (com o tamanho do arquivo de cada uma) e o registro dos sistemas de arquivos (pontos de montagem) |
| Execução | [`iozone_bench/runner.py`](iozone_bench/runner.py) | Monta a linha de comando, intercala os sistemas, exige o ponto de montagem, confere se ele vem de uma partição ou de um loop conforme a bancada e grava `results/<bancada>/<cenário>/raw/<fs>/run-NNN.txt` sem sobrescrever |
| Ambiente da rodada | [`iozone_bench/environment.py`](iozone_bench/environment.py) | Lê kernel, montagem, o modo DIO do loop e o disco (fabricante, modelo e velocidade USB) para o `run-NNN.meta.json` |
| Validação | [`iozone_bench/parser.py`](iozone_bench/parser.py) | Lê a saída do `-R` e confere unidade, O_DIRECT e fsync contra o plano, combinações do plano e a concordância entre a tabela legível e o bloco Excel |
| Análise | [`iozone_bench/analysis.py`](iozone_bench/analysis.py) | Média e desvio padrão por combinação e razão ext4 / FAT32 |
| Estatística | [`iozone_bench/stats.py`](iozone_bench/stats.py) | Intervalo de confiança de 95% da razão (Welch sobre o log da razão) |
| Gráficos | [`iozone_bench/plots.py`](iozone_bench/plots.py) | Uma figura por teste (barras com eixo log, mostra o efeito do registro) e a figura da razão com intervalo (mostra a diferença entre os sistemas) |
| Ambiente | [`scripts/filesystems.sh`](scripts/filesystems.sh), [`scripts/install_iozone.sh`](scripts/install_iozone.sh) | Particiona e formata o pen drive (ou cria as imagens) e monta os dois sistemas; baixa, confere o SHA-256 e compila o IOzone |
| Documentos | [`scripts/build_pdf.py`](scripts/build_pdf.py), [`scripts/gfs_figures.py`](scripts/gfs_figures.py) | Gera os PDFs dos textos (Markdown) e dos slides (HTML) pelo Chrome ou Edge em modo headless; desenha o gráfico do GFS |

Decisões que afetam os números: cada `scripts/filesystems.sh up pendrive` apaga o pen drive e recria as duas partições, alinhadas a 4 MiB (tamanho comum do bloco de apagamento da flash), e cada `up loop` recria as duas imagens pré-alocadas; nos dois casos o ext4 é formatado sem inicialização preguiçosa, para não haver escrita em segundo plano durante a medição. No pen drive o arquivo de teste é de 64 MB porque a escrita aleatória dele fica entre 0,1 e 0,3 MiB/s: com 256 MB uma rodada do `direct` passaria de uma hora, e o tamanho não decide se o cache entra na medida: o O_DIRECT já o tira do caminho e, no `cached`, os dois tamanhos cabem na RAM. As rodadas são intercaladas (ext4, FAT32, ext4, ...) para que variações do host ao longo do tempo não favoreçam um dos dois; são 5 por sistema e cenário. Uma diferença entre os dois só é tratada como real quando o intervalo de confiança de 95% da razão não contém 1 (coluna `difere` do `comparison.csv`). Uma saída que falha na validação é guardada como `run-NNN.invalid.txt` e fica fora da análise. No FAT32, a primeira escrita do arquivo não é direta mesmo com `-I`: o `fat_direct_IO` do kernel (`fs/fat/inode.c`) devolve 0 quando a escrita aumenta o arquivo, e o kernel completa a operação pelo cache; reescrita e escrita aleatória, sobre o arquivo já existente, são diretas.

## Base implementada

O código da Parte 2 está pronto e testado: 81 testes passam (`pytest`, cerca de 3 s), com duas saídas reais do IOzone em [`tests/fixtures/`](tests/fixtures/) (uma por cenário) como menor caso conhecido. As bancadas `pendrive` e `wsl-loop` têm, em cada cenário, 5 rodadas válidas por sistema de arquivos, intercaladas (a de controle, `pendrive-invertido`, tem o mesmo só para o teste de escrita), com tabelas em `results/<bancada>/<cenário>/summary.csv` e `comparison.csv` e figuras em `results/<bancada>/<cenário>/figures/`. No SSD o sistema de arquivos quase não muda a vazão (1 das 18 razões ext4 / FAT32 com intervalo de 95% sem o 1, em cada cenário); no pen drive ele muda: 8 de 18 no `direct` e 15 de 18 no `cached`.

### Pen drive

No cenário [`direct`](results/pendrive/direct/), as leituras empatam e quem limita é o próprio pen drive (bem abaixo do que o USB 2.0 permite): de 15 a 18 MiB/s com 64 KB e 1 MB e 3,7 MiB/s com 4 KB nos dois sistemas (a única razão fora do 1 é a leitura com 1 MB, 0,94, de 0,89 a 0,99, a favor do FAT32). Na escrita sequencial com 64 KB e 1 MB o ext4 é cerca de duas vezes mais rápido: escrita de 7,0 e 9,7 MiB/s contra 3,7 e 4,8 MiB/s (razões 1,91 e 2,00) e reescrita de 12,3 e 14,5 MiB/s contra 6,6 e 6,5 MiB/s (razões 1,85, de 1,73 a 1,98, e 2,25, de 2,14 a 2,37); com 4 KB os dois empatam. A escrita aleatória é a operação mais lenta do pen drive, e com 64 KB é mais lenta que com 4 KB nos dois sistemas (0,11 e 0,14 MiB/s contra 0,17 e 0,28 MiB/s), o que mostra o custo de cada escrita fora de ordem para o controlador da flash. Nela o FAT32 vence com registros pequenos (razões 0,61 com 4 KB e 0,79 com 64 KB) e o ext4 com 1 MB (1,14; 2,0 contra 1,7 MiB/s).

No cenário [`cached`](results/pendrive/cached/), a escrita de um arquivo novo, contada até o `fsync`, é onde a diferença é maior: 15,1 MiB/s no ext4 com 64 KB e 1 MB contra 3,5 e 5,2 MiB/s no FAT32 (razões 4,33, de 3,39 a 5,53, e 2,90, de 2,64 a 3,18), e 6,0 contra 3,2 MiB/s com 4 KB (1,86). Na reescrita, sem alocação, a vantagem do ext4 cai para 1,44 a 1,83 (com 4 KB não é significativa), e na escrita aleatória para cerca de 1,1: as duas ficam perto da escrita sequencial (de 12,7 a 15,2 MiB/s) porque o cache junta as páginas sujas e o `fsync` as grava em ordem. As leituras vêm do cache de páginas (de 4,2 a 10,9 GiB/s) e as diferenças nelas, embora significativas, falam do caminho do kernel na memória, não do pen drive.

Na bancada principal o ext4 está sempre no início do pen drive e o FAT32 2 GiB adiante, e controladores de flash baratos podem tratar regiões diferentes de forma diferente. Por isso o teste de escrita foi repetido com as partições trocadas, na bancada de controle [`pendrive-invertido`](results/pendrive-invertido/) (5 rodadas intercaladas por sistema em cada cenário, com o pen drive formatado de novo). A vantagem do ext4 ao criar um arquivo se manteve: razões de 3,10 e 3,12 sem cache (64 KB e 1 MB) e de 1,62 a 4,71 com cache. Já a da reescrita com 1 MB caiu de 2,25 para 1,24 sem cache e de 1,83 para 1,17 com cache, porque o FAT32 na partição 1 reescreve a 11,8 e 12,9 MiB/s, contra 6,5 e 8,3 MiB/s na partição 2; parte dessa diferença vinha, portanto, da posição. Ressalva: a rodada 5 do `direct` foi feita cerca de duas horas depois da 4, depois de o pen drive voltar ao Windows e ser remontado sem formatar; a escrita com 1 MB do ext4 nela (14,7 MiB/s, contra 7,8 a 8,8 MiB/s nas outras) é o que alarga o intervalo dessa razão.

### SSD (imagens loop no WSL)

No cenário [`direct`](results/wsl-loop/direct/), o tamanho do registro pesa muito mais que o sistema de arquivos (leitura sequencial de 600 a 640 MiB/s com 1 MB nos dois, contra 15 a 16 MiB/s com 4 KB), e só 1 das 18 razões ext4 / FAT32 tem intervalo de 95% sem o 1: a leitura aleatória com 4 KB, 0,91 (0,825 a 0,998), no limite e a favor do FAT32. As rodadas 1 a 3 e 4 e 5 vêm de duas montagens diferentes das imagens; na segunda, a escrita de um arquivo novo com 64 KB e 1 MB caiu de 57 a 118 MiB/s para 26 a 33 MiB/s nos dois sistemas ao mesmo tempo, o que alarga os intervalos da escrita mas não favorece nenhum dos dois, porque as rodadas são intercaladas.

No cenário [`cached`](results/wsl-loop/cached/), a única diferença com intervalo sem o 1 é a escrita de um arquivo novo com 4 KB: 108 MiB/s no ext4 contra 67 MiB/s no FAT32, razão 1,60 (1,06 a 2,42); com 1 MB a razão é 1,36 (0,96 a 1,92). Na reescrita, sobre blocos já alocados, os dois empatam (razões de 0,88 a 1,01). As leituras (sequenciais e aleatórias) vêm do cache de páginas, com médias entre 2,4 e 6 GiB/s, variação alta e nenhuma diferença significativa entre os sistemas.

| Entrega | Arquivo | Fonte |
| --- | --- | --- |
| Análise dos resultados (10 páginas) | [docs/ANALISE_PARTE2.pdf](docs/ANALISE_PARTE2.pdf) | [docs/ANALISE_PARTE2.md](docs/ANALISE_PARTE2.md) |
| Apresentação (12 slides) | [docs/SLIDES_PARTE2.pdf](docs/SLIDES_PARTE2.pdf) | [docs/slides/parte2.html](docs/slides/parte2.html) |

## Tecnologias

| Parte | Tecnologias | Uso no projeto |
| --- | --- | --- |
| Linguagem | **Python 3.13** | Execução, validação, análise e gráficos. Configuração em [.python-version](.python-version). |
| Gráficos | **matplotlib 3.11.2** | Figuras de `results/<bancada>/<cenário>/figures/` e o gráfico do GFS. Versão em [requirements.txt](requirements.txt). |
| Documentos | **markdown 3.11.4**, **Chrome ou Edge** | Converte os textos em HTML e imprime textos e slides em PDF (`scripts/build_pdf.py`). |
| Testes | **pytest 9.2.0** | Testes de `tests/`. Versão em [requirements.txt](requirements.txt); configuração em [pytest.ini](pytest.ini). |
| Benchmark | **IOzone 3.511** | Medição de E/S, compilado do código-fonte oficial pelo [scripts/install_iozone.sh](scripts/install_iozone.sh). |
| Ambiente | **WSL 2 com Debian 13**, **dosfstools** | Linux onde rodam o IOzone e os sistemas ext4 e FAT32 (`mkfs.vfat` vem do dosfstools). |
| Pen drive | **usbipd-win 5.3.0** | Passa o pen drive USB do Windows para o WSL 2, que o vê como um disco comum (`/dev/sdX`). |

As dependências Python estão em [requirements.txt](requirements.txt); o resto da biblioteca usada é a padrão.

## Como executar

Pré-requisitos: Windows com WSL 2 e Debian, Python 3.13 no Debian, `gcc`, `make` e `curl`, e um pen drive que pode ser apagado. Os comandos de Python e do `filesystems.sh` rodam **dentro do WSL**, a partir da raiz do repositório.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
scripts/install_iozone.sh
sudo apt install dosfstools
```

O `install_iozone.sh` instala o executável em `~/.local/bin/iozone`; se essa pasta não estiver no PATH, aponte a variável `IOZONE` para ele ou use a opção `--iozone` do `run_benchmark.py`.

Para passar o pen drive ao WSL, instale o usbipd-win e compartilhe o pen drive, num PowerShell **como administrador** (o `BUSID` é o da linha do pen drive no `usbipd list`, ex.: `2-2`):

```powershell
winget install --exact dorssel.usbipd-win
usbipd list
usbipd bind --busid <BUSID>
```

Depois, num PowerShell comum, ligue o pen drive ao WSL (ele some do Windows enquanto estiver ligado) e, dentro do WSL, ache o disco e prepare as partições:

```powershell
usbipd attach --wsl --busid <BUSID>
```

```sh
sudo modprobe usb-storage
lsblk -o NAME,TRAN,SIZE,MODEL
sudo scripts/filesystems.sh up pendrive /dev/sdX
```

O `up pendrive` **apaga o pen drive inteiro**: ele só aceita um disco USB sem nada montado e pede que o nome do disco seja digitado para confirmar. Quando o WSL fica ocioso ele desliga, e o pen drive volta ao Windows; para continuar sem apagar o que já foi medido, repita o `usbipd attach` e rode `sudo scripts/filesystems.sh mount pendrive /dev/sdX`, que só remonta as partições. O Windows pode criar uma pasta `System Volume Information` na partição FAT32 enquanto o pen drive estiver com ele; vale apagá-la antes de continuar. Para a bancada de controle `pendrive-invertido`, prepare o pen drive com `sudo scripts/filesystems.sh up pendrive /dev/sdX --fat32-primeiro` (FAT32 na partição 1 e ext4 na 2) e use `--testbed pendrive-invertido` nos comandos abaixo; ela roda só o teste de escrita. Para medir a bancada antiga, use `sudo scripts/filesystems.sh up loop` (a coluna DIO do `losetup` deve mostrar `1` nas duas imagens) e `--testbed wsl-loop` nos comandos abaixo.

| Comando | O que faz | Saída |
| --- | --- | --- |
| `python run_benchmark.py ext4 fat32` | Roda o cenário `direct` no pen drive, nos dois sistemas, intercalados (5 rodadas por sistema; `--repetitions N` muda) | `results/pendrive/direct/raw/<fs>/run-NNN.txt` e `run-NNN.meta.json` |
| `python run_benchmark.py ext4 fat32 --scenario cached` | Roda o cenário `cached` nos dois, intercalados | `results/pendrive/cached/raw/<fs>/run-NNN.txt` e `run-NNN.meta.json` |
| `python analyze_results.py` | Valida as rodadas de cada bancada e cenário, agrega e desenha | em `results/<bancada>/<cenário>/`: `summary.csv`, `comparison.csv`, `figures/teste-<n>.png`, `figures/razao.png` |
| `python -m pytest` | Roda os testes | resultado no terminal |
| `python scripts/build_pdf.py` | Gera os PDFs dos textos e dos slides (roda no Windows, ou onde houver Chrome ou Edge; aceita uma lista de origens) | `docs/*.pdf` |
| `sudo scripts/filesystems.sh down` | Desmonta os dois sistemas (e solta os loops, na bancada `wsl-loop`) | nenhuma |

No pen drive, cada rodada do `direct` leva de 15,5 a 16 min no FAT32 e de 19 a 20,5 min no ext4 (cerca de 3 h para as 10), e cada rodada do `cached`, de 44 a 92 s; nas imagens loop, cerca de 3,5 min e de 21 a 31 s. O terminal fica parado enquanto o IOzone trabalha, e o processo precisa continuar vivo até o fim: rode num terminal próprio, não em segundo plano. A duração de cada rodada fica no `elapsed_s` do `run-NNN.meta.json`, junto com o horário de início, a linha de comando, o kernel, as opções de montagem, a coluna DIO do loop e o disco (as rodadas 1 a 3 do `direct` da bancada `wsl-loop` são anteriores aos metadados). Nenhuma saída bruta é sobrescrita: uma rodada nova recebe o próximo número livre, então apague à mão as rodadas que não devem entrar na análise. O `analyze_results.py` recusa rodadas que não batem com o plano do cenário naquela bancada (`iozone_bench/plan.py`); se o plano mudar, as rodadas antigas precisam sair de `results/<bancada>/<cenário>/raw/`.

Para devolver o pen drive ao uso normal: `sudo scripts/filesystems.sh down` no WSL, `usbipd detach --busid <BUSID>` e `usbipd unbind --busid <BUSID>` (como administrador) no Windows e, no Gerenciamento de Disco, excluir as duas partições e criar um volume FAT32 no espaço livre.

### Estrutura do repositório

```
.
├── docs/
│   ├── ENUNCIADO.md        enunciado do trabalho
│   ├── PARTE1_GFS.md       texto da Parte 1 (e o PDF gerado)
│   ├── ANALISE_PARTE2.md   análise da Parte 2 (e o PDF gerado)
│   ├── SLIDES_PARTE*.pdf   apresentações das duas partes
│   ├── figuras/            figuras do GFS (SVG e PNG)
│   └── slides/             fonte dos slides em HTML e o estilo comum
├── iozone_bench/           pacote: plano, execução, ambiente, validação, análise, estatística e gráficos
├── results/
│   └── <bancada>/            pendrive, pendrive-invertido ou wsl-loop
│       └── <cenário>/        direct ou cached
│           ├── raw/<fs>/       saídas brutas (run-NNN.txt) e metadados (run-NNN.meta.json), nunca sobrescritos
│           ├── figures/        teste-<n>.png e razao.png, gerados pelo analyze_results.py
│           ├── summary.csv     média e desvio por sistema, operação e registro
│           └── comparison.csv  razão ext4 / FAT32 com intervalo de confiança de 95%
├── scripts/
│   ├── build_pdf.py        gera os PDFs dos textos e dos slides
│   ├── gfs_figures.py      desenha o gráfico de desempenho do GFS
│   ├── filesystems.sh      particiona o pen drive (ou cria as imagens), formata, monta e desmonta ext4 e FAT32 (sudo)
│   └── install_iozone.sh   baixa, confere e compila o IOzone 3.511
├── tests/                  testes e a saída real do IOzone usada como fixture
├── analyze_results.py      agrega as rodadas e gera tabelas e gráficos
├── run_benchmark.py        roda o IOzone nos sistemas de arquivos, intercalados
├── requirements.txt        dependências Python
└── .python-version         versão do Python
```

## Documentação

- [Enunciado do trabalho](docs/ENUNCIADO.md)
- [Parte 1: texto sobre o GFS](docs/PARTE1_GFS.md) ([PDF](docs/PARTE1_GFS.pdf)) e [slides](docs/SLIDES_PARTE1.pdf)
- [Parte 2: análise dos resultados](docs/ANALISE_PARTE2.md) ([PDF](docs/ANALISE_PARTE2.pdf)) e [slides](docs/SLIDES_PARTE2.pdf)
- [IOzone: site oficial e documentação](https://www.iozone.org/)
- [The Google File System (Ghemawat, Gobioff e Leung, SOSP 2003)](https://research.google/pubs/the-google-file-system/)

## Autora

| Nome |
| --- |
| Rafaela Pacheco Nunes |
