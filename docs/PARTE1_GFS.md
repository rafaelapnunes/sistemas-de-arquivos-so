# O Google File System (GFS)

O Google File System é o sistema de arquivos distribuído que o Google construiu no começo dos anos 2000 para guardar e processar os dados dos seus serviços. Ele foi descrito por Sanjay Ghemawat, Howard Gobioff e Shun-Tak Leung no artigo *The Google File System*, apresentado no 19º Simpósio de Princípios de Sistemas Operacionais da ACM (SOSP 2003). Na época, o maior cluster tinha centenas de terabytes em milhares de discos, espalhados por mais de mil máquinas e acessados por centenas de clientes ao mesmo tempo. Este texto resume as características, a estrutura, o funcionamento e o desempenho do GFS a partir desse artigo, que é a fonte de todos os números citados.

## 1. Características

O GFS não tenta ser um sistema de arquivos de uso geral: ele foi desenhado a partir da carga de trabalho do Google.

- **Falhas são a regra.** Os clusters usam centenas ou milhares de máquinas comuns, e a todo momento algumas estão com defeito (erros de programa, erros humanos, discos, memória, rede, energia). Detecção de erros, tolerância a falhas e recuperação automática fazem parte do projeto.
- **Arquivos enormes, que crescem por anexação.** Arquivos de vários GB são comuns. A maior parte das escritas acrescenta dados no fim do arquivo, e depois de escrito ele quase só é lido, em geral em sequência.
- **Muitos clientes anexam ao mesmo arquivo ao mesmo tempo**, como em filas produtor-consumidor, e **vazão sustentada importa mais que latência**.

Por isso, o GFS **não implementa a interface POSIX**. Além das operações usuais (criar, apagar, abrir, fechar, ler e escrever), oferece **snapshot**, que copia um arquivo ou diretório a custo baixo, e **record append**, que permite a muitos clientes anexarem registros ao mesmo arquivo, cada um gravado de forma atômica. Em troca de simplicidade e desempenho, adota um **modelo de consistência relaxado** (seção 3.3).

## 2. Estrutura

Um cluster GFS tem **um único master**, **vários chunkservers** e é acessado por **vários clientes** (Figura 1), todos máquinas Linux comuns rodando processos de usuário.

**Chunks.** Os arquivos são divididos em **chunks de 64 MB**, cada um identificado por um *handle* de 64 bits, único e imutável, atribuído pelo master. Os chunkservers guardam os chunks como arquivos comuns no Linux local, e cada chunk tem **três réplicas por padrão**, em chunkservers diferentes. O tamanho grande reduz as consultas ao master (uma consulta cobre 64 MB), permite manter conexões TCP longas com um chunkserver e diminui os metadados. A desvantagem são pontos quentes em arquivos pequenos lidos por muitos clientes, que o Google resolveu com mais réplicas para esses arquivos.

![Arquitetura do GFS](figuras/gfs-arquitetura.svg)

*Figura 1. Arquitetura do GFS (redesenhada a partir da Figura 1 do artigo).*

**Master.** O master guarda todos os metadados: o namespace, o mapeamento de cada arquivo para os seus chunks e a localização das réplicas. Ele também concede leases, coleta lixo e migra chunks, e troca mensagens de **HeartBeat** com cada chunkserver para dar instruções e recolher o estado deles. Os metadados ficam **em memória**: são **menos de 64 bytes por chunk de 64 MB**. Só o namespace e o mapeamento arquivo-chunks são persistidos, num **log de operações** replicado em outras máquinas; o master só responde a uma operação depois de gravá-la no log local e nas réplicas. **Checkpoints** periódicos, em forma de árvore B, limitam o tamanho do log e aceleram a recuperação. A localização das réplicas não é gravada: o master pergunta aos chunkservers quando inicia e quando um deles entra no cluster.

**Clientes.** O cliente é uma biblioteca ligada à aplicação. Ele fala com o master só para metadados, que guarda em cache, e **lê e escreve os dados direto nos chunkservers**: os dados nunca passam pelo master. Não há cache de dados de arquivos, porque as aplicações leem arquivos grandes em sequência.

