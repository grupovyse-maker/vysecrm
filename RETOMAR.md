# Vyse CRM: onde paramos (sessão de 03/12/2026)

## Já está pronto
- **Site:** https://vyse-crm.onrender.com (Render srv-dc8i5kmi0phs73cp6gqg).
  - O deploy automático NÃO dispara. Depois de cada push, disparar pela API do Render.
- **Código:** GitHub grupovyse-maker/vysecrm.
  - Está público; recomendei deixar privado.
- **Banco:** Supabase vyse-crm, tabela crm_doc (id principal).
- **Ponte do Claude no PC:** porta 5178. Liga com o Windows pelo vyse-crm.vbs da pasta de inicialização.
- **Conector MCP vyse-crm:** pasta crm-vyse/mcp.
- **WhatsApp não oficial (Evolution, vyse-whats.onrender.com):**
  - O número comercial está conectado por QR (instância "comercial").
  - Foram importadas 94 conversas: aprovei 20 leads e ignorei 15. Ficaram **55 na fila para o Tony revisar**.
- **Tarefas de retomada:** 22 tarefas com mensagem sugerida, seguindo a cadência do PDF (funil f5).
  - As mensagens do Pablo e do Werner citam ofertas que o Tony precisa confirmar.
- **Receptor da API oficial:**
  - Rota /webhook/meta, com verificação e assinatura HMAC.
  - Envio pela função meta_enviar (graph v23.0).
  - Variáveis META_* no .env.

## API oficial no número comercial (+55 47 9292-2334)
- **Vyse Conexão (nosso app):** a análise da Meta ainda está em andamento. A coexistência só libera depois da aprovação.
  - Roteiro dos vídeos: conexao-meta/ROTEIRO-VIDEOS-ANALISE.md.
- **DECISÃO PENDENTE, e é a minha recomendação:** usar a **licença grátis que sobrou no DKW** para fazer a coexistência do 9292-2334.
  - Depois, o Vyse Conexão escuta o número, como nas lojas (ver reference_ligar_loja_no_crm).
  - O Tony pede a ativação ao DKW e me avisa quando estiver ligado.
- **Reserva: DatafyAPI** (datafyapi.com.br, documentação em developers.datafyapi.com.br).
  - R$ 49,90 por mês, com 7 dias grátis.
  - Eles dizem ser "Tech Partner" da Meta e que a coexistência é feita pelo app deles.
  - O webhook é cadastrado no painel deles e as mensagens chegam assinadas (cabeçalho x-datafy-signature-256).
  - Se usar: ajustar o receptor para essa assinatura e o meta_enviar para a URL base deles.
- **NUNCA** registrar o 9292-2334 como "número novo + SMS".

## Falta
1. Ligar o número comercial na API oficial (DKW ou Datafy) e testar **só com um número do Tony**.
2. Opcional: receber em tempo real pelo webhook da Evolution (messages.upsert) e responder pelo CRM.
   - O agente SDR responderia sozinho só a lead que chega, e só com o ok do Tony.
3. **Próximo (pedido do Tony, 07/12):** conectar o CRM onde for preciso para os agentes trabalharem dentro dele, prospectando clientes e agendando reuniões para o Tony. Vai ser feito com os nossos agentes junto com o Muse.
4. Tony: apagar a cópia antiga grupovyse-fabio-wielewski/vyse-crm, verificar o e-mail de contato do app na Meta e revisar os 55 da fila.

## Auditoria de responsivo (16/12/2026, pedido do Tony)
- Commit 4f7e2e8, no ar no Render. Os ícones do atalho (PNG) também foram enviados ao GitHub (o `gh` do PC está logado como grupovyse-maker; push com `gh auth token`).
- Corrigido: menu lateral com fundo para fechar, botão "+ Lead" no celular, painel e cartões clicáveis (levam a Pipelines, Agenda, Contatos), pendências do lead clicáveis, arraste de cartão por toque (segurar e arrastar), rolagem não volta ao topo ao salvar, campos 16px (sem zoom no iPhone), botões e chaves de 44px, modal vira gaveta embaixo, formulários de funil e automação empilhados, linhas de tarefa e botões quebram linha, altura 100dvh.
- Não testado em aparelho real: Tony confere pelo celular.

- 16/12 04h38: Pipeline (commit c8f55c6, live): arraste sem blur pesado, coluna de destino destacada, autorrolagem lateral/vertical, toque em 220 ms e botão ⇄ Mover em cada cartão (menu de etapas). Não testado em aparelho real.

## Método de auditoria (Tony, 16/12/2026)
Toda auditoria do CRM inclui: (1) abrir num navegador de verdade e passar pelas 14 telas, (2) medir no celular (390 px, iframe)
e no computador, (3) revisar o design (espaçamento, alinhamento, texto, alvo de toque, contraste).
Teste: copiar a pasta para D:\teste-crm, subir com PORT=5190 sem .env (banco vazio, "Carregar exemplos" em Configurações). Nunca logar no site de produção.
Push: o git-credential-manager trava; usar `git -c credential.helper='!gh auth git-credential' push origin main`. Deploy: API do Render.

## Login salvo pelo navegador (22/12/2026)
- Tela de entrar virou formulário com `autocomplete`, para o navegador oferecer salvar a senha (commit 2115ff8, no ar). Testado em cópia local; falta o Tony confirmar no aparelho dele.

## Portugal (22/12/2026)
- Caçador tem "Busca automática: Portugal" por distrito (cacador_pt.py, lê mapa_pt.json, © OpenStreetMap, e o site de cada stand). Atualizar o mapa: python gerar_mapa_pt.py.
- Canal "Revendas de carros Portugal" (nicho revendas_pt) e cadência fpt (ligação e e-mail; WhatsApp só com autorização).
- Só fonte grátis, por decisão do Tony.

## Guia Portugal (22/12/2026)
- Tela "Guia Portugal" (vGuia em index.html): 40 dias úteis de 04/01 a 26/02/2027, ondas de 30 stands; tarefa de cadência atrasada é arquivada. Cadência "fpt" com ligação, e-mail e WhatsApp. Testada local; publicada em 22/12.
- Cada passo tem botões (ligar, WhatsApp, e-mail, Instagram, site) e texto PT com tradução (linksDe). Instagram de 46 stands gravado nos achados.
- Guia: contatos do dia em um cartão por stand e lista "Todos os stands" (busca e filtro, botão Começar). Publicado em 22/12.
