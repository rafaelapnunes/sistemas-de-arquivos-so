# Análise dos resultados da Parte 2: ext4 contra FAT32 com o IOzone

Trabalho 3 de Sistemas Operacionais. Este texto descreve o que foi medido, como foi medido e o que os números mostram sobre a vazão de E/S do ext4 e do FAT32. As tabelas completas estão em `results/<bancada>/<cenário>/summary.csv` (média e desvio) e `comparison.csv` (razão com intervalo de confiança), e as figuras em `results/<bancada>/<cenário>/figures/`. Como reproduzir está no [README](../README.md#como-executar).

## 1. O que foi medido

O enunciado pede a avaliação de desempenho de E/S de dois sistemas de arquivos com o IOzone, com pelo menos três testes. Os sistemas são o **ext4**, o padrão do Linux, e o **FAT32**, o formato usual de pen drives e cartões de memória. Eles representam projetos opostos:

| Aspecto | ext4 | FAT32 |
| --- | --- | --- |
| Mapa dos blocos do arquivo | árvore de extents (trechos contíguos descritos por início e tamanho) | lista encadeada de clusters na FAT (uma entrada por cluster de 4 KiB), com duas cópias da tabela |
| Alocação | atrasada (delayed allocation): no uso com cache, os blocos só são escolhidos na hora de gravar, já sabendo o tamanho do trecho | imediata: cada cluster é reservado na FAT no momento do `write` |
| Consistência | journal de metadados (modo ordered) | nenhuma; uma queda pode deixar a FAT inconsistente |
| Metadados e permissões | inodes, dono, permissões, datas com nanossegundos | entrada de diretório de 32 bytes, sem dono nem permissões; arquivo de no máximo 4 GiB |

O IOzone é um benchmark de sistemas de arquivos que cria um arquivo de teste, executa sobre ele uma sequência de operações de E/S escolhidas por parâmetro e informa a vazão de cada uma. Foram usados os três primeiros testes do IOzone, que geram seis relatórios:

| Teste (`-i`) | Relatórios | O que mede |
| --- | --- | --- |
| 0 | escrita e reescrita | escrita sequencial de um arquivo novo (com alocação) e de um já existente (sem alocação) |
| 1 | leitura e releitura | leitura sequencial intensiva |
| 2 | leitura e escrita aleatórias | acesso a posições sorteadas do arquivo |

Cada teste roda com três tamanhos de registro (4 KB, 64 KB e 1 MB), em dois cenários:

- **`direct`** (`-I`, O_DIRECT): as operações vão direto ao dispositivo, sem o cache de páginas do kernel. Mede o caminho até o disco.
- **`cached`** (`-e`, `fsync` no tempo): o uso comum, com cache, mas a escrita só é dada como terminada quando o `fsync` confirma os dados no disco. As leituras, feitas logo depois da escrita, vêm do cache.

## 2. Ambiente e método

**Máquina:** notebook com Intel Core i7-1165G7 (4 núcleos, 8 threads) e 7,7 GiB de RAM, com Windows 11. O IOzone 3.511 (compilado do código-fonte oficial) roda no WSL 2 com Debian 13, kernel Linux 6.18.33.2, que recebe 8 CPUs e 3,7 GiB de RAM.

**Bancadas:** a mesma medição foi feita em dois discos. Em cada bancada, ext4 e FAT32 têm o mesmo tamanho (2 GiB) e ficam no mesmo disco, de modo que só o sistema de arquivos muda entre eles.

| Bancada | Disco | Onde ficam ext4 e FAT32 | Arquivo de teste |
| --- | --- | --- | --- |
| `pendrive` (principal) | pen drive SanDisk Cruzer Blade de 16 GB, em USB 2.0 (480 Mbit/s), sem cache de escrita, passado ao WSL pelo usbipd-win | partições 1 e 2 do pen drive, alinhadas a 4 MiB, montadas direto | 64 MB |
| `wsl-loop` (comparação) | SSD NVMe Samsung de 256 GB, através do disco virtual do WSL | imagens de 2 GiB montadas como dispositivos loop com O_DIRECT | 256 MB |
| `pendrive-invertido` (controle) | o mesmo pen drive, só com o teste de escrita (`-i 0`) | partições trocadas: FAT32 na 1 e ext4 na 2 | 64 MB |

O arquivo é menor no pen drive porque a escrita aleatória dele fica entre 0,1 e 0,3 MiB/s: com 256 MB, uma rodada do `direct` passaria de uma hora. Isso não muda o que é medido. No `direct`, o O_DIRECT já tira o cache do caminho; no `cached`, os dois tamanhos cabem na RAM.

**Repetições e ordem:** 5 rodadas por sistema de arquivos, bancada e cenário, intercaladas (ext4, FAT32, ext4, ...), para que variações do computador ao longo do tempo afetem os dois igualmente. Cada `filesystems.sh up` formata os dois sistemas do zero, e o ext4 é criado sem inicialização preguiçosa, para não escrever em segundo plano durante a medição. No pen drive, as 20 rodadas levaram cerca de 3 h 15 min: de 15,5 a 20,5 min cada uma no `direct` e de 44 a 92 s no `cached`. As 20 rodadas de controle, só com o teste de escrita, levaram cerca de 30 min.

**Linha de comando.** Cada rodada executa exatamente uma destas linhas (registradas também no `run-NNN.meta.json`), com o arquivo de teste dentro do sistema de arquivos avaliado (`/mnt/iozone/ext4` ou `/mnt/iozone/fat32`):

| Cenário | Comando |
| --- | --- |
| `direct` | `iozone -i 0 -i 1 -i 2 -s 65536k -r 4k -r 64k -r 1024k -I -R -f /mnt/iozone/<fs>/iozone.tmp` |
| `cached` | `iozone -i 0 -i 1 -i 2 -s 65536k -r 4k -r 64k -r 1024k -e -R -f /mnt/iozone/<fs>/iozone.tmp` |

As opções são: `-i` escolhe os testes (0, 1 e 2), `-s` o tamanho do arquivo (64 MB no pen drive; `262144k` no SSD), `-r` cada tamanho de registro, `-I` liga o O_DIRECT, `-e` inclui o `fsync` (e o `fflush`) no tempo, `-R` gera o relatório em formato de planilha, que o script usa para conferir a tabela legível, e `-f` indica o arquivo de teste.

**Validação:** cada saída do IOzone é conferida antes de ser aceita: unidade, uso ou não de O_DIRECT e de `fsync`, todas as combinações do plano presentes, e a tabela legível batendo com o bloco de números do `-R`. Junto de cada saída fica um `run-NNN.meta.json` com horário, duração, linha de comando, kernel, opções de montagem e o disco usado.

**Estatística:** para cada operação e registro, a comparação é a razão entre as médias, ext4 / FAT32 (acima de 1, o ext4 é mais rápido). O intervalo de confiança de 95% vem do teste de Welch sobre o logaritmo da razão. Uma diferença só é considerada real quando o intervalo não contém 1; nas tabelas, esses casos estão em **negrito**. Os limites têm duas casas decimais, exceto quando ficam a menos de 0,005 de 1: aí aparecem com três (ex.: 1,004), para não parecerem iguais a 1. A vazão é dada em MiB/s ou GiB/s: o IOzone informa kB/s, que na prática são KiB/s.

## 3. Resultados no pen drive

### 3.1 Sem cache (`direct`)

| Operação | Registro | ext4 | FAT32 | Razão ext4 / FAT32 (IC 95%) |
| --- | --- | --- | --- | --- |
| Escrita | 4 KB | 1,5 ± 0,1 MiB/s | 1,4 ± 0,0 MiB/s | 1,08 (0,98 a 1,18) |
| Escrita | 64 KB | 7,0 ± 2,7 MiB/s | 3,7 ± 0,2 MiB/s | **1,91 (1,18 a 3,08)** |
| Escrita | 1 MB | 9,7 ± 2,8 MiB/s | 4,8 ± 0,1 MiB/s | **2,00 (1,39 a 2,88)** |
| Reescrita | 4 KB | 1,9 ± 0,1 MiB/s | 1,9 ± 0,1 MiB/s | 1,03 (0,95 a 1,11) |
| Reescrita | 64 KB | 12,3 ± 0,6 MiB/s | 6,6 ± 0,3 MiB/s | **1,85 (1,73 a 1,98)** |
| Reescrita | 1 MB | 14,5 ± 0,6 MiB/s | 6,5 ± 0,2 MiB/s | **2,25 (2,14 a 2,37)** |
| Leitura | 4 KB | 3,7 ± 0,0 MiB/s | 3,7 ± 0,0 MiB/s | 0,99 (0,98 a 1,01) |
| Leitura | 64 KB | 15,1 ± 0,9 MiB/s | 15,4 ± 1,4 MiB/s | 0,98 (0,88 a 1,10) |
| Leitura | 1 MB | 16,7 ± 0,6 MiB/s | 17,7 ± 0,6 MiB/s | **0,94 (0,89 a 0,99)** |
| Releitura | 4 KB | 3,7 ± 0,0 MiB/s | 3,7 ± 0,0 MiB/s | 1,00 (0,98 a 1,02) |
| Releitura | 64 KB | 14,9 ± 0,6 MiB/s | 15,1 ± 1,4 MiB/s | 0,99 (0,88 a 1,10) |
| Releitura | 1 MB | 16,6 ± 0,8 MiB/s | 17,3 ± 0,9 MiB/s | 0,96 (0,89 a 1,03) |
| Leitura aleatória | 4 KB | 3,7 ± 0,1 MiB/s | 3,7 ± 0,1 MiB/s | 1,00 (0,98 a 1,03) |
| Leitura aleatória | 64 KB | 14,9 ± 0,8 MiB/s | 15,2 ± 1,2 MiB/s | 0,98 (0,89 a 1,09) |
| Leitura aleatória | 1 MB | 17,3 ± 0,5 MiB/s | 17,2 ± 0,6 MiB/s | 1,01 (0,96 a 1,05) |
| Escrita aleatória | 4 KB | 0,17 ± 0,02 MiB/s | 0,28 ± 0,01 MiB/s | **0,61 (0,54 a 0,68)** |
| Escrita aleatória | 64 KB | 0,11 ± 0,00 MiB/s | 0,14 ± 0,00 MiB/s | **0,79 (0,75 a 0,82)** |
| Escrita aleatória | 1 MB | 2,0 ± 0,1 MiB/s | 1,7 ± 0,1 MiB/s | **1,14 (1,07 a 1,22)** |

Figuras: [escrita](../results/pendrive/direct/figures/teste-0.png), [leitura](../results/pendrive/direct/figures/teste-1.png), [acesso aleatório](../results/pendrive/direct/figures/teste-2.png) e [razões com intervalo](../results/pendrive/direct/figures/razao.png).

![Razão ext4 / FAT32 no pen drive, sem cache](../results/pendrive/direct/figures/razao.png)

**Leituras: empate.** As leituras sequenciais, as releituras e as leituras aleatórias dão a mesma vazão nos dois sistemas. A única exceção é a leitura com 1 MB, 6% mais rápida no FAT32, com o intervalo encostando no 1. Ler um arquivo já gravado e contíguo exige do sistema de arquivos pouco mais que traduzir posições do arquivo em blocos do disco, e o resto do caminho (kernel, USB, pen drive) é o mesmo para os dois. Leitura sequencial e aleatória também empatam entre si: a memória flash não tem cabeça de leitura para mover, então ler fora de ordem não custa mais caro.

**O tamanho do registro pesa mais que o sistema de arquivos.** Com 4 KB, a leitura fica em 3,7 MiB/s; com 1 MB, em cerca de 17 MiB/s. 3,7 MiB/s em blocos de 4 KiB são cerca de 950 operações por segundo, ou seja, uns 1,05 ms por pedido. Esse custo fixo de cada pedido (passar pelo USB e pelo controlador do pen drive) domina quando o pedido é pequeno. Os pedidos grandes chegam ao dispositivo em partes de até 120 KiB, o limite (`max_sectors_kb`) do driver `usb-storage`. Mesmo assim, 17 MiB/s fica bem abaixo dos 35 a 40 MB/s que o USB 2.0 permite na prática, então o limite é o próprio pen drive.

**Escrita sequencial: o ext4 é cerca de duas vezes mais rápido com registros grandes.** Com 64 KB e 1 MB, o ext4 escreve um arquivo novo a 7,0 e 9,7 MiB/s e reescreve a 12,3 e 14,5 MiB/s; o FAT32 fica em 3,7 a 6,6 MiB/s nos dois casos. As razões vão de 1,85 a 2,25, e os intervalos da reescrita são estreitos (de 1,73 a 2,37). Com 4 KB os dois empatam, porque aí o custo de cada pedido domina tudo. A escrita de arquivo novo varia mais no ext4 (desvio de 2,7 a 2,8 MiB/s) e por isso tem intervalos largos: a rodada 5 do `direct`, feita duas horas depois das outras, deu 14,7 MiB/s com 1 MB, contra 7,8 a 8,8 MiB/s nas demais.

**Escrita aleatória: o gargalo do pen drive.** Com 4 KB e 64 KB, a escrita aleatória fica entre 0,11 e 0,28 MiB/s: de 13 a 22 vezes mais lenta que a leitura com 4 KB e de 100 a 140 vezes mais lenta com 64 KB. Com 64 KB ela é ainda mais lenta que com 4 KB, nos dois sistemas. Isso vem da memória flash, não do sistema de arquivos. A flash não regrava uma página no lugar: ela apaga blocos inteiros (de alguns MiB) e grava páginas em sequência. Uma escrita fora de ordem obriga o controlador a copiar o resto do bloco para outro lugar antes de apagar, e pen drives baratos têm pouca memória para adiar esse trabalho. Nessa operação o FAT32 vence com registros pequenos (64% mais rápido com 4 KB e 27% com 64 KB), e o ext4 vence com 1 MB (14%).

### 3.2 Com cache e `fsync` (`cached`)

| Operação | Registro | ext4 | FAT32 | Razão ext4 / FAT32 (IC 95%) |
| --- | --- | --- | --- | --- |
| Escrita | 4 KB | 6,0 ± 0,5 MiB/s | 3,2 ± 0,4 MiB/s | **1,86 (1,59 a 2,18)** |
| Escrita | 64 KB | 15,1 ± 0,2 MiB/s | 3,5 ± 0,7 MiB/s | **4,33 (3,39 a 5,53)** |
| Escrita | 1 MB | 15,1 ± 0,1 MiB/s | 5,2 ± 0,4 MiB/s | **2,90 (2,64 a 3,18)** |
| Reescrita | 4 KB | 13,5 ± 1,7 MiB/s | 10,4 ± 2,9 MiB/s | 1,30 (0,93 a 1,83) |
| Reescrita | 64 KB | 15,1 ± 0,2 MiB/s | 10,5 ± 3,0 MiB/s | **1,44 (1,01 a 2,04)** |
| Reescrita | 1 MB | 15,2 ± 0,3 MiB/s | 8,3 ± 0,4 MiB/s | **1,83 (1,73 a 1,93)** |
| Leitura | 4 KB | 4,3 ± 0,4 GiB/s | 4,8 ± 0,2 GiB/s | 0,90 (0,80 a 1,00) |
| Leitura | 64 KB | 4,2 ± 0,7 GiB/s | 6,5 ± 0,2 GiB/s | **0,64 (0,53 a 0,79)** |
| Leitura | 1 MB | 4,7 ± 0,7 GiB/s | 5,5 ± 0,1 GiB/s | 0,86 (0,71 a 1,04) |
| Releitura | 4 KB | 6,5 ± 0,1 GiB/s | 4,7 ± 0,2 GiB/s | **1,40 (1,33 a 1,46)** |
| Releitura | 64 KB | 10,6 ± 0,3 GiB/s | 5,7 ± 0,2 GiB/s | **1,86 (1,79 a 1,93)** |
| Releitura | 1 MB | 8,7 ± 0,7 GiB/s | 5,1 ± 0,3 GiB/s | **1,70 (1,54 a 1,88)** |
| Leitura aleatória | 4 KB | 5,4 ± 0,3 GiB/s | 4,2 ± 0,1 GiB/s | **1,30 (1,22 a 1,39)** |
| Leitura aleatória | 64 KB | 10,9 ± 0,4 GiB/s | 6,5 ± 0,3 GiB/s | **1,69 (1,60 a 1,78)** |
| Leitura aleatória | 1 MB | 8,8 ± 0,3 GiB/s | 5,4 ± 0,1 GiB/s | **1,64 (1,57 a 1,71)** |
| Escrita aleatória | 4 KB | 14,2 ± 1,3 MiB/s | 12,7 ± 0,4 MiB/s | **1,12 (1,004 a 1,25)** |
| Escrita aleatória | 64 KB | 15,2 ± 0,2 MiB/s | 13,7 ± 1,0 MiB/s | **1,11 (1,01 a 1,21)** |
| Escrita aleatória | 1 MB | 15,2 ± 0,2 MiB/s | 13,8 ± 0,9 MiB/s | **1,10 (1,02 a 1,19)** |

Figuras: [escrita](../results/pendrive/cached/figures/teste-0.png), [leitura](../results/pendrive/cached/figures/teste-1.png), [acesso aleatório](../results/pendrive/cached/figures/teste-2.png) e [razões com intervalo](../results/pendrive/cached/figures/razao.png).

![Escrita sequencial no pen drive, com cache e fsync](../results/pendrive/cached/figures/teste-0.png)

**Escrita de arquivo novo: a maior diferença do trabalho.** Com cache, o ext4 escreve um arquivo novo até o `fsync` a 15,1 MiB/s com 64 KB e 1 MB, e o FAT32 a 3,5 e 5,2 MiB/s: razões de 4,33 e 2,90, com intervalos bem afastados do 1. Com 4 KB a vantagem cai para 1,86. Os 15,1 MiB/s do ext4 parecem ser o teto do pen drive para escrita sequencial: é a mesma vazão da reescrita direta com 1 MB (14,5 MiB/s) e não depende do registro. Isso combina com a alocação atrasada. Os `write` só copiam dados para o cache, e quando o `fsync` manda gravar, o ext4 já sabe o tamanho do arquivo e reserva poucos trechos contíguos (extents) de uma vez, gerando uma gravação sequencial longa. O FAT32 reserva cada cluster de 4 KiB no momento do `write`, encadeia os clusters na FAT e mantém duas cópias da tabela no começo da partição. Na gravação, os dados se misturam com atualizações da FAT longe deles, o tipo de acesso que a flash faz mal (ver a escrita aleatória acima). Essa explicação vem do projeto dos dois sistemas; a ordem real das escritas no pen drive não foi registrada.

**Reescrita: diferença menor.** Sem alocação, a vantagem do ext4 cai para 1,44 com 64 KB e 1,83 com 1 MB (com 4 KB não é significativa). O FAT32 também melhora bastante em relação à escrita de arquivo novo (de 3,5 para 10,5 MiB/s com 64 KB), o que reforça que a alocação de clusters é a parte cara para ele.

**Escrita aleatória com cache: quase igual à sequencial.** Ao contrário do `direct`, aqui a escrita aleatória fica entre 12,7 e 15,2 MiB/s, perto da escrita sequencial, com o ext4 só 10% a 12% à frente. O teste reescreve posições sorteadas de um arquivo que cabe todo no cache: o cache junta as páginas alteradas, e o `fsync` as manda ao disco em ordem de posição. O dispositivo recebe uma gravação praticamente sequencial. É o melhor exemplo, nestes dados, de como o cache de páginas esconde o padrão de acesso do programa.

**Leituras: medem a memória, não o pen drive.** As leituras vêm do cache, a 4,2 a 10,9 GiB/s, centenas de vezes mais que o pen drive. As diferenças entre os sistemas aqui são grandes e significativas (o ext4 relê 1,4 a 1,9 vez mais rápido, e o FAT32 vence a primeira leitura com 64 KB), mas falam do caminho do kernel na memória: buscar páginas no cache e copiá-las para o programa. Uma explicação possível, não verificada aqui, é que a partir do Linux 6.16 o ext4 guarda arquivos no cache em folios grandes (várias páginas por entrada), o que reduz o trabalho por byte lido, enquanto o FAT32 continua com páginas de 4 KiB.

### 3.3 Controle: partições invertidas (`pendrive-invertido`)

Na bancada principal, o ext4 fica sempre no início do pen drive e o FAT32 2 GiB adiante. Para separar o efeito do sistema de arquivos do efeito da posição, o teste de escrita (`-i 0`) foi repetido com as partições trocadas: o pen drive foi formatado de novo, com o FAT32 na partição 1 e o ext4 na 2, e cada cenário teve outra vez 5 rodadas intercaladas por sistema. A tabela compara as razões ext4 / FAT32 nas duas posições.

| Cenário | Operação | Registro | ext4 na partição 1 (principal) | FAT32 na partição 1 (controle) |
| --- | --- | --- | --- | --- |
| `direct` | Escrita | 4 KB | 1,08 (0,98 a 1,18) | 1,08 (0,92 a 1,26) |
| `direct` | Escrita | 64 KB | **1,91 (1,18 a 3,08)** | **3,10 (2,19 a 4,40)** |
| `direct` | Escrita | 1 MB | **2,00 (1,39 a 2,88)** | **3,12 (2,63 a 3,69)** |
| `direct` | Reescrita | 4 KB | 1,03 (0,95 a 1,11) | 0,96 (0,87 a 1,07) |
| `direct` | Reescrita | 64 KB | **1,85 (1,73 a 1,98)** | **2,07 (1,69 a 2,54)** |
| `direct` | Reescrita | 1 MB | **2,25 (2,14 a 2,37)** | **1,24 (1,16 a 1,33)** |
| `cached` | Escrita | 4 KB | **1,86 (1,59 a 2,18)** | **1,62 (1,58 a 1,66)** |
| `cached` | Escrita | 64 KB | **4,33 (3,39 a 5,53)** | **4,71 (4,33 a 5,13)** |
| `cached` | Escrita | 1 MB | **2,90 (2,64 a 3,18)** | **2,96 (2,83 a 3,09)** |
| `cached` | Reescrita | 4 KB | 1,30 (0,93 a 1,83) | 1,19 (0,94 a 1,51) |
| `cached` | Reescrita | 64 KB | **1,44 (1,01 a 2,04)** | **1,14 (1,01 a 1,29)** |
| `cached` | Reescrita | 1 MB | **1,83 (1,73 a 1,93)** | **1,17 (1,03 a 1,34)** |

Figuras do controle: [sem cache](../results/pendrive-invertido/direct/figures/teste-0.png) e [com cache](../results/pendrive-invertido/cached/figures/teste-0.png).

**A vantagem do ext4 ao criar arquivos não vem da posição.** Com as partições trocadas, ela se mantém ou cresce: 3,10 e 3,12 sem cache (64 KB e 1 MB) e 4,71 e 2,96 com cache. O FAT32 escreve um arquivo novo na mesma faixa nas duas posições (de 3,2 a 4,8 MiB/s sem cache e de 3,2 a 5,0 MiB/s com cache), e o ext4 chega a cerca de 15 MiB/s também na partição 2 (14,8 MiB/s com 1 MB sem cache, em todas as rodadas). Essa é a diferença mais sólida do trabalho e vem do sistema de arquivos.

**A vantagem na reescrita com 1 MB vem em parte da posição.** Na partição 1, o FAT32 reescreve com 1 MB a 11,8 MiB/s sem cache e a 12,9 MiB/s com cache, contra 6,5 e 8,3 MiB/s na partição 2, enquanto o ext4 fica perto de 15 MiB/s nas duas posições. A razão cai de 2,25 para 1,24 sem cache e de 1,83 para 1,17 com cache, mas continua acima de 1. Com 64 KB sem cache a vantagem do ext4 não muda (2,07), e com cache ela cai de 1,44 para 1,14. Logo, parte da diferença na reescrita medida na bancada principal se deve ao lugar do pen drive em que cada sistema está, e não ao sistema em si; o restante continua a favor do ext4. As rodadas de controle foram feitas em outro dia e com o pen drive formatado de novo, o que também pode contribuir para a mudança.

## 4. Comparação com o SSD (bancada `wsl-loop`)

No SSD, o sistema de arquivos quase não muda a vazão: só 1 das 18 razões tem intervalo sem o 1 em cada cenário. No `direct` é a leitura aleatória com 4 KB, 0,91 (0,825 a 0,998), no limite; no `cached`, a escrita de arquivo novo com 4 KB, 1,60 (1,06 a 2,42). As tabelas completas estão no [apêndice](#apêndice-resultados-no-ssd).

| Medida (`direct`) | Pen drive | SSD | SSD / pen drive |
| --- | --- | --- | --- |
| Leitura sequencial, 1 MB | 16,7 a 17,7 MiB/s | 599 a 636 MiB/s | cerca de 36× |
| Leitura sequencial, 4 KB | 3,7 MiB/s | 15,2 a 16,1 MiB/s | cerca de 4× |
| Escrita aleatória, 4 KB | 0,17 a 0,28 MiB/s | 11,2 a 11,8 MiB/s | de 40 a 70× |
| Reescrita, 1 MB | 6,5 a 14,5 MiB/s | 92 a 104 MiB/s | de 7 a 14× |

Três pontos se destacam:

1. **O mesmo par de sistemas de arquivos se comporta de forma diferente conforme o disco.** No SSD, que regrava blocos rapidamente e tem cache e paralelismo internos, o jeito como cada sistema organiza dados e metadados quase não aparece. No pen drive, onde cada escrita fora de ordem custa caro, ele passa a ser decisivo: de 2 a 4 vezes na escrita.
2. **O tamanho do registro importa nos dois discos, mas por razões em parte diferentes.** No SSD, a leitura com 4 KB fica em 15 MiB/s (cerca de 0,25 ms por pedido, somando o disco virtual do WSL e o loop) contra mais de 600 MiB/s com 1 MB. No pen drive, o custo fixo por pedido é quatro vezes maior (cerca de 1 ms).
3. **A diferença na escrita de arquivo novo com cache aparece nos dois discos, sempre a favor do ext4.** No SSD ela só é significativa com 4 KB (1,60), mas com 1 MB a razão é 1,36 (0,96 a 1,92). No pen drive ela chega a 4,33. A alocação é o ponto em que os dois projetos mais diferem, e o disco lento amplifica essa diferença.

## 5. Limitações

- **A posição das partições pesa na reescrita.** O controle com as partições trocadas (seção 3.3) mostrou que a escrita de arquivo novo não depende da posição, mas a reescrita do FAT32 com 1 MB é bem mais rápida no início do pen drive. Controladores de flash baratos podem tratar regiões diferentes de forma diferente, e alguns otimizam justamente o início, onde a FAT costuma ficar. O controle só repetiu o teste de escrita; leituras e acesso aleatório não foram medidos com as partições trocadas.
- **A causa da diferença na reescrita direta só foi identificada em parte.** No `direct`, a reescrita não aloca nada e mesmo assim o FAT32 fica com metade da vazão. Uma verificação à parte, fora do IOzone e não guardada no repositório, mostrou que os dois sistemas mandam ao pen drive pedidos do mesmo tamanho (cerca de 112 KiB). Uma reescrita de 32 MB com `dd` deu vazões próximas (10,9 MiB/s no ext4 e 10,1 MiB/s no FAT32). Então a diferença não vem só do tamanho dos pedidos. O controle da seção 3.3 mostra que, com registros de 1 MB, a posição das partições explica boa parte dela, mas não com 64 KB; o restante pode depender do estado em que a sequência de testes do IOzone deixa o pen drive.
- **A rodada 5 do `direct` foi feita depois de uma pausa.** O WSL desligou entre as rodadas 4 e 5; o pen drive voltou ao Windows e foi remontado sem formatar, cerca de duas horas depois. Os valores dessa rodada são coerentes com os outros, exceto a escrita de arquivo novo do ext4 com 1 MB, que saiu mais alta e alarga o intervalo dessa razão.
- **No FAT32, a escrita de arquivo novo não é direta mesmo com `-I`.** No kernel, o `fat_direct_IO` (`fs/fat/inode.c`) recusa O_DIRECT quando a escrita aumenta o arquivo, e a operação é completada pelo cache e gravada em seguida. A reescrita e a escrita aleatória, sobre o arquivo já existente, são diretas. A linha "Escrita" do `direct` compara, portanto, caminhos um pouco diferentes.
- **Ambiente virtualizado.** O Linux roda no WSL 2, e o pen drive chega a ele por USB/IP (usbipd-win), que encapsula o tráfego USB numa conexão de rede local com o Windows. Esse caminho é o mesmo para os dois sistemas, mas aumenta o custo de cada pedido; as vazões absolutas num Linux nativo seriam um pouco maiores.
- **Um único pen drive, um único SSD.** Os resultados descrevem estes dispositivos. Outros pen drives, com outros controladores, podem ter outro comportamento na escrita aleatória.

## 6. Conclusão

No SSD, ext4 e FAT32 têm desempenho equivalente em quase todos os testes: o disco é rápido o bastante para que as diferenças de projeto entre os dois não apareçam. No pen drive, as leituras continuam empatadas, mas a escrita separa os dois. O ext4 escreve de 1,9 a 2,3 vezes mais rápido sem cache, e de 2,9 a 4,3 vezes mais rápido ao criar um arquivo com cache e `fsync`, onde a alocação atrasada e os extents produzem gravações sequenciais longas e a alocação cluster a cluster do FAT32 não. Com as partições trocadas, a vantagem ao criar arquivos se manteve (3,1 vezes sem cache e de 1,6 a 4,7 vezes com cache), enquanto a da reescrita com 1 MB caiu para cerca de 1,2, porque parte dela vinha da posição no pen drive. O FAT32 só vence na escrita aleatória direta com registros pequenos, uma operação em que os dois ficam abaixo de 0,3 MiB/s.

Para quem grava muitos dados em mídia flash simples, o ext4 rendeu mais. Mesmo assim, o FAT32 segue como formato padrão de pen drives porque é lido por praticamente qualquer sistema, não por desempenho. Fora a escolha do sistema de arquivos, dois fatores pesaram tanto quanto ela ou mais: o tamanho do registro (até 5 vezes no pen drive e 40 vezes no SSD, na leitura) e o padrão de acesso (a escrita aleatória direta no pen drive é de 13 a 140 vezes mais lenta que a leitura com o mesmo registro). O cache de páginas esconde boa parte disso, a ponto de transformar uma escrita aleatória numa sequencial.

## Apêndice: resultados no SSD

### Sem cache (`direct`), arquivo de 256 MB

| Operação | Registro | ext4 | FAT32 | Razão ext4 / FAT32 (IC 95%) |
| --- | --- | --- | --- | --- |
| Escrita | 4 KB | 11,1 ± 4,2 MiB/s | 10,0 ± 3,0 MiB/s | 1,11 (0,67 a 1,82) |
| Escrita | 64 KB | 54,3 ± 22,0 MiB/s | 48,3 ± 20,3 MiB/s | 1,12 (0,62 a 2,05) |
| Escrita | 1 MB | 68,0 ± 33,6 MiB/s | 69,7 ± 40,3 MiB/s | 0,98 (0,44 a 2,14) |
| Reescrita | 4 KB | 10,5 ± 1,7 MiB/s | 13,0 ± 3,5 MiB/s | 0,80 (0,57 a 1,13) |
| Reescrita | 64 KB | 73,6 ± 3,7 MiB/s | 76,7 ± 8,8 MiB/s | 0,96 (0,83 a 1,10) |
| Reescrita | 1 MB | 103,7 ± 10,9 MiB/s | 92,2 ± 5,4 MiB/s | 1,13 (0,99 a 1,28) |
| Leitura | 4 KB | 15,2 ± 2,1 MiB/s | 16,1 ± 2,7 MiB/s | 0,95 (0,75 a 1,19) |
| Leitura | 64 KB | 107,8 ± 42,4 MiB/s | 93,9 ± 7,6 MiB/s | 1,15 (0,71 a 1,86) |
| Leitura | 1 MB | 635,5 ± 89,8 MiB/s | 598,8 ± 37,9 MiB/s | 1,06 (0,89 a 1,26) |
| Releitura | 4 KB | 14,7 ± 3,1 MiB/s | 14,9 ± 4,1 MiB/s | 0,98 (0,68 a 1,41) |
| Releitura | 64 KB | 86,0 ± 4,0 MiB/s | 135,4 ± 51,6 MiB/s | 0,64 (0,40 a 1,02) |
| Releitura | 1 MB | 604,3 ± 67,8 MiB/s | 643,4 ± 44,0 MiB/s | 0,94 (0,82 a 1,08) |
| Leitura aleatória | 4 KB | 6,0 ± 0,2 MiB/s | 6,6 ± 0,5 MiB/s | **0,91 (0,825 a 0,998)** |
| Leitura aleatória | 64 KB | 80,3 ± 4,9 MiB/s | 82,5 ± 5,9 MiB/s | 0,97 (0,88 a 1,07) |
| Leitura aleatória | 1 MB | 480,7 ± 17,3 MiB/s | 511,4 ± 92,1 MiB/s | 0,94 (0,75 a 1,17) |
| Escrita aleatória | 4 KB | 11,8 ± 2,2 MiB/s | 11,2 ± 2,5 MiB/s | 1,05 (0,77 a 1,41) |
| Escrita aleatória | 64 KB | 72,2 ± 5,2 MiB/s | 76,2 ± 5,9 MiB/s | 0,95 (0,85 a 1,06) |
| Escrita aleatória | 1 MB | 97,1 ± 5,9 MiB/s | 99,4 ± 5,9 MiB/s | 0,98 (0,90 a 1,07) |

As rodadas 1 a 3 e 4 e 5 vêm de duas montagens diferentes das imagens. Na segunda, a escrita de arquivo novo com 64 KB e 1 MB caiu de 57 a 118 MiB/s para 26 a 33 MiB/s nos dois sistemas ao mesmo tempo, o que explica os desvios altos dessa linha; como as rodadas são intercaladas, isso não favorece nenhum dos dois.

### Com cache e `fsync` (`cached`), arquivo de 256 MB

| Operação | Registro | ext4 | FAT32 | Razão ext4 / FAT32 (IC 95%) |
| --- | --- | --- | --- | --- |
| Escrita | 4 KB | 107,8 ± 36,4 MiB/s | 67,4 ± 10,4 MiB/s | **1,60 (1,06 a 2,42)** |
| Escrita | 64 KB | 102,0 ± 25,4 MiB/s | 94,1 ± 26,7 MiB/s | 1,08 (0,73 a 1,60) |
| Escrita | 1 MB | 105,9 ± 29,4 MiB/s | 77,8 ± 12,3 MiB/s | 1,36 (0,96 a 1,92) |
| Reescrita | 4 KB | 121,7 ± 31,0 MiB/s | 120,4 ± 27,1 MiB/s | 1,01 (0,71 a 1,44) |
| Reescrita | 64 KB | 113,2 ± 21,2 MiB/s | 128,8 ± 19,9 MiB/s | 0,88 (0,68 a 1,13) |
| Reescrita | 1 MB | 114,0 ± 11,1 MiB/s | 127,6 ± 9,6 MiB/s | 0,89 (0,79 a 1,02) |
| Leitura | 4 KB | 2,9 ± 0,7 GiB/s | 3,0 ± 1,2 GiB/s | 0,97 (0,59 a 1,61) |
| Leitura | 64 KB | 3,5 ± 1,8 GiB/s | 4,4 ± 0,3 GiB/s | 0,81 (0,43 a 1,51) |
| Leitura | 1 MB | 2,8 ± 1,4 GiB/s | 3,7 ± 1,1 GiB/s | 0,75 (0,39 a 1,41) |
| Releitura | 4 KB | 3,2 ± 1,0 GiB/s | 2,6 ± 0,7 GiB/s | 1,20 (0,77 a 1,87) |
| Releitura | 64 KB | 5,4 ± 2,9 GiB/s | 4,1 ± 0,6 GiB/s | 1,32 (0,68 a 2,54) |
| Releitura | 1 MB | 4,8 ± 2,0 GiB/s | 3,9 ± 0,7 GiB/s | 1,22 (0,72 a 2,05) |
| Leitura aleatória | 4 KB | 2,6 ± 1,1 GiB/s | 2,4 ± 0,8 GiB/s | 1,09 (0,63 a 1,90) |
| Leitura aleatória | 64 KB | 6,0 ± 2,4 GiB/s | 5,1 ± 1,1 GiB/s | 1,18 (0,72 a 1,93) |
| Leitura aleatória | 1 MB | 5,3 ± 1,7 GiB/s | 4,5 ± 0,8 GiB/s | 1,19 (0,80 a 1,77) |
| Escrita aleatória | 4 KB | 106,5 ± 20,4 MiB/s | 120,5 ± 7,8 MiB/s | 0,88 (0,70 a 1,12) |
| Escrita aleatória | 64 KB | 112,9 ± 17,9 MiB/s | 118,5 ± 12,9 MiB/s | 0,95 (0,78 a 1,17) |
| Escrita aleatória | 1 MB | 139,5 ± 11,9 MiB/s | 123,9 ± 25,7 MiB/s | 1,13 (0,87 a 1,45) |