## 3. Funcionamento

### 3.1 Leitura

O cliente converte a posição em bytes num **índice de chunk** (posição dividida por 64 MB) e envia ao master o par (nome do arquivo, índice). O master responde com o handle e a localização das réplicas, que o cliente guarda em cache. O cliente então pede o intervalo de bytes à réplica mais próxima, sem voltar ao master enquanto o cache valer.

### 3.2 Escrita: leases e fluxo de dados

Para que todas as réplicas apliquem as mutações na mesma ordem sem envolver o master em cada uma, o master concede a uma réplica um **lease** de **60 segundos**, renovável pelos HeartBeats. Essa réplica, a **primária**, define a ordem das mutações. A escrita segue sete passos (Figura 2).

![Fluxo de uma escrita no GFS](figuras/gfs-escrita.svg)

*Figura 2. Fluxo de controle e de dados de uma escrita (redesenhada a partir da Figura 2 do artigo).*

1. O cliente pergunta ao master quem tem o lease do chunk e onde estão as outras réplicas.
2. O master responde com a primária e as secundárias.
3. O cliente envia os dados a todas as réplicas, que os guardam num buffer.
4. Com todas as confirmações, o cliente envia o pedido de escrita à primária, que atribui números seriais às mutações e as aplica nessa ordem.
5. A primária repassa o pedido e a ordem às secundárias.
6. As secundárias confirmam.
7. A primária responde ao cliente; em caso de erro, o cliente repete os passos 3 a 7.

O ponto central é **separar o fluxo de dados do fluxo de controle**. Os dados são empurrados **em cadeia**: cada máquina repassa à mais próxima (estimada pelos endereços IP) assim que começa a receber, usando toda a sua banda de saída. Transferir B bytes para R réplicas leva idealmente B/T + RL (T é a vazão da rede, L a latência); com enlaces de 100 Mbps, 1 MB é distribuído em cerca de 80 ms.

### 3.3 Record append e consistência

No **record append**, o cliente informa só os dados, e o GFS os anexa **de forma atômica pelo menos uma vez**, numa posição escolhida por ele e devolvida ao cliente. Se o registro não couber no chunk atual, a primária completa o chunk com enchimento e o cliente tenta no próximo; por isso um registro tem no máximo um quarto do chunk (16 MB). Se uma réplica falhar, o cliente repete a operação, e algumas réplicas podem ficar com o registro duplicado. Uma região do arquivo é **consistente** quando todos os clientes veem os mesmos dados, em qualquer réplica, e **definida** quando, além disso, veem por inteiro o que a mutação escreveu:

| Resultado da mutação | Escrita | Record append |
| --- | --- | --- |
| Sucesso, sem concorrência | definida | definida, intercalada com inconsistente |
| Sucessos concorrentes | consistente, mas indefinida | definida, intercalada com inconsistente |
| Falha | inconsistente | inconsistente |

*Tabela 1. Estado de uma região depois de uma mutação (Tabela 1 do artigo).*

As aplicações convivem com isso preferindo anexar a sobrescrever e gravando registros com checksum e identificador único, para descartar enchimento e duplicatas na leitura.

### 3.4 Operações do master e tolerância a falhas

- **Snapshot** por *copy-on-write*: o master revoga os leases e duplica só os metadados; um chunk só é copiado, localmente no próprio chunkserver, na primeira escrita depois do snapshot.
- **Réplicas em racks diferentes**, para sobreviver à perda de um rack inteiro. Quando um chunk perde réplicas, o master o copia de novo, com prioridade para os mais desfalcados.
- **Coleta de lixo preguiçosa**: apagar um arquivo só o renomeia para um nome oculto; ele é removido depois de **três dias**. Réplicas desatualizadas são detectadas por um **número de versão** do chunk, aumentado a cada lease.
- **Recuperação rápida e masters sombra**: master e chunkservers voltam em segundos depois de qualquer parada, e *shadow masters* oferecem acesso somente de leitura enquanto o master está fora.
- **Integridade**: cada chunk é dividido em blocos de **64 KB, cada um com checksum de 32 bits**, conferido pelo chunkserver antes de cada leitura.

