# 3. Manual de Operação

## 3.1 Instalação

```bash
uv sync --all-extras --all-groups
```

É necessário Python 3.12, 3.13 ou 3.14.

## 3.2 Executar a demonstração

```bash
uv run cibersoc-sim --locale pt
```

O comando monta uma federação de quatro comunas e uma associação produtiva com 320 cidadãos sintéticos, executa a demonstração e imprime o registro. O registro mostra, em ordem:

1. um acordo na federação regional, em que uma comuna objeta e depois consente após uma emenda, uma unidade decide com isenções após objeção persistente, e a associação produtiva registra uma reserva;
2. delegados sorteados para uma comuna e para a associação produtiva, com a prova verificada;
3. a revogação de um delegado e a conclusão do ciclo;
4. a reintegração do delegado da associação produtiva à renda anterior;
5. aprendizado registrado no registro aberto;
6. um compromisso de defesa comunal e um compromisso de ajuda mútua com outra comuna;
7. um laudo arbitral após uma objeção e uma emenda;
8. um relatório técnico consultivo sobre um plano;
9. a distribuição igual do excedente entre os membros;
10. duas recusas explícitas: a contagem de cédulas, e uma federação que tenta comandar uma unidade.

Os números são entradas ilustrativas.

## 3.3 Idiomas

`--locale` aceita `en-GB`, `pt` ou `es`. O relatório e o registro são traduzidos. As razões de recusa vêm em inglês.

## 3.4 Verificar o código

```bash
uv run pyright src/cibersoc
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_clean_code_compliance as a; print(a(Path('src/cibersoc')))"
```

O primeiro comando verifica os tipos do pacote. O segundo confirma que o código não tem comentários nem docstrings.

## 3.5 Executar os testes

```bash
QT_QPA_PLATFORM=offscreen uv run pytest
```

A suíte cobre todos os módulos com objetos reais, sem mocks. O comando passa somente quando a cobertura de linhas e ramos é de 100%.

## 3.6 Verificação de integridade

`audit_project_integrity` verifica que os arquivos obrigatórios existem e não estão vazios, incluindo os quatro manuais em cada idioma.

## 3.7 Janela desktop

```bash
uv run cibersoc-ui
```

A janela abre em en-GB e executa a demonstração na inicialização. Ela precisa de um display; em máquina sem tela, defina `QT_QPA_PLATFORM=offscreen` para renderizá-la sem um.
