"""WhatsApp Web pela aba da Kani do KaniBrowser (logado com a conta do Pailer), barato e conferido.

  py -3.13 wa.py ler --conversa "camila studio" [--n 20] [--transcrever]
  py -3.13 wa.py galeria --conversa X --id ID [--album] [--max 80] --pasta P --nome pref   (fotos E vídeos do álbum, seta direita)
  py -3.13 wa.py varrer --conversa X --transcrever [--n 300] [--desde AAAA-MM-DD] [--de-quem nome] [--tipo-msg link,imagem] [--busca termo] [--json]
      varredura: cada mensagem com quem, data, hora, tipo, links, áudio/arquivo; salva .md e .json em D:/Kanivete/KaniBrowser/wa_varreduras
  py -3.13 wa.py conversas [--busca termo]
  py -3.13 wa.py arquivo --conversa "camila studio" [--nome proposta] [--pasta P]   (baixa o documento, inclusive MP4 enviado como arquivo; imprime o caminho)
  py -3.13 wa.py midia --conversa "camila studio" --tipo video --duracao 1:10 --saida a.mp4   (vídeo pela duração; --tipo foto = a última foto)
  py -3.13 wa.py demanda --conversa "X" --cliente "oficina produtiva" --titulo "VÍDEOS 17-11" [--peca reels] [--data hoje|AAAA-MM-DD|tudo] [--n 60]   (cria a pasta da demanda no padrão do cliente e baixa as mídias do dia)
  py -3.13 wa.py enviar --conversa "CLAUDE CODE" --texto "linha 1\\nlinha 2"
  py -3.13 wa.py enviar --conversa X --arquivo v.mp4 [--texto legenda] [--sim] [--comprimir] [--documento]   (vídeo acima de 16 MB vai como arquivo)
      saída 0 = enviado, 1 = não enviado, 3 = incerto: olhar a conversa antes de reenviar
      Travas (29/11, 3 mensagens duplicadas em grupo de cliente): aba à frente antes de enviar; legenda conferida e prévia
      com 1 item; diário wa_envios.json bloqueia repetir o mesmo envio (24 h arquivo, 15 min texto) salvo --reenviar.

Abre o navegador e o WhatsApp sozinho se preciso. --conversa aceita parte do nome, sem acento nem emoji ("camila studio"
acha "Camila 🧿 Studio"); se não está na lista, usa a busca do WhatsApp. Confere o cabeçalho antes de ler/colar (nunca
manda para outra conversa).
ler: uma linha por mensagem — hora, quem (Eu/nome), texto; áudio vira [áudio 1:08] e, com --transcrever, o texto falado
(Parakeet pt-BR local, no processador; guardado em D:/Kanivete/KaniBrowser/wa_audios/<id>.txt: a 2ª leitura é grátis).
Atenção: transcrever TOCA o áudio (mudo) no WhatsApp: o áudio de quem mandou fica marcado como ouvido.
Mandar só com o ok do Pailer.
"""
import argparse, base64, json, os, re, subprocess, sys, time, unicodedata
from urllib.parse import urlsplit

from kb import chamar

sys.stdout.reconfigure(encoding="utf-8")
PASTA_AUD = os.path.join(os.path.splitdrive(os.path.abspath(__file__))[0] + os.sep, "Kanivete", "KaniBrowser", "wa_audios")
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "CANIVETE DO PAILER")
PORTA = 9222
ABA_WA = None
LIMITE_VIDEO = 16 * 1024 * 1024
SEM_MARCA_ARQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wa_sem_marca.json")   # textos que a Kani mandou sem marca (link p/ encaminhar ao cliente)


def registrar_sem_marca(texto):
    """--sem-marca: guarda o texto para o ouvinte (wa_comando.da_kani) não tratar como pedido."""
    try:
        lst = json.load(open(SEM_MARCA_ARQ, encoding="utf-8"))
    except Exception:
        lst = []
    lst = (lst + [texto.strip()])[-200:]
    json.dump(lst, open(SEM_MARCA_ARQ, "w", encoding="utf-8"), ensure_ascii=False)


MARCA_KANI = "🟢 *KANI*:"   # o que a Kani manda no grupo KaniCode começa com isto: o ouvinte (wa_comando.py) não trata como pedido

# normalizar no JS igual ao Python: sem acento, sem emoji/símbolo, minúsculo, espaços simples
NORM = r"""const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();"""
CABEC = """const cab = () => { const h = document.querySelector('#main header'); return h ? h.innerText.split(String.fromCharCode(10))[0].trim() : ''; };"""

ABRIR = """(async () => {
  NORMCAB
  const q = %s, palavras = q.split(' ');
  if (norm(cab()) === q) return {ok: 1, titulo: cab()};
  const nota = t => { const n = norm(t); return n === q ? 3 : n.startsWith(q) ? 2 : palavras.every(p => n.includes(p)) ? 1 : 0; };
  const achar = () => { let m = null, b = 0;
    for (const s of document.querySelectorAll('#pane-side span[title]')) { const v = nota(s.getAttribute('title')); if (v > b) { b = v; m = s; } }
    return m; };
  let alvo = achar(), inp = document.querySelector('#side input[role=textbox]');
  if (!alvo && inp) {
    const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    inp.focus(); set.call(inp, %s); inp.dispatchEvent(new Event('input', {bubbles: true}));
    for (let i = 0; i < 15 && !(alvo = achar()); i++) await new Promise(r => setTimeout(r, 300));
  }
  if (!alvo) return {erro: 'conversa não encontrada'};
  const titulo = alvo.getAttribute('title').trim();
  const r = alvo.getBoundingClientRect(), o = {bubbles: true, cancelable: true, view: window, clientX: r.x + 5, clientY: r.y + 5, button: 0};
  for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'])
    alvo.dispatchEvent(t.startsWith('pointer') ? new PointerEvent(t, o) : new MouseEvent(t, o));
  for (let i = 0; i < 25; i++) {
    await new Promise(r => setTimeout(r, 300));
    if (norm(cab()) === norm(titulo)) {
      if (inp && inp.value) { const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
        set.call(inp, ''); inp.dispatchEvent(new Event('input', {bubbles: true})); }
      return {ok: 1, titulo};
    }
  }
  return {erro: 'não abriu a conversa'};
})()"""

# foto de perfil grande: abre "Dados do contato/grupo", clica na foto (visualizador em 640 px), copia pelo canvas e fecha tudo
FOTO = """(async () => {
  const z = ms => new Promise(r => setTimeout(r, ms));
  const fechar = () => { for (const b of document.querySelectorAll('[aria-label="Fechar"], [data-icon="x-viewer"], [data-icon="close"]')) (b.closest('button,[role=button]') || b).click(); };
  const h = document.querySelector('#main header'); if (!h) return {erro: 'conversa não aberta'};
  (h.querySelector('[role=button]') || h).click();
  let bt = null;
  for (let i = 0; i < 20 && !bt; i++) { await z(250);
    bt = [...document.querySelectorAll('button')].find(b => { const r = b.getBoundingClientRect(); return r.width >= 90 && r.height >= 90 && r.x > innerWidth * 0.4 && r.y < 300; }); }
  if (!bt) { fechar(); return {erro: 'sem foto de perfil (ou a pessoa esconde a foto)'}; }
  bt.click();
  let im = null;
  for (let i = 0; i < 20 && !im; i++) { await z(300); im = [...document.querySelectorAll('img')].find(x => x.naturalWidth > 200 && x.complete); }
  if (!im) { fechar(); return {erro: 'a foto grande não abriu'}; }
  const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
  c.getContext('2d').drawImage(im, 0, 0); const url = c.toDataURL('image/jpeg', 0.95);
  fechar(); await z(600); fechar();
  return {ok: 1, w: c.width, b64: url.split(',')[1]};
})()"""

# documento colado na caixa de mensagem (o WhatsApp abre a prévia) → legenda opcional → enviar; confere o cabeçalho antes
ANEXO = """(async () => {
  NORMCAB
  if (norm(cab()) !== %s) return {erro: 'conversa errada: ' + cab()};
  if (document.querySelector('[aria-label^="Enviar"][aria-label*="selecionad"]')) return {erro: 'já há uma prévia aberta nesta aba'};
  const partes = window.__waB64.map(c => { const bin = atob(c), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u; });
  window.__waB64 = [];   // pedaços de 300k (múltiplo de 4): uma string só passaria do limite de ~536M do V8 em arquivo grande
  const f = new File(partes, %s, {type: %s});
  const ed = document.querySelector('#main footer [contenteditable=true]'); ed.focus();
  const dt = new DataTransfer(); dt.items.add(f);
  if (%s) {   // como documento: pelo item "Documento" do clipe, com o tipo real (octet-stream chega como .bin no celular)
    const esp = ms => new Promise(r => setTimeout(r, ms));
    const clipe = [...document.querySelectorAll('#main footer button, #main footer [role=button]')].find(x => /anexar|attach/i.test(x.getAttribute('aria-label') || ''));
    if (!clipe) return {erro: 'botão de anexar não encontrado'};
    const item = () => [...document.querySelectorAll('[role=menuitem]')].find(m => /^(Documento|Document)$/.test(m.innerText.trim()));
    for (let i = 0; i < 2 && !item(); i++) { clipe.click(); await esp(900); }
    if (!item()) return {erro: 'item Documento não apareceu no menu'};
    const orig = HTMLInputElement.prototype.click; let inp = null;   // segura o input: nada de janela nativa de abrir arquivo
    HTMLInputElement.prototype.click = function () { if (this.type === 'file') { inp = this; return; } return orig.call(this); };
    try { item().click(); await esp(800); } finally { HTMLInputElement.prototype.click = orig; }
    if (!inp) return {erro: 'input de documento não apareceu'};
    inp.files = dt.files; inp.dispatchEvent(new Event('change', {bubbles: true}));
  } else ed.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: dt}));
  let s = null;
  for (let i = 0; i < 240 && !s; i++) { await new Promise(r => setTimeout(r, 500)); s = document.querySelector('[aria-label^="Enviar"][aria-label*="selecionad"]'); }
  if (!s) return {erro: 'a prévia do arquivo não abriu'};
  const leg = %s;
  if (%s) { const como = document.querySelector('video') ? 'vídeo comprimido' : 'arquivo';   // --sim: só olha a prévia e cancela
    for (const b of [...document.querySelectorAll('[aria-label="Fechar"],[data-icon="x-viewer"],[data-icon="close"]')].reverse()) { (b.closest('button,[role=button]') || b).click(); break; }
    for (let i = 0; i < 20 && document.querySelector('[aria-label^="Enviar"][aria-label*="selecionad"]'); i++) { await new Promise(r => setTimeout(r, 250));
      const d = [...document.querySelectorAll('button,[role=button]')].find(b => b.innerText.trim() === 'Descartar'); if (d) d.click(); }
    return {ok: 1, como, cancelou: !document.querySelector('[aria-label^="Enviar"][aria-label*="selecionad"]')}; }
  // sem legenda também limpa a caixa: sobra de rascunho (um "'") saiu com o FEED.png e o vigia leu como pedido (02/12)
  { const c = [...document.querySelectorAll('[contenteditable=true]')].find(e => !e.closest('#main footer'));
    if (c && !leg) { c.focus(); document.execCommand('selectAll', false, null); document.execCommand('delete', false, null);
      await new Promise(r => setTimeout(r, 200));
      if (c.innerText.trim()) return {erro: 'legenda com sobra que não saiu: ' + c.innerText.slice(0, 100)}; } }
  if (leg) { const c = [...document.querySelectorAll('[contenteditable=true]')].find(e => !e.closest('#main footer'));
    if (!c) return {erro: 'caixa de legenda não achada'};
    c.focus(); document.execCommand('selectAll', false, null); document.execCommand('delete', false, null);
    document.execCommand('insertText', false, leg); await new Promise(r => setTimeout(r, 400));
    // legenda tem que ser EXATAMENTE a pedida (sobra de prévia antiga duplicou o link no grupo de cliente, 29/11)
    const so = x => x.split(' ').join('').split('\\n').join('');
    if (so(c.innerText) !== so(leg)) return {erro: 'legenda diferente da pedida: ' + c.innerText.slice(0, 200)}; }
  const itens = s.getAttribute('aria-label').includes(' 1 ') ? '1' : s.getAttribute('aria-label');
  if (itens !== '1') return {erro: 'prévia com ' + itens + ' itens (esperado 1); nada enviado'};
  if (document.hidden) return {erro: 'aba do WhatsApp em segundo plano: o clique ficaria preso e sairia depois'};
  s.click(); return {ok: 1};
})()""".replace("NORMCAB", NORM + CABEC)

