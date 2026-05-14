# Respostas ao Questionário

---

## Parte 1 — Sobre o que você construiu

**1.1** O pipeline lê dois arquivos com as cobranças do mês — uma planilha Excel preenchida pela equipe e um arquivo CSV exportado do sistema do convênio —, compara os dois, identifica diferenças e consolida tudo em um único dataset. Em seguida, pega os laudos em PDF que estão espalhados na pasta com nomes inconsistentes e os renomeia para um padrão fixo que inclui CPF, nome do paciente, ID da cobrança e mês. Por fim, gera um relatório Excel com três seções (resumo, detalhamento completo e alertas) e envia por e-mail para o gestor. O que antes exigia horas de trabalho manual vira uma execução de alguns segundos.

---

**1.2** A etapa mais difícil foi o vínculo entre PDFs e cobranças. O desafio não é só encontrar o paciente certo pelo nome do arquivo — é que um mesmo paciente pode ter várias cobranças no mês com procedimentos diferentes, e o nome do PDF não deixa claro a qual pertence. Resolvi isso em três camadas: primeiro, similaridade fuzzy do nome do arquivo com os nomes dos pacientes; depois, se o paciente tem mais de uma cobrança, tento extrair uma data do nome do arquivo para cruzar com `dt_realizacao`; se ainda houver empate, comparo tokens do nome do arquivo com a descrição do procedimento (via `partial_ratio`). O maior risco era falso positivo — vincular o laudo errado. Por isso o critério de desempate por procedimento exige margem mínima de 15 pontos entre o primeiro e segundo colocado, caso contrário o arquivo fica marcado como `cobranca_ambigua` em vez de ser renomeado erroneamente.

---

**1.3** Decisões sobre divergências na reconciliação:

- **Quando o valor difere entre as fontes:** o valor de referência para o relatório é o `vl_liquido` do CSV. Para *detectar* divergência, comparo o campo `valor` do Excel com o `vl_servico` do CSV (ambos representam o valor bruto do serviço antes de glosas), com tolerância de R$ 0,50 para diferenças de arredondamento. Diferenças de `vl_liquido` são esperadas e explicadas pelas glosas — não são registradas como divergência.

- **Cobrança só no CSV:** é incorporada ao dataset consolidado normalmente (outer join), com os campos do Excel como nulos. Fica marcada como `apenas_convenio` e aparece na aba de alertas. Não é descartada porque o CSV é declarado como a fonte mais completa.

- **Grafias diferentes:** normalizei os nomes das duas fontes para o mesmo padrão (sem acento, maiúsculas, sem espaços duplos) e inverti o formato `SOBRENOME, NOME` do CSV para `NOME SOBRENOME`. O join principal é feito por `id_cobranca` / `num_guia`, não por nome — então erros de digitação no nome não impedem o match. Após o merge, comparo os nomes normalizados com `fuzz.ratio`; se a similaridade cair abaixo de 90, registro `nome_divergente` como alerta.

---

**1.4** O vínculo PDF→cobrança usa três passos em cascata:

1. **Nome do paciente:** `fuzz.WRatio` entre o stem do arquivo normalizado e os nomes dos pacientes do dataset. WRatio cobre inversão de tokens e correspondências parciais, que é comum nesses arquivos. Threshold padrão: 75.
2. **Data:** se o paciente tem mais de uma cobrança, tento extrair uma data do nome do arquivo com três padrões regex (`YYYY-MM-DD`, `DD.MM.YYYY`, `DD_MM`). Se a data bate com exatamente uma cobrança, ela é escolhida.
3. **Procedimento:** se a data não resolve, comparo tokens do nome do arquivo com `descricao_servico` + `procedimento` usando `partial_ratio`. Só aceito o resultado se o melhor score for ≥ 60 **e** a margem para o segundo colocado for ≥ 15 pontos.

O maior risco é vincular o laudo à cobrança errada quando o nome do arquivo não carrega informação suficiente. A mitigação é a regra de empate conservadora: quando não há winner claro, o arquivo recebe status `cobranca_ambigua` e não é renomeado. 107 de 324 PDFs foram renomeados com confiança; os demais ficaram como estavam e aparecem no log.

