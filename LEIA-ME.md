# Vyse CRM

CRM do comercial do Grupo Vyse. Ele vende o funil de geração de visitas e agendamento automático para 4 nichos: Clínicas, Revendas, Indústria e Mecânicas.

- **Como rodar:** `python servidor.py`, depois abrir http://localhost:5178.
- **Primeiro acesso:** o primeiro usuário criado vira o Dono.
- **Dados:** ficam em `dados/crm.json`, que não vai para o git. O sistema faz uma cópia de segurança por dia (`dados/copia-AAAA-MM-DD.json`).
- **No celular:** com o celular no mesmo Wi-Fi do PC, abrir http://IP-DO-PC:5178 e tocar em "Adicionar à tela inicial".

## Módulos
Painel · Pipelines por nicho (quadro de arrastar) · Contatos · Tarefas · Agenda (mês e semana) · Funis de prospecção (cadências)
· Agente SDR · Automações (fluxos estilo ManyChat + agentes) · Conexões · Equipe (Dono, Sócio, Vendedor) · Configurações.

Recursos tirados dos CRMs grandes: nota do lead (0–100, quente/morno/frio), aviso de negócio parado com tarefa automática,
previsão ponderada pela etapa, cadências que geram tarefas e conversão por estratégia de prospecção.

## O que ainda não está ligado de verdade
As conexões (WhatsApp oficial e não oficial, Instagram, Google Agenda, IA) guardam a configuração, mas ainda não trocam mensagens.
Os fluxos e os agentes estão desenhados e com liga/desliga, mas ainda não executam sozinhos.
Próximo passo: subir para a nuvem (Supabase + servidor) e ligar o WhatsApp oficial e o agente SDR.