# mensagens na tela antes do envio, para não confundir com um envio antigo do mesmo arquivo
IDS = "[...document.querySelectorAll('#main [role=row] [data-id]')].map(e => e.getAttribute('data-id'))"
# a mensagem nova com o arquivo: o WhatsApp só marca Enviada quando o upload termina
CONFERE = """(() => { const antes = new Set(%s), nome = %s, leg = %s;
  const chave = s => (s || '').split(' ').join('').split('\\n').join('').slice(0, 30);
  for (const r of [...document.querySelectorAll('#main [role=row]')].reverse()) {
    const d = r.querySelector('[data-id]'); if (!d || antes.has(d.getAttribute('data-id'))) continue;
    // foto/vídeo não mostra o nome do arquivo: casa pela legenda ou pela mídia (antes dava INCERTO falso e convidava a reenviar)
    if (!(r.innerText.includes(nome) || (leg && chave(r.innerText).includes(chave(leg))) || (!leg && r.querySelector('img[src^=blob],video')))) continue;
    return {achou: 1, enviada: [...r.querySelectorAll('[aria-label]')].some(e => /Enviada|Entregue|Lida/.test(e.getAttribute('aria-label')))}; }
  return {achou: 0}; })()"""

# carrega até n mensagens (rola para cima) e devolve cada uma já resumida
# junta até n mensagens rolando para cima (a lista do WhatsApp só guarda na tela um pedaço) e volta para o fim
LER = r"""(async () => {
  const n = %d, lista = () => [...document.querySelectorAll('#main [role=row]')];
  const desde = %s;
  const main = document.querySelector('#main').getBoundingClientRect(), meio = main.x + main.width / 2;
  const caixa = () => { for (let e = lista()[0]; e; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 50 && getComputedStyle(e).overflowY !== 'visible') return e; };
  let autor = %s;
  // data de cada mensagem: o separador do dia ("Hoje", "Ontem", "sexta-feira", "17 de novembro de 2026") vale para
  // tudo o que vem depois dele; sem isso as mensagens recebidas ficavam sem data e nǜo dava para pedir "s�� as de hoje"
  const DIA = {domingo: 0, segunda: 1, terca: 2, quarta: 3, quinta: 4, sexta: 5, sabado: 6};
  const MES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const rotulo = t => {
    t = (t || '').trim().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    const hj = new Date();
    if (t === 'hoje') return iso(hj);
    if (t === 'ontem') { const d = new Date(hj); d.setDate(d.getDate() - 1); return iso(d); }
    let m = t.match(/^(\d{1,2}) de ([a-z]+) de (\d{4})$/);
    if (m) { const i = MES.indexOf(m[2]); if (i >= 0) return m[3] + '-' + String(i + 1).padStart(2, '0') + '-' + m[1].padStart(2, '0'); }
    const w = t.replace(/-feira$/, '');
    if (w in DIA) { const d = new Date(hj); const volta = (hj.getDay() - DIA[w] + 7) %% 7 || 7; d.setDate(d.getDate() - volta); return iso(d); }
    return '';
  };
  const seps = [...document.querySelectorAll('#main span')].filter(e => !e.children.length && e.offsetParent !== null && rotulo(e.textContent))
    .map(e => [e, rotulo(e.textContent)]);
  const diaDe = r => { let d = ''; for (const [el, x] of seps) if (el.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING) d = x; return d; };
  const ler = r => {
    const d = r.querySelector('[data-id]'); if (!d) return {sis: r.innerText.trim().slice(0, 120)};
    const pre = r.querySelector('[data-pre-plain-text]'), pp = pre ? pre.getAttribute('data-pre-plain-text') : '';
    const m = pp.match(/\[([^\]]+)\]\s*([^:]+):/);
    // "[14:00, 17/11/2026] Nome:" -> data ISO (o --json antes s�� tinha a hora e nǜo dava para separar "hoje")
    const dm = (m ? m[1] : '').match(/(\d{1,2})\/(\d{1,2})\/(\d{2,4})/);
    const bolha = [...d.querySelectorAll('div')].map(e => e.getBoundingClientRect()).filter(b => b.width > 60 && b.width < main.width * 0.8)
      .sort((a, b) => b.width - a.width)[0] || d.getBoundingClientRect(), eu = bolha.x + bolha.width / 2 > meio;
    const play = r.querySelector('button[aria-label="Reproduzir mensagem de voz"], button[aria-label="Pausar mensagem de voz"]');
    const txt = [...r.querySelectorAll('span.selectable-text')].filter(e => !e.parentElement.closest('span.selectable-text')).map(e => e.innerText).join(' ').trim();
    const linhas = r.innerText.split(String.fromCharCode(10)).map(s => s.trim()).filter(Boolean);
    const hora = (linhas.filter(s => /^\d{1,2}:\d{2}$/.test(s)).pop()) || (m ? m[1] : '');
    const o = {id: d.getAttribute('data-id'), eu, autor: m ? m[2].trim() : '', hora};
    const dat = dm ? (dm[3].length === 2 ? '20' + dm[3] : dm[3]) + '-' + dm[2].padStart(2, '0') + '-' + dm[1].padStart(2, '0') : '';
    if (dat || diaDe(r)) o.data = dat || diaDe(r);
    if (play) o.audio = (linhas.find(s => /^\d+:\d{2}$/.test(s) && s !== hora)) || '?';
    else if (r.querySelector('[data-icon^="document"]')) o.doc = ((r.querySelector('[title^="Mostrar"],[title^="Baixar "]') || {}).title || '').replace(/^(Mostrar|Baixar) "?|"$/g, '');
    else if (!txt && r.querySelector('img')) o.img = 1;
    o.txt = txt || (!play && !o.doc && !o.img ? linhas.filter(s => s !== hora).join(' ').slice(0, 400) : '');
    // links de verdade (href): o texto pode vir encurtado ("drive.google.com/...") ou só a prévia do site
    const lk = [...new Set([...r.querySelectorAll('a[href^="http"]')].map(a => a.href))];
    if (lk.length) o.links = lk;
    return o;
  };
  // um passo por chamada (o navegador corta comando longo): junta o que está na tela e rola um pouco para cima
  const E = window.__kvLer = (%s) ? {vistos: new Map(), msgs: [], parado: 0} : window.__kvLer;
  if (!E.desceu) { E.desceu = 1;      // começa do fim de verdade (a lista vai crescendo enquanto desce)
    for (let i = 0, ok = 0; i < 15 && ok < 2; i++) { const c0 = caixa(); if (!c0) break; c0.scrollTop = c0.scrollHeight;
      await new Promise(r => setTimeout(r, 600)); ok = c0.scrollTop + c0.clientHeight >= c0.scrollHeight - 5 ? ok + 1 : 0; } }
  const novas = [];
  const cx = caixa(), vis = cx ? cx.getBoundingClientRect() : null;
  for (const r of lista().filter(r => { if (!vis) return true; const b = r.getBoundingClientRect(); return b.bottom > vis.top - 50 && b.top < vis.bottom + 50; })) { const o = ler(r), k = o.id || ('s:' + o.sis), cheia = o.sis !== undefined ? !!o.sis : !!(o.hora || o.txt || o.audio || o.doc || o.img);
    if (!E.vistos.has(k)) { E.vistos.set(k, o); novas.push(o); } else if (cheia) Object.assign(E.vistos.get(k), o); }
  E.msgs.unshift(...novas);
  const c = caixa();
  const passou = desde && E.msgs.some(m => m.data && m.data < desde);   // já leu uma mensagem anterior ao dia pedido
  if (E.msgs.length < n && c && !passou) {
    const antes = c.scrollTop; c.scrollTop = Math.max(0, antes - c.clientHeight * 0.6);
    await new Promise(r => setTimeout(r, 900));
    if (c.scrollTop === antes) E.parado++;
    if (E.parado < 3) return {mais: 1, total: E.msgs.length};
  }
  if (c) c.scrollTop = c.scrollHeight;
  E.desceu = 0;
  const fim = E.msgs.slice(-n);
  for (const o of fim) { if (o.autor) autor = o.autor; if (o.id) o.quem = o.eu ? 'Eu' : (o.autor || autor); }
  return {fim};
})()"""