---

**1.5** Dois pontos me surpreenderam:

- **Arquivos com caracteres especiais no nome:** vários PDFs tinham caracteres como `└ú` e `├ú` (corrupção de codificação em `ã`, `é`) no nome. O Python lida com isso sem erro, mas o matching fuzzy pode perder pontos por causa dos tokens corrompidos. Resolvi usando a normalização `unicodedata.NFD` que remove diacríticos antes do matching, o que reduz o dano — mas um arquivo com nome completamente corrompido ainda pode ficar sem match.

- **CSV com campo `nome_beneficiario` no formato `SOBRENOME, NOME`:** não estava explicitado no desafio como padrão consistente, mas ao inspecionar os dados todos seguiam esse formato. Criei uma função `_invert_name` para converter antes da normalização.

---

## Parte 2 — Sobre as decisões técnicas

**2.1** Escolhi Python com pandas, openpyxl, rapidfuzz e mailtrap.

- **pandas:** manipulação de dataframes com merge, groupby e aplicação de funções é natural para esse tipo de reconciliação. Alternativa seria DuckDB ou polars para performance, mas com ~200 registros não faz diferença.
- **rapidfuzz:** implementação em C++ do algoritmo Levenshtein/Jaro-Winkler, muito mais rápido que `fuzzywuzzy` e sem dependência do `python-Levenshtein`. `WRatio` cobre os casos de nome invertido e nomes truncados que aparecem nos arquivos.
- **openpyxl:** único que permite escrever e formatar `.xlsx` sem precisar de LibreOffice instalado no servidor. Alternativa: `xlsxwriter`, mas tem API menos intuitiva para formatação condicional.
- **mailtrap:** usado como SDK direto (não SMTP genérico) porque é mais simples para testes e a configuração é só o token. Para produção com Gmail, a mudança é só trocar o `EmailSender` por uma implementação `smtplib` — está isolado na própria classe.

---

**2.2** O código está organizado em camadas por responsabilidade:

```
src/
├── pipeline.py          # orquestrador — só chama os outros módulos em ordem
├── config.py            # variáveis de ambiente e paths centralizados
├── readers/             # leitura e validação dos arquivos de entrada
├── consolidation/       # normalização, merge e detecção de divergências
├── pdf/                 # matching e renomeação dos laudos
├── report/              # construção e formatação do relatório Excel
└── email/               # envio do relatório
```

Cada módulo tem uma responsabilidade clara e pode ser testado isoladamente. O `pipeline.py` não tem lógica de negócio — só sequencia as etapas. `config.py` centraliza todos os paths e variáveis de ambiente para que nenhum módulo leia `.env` diretamente.

---

**2.3** Tratamento de erros por cenário:

- **Excel com coluna faltando:** `CobrancasInternasReader` valida o conjunto de colunas obrigatórias antes de retornar o dataframe. Se qualquer coluna estiver ausente, lança `ValueError` com a lista das colunas faltando. O pipeline captura e encerra com código 1.

- **`vl_liquido` vazio ou com texto:** `pd.to_numeric(..., errors="coerce")` converte valores inválidos para `NaN` silenciosamente. O registro ainda entra no dataset, mas com `vl_liquido = NaN`. O relatório mostra a célula em branco e o cálculo de totais ignora NaN por padrão do pandas.

- **Dois PDFs com score empatado:** `_pick_by_procedure` exige margem mínima de 15 pontos entre primeiro e segundo colocado. Se o empate impede decidir com certeza, retorna `None` e o arquivo é marcado `cobranca_ambigua` — não é renomeado. O log registra o nome do arquivo para revisão manual.

- **Pipeline rodando duas vezes sem mudança nos arquivos:** o `DataExtractor` sempre apaga e re-extrai o `data/` antes de começar. A renomeação de PDFs verifica se o destino já existe (`if target_name in self._used_targets or (pdf.parent / target_name).exists()`) e pula com status `destino_ja_existe`. O relatório é sobrescrito com os mesmos dados. Sem efeitos colaterais além disso.

