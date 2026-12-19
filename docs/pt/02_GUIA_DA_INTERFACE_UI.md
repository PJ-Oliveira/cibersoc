# 2. Guia da Interface

## 2.1 Estado atual

A janela desktop (`cibersoc-ui`) está sendo reconstruída sobre a camada de aplicação. A janela anterior estava ligada ao modelo antigo e foi removida. Até que a nova janela exista, a linha de comando é a interface em funcionamento.

## 2.2 Sistema visual compartilhado

Os módulos que não dependem do domínio são mantidos:

- `ui/theme.py`: a paleta escura, a folha de estilos e os passos de tamanho de fonte.
- `ui/widgets.py`: botões e caixas de grupo que encurtam textos longos, e o tamanho adaptativo da janela.
- `ui/icon.py`: o emblema e o papel de parede em Full HD, exportados em cada idioma.
- `ui/markdown_renderer.py`: renderização de Markdown para os manuais.

## 2.3 Abas previstas

A nova janela mostrará o domínio em seis visões:

1. **Federação**: unidades, o seu tipo e a sua adesão a federações.
2. **Acordos**: a decisão de cada unidade sobre uma proposta, e os membros isentos após objeção.
3. **Mandatos**: delegados sorteados, a sua situação e a sua revogação.
4. **Associação produtiva**: membros, a última distribuição de excedente e a proteção dos delegados.
5. **Justiça e defesa**: laudos arbitrais e compromissos de defesa comunal.
6. **Carta e registro**: os princípios recusados e o registro cronológico.

## 2.4 Idioma

A interface segue um de três idiomas: en-GB, pt ou es. Todo texto visível ao usuário é uma chave nos três catálogos.