# sobe o histórico: rola até o topo, clica "obter mensagens mais antigas do seu celular" quando aparece, e só para
# ao achar o dia pedido (um separador de data mais antigo que ATE), o documento NOME, ou o topo de verdade
SUBIR = r"""(async () => {
  const ate = %s, nome = %s.toLowerCase(), z = ms => new Promise(r => setTimeout(r, ms));
  const MES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const DIA = {domingo: 0, segunda: 1, terca: 2, quarta: 3, quinta: 4, sexta: 5, sabado: 6};
  const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const rotulo = t => {
    t = (t || '').trim().toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
    const hj = new Date();
    if (t === 'hoje') return iso(hj);
    if (t === 'ontem') { const d = new Date(hj); d.setDate(d.getDate() - 1); return iso(d); }
    let m = t.match(/^(\d{1,2}) de ([a-z]+) de (\d{4})$/);
    if (m) { const i = MES.indexOf(m[2]); if (i >= 0) return m[3] + '-' + String(i + 1).padStart(2, '0') + '-' + m[1].padStart(2, '0'); }
    m = t.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
    if (m) return m[3] + '-' + m[2].padStart(2, '0') + '-' + m[1].padStart(2, '0');
    const w = t.replace(/-feira$/, '');
    if (w in DIA) { const d = new Date(hj); const volta = (hj.getDay() - DIA[w] + 7) %% 7 || 7; d.setDate(d.getDate() - volta); return iso(d); }
    return '';
  };
  const linhas = () => [...document.querySelectorAll('#main [role=row]')];
  const caixa = () => { for (let e = linhas()[0]; e; e = e.parentElement) if (/auto|scroll/.test(getComputedStyle(e).overflowY) && e.id !== 'app') return e; };   // sem exigir sobra: chat curto cabe na tela e ainda tem o aviso do celular
  const maisAntiga = () => { let m = ''; for (const e of document.querySelectorAll('#main span')) { if (e.children.length || !e.offsetParent) continue;
    const d = rotulo(e.textContent); if (d && (!m || d < m)) m = d; } return m; };
  const achouNome = () => nome && linhas().some(r => r.querySelector('[data-icon^="document"]') && r.innerText.toLowerCase().includes(nome));
  const celular = () => [...document.querySelectorAll('#main button, #main [role=button], #main div[tabindex]')].find(b => b.offsetParent &&
    /mensagens mais antigas|older messages|obter mensagens/i.test(b.innerText || '') && (b.innerText || '').length < 200);
  const S = window.__kvSub = window.__kvSub || {altura: -1, parado: 0, cliques: 0, min: '', passos: 0};
  const t0 = Date.now();
  while (Date.now() - t0 < 20000) {
    const ant = maisAntiga(); if (ant && (!S.min || ant < S.min)) S.min = ant;
    if (achouNome()) return {fim: 'nome', mais_antiga: S.min, cliques: S.cliques};
    if (ate && S.min && S.min < ate) return {fim: 'data', mais_antiga: S.min, cliques: S.cliques};
    let c = caixa(); for (let i = 0; i < 20 && !c; i++) { await z(500); c = caixa(); }
    if (!c) return {erro: 'caixa de mensagens não achada', linhas: linhas().length};
    const bt = celular();
    if (bt && c.scrollTop <= 5) { bt.click(); S.cliques++; S.parado = 0; await z(4000); continue; }
    // sobe aos poucos (a lista só mantém na tela um pedaço: pular direto para o topo perderia o que está no meio)
    if (c.scrollTop > 5) { c.scrollTop = Math.max(0, c.scrollTop - c.clientHeight * 0.7); S.passos++; await z(450); S.parado = 0; continue; }
    await z(1500);   // no topo: espera a lista crescer (carregando do celular)
    if (c.scrollHeight === S.altura && !celular()) S.parado++; else { S.parado = 0; S.altura = c.scrollHeight; }
    if (S.parado >= 4) { const f = {fim: 'topo', mais_antiga: S.min, cliques: S.cliques}; window.__kvSub = null; return f; }
  }
  return {mais: 1, mais_antiga: S.min, cliques: S.cliques, altura: S.altura, passos: S.passos};
})()"""

# depois de subir: desce do topo em passos, parando no documento NOME (a lista só mantém na tela um pedaço)
DESCER = r"""(async () => {
  const nome = %s.toLowerCase(), z = ms => new Promise(r => setTimeout(r, ms));
  const linhas = () => [...document.querySelectorAll('#main [role=row]')];
  const caixa = () => { for (let e = linhas()[0]; e; e = e.parentElement) if (/auto|scroll/.test(getComputedStyle(e).overflowY) && e.id !== 'app') return e; };
  const row = () => linhas().find(r => r.querySelector('[data-icon^="document"]') && r.innerText.toLowerCase().includes(nome));
  const c = caixa(); if (!c) return {erro: 'caixa de mensagens não achada'};
  c.scrollTop = 0; await z(600);
  for (let i = 0; i < 60; i++) {
    const r = row(); if (r) { r.scrollIntoView({block: 'center'}); return {achou: 1}; }
    const antes = c.scrollTop; c.scrollTop += c.clientHeight * 0.7; await z(450);
    if (c.scrollTop === antes) break;
  }
  return {achou: 0};
})()"""

# toca a mensagem de voz (mudo), pega o arquivo e para
AUDIO ="""(async () => {
  const sel = '#main [data-id="%s"]', caixa = () => { for (let e = document.querySelector('#main [role=row]'); e; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 50 && getComputedStyle(e).overflowY !== 'visible') return e; };
  let d = document.querySelector(sel);
  for (let i = 0; i < 40 && !d; i++) { const c = caixa(); if (!c || c.scrollTop === 0) break; c.scrollTop -= c.clientHeight * 0.8;
    await new Promise(r => setTimeout(r, 600)); d = document.querySelector(sel); }
  if (!d) return {erro: 'mensagem sumiu'};
  d.scrollIntoView({block: 'center'});
  // mensagem antiga: o WhatsApp monta o player com atraso e às vezes pede "Baixar" antes do play
  const playDe = () => { const e = document.querySelector(sel); const r = e && (e.closest('[role=row]') || e);
    return r && r.querySelector('button[aria-label*="eproduzir"], [data-icon*="audio-play"], [data-icon*="ptt-play"]'); };
  const baixarDe = () => { const e = document.querySelector(sel); const r = e && (e.closest('[role=row]') || e);
    return r && r.querySelector('[aria-label*="Baixar"], [aria-label*="Download"], [data-icon*="audio-download"], [data-icon*="ptt-download"]'); };
  let b = playDe();
  for (let i = 0; i < 50 && !b; i++) {
    const bx = baixarDe(); if (bx && i %% 10 === 0) bx.click();
    await new Promise(r => setTimeout(r, 300)); b = playDe();
  }
  if (b && b.tagName !== 'BUTTON') b = b.closest('button,[role=button]') || b;
  if (!b) return {erro: 'sem botão de play'};
  const original = HTMLMediaElement.prototype.play;
  let midia = null, mudo = false;
  const capturar = function () {
    if (!midia) { midia = this; mudo = this.muted; this.muted = true; }
    return original.apply(this, arguments);
  };
  HTMLMediaElement.prototype.play = capturar;
  try {
    b.click();
    for (let i = 0; i < 75 && !(midia && midia.src); i++) await new Promise(r => setTimeout(r, 200));
    if (!midia || !midia.src) return {erro: 'não tocou'};
    midia.pause(); midia.currentTime = 0;
    const blob = await (await fetch(midia.src)).blob();
    const url = await new Promise((ok, erro) => { const f = new FileReader(); f.onload = () => ok(f.result);
      f.onerror = () => erro(f.error); f.readAsDataURL(blob); });
    return {ok: 1, b64: url.split(',')[1]};
  } finally {
    if (HTMLMediaElement.prototype.play === capturar) HTMLMediaElement.prototype.play = original;
    if (midia) { try { midia.pause(); } finally { midia.muted = mudo; } }
  }
})()"""

# abre o documento da mensagem, aperta Baixar com o download desviado para cá e fecha o visualizador
ARQUIVO = """(async () => {
  if (!window.__kvArq) { window.__kvArq = 1; const o = URL.createObjectURL; window.__kvArqB = [];
    URL.createObjectURL = function (b) { const u = o.apply(this, arguments); if (window.__kvPega) window.__kvArqB.push(b); return u; };
    const oc = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () { if (window.__kvPega && this.href.startsWith('blob:')) { window.__kvArqH = this.href; return; } return oc.apply(this, arguments); };
    const od = HTMLAnchorElement.prototype.dispatchEvent;
    HTMLAnchorElement.prototype.dispatchEvent = function (e) { if (window.__kvPega && this.href.startsWith('blob:')) { window.__kvArqH = this.href; return true; } return od.apply(this, arguments); }; }
  const q = %s.toLowerCase();
  const achar = () => [...document.querySelectorAll('#main [role=row]')].filter(r => r.querySelector('[data-icon^="document"]') && r.innerText.toLowerCase().includes(q)).pop();
  const caixa = () => { for (let e = document.querySelector('#main [role=row]'); e; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 50 && getComputedStyle(e).overflowY !== 'visible') return e; };
  let row = achar();
  for (let i = 0; i < 25 && !row; i++) { const c = caixa(); if (!c || c.scrollTop === 0) break; c.scrollTop -= c.clientHeight * 0.6;
    await new Promise(r => setTimeout(r, 700)); row = achar(); }
  if (!row) return {erro: 'arquivo não achado na conversa'};
  row.scrollIntoView({block: 'center'}); await new Promise(r => setTimeout(r, 400));
  // documento que o WhatsApp não abre em prévia (MP4 enviado como arquivo): o Baixar fica na própria mensagem
  const direto = row.querySelector('[aria-label^="Baixar "],[title^="Baixar "]');
  const nome = (row.querySelector('[title^="Mostrar"]') || direto || {}).title || (direto && direto.getAttribute('aria-label')) || '';
  if (!direto) (row.querySelector('[title^="Mostrar"]') || row.querySelector('[data-icon^="document"]')).click();
  const baixar = () => direto || [...document.querySelectorAll('[aria-label="Baixar"],[title="Baixar"]')].pop();
  for (let i = 0; i < 40 && !baixar(); i++) await new Promise(r => setTimeout(r, 250));
  if (!baixar()) return {erro: 'sem botão Baixar'};
  window.__kvArqB = []; window.__kvArqH = null; window.__kvPega = 1; (baixar().closest('button,[role=button]') || baixar()).click();
  for (let i = 0; i < 1500 && !window.__kvArqB.length && !window.__kvArqH; i++) await new Promise(r => setTimeout(r, 200));
  await new Promise(r => setTimeout(r, 3000));   // o WhatsApp pode criar blobs de prévia antes do arquivo final
  window.__kvPega = 0;
  const fechar = [...document.querySelectorAll('[aria-label="Fechar"],[title="Fechar"]')].pop(); if (fechar) fechar.click();
  // escolhe o maior blob capturado: prévias pequenas (figurinha, miniatura) não são o arquivo
  const grandes = [...window.__kvArqB].sort((a, b) => b.size - a.size);
  const blob = grandes[0] || (window.__kvArqH && await (await fetch(window.__kvArqH)).blob()); if (!blob) return {erro: 'o download não veio'};
  window.__kvBlob = blob;
  return {ok: 1, nome: nome.replace(/^(Mostrar|Baixar) "?|"$/g, ''), tam: blob.size};
})()"""