---

**2.4** Para produção mensal, reforçaria:

- **Testes automatizados:** nenhum teste unitário foi escrito. No mínimo, cobriria os casos de edge do normalizer, do divergence_detector e do name_matcher com dados sintéticos.
- **Idempotência da pasta de laudos:** o pipeline assume que os PDFs em `laudos/` ainda têm os nomes originais. Na segunda execução, alguns já estão renomeados e o matcher pode se confundir. O correto seria operar sobre uma cópia dos arquivos originais ou manter os originais intocados em outra pasta.
- **Validação de schema do CSV mais robusta:** hoje valido só a presença de colunas, não tipos nem ranges de valor. Um `vl_glosa` negativo ou uma data impossível passam sem aviso.
- **Configuração de SMTP genérico:** trocar o `mailtrap` SDK por `smtplib` com suporte a TLS/STARTTLS, para não depender de um provedor específico em produção.

---

**2.5** A lógica de desempate do PDF está conservadora demais em alguns casos. Arquivos como `Bruno_Rodrigues_ELE_12_11.pdf` têm a abreviação do procedimento no nome (`ELE` = eletrocardiograma) e uma data (`12_11` = dia 12, novembro). O código extrai a data e encontra a cobrança certa — mas quando há duas cobranças na mesma data, cai para o critério de procedimento com abreviações de três letras que foram propositalmente excluídas como ruído em `_NOISE_WORDS`. O resultado é que arquivos que *poderiam* ser resolvidos corretamente ficam como `cobranca_ambigua`. Corrigiria separando o dicionário de ruído em dois: palavras que nunca identificam procedimento versus abreviações que identificam procedimento quando nenhum outro critério resolve.

---

## Parte 3 — Visão de evolução

**3.1** Para uma VPS Linux sem cloud, a evolução natural do cron seria **Airflow em modo local** (ou Prefect/Dagster como alternativa mais leve).

O cron resolve o agendamento, mas não resolve monitoramento. Se o pipeline falha às 06h30 de segunda, o gestor só descobre quando abre o e-mail e não recebe nada — ou pior, não descobre. Airflow oferece: UI web com histórico de execuções, retentativas automáticas configuráveis por etapa, alertas de falha, e a possibilidade de reprocessar só uma etapa específica sem rodar tudo. O problema concreto que resolve é visibilidade: saber que o pipeline rodou, quanto tempo demorou, e onde falhou quando algo dá errado.

Alternativa mais simples se Airflow for pesado demais para a VPS: **systemd timer** (substituto ao cron com logs integrados ao journalctl) + um script que envia alerta por e-mail/Telegram em caso de falha.

---

**3.2** Integraria o XML como uma quarta fonte, processada depois da consolidação existente.

Adicionaria um `XmlRetornoReader` que lê o XML e produz um dataframe com `num_guia`, `status` (aprovada/glosada/negada) e `motivo`. Depois do `DivergenceDetector`, um novo `RetornoEnriquecedor` faria um left join entre o dataset consolidado e esse dataframe por `id_cobranca`. Campos novos: `status_convenio`, `motivo_glosa`.

No relatório: uma coluna a mais no Detalhamento, e um novo grupo de alertas — cobranças negadas ou com glosa não prevista no dataset interno. O Resumo ganharia linha com total aprovado/glosado/negado em valor. A lógica existente não precisaria mudar; a integração seria aditiva.

---

**3.3** Estruturaria assim:

**Backend:** API REST em FastAPI (ou Flask) rodando na VPS, com banco SQLite (ou PostgreSQL se o volume crescer). O pipeline, ao invés de salvar o xlsx só no disco, também inseriria o relatório e o resumo no banco. Endpoints: `GET /relatorios?mes=2024-11`, `GET /relatorios/{id}` (download do xlsx), `GET /alertas?convenio=xxx`.

**Frontend:** SPA leve com Vue ou htmx (mais simples, sem build step). Tabela paginada de relatórios com filtros por mês, convênio e tipo de alerta. Clique para baixar o xlsx.

