# 2. Guia da Interface

## 2.1 Estado atual

A janela desktop (`cibersoc-ui`) mostra a federação depois que a demonstração foi executada. O botão **Executar demonstração** a executa de novo e atualiza todas as abas. O seletor de idioma troca a janela inteira entre en-GB, pt e es.

## 2.2 Sistema visual compartilhado

Os módulos que não dependem do domínio são mantidos:

- `ui/theme.py`: a paleta escura, a folha de estilos e os passos de tamanho de fonte.
- `ui/widgets.py`: botões e caixas de grupo que encurtam textos longos, e o tamanho adaptativo da janela.
- `ui/icon.py`: o emblema e o papel de parede em Full HD, exportados em cada idioma.
- `ui/markdown_renderer.py`: renderização de Markdown para os manuais.

## 2.3 Abas

1. **Federação**: unidades, o seu tipo, o número de membros e as federações a que cada uma adere.
2. **Acordos**: a decisão de cada unidade sobre o acordo regional, e quantos membros ficam isentos após objeção.
3. **Mandatos**: delegados sorteados, a assembleia que enviou cada um, a sua situação e os seus ciclos.
4. **Associação e consequências**: a última distribuição de excedente da associação produtiva, e o relatório técnico consultivo sobre um plano.
5. **Justiça e defesa**: laudos arbitrais, e os compromissos de defesa comunal e de ajuda mútua.
6. **Carta e registro**: os princípios recusados e o registro cronológico.

## 2.4 Idioma

A interface segue um de três idiomas: en-GB, pt ou es. Todo texto visível ao usuário é uma chave nos três catálogos.