# última foto/vídeo da conversa: a lista só desenha a mensagem visível, então anda de baixo para cima; vídeo vem pelo
# Baixar (o <video> só tem o começo do arquivo)
MIDIA = r"""(async () => {
  const tipo = %s, dur = %s, alvoId = %s, z = ms => new Promise(r => setTimeout(r, ms));
  if (!window.__kvArq) { window.__kvArq = 1; const o = URL.createObjectURL; window.__kvArqB = [];
    URL.createObjectURL = function (b) { const u = o.apply(this, arguments); if (window.__kvPega) window.__kvArqB.push(b); return u; };
    const oc = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () { if (window.__kvPega && this.href.startsWith('blob:')) { window.__kvArqH = this.href; return; } return oc.apply(this, arguments); };
    const od = HTMLAnchorElement.prototype.dispatchEvent;
    HTMLAnchorElement.prototype.dispatchEvent = function (e) { if (window.__kvPega && this.href.startsWith('blob:')) { window.__kvArqH = this.href; return true; } return od.apply(this, arguments); }; }
  const caixa = () => { for (let e = document.querySelector('#main [role=row]'); e; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 50 && getComputedStyle(e).overflowY !== 'visible') return e; };
  const c0 = caixa(); if (c0) { c0.scrollTop = c0.scrollHeight; await z(800); }
  const vale = r => { const v = r.querySelector('[data-testid="video-content"]');
    if (tipo === 'video') return v && (!dur || r.innerText.split(String.fromCharCode(10)).map(s => s.trim()).includes(dur));
    return !v && !r.querySelector('button[aria-label*="mensagem de voz"]') && (!dur || r.innerText.split(String.fromCharCode(10)).map(s => s.trim()).includes(dur)) && [...r.querySelectorAll('img')].some(i => i.width > 120); };
  let row = null; const vistos = new Set();
  if (alvoId) {   // mensagem exata (id do --json): rola atǸ ela, sem depender da ordem ou da dura��ǜo
    for (let i = 0; i < 40 && !row; i++) {
      const d = document.querySelector('#main [data-id="' + alvoId + '"]');
      row = d && d.closest('[role=row]');
      if (!row) { const c = caixa(); if (!c || c.scrollTop === 0) break; c.scrollTop -= c.clientHeight * 0.8; await z(500); }
    }
    if (row) { row.scrollIntoView({block: 'center'}); await z(600); }
  }
  for (let volta = 0; volta < (alvoId ? 0 : 10) && !row; volta++) {
    for (const r of [...document.querySelectorAll('#main [role=row]')].reverse()) {
      const id = (r.querySelector('[data-id]') || {getAttribute() {}}).getAttribute('data-id'); if (!id || vistos.has(id)) continue; vistos.add(id);
      r.scrollIntoView({block: 'center'}); await z(250); if (vale(r)) { row = r; break; } }
    if (!row) { const c = caixa(); if (!c || c.scrollTop === 0) break; c.scrollTop -= c.clientHeight; await z(600); } }
  if (!row) return {erro: tipo + ' não achado nas últimas mensagens'};
  await z(600);
  const fechar = () => { const f = [...document.querySelectorAll('[aria-label="Fechar"],[title="Fechar"]')].pop(); if (f) (f.closest('button,[role=button]') || f).click(); };
  const b64 = async b => { const d = await new Promise(ok => { const f = new FileReader(); f.onload = () => ok(f.result); f.readAsDataURL(b); }); return d.split(',')[1]; };
  if (tipo === 'foto') {
    for (let i = 0; i < 20 && ![...row.querySelectorAll('img')].some(x => x.width > 120); i++) { row.scrollIntoView({block: 'center'}); await z(300); }
    const alvoImg = (window.__kvTodas ? [...row.querySelectorAll('img')].filter(i => i.width > 120)[0] : [...row.querySelectorAll('img')].filter(i => i.width > 120).pop()) || (window.__kvTodas ? [...row.querySelectorAll('img')].filter(i => i.width > 60)[0] : [...row.querySelectorAll('img')].filter(i => i.width > 60).pop());
    if (!alvoImg) return {erro: 'miniatura da foto não carregou'};
    (alvoImg.closest('[role=button],button') || alvoImg).click();
    const grande = () => [...document.querySelectorAll('img')].filter(x => x.src.startsWith('blob:') && !x.closest('#main') && !x.closest('#side')).sort((a, b) => b.naturalWidth - a.naturalWidth)[0];
    for (let i = 0; i < 40 && !grande(); i++) await z(250);
    await z(1500); const im = grande(); if (!im) { fechar(); return {erro: 'visualizador não abriu'}; }
    if (window.__kvTodas) {   // álbum: percorre o visualizador com a seta direita até repetir a foto
      const fotos = [], vis = new Set();
      for (let n = 0; n < 80; n++) {
        const g = grande(); if (!g || vis.has(g.src)) break; vis.add(g.src);
        const bb = await (await fetch(g.src)).blob(); fotos.push({tipo: bb.type, w: g.naturalWidth, h: g.naturalHeight, b64: await b64(bb)});
        const antes = g.src;
        for (const t of ['keydown', 'keyup']) document.dispatchEvent(new KeyboardEvent(t, {key: 'ArrowRight', code: 'ArrowRight', keyCode: 39, which: 39, bubbles: true}));
        for (let i = 0; i < 16 && (!grande() || grande().src === antes); i++) await z(250);
        await z(900);
      }
      fechar(); return {ok: 1, fotos};
    }
    const b = await (await fetch(im.src)).blob(); fechar();
    return {ok: 1, tipo: b.type, w: im.naturalWidth, h: im.naturalHeight, b64: await b64(b)};
  }
  const vcs = [...row.querySelectorAll('[data-testid="video-content"]')];   // álbum: vários vídeos na mesma mensagem
  (vcs.find(v => !dur || (v.innerText || '').trim() === dur) || vcs[0]).click();
  const botao = () => [...document.querySelectorAll('[aria-label="Baixar"],[title="Baixar"]')].pop();
  // WhatsApp novo (2026-11): Baixar fica no menu ⋮ do visualizador
  const doMenu = () => [...document.querySelectorAll('li,[role=menuitem],[role=button]')].find(e => e.offsetParent && !e.closest('#main') && !e.closest('#side') && /Baixar$/.test((e.textContent || '').trim()) && !/WhatsApp/.test(e.textContent));
  let baixar = botao;
  for (let i = 0; i < 16 && !botao(); i++) await z(250);
  if (!botao()) {
    const mais = [...document.querySelectorAll('[aria-label="Mais opções"]')].filter(e => !e.closest('#main') && !e.closest('#side'))
      .map(e => e.closest('button,[role=button]') || e).sort((a, b) => b.getBoundingClientRect().x - a.getBoundingClientRect().x)[0];
    if (mais) { mais.click(); for (let i = 0; i < 20 && !doMenu(); i++) await z(150); }
    baixar = doMenu;
  }
  if (!baixar()) { fechar(); return {erro: 'sem botão Baixar'}; }
  window.__kvArqB = []; window.__kvArqH = null; window.__kvPega = 1; baixar().click();
  const eVideo = () => window.__kvArqB.find(x => !x.type.startsWith('image'));   // a miniatura também vira blob: não é o vídeo
  for (let i = 0; i < 1500 && !eVideo() && !window.__kvArqH; i++) await z(200);
  window.__kvPega = 0; const b = eVideo() || (window.__kvArqH && await (await fetch(window.__kvArqH)).blob()); fechar();
  if (!b) return {erro: 'o download não veio'};
  window.__kvBlob = b;
  return {ok: 1, tipo: b.type, tam: b.size};
})()"""

ENVIAR = """(async () => {
  NORMCAB
  if (norm(cab()) !== %s) return {erro: 'conversa errada'};
  const caixa = document.querySelector('footer [contenteditable="true"]');
  if (!caixa) return {erro: 'sem caixa de texto'};
  if (caixa.innerText.trim()) return {erro: 'caixa de texto já tinha rascunho; nada enviado: ' + caixa.innerText.slice(0, 120)};
  if (document.hidden) return {erro: 'aba do WhatsApp em segundo plano'};
  caixa.focus();
  const dt = new DataTransfer(); dt.setData('text/plain', %s);
  caixa.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
  await new Promise(r => setTimeout(r, 1200));
  if (!caixa.innerText.trim()) return {erro: 'não colou'};
  caixa.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true}));
  await new Promise(r => setTimeout(r, 2500));
  const ult = [...document.querySelectorAll('#main [role="row"]')].slice(-1)[0];
  return {ok: 1, ultima: ult ? ult.innerText : ''};
})()"""

ABRIR = ABRIR.replace("NORMCAB", NORM + CABEC)
ENVIAR = ENVIAR.replace("NORMCAB", NORM + CABEC)
LISTA = """[...document.querySelectorAll('#pane-side span[title]')].map(s => s.getAttribute('title')).filter(t => t && t.length < 60 && !t.includes(String.fromCharCode(10))).slice(0, 60)"""


