# KaniHand: guia para todos os agentes

Mão da Kani: mouse e teclado em apps sem API. Borda verde mostra quando está agindo; ESC para tudo por 10 min.
Uso: MCP `kanihand_*` ou `py -3.13 D:/Kanivete/Plugins/kanihand/kanihand.py CMD [opções]`.

## Quando usar sozinho (gatilhos)
Antes de escrever "preciso que você clique/abra/aceite/copie", tente a KaniHand. Exemplos:
- Diálogo nativo do Windows travou o fluxo (Salvar como, Abrir arquivo, "Permitir?", UAC não).
- App sem API, MCP ou porta: instalador, painel de driver, OBS, Premiere sem ponte, programa antigo.
- Precisa copiar um valor que só aparece na tela de um app.
- Conferir se algo abriu/terminou num app: `print` ou `ler`.
- Navegador da web NÃO: use o KaniBrowser. Kanivete NÃO: use o MCP kanivete.

## Ordem de trabalho
1. `janelas` → achar o título.
2. `arvore --janela T` (nomes UIA). Sem nomes úteis? `ler --janela T` (OCR do Windows, ~1 s; `--motor rapido` se não achar).
3. `clicar --janela T --nome N` ou `clicar --janela T --texto X` (OCR); `digitar` (colado e conferido; `conferido:false` = não entrou; `--lento` letra a letra), `tecla --janela`, `rolar`.
4. `esperar --janela T [--nome N]` em vez de sleep.
5. `print --janela T` para conferir o resultado antes de dizer pronto.
6. `desligar` ao terminar (some a borda).

## Onde parar e chamar o Pailer
- Saída 4 = app bloqueado (banco, senha, carteira). Só ele libera: `permitir --janela X --minutos 30`.
- Login, 2FA, captcha, pagamento, enviar mensagem a terceiros, apagar dados dele.
- Saída de trava ESC: ele pediu para parar; não insista.

## Ideias anotadas (2026-12-02)
- Autonomia: gatilhos já no prompt de todos (sessao.py e regra_ferramentas.py). Próximo: hook que detecta "preciso que você clique/abra" na resposta e lembra da KaniHand.
- Destravar: o agente sem API/MCP/porta usa a KaniHand e segue; só para nos casos da seção acima.
- OCR: padrão agora é o OCR nativo do Windows (0,2 s de leitura, ~1 s total; antes 7-10 s). RapidOCR fica como `--motor rapido`. Tela repetida usa cache.
- Gravar vídeo curto do que a Kani fez; botão para o Pailer liberar app sensível.
- Animação: ponteiro vai em 90-260 ms pela distância, com leve curva e freada no alvo; onda verde no ponto do clique (overlay a 60 fps enquanto age).
- Digitar: texto colado (devolve o clipboard) e conferido no campo; janela achada mesmo se o título mudar.