**Autenticação:** HTTP Basic ou JWT simples — não precisa de OAuth para um gestor interno.

A vantagem sobre envio por e-mail é o histórico consultável: hoje, para ver o relatório de dois meses atrás, é preciso procurar no e-mail. Com painel, é uma busca.

---

**3.4** Métricas que monitoraria em produção:

**Devem disparar alerta imediato:**
- Pipeline encerrou com código de saída ≠ 0 (falha total).
- Arquivos de entrada não chegaram até X horas antes do horário agendado.
- Número de registros consolidados caiu mais de 20% em relação ao mês anterior (pode indicar arquivo truncado).
- `vl_liquido` total caiu mais de 30% sem aumento proporcional de glosas (anomalia financeira).
- Nenhum PDF renomeado (pode indicar pasta errada ou arquivos com naming completamente diferente).

**Não devem disparar alerta:**
- Variação normal de quantidade de cobranças mês a mês (±10%).
- Novos pacientes aparecendo só no CSV (situação esperada — são cobranças não lançadas ainda no interno).
- PDFs com `cobranca_ambigua` — é esperado quando o nome do arquivo não tem informação suficiente; gera log, não alerta.
- Tempo de execução levemente maior (o pipeline é I/O-bound pelo PDF).

---

## Parte 4 — Uso de agentes de IA

**4.1** Sim, usei o Claude (Claude Code, via CLI) em partes específicas do desafio.

Usei principalmente para: (1) rascunhar a estrutura inicial de módulos e discutir o design da separação de responsabilidades antes de escrever; (2) revisar a lógica de desempate do `_pick_by_procedure` — sugeri o critério de margem mínima de 15 pontos depois de discutir os trade-offs com o agente; (3) depurar um edge case em que o merge outer não estava preenchendo corretamente o `id_cobranca` para registros só no CSV.

O código foi escrito por mim, mas o agente funcionou como um par de revisão — útil para validar raciocínio sem precisar de outra pessoa disponível.

---

## Parte 5 — Contexto pessoal

**5.1** Sim. Automatizei o processo de geração de relatórios semanais de um e-commerce onde trabalhei como assistente: a equipe compilava manualmente vendas de três planilhas diferentes em um relatório para o gestor toda segunda. Escrevi um script Python que lia as três planilhas, cruzava os dados por SKU e gerava o relatório formatado automaticamente. O tempo da tarefa caiu de ~2 horas para menos de 1 minuto, e os erros de cópia/cola deixaram de acontecer. Esse projeto foi meu primeiro contato com pandas e openpyxl — o desafio atual é uma versão mais complexa do mesmo problema.

---

**5.2** Com o dobro do tempo, focaria em dois pontos:

1. **Testes automatizados:** criaria fixtures com dados sintéticos cobrindo os edge cases do normalizer, do divergence_detector e principalmente do name_matcher. É a parte mais frágil do código e a que mais precisa de documentação executável.
2. **Matching de PDFs mais robusto:** investigaria uma abordagem baseada em embeddings para os casos em que o nome do arquivo não carrega nem nome do paciente de forma legível — alguns arquivos têm só abreviações ou codificação quebrada. Um modelo leve de embeddings de texto poderia recuperar mais casos do que fuzzy matching puro.

---

**5.3** A parte mais ambígua foi o critério de empate nos PDFs: o desafio pede para "nunca sobrescrever arquivo existente" mas não diz o que fazer quando o algoritmo não consegue decidir. Interpretei que a opção conservadora era não renomear e registrar no log, evitando um vínculo incorreto. Outra interpretação seria pegar a cobrança com data mais próxima ou a de maior valor — mas isso introduz heurísticas sem base clara na especificação.

Também estava implícito que o CSV poderia ter cobranças sem correspondente no Excel — o texto diz "pode ter cobranças a mais", o que confirmei nos dados (6 registros: COB192–COB197). A decisão de mantê-los no dataset em vez de descartá-los veio diretamente da declaração "o CSV é a fonte mais completa e confiável".