# galeria: abre a 1ª mídia do álbum/mensagem e percorre o visualizador com a seta direita, guardando fotos E vídeos
# (blobs ficam em window.__kvGal; o Python puxa em pedaços). Conta o álbum pelo "+N" da grade. Mídia ainda não baixada: clica Baixar.
GALERIA = r"""(async () => {
  const alvoId = %s, maxN = %d, soAlbum = %d, pular = %d, z = ms => new Promise(r => setTimeout(r, ms));
  const caixa = () => { for (let e = document.querySelector('#main [role=row]'); e; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 50 && getComputedStyle(e).overflowY !== 'visible') return e; };
  const c0 = caixa(); if (c0) { c0.scrollTop = c0.scrollHeight; await z(800); }
  const temMidia = r => [...r.querySelectorAll('img')].some(i => i.width > 100) || r.querySelector('[data-testid="video-content"]');
  let row = null;
  for (let i = 0; i < 60 && !row; i++) {
    if (alvoId) { const d = document.querySelector('#main [data-id="' + alvoId + '"]'); row = d && d.closest('[role=row]'); }
    else row = [...document.querySelectorAll('#main [role=row]')].reverse().find(temMidia);
    if (!row) { const c = caixa(); if (!c || c.scrollTop === 0) break; c.scrollTop -= c.clientHeight * 0.8; await z(500); }
  }
  if (!row) return {erro: 'mensagem com mídia não achada'};
  row.scrollIntoView({block: 'center'}); await z(800);
  // botão de baixar na grade (mídia ainda não baixada no navegador)
  for (const b of [...row.querySelectorAll('[data-icon*="download"],[aria-label*="Baixar"]')]) { (b.closest('button,[role=button]') || b).click(); await z(400); }
  const mais = (row.innerText.match(/\+\s?(\d+)/) || [])[1];
  const ladrilhos = [...row.querySelectorAll('[role=button]')].filter(b => b.offsetWidth > 100 && (b.querySelector('img') || /\d+:\d\d/.test(b.innerText) || b.querySelector('[data-testid="video-content"]')));
  const esperado = mais ? ladrilhos.length - 1 + Number(mais) : ladrilhos.length;
  if (!ladrilhos.length) return {erro: 'sem miniatura clicável'};
  ladrilhos[0].click();
  const fora = e => !e.closest('#main') && !e.closest('#side');
  const atual = () => { const v = [...document.querySelectorAll('video')].find(v => fora(v) && v.src.startsWith('blob:'));
    if (v) return {el: v, src: v.src, video: 1};
    const im = [...document.querySelectorAll('img')].filter(x => fora(x) && x.src.startsWith('blob:') && x.naturalWidth > 200).sort((a, b) => b.naturalWidth - a.naturalWidth)[0];
    return im ? {el: im, src: im.src, video: 0} : null; };
  const baixarNoVisor = () => { const b = [...document.querySelectorAll('[data-icon*="download"],[aria-label="Baixar"],[title="Baixar"]')].find(e => fora(e) && e.offsetParent); if (b) (b.closest('button,[role=button]') || b).click(); return !!b; };
  window.__kvGal = []; const lista = [], vistos = new Set(), limite = soAlbum ? Math.min(esperado, maxN) : maxN;
  let ultimo = null;
  for (let n = 0; n < limite; n++) {
    let a = null;
    for (let tent = 0; tent < 3; tent++) {
      for (let i = 0; i < 100; i++) { a = atual(); if (a && a.src !== ultimo && !vistos.has(a.src)) break; if (i %% 20 === 12) baixarNoVisor(); await z(250); }
      if (a && a.src !== ultimo && !vistos.has(a.src)) break;
      for (const t of ['keydown', 'keyup']) document.dispatchEvent(new KeyboardEvent(t, {key: 'ArrowRight', code: 'ArrowRight', keyCode: 39, which: 39, bubbles: true}));
      await z(1200);
    }
    if (!a || a.src === ultimo || vistos.has(a.src)) { lista.push({falhou: 1, n: n + 1}); break; }
    if (n < pular) { vistos.add(a.src); ultimo = a.src; window.__kvGal.push(null); lista.push({pulado: 1});
      for (const t of ['keydown', 'keyup']) document.dispatchEvent(new KeyboardEvent(t, {key: 'ArrowRight', code: 'ArrowRight', keyCode: 39, which: 39, bubbles: true})); await z(500); continue; }
    vistos.add(a.src); ultimo = a.src;
    const b = await (await fetch(a.src)).blob();
    window.__kvGal.push(b);
    lista.push({tipo: b.type, tam: b.size, video: a.video, w: a.el.naturalWidth || a.el.videoWidth || 0, h: a.el.naturalHeight || a.el.videoHeight || 0, dur: a.video ? Math.round(a.el.duration * 10) / 10 : 0});
    for (const t of ['keydown', 'keyup']) document.dispatchEvent(new KeyboardEvent(t, {key: 'ArrowRight', code: 'ArrowRight', keyCode: 39, which: 39, bubbles: true}));
    await z(700);
  }
  document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', code: 'Escape', keyCode: 27, which: 27, bubbles: true}));
  const f = [...document.querySelectorAll('[aria-label="Fechar"],[title="Fechar"]')].filter(fora).pop(); if (f) (f.closest('button,[role=button]') || f).click();
  return {ok: 1, esperado, itens: lista};
})()"""