## 4. Desempenho

**Micro-benchmarks.** O cluster de teste tinha um master, duas réplicas do master, 16 chunkservers e 16 clientes (Pentium III de 1,4 GHz, 2 GB de memória, Ethernet de 100 Mbps), com servidores e clientes em dois switches ligados por 1 Gbps. Esse enlace limita a vazão agregada a 125 MB/s, e a rede de cada cliente a 12,5 MB/s.

![Vazão agregada nos micro-benchmarks do GFS](figuras/gfs-desempenho.png)

*Figura 3. Vazão agregada com 1 e com 16 clientes (números da seção 6.1 do artigo). As linhas tracejadas são os limites da rede.*

- **Leitura**: 10 MB/s com um cliente (80% do limite) e 94 MB/s com 16 (75% de 125 MB/s). A eficiência cai porque mais clientes passam a disputar os mesmos chunkservers.
- **Escrita**: 6,3 MB/s com um cliente e 35 MB/s com 16, cerca de metade do limite de 67 MB/s (cada byte é gravado em 3 dos 16 chunkservers). Os autores atribuem a perda à pilha de rede, que não combina bem com o envio em cadeia.
- **Record append** ao mesmo arquivo: 6,0 MB/s com um cliente e 4,8 MB/s com 16, limitado pela rede dos chunkservers do último chunk. Como as aplicações escrevem em muitos arquivos ao mesmo tempo, isso não é problema na prática.

**Clusters em produção.**

| Característica | Cluster A (pesquisa) | Cluster B (produção) |
| --- | --- | --- |
| Chunkservers | 342 | 227 |
| Espaço em disco usado | 55 TB de 72 TB | 155 TB de 180 TB |
| Arquivos / chunks | 735 mil / 992 mil | 737 mil / 1,55 milhão |
| Metadados no master | 48 MB | 60 MB |
| Leitura / escrita (último minuto) | 583 MB/s / 1 MB/s | 380 MB/s / 101 MB/s |
| Operações no master (último minuto) | 325 por segundo | 533 por segundo |

*Tabela 2. Dois clusters em produção (Tabelas 2 e 3 do artigo).*

Esses números explicam por que o master único não é gargalo: com dezenas de TB de dados, os metadados ocupam dezenas de MB e cabem na memória, e o master atende centenas de operações por segundo enquanto os dados trafegam a centenas de MB/s sem passar por ele. Na recuperação, ao desligar um chunkserver do cluster B com cerca de 15.000 chunks (600 GB), todos foram recriados em **23,2 minutos**, a 440 MB/s. Ao desligar dois chunkservers, os 266 chunks que ficaram com uma só réplica voltaram a ter duas em até **2 minutos**.

## 5. Conclusão

O GFS mostra como projetar um sistema de arquivos a partir da carga real em vez da interface tradicional. Chunks grandes, um master único só para metadados, dados que nunca passam por ele, leases e consistência relaxada permitem alta vazão agregada e tolerância a falhas com máquinas baratas. O custo aparece fora desse padrão: arquivos pequenos geram pontos quentes, as aplicações lidam com duplicatas, e o master único concentra todo o namespace. O GFS inspirou o HDFS, do Hadoop, que adota a mesma arquitetura de um servidor de metadados e vários servidores de dados.

## Referências

- GHEMAWAT, S.; GOBIOFF, H.; LEUNG, S.-T. The Google File System. In: *Proceedings of the 19th ACM Symposium on Operating Systems Principles (SOSP '03)*. Bolton Landing, NY: ACM, 2003. Disponível em: <https://research.google/pubs/the-google-file-system/>.
- SHVACHKO, K.; KUANG, H.; RADIA, S.; CHANSLER, R. The Hadoop Distributed File System. In: *Proceedings of the 26th IEEE Symposium on Mass Storage Systems and Technologies (MSST)*. IEEE, 2010.
