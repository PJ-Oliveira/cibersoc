# 4. Mecânica Subjacente

## 4.1 Mapa dos módulos

| Pacote | Responsabilidade |
| :--- | :--- |
| `application.workspace` | Monta a federação, executa a demonstração, mantém o registro. Sem Qt. |
| `federation.assembly` | Propostas, posições e decisões. Sem contagem. |
| `federation.mandate` | Mandatos de delegados sorteados de uma decisão adotada; revogação; conclusão. |
| `federation.network` | Unidades e federações. Adesão e saída. Recusa qualquer comando. |
| `federation.agreements` | Propõe um acordo a todas as unidades de uma federação e lê a situação de cada uma. |
| `federation.arbitration` | Painel sorteado com o consentimento das duas partes; laudo só com consentimento pleno. |
| `federation.defence` | Compromissos voluntários de defesa comunal e de ajuda mútua. |
| `lottery` | Sinal de compromisso e revelação, DRBG, raiz de Merkle, quotas de Hamilton, sorteios, período de repouso. |
| `economy.productive_association` | Membros, excedente igual, saldo a transportar, verificação de usufruto. |
| `economy.delegate_protection` | Suspensão, compensação pela renda anterior corrigida pelos preços, reintegração. |
| `knowledge` | Matrizes esparsas, relatório técnico consultivo, registro de aprendizado aberto. |
| `charter` | Os doze princípios recusados. |

## 4.2 Consentimento

`Assembly.resolve` lê as posições dos membros.

- Todo membro precisa ter uma posição. Uma rodada incompleta gera erro.
- Consentimento e reserva são vinculantes. Abstenção não é.
- Uma objeção com rodadas restantes devolve a proposta como `RETURNED_FOR_AMENDMENT`. As posições são limpas e a proposta é emendada.
- Após o limite de rodadas, os objetores ficam isentos. O estado é `ADOPTED_WITH_EXEMPTIONS`.

Uma decisão carrega um hash do seu conteúdo, para que o registro possa ser verificado depois.

## 4.3 Sorteio

`draw_by_lot` recebe o conjunto de candidatos, o número de vagas e um sinal. O sinal é de compromisso e revelação: cada fonte publica um compromisso e depois revela a sua semente. São necessárias pelo menos três fontes. A semente alimenta um gerador HMAC em modo contador. Uma etapa de amostragem por rejeição elimina o viés. O sorteio devolve uma prova com a raiz de Merkle do conjunto e do resultado, e `verify_lottery_proof` a recalcula.

## 4.4 Delegados

Um mandato só pode ser emitido de uma decisão adotada com o escopo `MANDATE`. O conjunto de candidatos são os voluntários que não estão em repouso. Um delegado sorteado num ciclo não pode ser sorteado no ciclo seguinte. A assembleia que o enviou pode revogar o mandato; nenhum outro órgão pode.

## 4.5 Excedente

`distribute_period_surplus` usa `Decimal` com arredondamento para baixo. A parcela igual por membro é o lucro líquido distribuível dividido pelo número de membros elegíveis, até o centavo. O resto passa ao período seguinte. Um período sem excedente ainda produz um recibo. O recibo carrega um hash.

## 4.6 Proteção do delegado

A suspensão registra a renda anterior e o índice de preços na entrada. A compensação é a renda anterior multiplicada pela razão entre o índice atual e o índice de entrada, sem prêmio, arredondada ao centavo. Uma tentativa de remoção antes do fim do período de estabilidade gera erro, a menos que uma falta grave seja comprovada.

## 4.7 Recusas

`count_votes` sempre gera `VotingRefusedError`. `command` sempre gera `AuthorityRefusedError`. A recusa é registrada no log com o tipo e o motivo. São os únicos dois caminhos que alguém poderia esperar que existissem, e existem para recusar.

## 4.8 Regras de código limpo

`audit_clean_code_compliance` tokeniza cada arquivo Python. Falha em qualquer comentário e em qualquer docstring. `audit_project_integrity` verifica que os arquivos obrigatórios existem.
