# ESPECTRO

**Projeto independente — candidato de desenvolvimento (P27). Não instalado, não homologado como produto final.**

## Escopo funcional e arquitetura

Natureza: Laboratório/motor universal de ondas.

Design e fluxo: Painel de espectros, forma de onda, eixo tempo/frequência, comparação e filtros de visualização; selecionar domínio e unidades. Dados originais imutáveis.

Arquitetura de código e contratos: espectro/{signal_io,units,spectral_analysis,compare,visualization,report}; adaptadores por domínio e validade. Não confundir representação similar com equivalência física.

Motores, reuso e integrações: ORFEU, MRC, SUTIL, MATÉRIA, ROBOFICINA; METRON para medições.

Etapas/dependências de execução futura: Sinais sintéticos seguros > áudio autorizado e medições passivas > motores de comparação > APIs internas.

Testes e critério de aceite: Frequências sintéticas, unidade/escala, ruído, resolução e erro, export e proveniência. Não desenvolver técnicas de exposição perigosa, armas ou estimulação.

Vistas propostas: P27-T01 Sinal e espectro  |  P27-T02 Comparação de espectros  |  P27-T03 Proveniência & exportação  |  Índice

## Evidência anterior e limites

Inventário R3 v6, 31/12/2026: R1 45 unitarios,14 smoke R1,36 tons,100 estimacoes ruido

Offline numerico/sintetico sem capturar, monitorar, audio, dispositivos. ZIP Library so metadata.

Manifesto público potencial: fonte local verificada arquivo por arquivo; ZIP do inventário apenas metadata Library..

## Publicação e dependências

Esta seleção preserva apenas fontes textuais próprias revisadas, testes e fixtures sintéticas identificadas. Exclui executáveis, imagens, dados privados, capturas, provas locais, backups e fornecedores com aprovação pública pendente. Não equivale ao pacote executável completo; executar apenas em ambiente de desenvolvimento auditado. Nenhuma nova suíte foi executada nesta triagem.


## R2 — distribuição pública independente e comparação por faixa

- O núcleo roda com Python, NumPy e SciPy sem o pacote privado de fornecedores;
  estatísticas locais usam média e desvio amostral NumPy. O recibo distingue a
  indisponibilidade do ORFEU nesta distribuição; não simula uma referência nativa.
  Se componentes nativos forem fornecidos/licenciados, o caminho anterior permanece.
- O ícone ausente não impede abrir a interface: identificação textual, sem imagem inventada.
- Na comparação escolha os dois limites opcionais em Hz. A faixa usa os centros
  dos bins efetivamente comparáveis, sem interpolação; exige ao menos dois bins.
  Soma discreta PSD × espaçamento não é integração contínua nem equivalência física.
  Os recibos identificam a faixa pedida e verificação recalcula exatamente a seleção.
- Recibos com pico reenvelopado, índice errado ou metadados inconsistentes agora são recusados.
- Execute `python -m unittest discover -s tests -v` e `python app.py`.
  Somente fixtures numéricas próprias, sem áudio, captura de sensores, monitoramento ou rede.