def norm(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


def confirma_envio(texto, ultima):
    """A última linha do chat contém o começo do texto enviado? Compara sem pontuação, emoji ou quebra de linha
    (o WhatsApp tira *negrito*, quebra linhas e põe o nome antes). Mensagem longa: basta o começo."""
    chave = norm(texto).replace(" ", "")[:30]
    return bool(chave) and chave in norm(ultima).replace(" ", "")


def legenda_marcada(legenda, titulo, sem_marca=False):
    """Grupo KaniCode: legenda de arquivo também leva a marca da Kani. Sem ela o ouvinte tratava a entrega como pedido
    do Pailer (bug do Fialho, 2026-11-06: legendas de 04/11 viraram pedidos quando o histórico recarregou no DOM)."""
    if sem_marca and legenda.strip():
        registrar_sem_marca(legenda); return legenda
    if legenda.strip() and "kanicode" in norm(titulo) and not legenda.startswith((MARCA_KANI, "🟢 KANI:", "[KANI]")):
        return MARCA_KANI + " " + legenda
    return legenda


DIARIO = os.path.join(os.path.dirname(PASTA_AUD), "wa_envios.json")


def _diario():
    try:
        return json.load(open(DIARIO, encoding="utf-8"))
    except Exception:
        return []


def trava_envio(titulo, conteudo, reenviar, janela_h):
    """Diário de envios por conversa+conteúdo. Bloqueia repetir o mesmo envio (enviado, incerto ou em curso) na janela:
    em 29/11 três tentativas presas na aba em segundo plano saíram juntas no grupo de cliente. Só libera com --reenviar,
    que exige ter olhado a conversa COM a aba à frente."""
    import hashlib
    chave = norm(titulo) + "|" + hashlib.sha1(conteudo).hexdigest()
    agora = time.time()
    for e in _diario():
        if e["chave"] == chave and agora - e["t"] < janela_h * 3600 and e["estado"] != "falhou" and not reenviar:
            raise RuntimeError(f"BLOQUEADO: mesmo envio para {titulo} já está '{e['estado']}' desde {time.strftime('%H:%M', time.localtime(e['t']))}. "
                               "Olhe a conversa (aba à frente). Não saiu de fato? Só então rode com --reenviar.")
    return chave


def marca_envio(chave, estado):
    d = [e for e in _diario() if time.time() - e["t"] < 7 * 86400 and e["chave"] != chave]
    d.append({"chave": chave, "estado": estado, "t": time.time()})
    os.makedirs(os.path.dirname(DIARIO), exist_ok=True)
    json.dump(d, open(DIARIO, "w", encoding="utf-8"))


def frente_wa():
    """clique em aba escondida fica na fila do navegador e sai depois, junto com as tentativas seguintes"""
    chamar(PORTA, "frente", {"aba": ABA_WA})
    for _ in range(20):
        if js("document.hidden") is False:
            return
        time.sleep(0.5)
    raise RuntimeError("não consegui trazer a aba do WhatsApp para a frente; nada enviado")


def js(codigo, timeout=30):
    return chamar(PORTA, "js_kani", {"codigo": codigo, "aba": ABA_WA, "timeout": timeout})


def garantir_whatsapp():
    """KaniBrowser aberto e aba do WhatsApp escolhida sem trocar o alvo do agente"""
    global ABA_WA
    try:
        abas = chamar(PORTA, "abas", {})
    except RuntimeError as e:
        if "fechado" not in str(e):
            raise
        chamar(PORTA, "abrir", {})
        abas = chamar(PORTA, "abas", {})
    wa = next((t for t in abas if (urlsplit(t.get("url", "")).hostname or "").lower() == "web.whatsapp.com"), None)
    if wa:
        ABA_WA = wa["id"]
    else:
        wa = chamar(PORTA, "nova", {"url": "https://web.whatsapp.com"})
        ABA_WA = wa["id"]
    for _ in range(60):
        host = js("location.host")
        if "whatsapp" in str(host) and js("document.querySelectorAll('#pane-side span[title]').length"):
            return
        time.sleep(1)
    raise RuntimeError("o WhatsApp não carregou (sem login? abra o KaniBrowser e confira)")


def abrir(conversa):
    q = norm(conversa)
    r = js(ABRIR % (json.dumps(q), json.dumps(conversa)))
    if not isinstance(r, dict) or not r.get("ok"):
        raise RuntimeError(f"{r}")
    return r["titulo"]


# ---------- transcrição (Parakeet pt-BR do KANIVETE, o mesmo do "Ei Kani") ----------
_asr = []


def _modelo():
    if not _asr:
        import onnx_asr
        _asr.append(onnx_asr.load_model("nemo-conformer-tdt", os.path.join(APP, "modelos_ia", "asr", "pt"), quantization="int8"))
    return _asr[0]


def transcrever_ogg(dados):
    import numpy as np
    ff = os.path.join(APP, "modelos_ia", "ffmpeg.exe")
    pcm = subprocess.run([ff if os.path.isfile(ff) else "ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "pipe:1"], input=dados, capture_output=True, check=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    x = np.frombuffer(pcm, np.float32)
    sr, alvo, partes, i = 16000, 18 * 16000, [], 0
    while i < len(x):           # pedaços de ~18 s cortados no trecho mais quieto (entre 12 e 18 s)
        if len(x) - i <= alvo:
            fim = len(x)
        else:
            j0 = i + 12 * sr
            e = np.convolve(np.abs(x[j0:i + alvo]), np.ones(sr // 10) / (sr // 10), "same")
            fim = j0 + int(np.argmin(e))
        if fim - i > sr // 4:
            partes.append(_modelo().recognize(x[i:fim], sample_rate=sr).strip())
        i = fim
    return " ".join(p for p in partes if p)


def texto_audio(mid):
    os.makedirs(PASTA_AUD, exist_ok=True)
    arq = os.path.join(PASTA_AUD, re.sub(r"[^\w.-]", "_", mid) + ".txt")
    if os.path.isfile(arq):
        return open(arq, encoding="utf-8").read()
    r = js(AUDIO % mid)
    if not isinstance(r, dict) or not r.get("ok"):
        return f"(não transcrevi: {r})"
    t = transcrever_ogg(base64.b64decode(r["b64"])) or "(sem fala)"
    open(arq, "w", encoding="utf-8").write(t)
    return t


def gravar_blob(destino, tam):
    """Traz window.__kvBlob em pedaços (o canal não aguenta dezenas de megas numa mensagem) e confere o tamanho."""
    pedaco = 3 * 1024 * 1024
    with open(destino, "wb") as f:
        for i in range(0, tam, pedaco):
            f.write(base64.b64decode(js("new Promise(ok => { const f = new FileReader(); f.onload = () => ok(f.result.split(',')[1]); "
                                        "f.readAsDataURL(window.__kvBlob.slice(%d, %d)); })" % (i, i + pedaco))))
    if os.path.getsize(destino) != tam:
        raise RuntimeError(f"arquivo incompleto: {os.path.getsize(destino)} de {tam} bytes")


def pastas_tipos():
    sys.path.insert(0, r"D:/Kanivete/Plugins/pandalab")
    import pastas
    return pastas.TIPO_PASTA


def subir_historico(ate="", nome="", limite_s=600):
    """Sobe o histórico da conversa aberta (carregando do celular) até o dia `ate` (AAAA-MM-DD), o documento `nome`
    ou o topo de verdade. Devolve o último estado: fim = data | nome | topo | tempo."""
    js("window.__kvSub = null; 1")
    t0, r = time.time(), {}
    while time.time() - t0 < limite_s:
        r = js(SUBIR % (json.dumps(ate), json.dumps(nome)), timeout=40)
        if not isinstance(r, dict):
            r = {"erro": str(r)}; break
        print(f"  subindo: {r.get('fim') or 'mais'} (mais antiga {r.get('mais_antiga') or '?'}, celular {r.get('cliques', 0)}x)", file=sys.stderr, flush=True)
        if r.get("fim") or r.get("erro"):
            return r
    return {"fim": "tempo", **r}


def ler_mensagens(n, titulo, desde=""):
    """roda o passo do LER até acabar o que ele consegue carregar; devolve a lista de mensagens.
    Com `desde`, antes sobe o histórico até esse dia e lê até passar dele (n deixa de limitar)."""
    if desde:
        st = subir_historico(ate=desde)
        print(f"  histórico: {st.get('fim')} (mais antiga {st.get('mais_antiga')})", file=sys.stderr, flush=True)
        n = max(n, 100000)
    r = {"mais": 1}; primeiro = "true"
    for _ in range(2000 if desde else 200):
        r = js(LER % (n, json.dumps(desde), json.dumps(titulo), primeiro)); primeiro = "false"
        if not r.get("mais"):
            break
    return r.get("fim") or []


def data_do_nome(nome):
    """data de um arquivo do celular: 20261117_134445.mp4, IMG-20261117-WA0001.jpg, 2026-11-17 ... ."""
    m = re.search(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})", nome or "")
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def demanda(a, titulo):
    """Cria a pasta da demanda no padrão do cliente e baixa nela as mídias da conversa (uma ordem em vez de seis).

    Antes: ler a conversa, achar a pasta de produção no mapa (que podia estar errada) e baixar mídia por mídia.
    """
    sys.path.insert(0, r"D:/Kanivete/Plugins/pandalab")
    import pastas
    m = pastas.mapa()
    alvo = pastas._norm(a.cliente)
    achados = [(k, c) for k, c in m.get("clientes", {}).items()
               if alvo and (alvo in pastas._norm(c.get("nome", "")) or alvo in pastas._norm(c.get("pasta", "")))]
    if len(achados) != 1:
        print(json.dumps({"erro": "cliente nǜo achado" if not achados else "mais de um cliente",
                          "opcoes": [c.get("nome") for _, c in achados]}, ensure_ascii=False))
        return 1
    k, c = achados[0]
    slug = re.sub(r"[^a-z0-9]+", "-", pastas._norm(a.titulo).lower()).strip("-")
    d = {"id": f"local-{k}-{slug}", "title": a.titulo, "client": {"id": k, "name": c.get("nome")}, "content_type": a.peca}
    caminho = pastas.pasta_demanda(d, criar=True)
    if not caminho:
        print(json.dumps({"erro": "cliente sem pasta no mapa", "cliente": c.get("nome")}, ensure_ascii=False))
        return 1
    destino = pastas.pasta_material(d, caminho)
    print(f"pasta: {caminho}\nmaterial: {destino}", flush=True)

    if a.data in ("", "hoje"):
        quer = time.strftime("%Y-%m-%d")
    elif a.data == "tudo":
        quer = None
    else:
        quer = a.data

    def do_dia(msg):
        if quer is None:
            return True
        return (msg.get("data") or data_do_nome(msg.get("doc"))) == quer

    msgs = ler_mensagens(a.n, titulo)
    docs, fotos = [], []
    sem_data = 0
    for msg in msgs:
        if msg.get("eu"):
            continue
        if quer and not (msg.get("data") or data_do_nome(msg.get("doc"))):
            sem_data += 1
        if not do_dia(msg):
            continue
        if msg.get("doc"):
            docs.append(msg["doc"])
        elif msg.get("img"):
            fotos.append(msg["id"])
    print(f"{len(docs)} arquivo(s), {len(fotos)} foto(s) no dia {quer or 'todo'} (sem data: {sem_data})", flush=True)

    resumo = {"pasta": caminho, "material": destino, "dia": quer or "tudo", "arquivos": {}, "fotos": {}}
    if docs:
        import wa_lote
        resumo["arquivos"] = wa_lote.baixar_lote(a.conversa, destino, docs, log=lambda t: print(t, flush=True))
    for mid in fotos:
        try:
            r = js(MIDIA % (json.dumps("foto"), json.dumps(""), json.dumps(mid)))
            if not isinstance(r, dict) or not r.get("ok"):
                resumo["fotos"][mid] = {"estado": "falhou", "erro": r}
                continue
            ext = ".png" if "png" in (r.get("tipo") or "") else ".jpg"
            saida = os.path.join(destino, f"{time.strftime('%Y%m%d')}_{mid[-6:]}{ext}")
            open(saida, "wb").write(base64.b64decode(r["b64"]))
            resumo["fotos"][mid] = {"estado": "ok", "arquivo": saida, "w": r.get("w"), "h": r.get("h")}
            print(f"{saida} ({r.get('w')}x{r.get('h')})", flush=True)
        except Exception as e:   # uma foto ruim nǜo derruba o resto
            resumo["fotos"][mid] = {"estado": "falhou", "erro": str(e)}
    ruins = [n for n, e in resumo["arquivos"].items() if e.get("estado") != "ok"] + \
            [n for n, e in resumo["fotos"].items() if e.get("estado") != "ok"]
    resumo["falharam"] = ruins
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
    return 1 if ruins else 0


SERVICO = [("drive.google", "Google Drive"), ("docs.google", "Google Docs"), ("photos.app.goo.gl", "Google Fotos"),
           ("photos.google", "Google Fotos"), ("wetransfer", "WeTransfer"), ("we.tl", "WeTransfer"),
           ("dropbox", "Dropbox"), ("onedrive", "OneDrive"), ("1drv.ms", "OneDrive"), ("youtu", "YouTube"),
           ("instagram", "Instagram"), ("vimeo", "Vimeo"), ("mega.nz", "Mega"), ("canva", "Canva"),
           ("figma", "Figma"), ("tiktok", "TikTok")]


def links(a, titulo):
    """Todos os links da conversa (meus e da outra pessoa), sem repetir, com quem mandou, quando e o texto junto."""
    msgs = ler_mensagens(a.n, titulo)
    achados = {}
    for m in msgs:
        urls = list(m.get("links") or [])
        urls += re.findall(r"https?://[^\s<>\"')\]]+", m.get("txt") or "")
        vistos = set()
        for u in urls:
            u = u.rstrip(".,;!?")
            chave = u.split("#")[0].rstrip("/")
            if chave in vistos:      # mesmo link no href e no texto da mesma mensagem
                continue
            vistos.add(chave)
            if chave in achados:
                achados[chave]["vezes"] += 1
                continue
            if a.data not in ("", "tudo", "hoje") and (m.get("data") or "") < a.data:
                continue
            dom = re.sub(r"^https?://(www\.)?", "", u).split("/")[0]
            serv = next((n for k, n in SERVICO if k in u), dom)
            if a.busca and not all(p in norm(u + " " + (m.get("txt") or "") + " " + serv) for p in norm(a.busca).split()):
                continue
            achados[chave] = {"link": u, "servico": serv, "quem": m.get("quem") or "?", "data": m.get("data", ""),
                              "hora": m.get("hora", ""), "texto": (m.get("txt") or "")[:300], "vezes": 1}
    lista = list(achados.values())
    if a.json:
        print(json.dumps({"conversa": titulo, "mensagens_lidas": len(msgs), "links": lista}, ensure_ascii=False))
        return 0
    print(f"== {titulo}: {len(lista)} link(s) em {len(msgs)} mensagens")
    for i, l in enumerate(lista, 1):
        rep = f" (x{l['vezes']})" if l["vezes"] > 1 else ""
        print(f"{i}. [{l['data']} {l['hora']}] {l['quem']} · {l['servico']}{rep}\n   {l['link']}")
        resto = l["texto"].replace(l["link"], "").strip()
        if resto:
            print(f"   \"{resto[:160]}\"")
    return 0


def varrer(a, titulo):
    """Varredura da conversa: cada mensagem com quem, data, hora, tipo (texto/link/imagem/áudio/arquivo), links e texto.
    Salva .json + .md em D:/Kanivete/KaniBrowser/wa_varreduras e imprime só um resumo compacto."""
    msgs = [m for m in ler_mensagens(a.n, titulo, a.desde) if "sis" not in m]
    reg = []
    for m in msgs:
        urls = []
        for u in list(m.get("links") or []) + re.findall(r"https?://[^\s<>\"')\]]+", m.get("txt") or ""):
            u = u.rstrip(".,;!?")
            if u.split("#")[0].rstrip("/") not in [x.split("#")[0].rstrip("/") for x in urls]:
                urls.append(u)
        tipo = "audio" if m.get("audio") else "arquivo" if m.get("doc") else "imagem" if m.get("img") else "link" if urls else "texto"
        reg.append({"id": m.get("id", ""), "quem": m.get("quem") or "?", "data": m.get("data", ""), "hora": m.get("hora", ""),
                    "tipo": tipo, "texto": m.get("txt") or "", "links": urls, "duracao_audio": m.get("audio", ""),
                    "arquivo": m.get("doc", "")})
    if a.desde:
        reg = [r for r in reg if (r["data"] or "9999") >= a.desde]
    if a.de_quem:
        reg = [r for r in reg if norm(a.de_quem) in norm(r["quem"])]
    if a.tipo_msg:
        pedidos = set(a.tipo_msg.split(","))
        reg = [r for r in reg if r["tipo"] in pedidos or ("link" in pedidos and r["links"])]
    if a.busca:
        reg = [r for r in reg if all(p in norm(r["texto"] + " " + r["arquivo"] + " " + " ".join(r["links"])) for p in norm(a.busca).split())]
    if a.transcrever:   # só os áudios que sobraram dos filtros; os já transcritos vêm do cache
        aud = [r for r in reg if r["tipo"] == "audio"]
        for i, r in enumerate(aud, 1):
            try:
                r["transcricao"] = texto_audio(r["id"]).strip()
            except Exception as e:
                r["transcricao"] = f"(não transcrevi: {e})"
            r["texto"] = r["transcricao"]
            print(f"  áudio {i}/{len(aud)}", file=sys.stderr, flush=True)
    pasta = os.path.join(os.path.dirname(PASTA_AUD), "wa_varreduras"); os.makedirs(pasta, exist_ok=True)
    base = os.path.join(pasta, re.sub(r'[<>:"/\\|?*]', "_", titulo)[:60] + "_" + time.strftime("%Y%m%d_%H%M%S"))
    contagem = {}
    for r in reg:
        contagem[r["tipo"]] = contagem.get(r["tipo"], 0) + 1
    por_quem = {}
    for r in reg:
        por_quem[r["quem"]] = por_quem.get(r["quem"], 0) + 1
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump({"conversa": titulo, "total": len(reg), "por_tipo": contagem, "por_pessoa": por_quem, "mensagens": reg}, f, ensure_ascii=False, indent=1)
    linhas, dia = [f"# {titulo} — {len(reg)} mensagens\n"], None
    for r in reg:
        if r["data"] != dia:
            dia = r["data"]; linhas.append(f"\n## {dia or 'sem data'}\n")
        extra = {"audio": f"[áudio {r['duracao_audio']}] 🎤 ", "arquivo": f"[arquivo {r['arquivo']}] ", "imagem": "[imagem] "}.get(r["tipo"], "")
        lk = "".join(f"\n   🔗 {u}" for u in r["links"] if u not in r["texto"])
        linhas.append(f"- **{r['hora']} {r['quem']}**: {extra}{r['texto'].replace(chr(10), ' ')}{lk}")
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    if a.json:
        print(json.dumps({"conversa": titulo, "arquivo_json": base + ".json", "arquivo_md": base + ".md", "total": len(reg),
                          "por_tipo": contagem, "por_pessoa": por_quem}, ensure_ascii=False))
        return 0
    print(f"== {titulo}: {len(reg)} mensagens")
    print("tipos:", ", ".join(f"{k} {v}" for k, v in sorted(contagem.items())) or "-")
    print("pessoas:", ", ".join(f"{k} {v}" for k, v in sorted(por_quem.items(), key=lambda x: -x[1])) or "-")
    if reg:
        print(f"período: {reg[0]['data']} {reg[0]['hora']} → {reg[-1]['data']} {reg[-1]['hora']}")
    print("últimas:")
    for r in reg[-a.mostrar:]:
        t = r["texto"].replace(chr(10), " ")[:110] or ({"audio": "[áudio]", "imagem": "[imagem]", "arquivo": "[arquivo]"}.get(r["tipo"], ""))
        print(f"  [{r['data']} {r['hora']}] {r['quem']}: {t}")
    print("completo:", base + ".md")
    return 0


def main():
    global PORTA
    ap = argparse.ArgumentParser()
    ap.add_argument("acao", choices=["ler", "enviar", "conversas", "arquivo", "foto", "midia", "demanda", "links", "varrer", "galeria"])
    ap.add_argument("--conversa", default="")
    ap.add_argument("--texto", default="")
    ap.add_argument("--sem-marca", action="store_true", help="enviar: sem o 🟢 KANI: (link para o Pailer encaminhar ao cliente)")
    ap.add_argument("--busca", default="")
    ap.add_argument("--n", type=int, default=15)
    ap.add_argument("--transcrever", action="store_true")
    ap.add_argument("--json", action="store_true", help="ler: mensagens estruturadas com ID estável")
    ap.add_argument("--audio-id", default="", help="ler: transcrever somente este ID na conversa conferida")
    ap.add_argument("--nome", default="", help="arquivo: parte do nome do documento (vazio = o último)")
    ap.add_argument("--pasta", default=os.path.join(os.path.dirname(PASTA_AUD), "wa_arquivos"))
    ap.add_argument("--saida", default="", help="foto: onde salvar o .jpg")
    ap.add_argument("--arquivo", default="", help="enviar: arquivo a anexar como documento")
    ap.add_argument("--documento", action="store_true", help="enviar: como arquivo, mesmo vídeo pequeno")
    ap.add_argument("--comprimir", action="store_true", help="enviar: vídeo acima de 16 MB como vídeo comum, comprimido")
    ap.add_argument("--reenviar", action="store_true", help="enviar: libera repetir um envio do diário (só depois de olhar a conversa com a aba à frente)")
    ap.add_argument("--sim", action="store_true", help="enviar --arquivo: abre a prévia, diz como iria e cancela")
    ap.add_argument("--pular", type=int, default=0, help="galeria: pula os N primeiros (retomar)")
    ap.add_argument("--max", type=int, default=80, help="galeria: no máximo N mídias (sem --album segue pelas mídias seguintes da conversa)")
    ap.add_argument("--album", action="store_true", help="midia --id de álbum: baixa todas as fotos do álbum em --pasta (--nome = prefixo)")
    ap.add_argument("--tipo", choices=["foto", "video"], default="foto", help="midia: a última foto ou vídeo da conversa")
    ap.add_argument("--duracao", default="", help="midia: duração do vídeo, ex. 0:30")
    ap.add_argument("--id", default="", help="midia: baixar a foto/vídeo desta mensagem (id do --json)")
    ap.add_argument("--cliente", default="", help="demanda: cliente do mapa do Pandalab (parte do nome)")
    ap.add_argument("--titulo", default="", help="demanda: título da peça")
    ap.add_argument("--peca", default="reels", choices=sorted(pastas_tipos()), help="demanda: tipo da peça")
    ap.add_argument("--data", default="hoje", help="demanda: hoje | AAAA-MM-DD | tudo; links: a partir de AAAA-MM-DD")
    ap.add_argument("--desde", "--ate-data", dest="desde", default="", help="ler/varrer/arquivo: sobe o histórico (carrega do celular) até o dia AAAA-MM-DD; varrer/ler só mostram a partir dele")
    ap.add_argument("--de-quem", default="", help="varrer: só desta pessoa (parte do nome; Eu = o Pailer)")
    ap.add_argument("--tipo-msg", default="", help="varrer: texto,link,imagem,audio,arquivo (vírgula)")
    ap.add_argument("--transcrever-tudo", dest="transcrever", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--mostrar", type=int, default=8, help="varrer: quantas das últimas mensagens imprimir")
    ap.add_argument("--porta", type=int, default=9222)
    a = ap.parse_args()
    PORTA = a.porta
    try:
        r = _via_waha(a)   # API primeiro, sem esperar a vez do navegador
        if r is not None:
            return r
        a.waha_tentado = True
        from kb import reservar_whatsapp
        with reservar_whatsapp(PORTA, a.acao + (": " + a.conversa if a.conversa else "")):
            return executar(a)
    except RuntimeError as e:
        print("ERRO:", e); return 1


def _via_waha(a):
    """Envio pelo WAHA (API, sem navegador) antes do WhatsApp do navegador. None = nada saiu, segue pelo navegador.
    Texto vai na WAHA grátis; arquivo só na Plus (waha_cliente.enviar_arquivo devolve falhou_antes na Core)."""
    if a.acao != "enviar" or a.sim or os.environ.get("KANICODE_SEM_WAHA"):
        return None
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "kanicode"))
        import waha_cliente
    except Exception:
        return None
    alvo = a.conversa.strip()
    if a.arquivo:
        if not os.path.isfile(a.arquivo):
            return None
        legenda = legenda_marcada(a.texto.replace("\\n", "\n"), alvo, a.sem_marca)
        chave = trava_envio(alvo, open(a.arquivo, "rb").read() + legenda.encode(), a.reenviar, 24)
        import mimetypes
        tipo = mimetypes.guess_type(a.arquivo)[0] or ""
        como_doc = a.documento or (tipo.startswith("video/") and os.path.getsize(a.arquivo) > LIMITE_VIDEO and not a.comprimir)
        estado, nota = waha_cliente.enviar_arquivo(alvo, a.arquivo, legenda, como_doc)
        nome = os.path.basename(a.arquivo)
    else:
        if not a.texto.strip():
            return None
        texto = a.texto.replace("\\n", "\n")
        if "kanicode" in norm(alvo) and texto.startswith("[KANI]"):
            texto = MARCA_KANI + " " + texto[len("[KANI]"):].lstrip(" :")
        if a.sem_marca:
            registrar_sem_marca(texto)
        elif "kanicode" in norm(alvo) and not texto.startswith((MARCA_KANI, "🟢 KANI:", "[KANI]")):
            texto = MARCA_KANI + " " + texto
        chave = trava_envio(alvo, texto.encode(), a.reenviar, 0.25)
        estado, nota = waha_cliente.enviar_texto(alvo, texto)
        nome = "texto"
    if estado == "falhou_antes":
        print("  WAHA:", nota, "-> navegador", file=sys.stderr, flush=True)
        return None
    marca_envio(chave, estado)
    if estado == "enviado":
        print(f"enviado (WAHA): {nome} | {nota}"); return 0
    print(f"INCERTO (WAHA), não reenvie sem olhar a conversa: {nome} | {nota}"); return 3


def executar(a):
    try:
        r = None if getattr(a, "waha_tentado", False) else _via_waha(a)
        if r is not None:
            return r
        garantir_whatsapp()
        if a.acao == "conversas":
            nomes = js(LISTA)
            print("\n".join(n for n in nomes if not a.busca or all(p in norm(n) for p in norm(a.busca).split())))
            return 0
        if not a.conversa:
            print("ERRO: falta --conversa"); return 1
        titulo = abrir(a.conversa)
        if a.acao == "varrer":
            if a.n == 15: a.n = 3000   # padrão: conversa inteira (até onde o WhatsApp carregar)
            return varrer(a, titulo)
        if a.acao == "links":
            if a.n == 15: a.n = 3000   # padrão: conversa inteira (até onde o WhatsApp carregar)
            return links(a, titulo)
        if a.acao == "demanda":
            if not a.cliente or not a.titulo:
                print("ERRO: demanda precisa de --cliente e --titulo"); return 1
            return demanda(a, titulo)
        if a.acao == "ler":
            if a.audio_id:
                # Confere que o ID pertence à conversa aberta antes de tocar o áudio.
                # A lista renderizada é virtual: mensagem antiga sai do DOM. Carrega o histórico antes
                # de conferir; o AUDIO ainda rola atrás dela só dentro desta conversa já conferida.
                ids = [m.get("id") for m in ler_mensagens(max(a.n, 60), titulo, "")]
                if a.audio_id not in ids:
                    raise RuntimeError("Áudio não está carregado na conversa conferida.")
                texto = texto_audio(a.audio_id).strip()
                if not texto or texto.startswith("(não transcrevi:") or texto == "(sem fala)":
                    raise RuntimeError("Não foi possível reconhecer fala neste áudio.")
                print(json.dumps({"id": a.audio_id, "texto": texto}, ensure_ascii=False))
                return 0
            if not a.json:
                print(f"== {titulo}")
            r = {"fim": [m for m in ler_mensagens(a.n, titulo, a.desde) if not a.desde or "sis" in m or (m.get("data") or "9999") >= a.desde]}
            if a.json:
                print(json.dumps({"conversa": titulo, "mensagens": r.get("fim") or []}, ensure_ascii=False))
                return 0
            for m in r.get("fim") or []:
                if "sis" in m:
                    print("  ·", m["sis"].replace("\n", " ")); continue
                ini = f"[{m['hora']}] {m['quem'] or '?'}:"
                if m.get("audio"):
                    t = texto_audio(m["id"]) if a.transcrever else ""
                    print(ini, f"[áudio {m['audio']}]", t)
                elif m.get("doc"):
                    print(ini, f"[arquivo {m['doc']}]", m.get("txt") or "")
                elif m.get("img"):
                    print(ini, "[imagem]", m.get("txt") or "")
                else:
                    print(ini, (m.get("txt") or "").replace("\n", " "))
            return 0
        if a.acao == "arquivo" and ("," in a.nome or a.nome.startswith("lote:")):
            # vários arquivos (nomes separados por vírgula): chamadas curtas, tamanho conferido, nova tentativa (wa_lote.py)
            import wa_lote
            est = wa_lote.baixar_lote(a.conversa, a.pasta, [x.strip() for x in a.nome.replace("lote:", "").split(",") if x.strip()], log=lambda t: print(t, flush=True))
            return 0 if all(e["estado"] == "ok" for e in est.values()) else 1
        if a.acao == "arquivo":
            for _t in range(3):   # arquivo grande: o WhatsApp baixa do celular antes; 'demorou' passa na tentativa seguinte
                try:
                    r = js(ARQUIVO % json.dumps(a.nome), timeout=120)
                    break
                except Exception as e:
                    if "demorou" not in str(e) or _t == 2:
                        raise
                    print("  navegador demorou, tentando de novo...", file=sys.stderr, flush=True)
            if isinstance(r, dict) and "não achado" in str(r.get("erro", "")):
                # não está no pedaço carregado: sobe o histórico (carrega do celular) até achar o documento ou o topo
                st = subir_historico(ate=a.desde, nome=a.nome.lower())
                print(f"  histórico: {st.get('fim')} (mais antiga {st.get('mais_antiga')}, celular {st.get('cliques', 0)}x)", file=sys.stderr, flush=True)
                if st.get("fim") != "nome" and js(DESCER % json.dumps(a.nome), timeout=60).get("achou"):
                    st["fim"] = "nome"
                if st.get("fim") == "nome":
                    r = js(ARQUIVO % json.dumps(a.nome))
                elif st.get("fim") in ("topo", "tempo", "data"):
                    r = {"erro": f"arquivo não achado: histórico percorrido até {st.get('mais_antiga') or '?'} ({st.get('fim')})"}
            if not isinstance(r, dict) or not r.get("ok"):
                print("ERRO:", r); return 1
            os.makedirs(a.pasta, exist_ok=True)
            destino = os.path.join(a.pasta, re.sub(r'[<>:"/\\|?*]', "_", r["nome"] or "arquivo"))
            gravar_blob(destino, r["tam"])
            print(destino)
            return 0
        if a.acao == "galeria":
            r = js(GALERIA % (json.dumps(a.id or None), a.max, 1 if a.album else 0, a.pular), timeout=max(120, a.max * 40))
            if not isinstance(r, dict) or not r.get("ok"):
                print("ERRO:", r); return 1
            os.makedirs(a.pasta, exist_ok=True)
            for i, it in enumerate(r["itens"]):
                if it.get("pulado"): continue
                if it.get("falhou"): print(f"item {it['n']}: não carregou (rode de novo com --pular {it['n'] - 1})"); continue
                ext = ".mp4" if it["video"] else ".png" if "png" in it["tipo"] else ".webp" if "webp" in it["tipo"] else ".jpg"
                sai = os.path.join(a.pasta, f"{a.nome or 'midia'}_{i + 1:02d}{ext}")
                js("window.__kvBlob = window.__kvGal[%d]; 1" % i)
                gravar_blob(sai, it["tam"])
                print(sai, f"({it['w']}x{it['h']}" + (f", {it['dur']} s" if it["video"] else "") + ")")
            r["itens"] = [x for x in r["itens"] if not x.get("falhou")]; print(f"{len(r['itens'])} de {r['esperado']} no álbum" if a.album else f"{len(r['itens'])} mídias")
            return 0
        if a.acao == "midia":
            r = js(("window.__kvTodas = %d;" % (1 if getattr(a, "album", False) else 0)) + MIDIA % (json.dumps(a.tipo), json.dumps(a.duracao), json.dumps(a.id or None)))
            if not isinstance(r, dict) or not r.get("ok"):
                print("ERRO:", r); return 1
            if r.get("fotos"):   # --album: grava todas as fotos do álbum em --pasta
                os.makedirs(a.pasta, exist_ok=True)
                for i, f in enumerate(r["fotos"], 1):
                    sai = os.path.join(a.pasta, f"{a.nome or 'album'}_{i:02d}" + (".png" if "png" in f["tipo"] else ".jpg"))
                    open(sai, "wb").write(base64.b64decode(f["b64"]))
                    print(sai, f"({f['w']}x{f['h']})")
                return 0
            ext = ".mp4" if a.tipo == "video" else ".png" if "png" in r["tipo"] else ".jpg"
            saida = a.saida or os.path.join(a.pasta, re.sub(r'[<>:"/\\|?*]', "_", titulo) + "_" + a.tipo + "_" + time.strftime("%Y%m%d_%H%M%S") + ext)
            os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
            if "tam" in r:
                gravar_blob(saida, r["tam"])
            else:
                open(saida, "wb").write(base64.b64decode(r["b64"]))
            print(saida, f"({os.path.getsize(saida)} bytes" + (f", {r['w']}x{r['h']})" if r.get("w") else ")"))
            return 0
        if a.acao == "foto":
            r = js(FOTO)
            if not isinstance(r, dict) or not r.get("ok"):
                print("ERRO:", r); return 1
            saida = a.saida or os.path.join(os.path.dirname(PASTA_AUD), "wa_fotos", re.sub(r'[<>:"/\\|?*]', "_", titulo) + ".jpg")
            os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
            open(saida, "wb").write(base64.b64decode(r["b64"]))
            print(saida, f"({r['w']} px)")
            return 0
        if a.acao == "enviar" and a.arquivo:
            import mimetypes
            if not os.path.isfile(a.arquivo):
                print("ERRO: arquivo não existe:", a.arquivo); return 1
            b64 = base64.b64encode(open(a.arquivo, "rb").read()).decode()
            nome = os.path.basename(a.arquivo)
            tam = os.path.getsize(a.arquivo)
            tipo = mimetypes.guess_type(nome)[0] or "application/octet-stream"
            # foto/vídeo como arquivo: vai pelo item "Documento" do clipe COM o tipo real. Antes trocava o tipo para
            # octet-stream e o celular recebia .bin que não abre (Pailer, 2026-11-03: "não quero que esse erro se repita")
            como_doc = (a.documento and tipo.startswith(("video/", "image/"))) or (tipo.startswith("video/") and tam > LIMITE_VIDEO and not a.comprimir)
            legenda = legenda_marcada(a.texto.replace("\\n", "\n"), titulo, a.sem_marca)
            chave = None if a.sim else trava_envio(titulo, open(a.arquivo, "rb").read() + legenda.encode(), a.reenviar, 24)
            frente_wa()
            antes = js(IDS)
            js("window.__waB64 = []; 1")   # arquivo grande: vai em pedaços (o canal não aguenta megas numa mensagem)
            for i in range(0, len(b64), 300_000):
                js("window.__waB64.push('%s'); 1" % b64[i:i + 300_000])
            r = js(ANEXO % (json.dumps(norm(titulo)), json.dumps(nome),
                            json.dumps(tipo), "true" if como_doc else "false", json.dumps(legenda),"true" if a.sim else "false"), timeout=300)
            js("window.__waB64 = []; 1")
            if not isinstance(r, dict) or not r.get("ok"):
                print("NÃO ENVIADO:", r); return 1
            if chave:
                marca_envio(chave, "em curso")
            if a.sim:
                print(f"simulação, nada enviado: {nome}, {tam / 1e6:.0f} MB, iria como {r['como']}, para {titulo}" + ("" if r["cancelou"] else " — PRÉVIA CONTINUA ABERTA"))
                return 0 if r["cancelou"] else 3
            r = {}
            for _ in range(int(min(600, max(30, tam / 1e6 * 2)) / 3)):   # upload de 200 MB leva minutos
                time.sleep(3)
                r = js(CONFERE % (json.dumps(antes), json.dumps(nome), json.dumps(legenda)))
                if r.get("enviada"):
                    marca_envio(chave, "enviado"); print("enviado:", nome); return 0
            marca_envio(chave, "incerto")
            print(f"INCERTO, não reenvie sem olhar a conversa ({'upload não terminou' if r.get('achou') else 'mensagem não apareceu'}): {nome}")
            return 3
        if a.acao != "enviar" or not a.texto.strip():
            print("ERRO: enviar precisa de --texto"); return 1
        texto = a.texto.replace("\\n", "\n")
        if "kanicode" in norm(titulo) and texto.startswith("[KANI]"):
            texto = MARCA_KANI + " " + texto[len("[KANI]"):].lstrip(" :")
        if a.sem_marca:
            registrar_sem_marca(texto)
        elif "kanicode" in norm(titulo) and not texto.startswith((MARCA_KANI, "🟢 KANI:", "[KANI]")):   # grupo KaniCode: o que eu mando leva o [KANI] para não virar pedido
            texto = MARCA_KANI + " " + texto
        chave = trava_envio(titulo, texto.encode(), a.reenviar, 0.25)   # texto igual em 15 min = repetição
        frente_wa()
        r = js(ENVIAR % (json.dumps(norm(titulo)), json.dumps(texto)))
        if not isinstance(r, dict) or not r.get("ok"):
            print("ERRO:", r); return 1
        corpo = texto[len(MARCA_KANI):].strip() if texto.startswith(MARCA_KANI) else texto   # emoji vira imagem e *negrito* some na leitura
        ok = confirma_envio(corpo, r.get("ultima") or "")
        marca_envio(chave, "enviado" if ok else "incerto")
        print(("enviado: " if ok else "ENVIADO? confira — última: ") + (r.get("ultima") or "").replace("\n", " | ")[-200:])
        return 0 if ok else 1
    except RuntimeError as e:
        print("ERRO:", e); return 1


if __name__ == "__main__":
    sys.exit(main())
