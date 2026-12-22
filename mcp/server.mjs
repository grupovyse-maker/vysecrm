// Conector do Vyse CRM para o Claude (MCP, stdio). Fala com o servidor do CRM (porta 5178)
// usando a chave em ../dados/chave-claude.txt. Lê e escreve: leads, etapas, notas, tarefas, reuniões, caçador.
// Log vai para stderr: o stdout é do protocolo MCP.
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const AQUI = dirname(fileURLToPath(import.meta.url));
const BASE = process.env.VYSE_CRM_URL || "http://127.0.0.1:5178";
const chave = () => readFileSync(join(AQUI, "..", "dados", "chave-claude.txt"), "utf-8").trim();
const hoje = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 5);

async function ler() {
  const r = await fetch(BASE + "/api/dados", { headers: { Authorization: "Bearer " + chave() } }).catch(() => null);
  if (!r) throw new Error("O Vyse CRM está desligado. Liga com: python servidor.py (pasta Documents\\crm-vyse).");
  if (!r.ok) throw new Error("CRM respondeu " + r.status);
  return r.json();
}
// lê, aplica a mudança e grava; se alguém gravou no meio, tenta de novo
async function mudar(fn) {
  for (let i = 0; i < 4; i++) {
    const { db, versao, usuarios } = await ler();
    const resultado = fn(db, usuarios);
    const r = await fetch(BASE + "/api/dados", {
      method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + chave() },
      body: JSON.stringify({ ...db, _versao: versao }),
    });
    if (r.status === 409) continue;
    if (!r.ok) throw new Error("CRM respondeu " + r.status);
    return resultado;
  }
  throw new Error("O CRM estava sendo alterado ao mesmo tempo; tenta de novo.");
}
// permissões ligadas pelo Tony em "Claude" no menu do CRM
const PERM_PADRAO = { ler: true, criar_leads: true, mover_etapas: true, anotar: true, tarefas: true, agenda: true, cacador: true };
const pode = (db, k) => ({ ...PERM_PADRAO, ...(db.claude || {}) })[k];
const BLOQ = "O Tony não liberou isso para o Claude no CRM (menu Claude).";
const txt = (o) => ({ content: [{ type: "text", text: typeof o === "string" ? o : JSON.stringify(o, null, 1) }] });
const nicho = (db, id) => db.nichos.find((n) => n.id === id) || db.nichos[0];
const achaLead = (db, q) => {
  const s = q.toLowerCase();
  return db.leads.find((l) => l.id === q) || db.leads.find((l) => [l.nome, l.empresa].join(" ").toLowerCase().includes(s));
};
const resumoLead = (db, l) => ({ id: l.id, nome: l.nome, empresa: l.empresa, nicho: nicho(db, l.nicho).nome, etapa: l.etapa, valor: l.valor,
  cidade: l.cidade, origem: l.origem, whats: l.whats, proximo: l.proximo, data: l.data, parado_desde: l.mov });

const server = new McpServer({ name: "vyse-crm", version: "1.0.0" });

server.registerTool("resumo_do_dia", { description: "Resumo do comercial do Grupo Vyse hoje: tarefas vencidas, reuniões próximas, negócios parados, fila do caçador e números por nicho." }, async () => {
  const { db } = await ler(); if (!pode(db, "ler")) return txt(BLOQ); const h = hoje(); const ab = db.leads.filter((l) => !["Fechado", "Perdido"].includes(l.etapa));
  const dias = (a) => Math.round((new Date(h) - new Date(a)) / 864e5);
  return txt({
    hoje: h,
    tarefas_para_hoje: db.tarefas.filter((t) => !t.feito && t.data <= h).map((t) => ({ id: t.id, titulo: t.titulo, data: t.data, lead: db.leads.find((l) => l.id === t.lead)?.nome })),
    reunioes_proximas: db.eventos.filter((e) => e.data >= h).sort((a, b) => (a.data + a.hora).localeCompare(b.data + b.hora)).slice(0, 10)
      .map((e) => ({ titulo: e.titulo, data: e.data, hora: e.hora, marcada_por: e.quem })),
    parados: ab.filter((l) => l.mov && dias(l.mov) >= (db.config.diasParado || 5)).map((l) => ({ nome: l.nome, empresa: l.empresa, etapa: l.etapa, dias: dias(l.mov) })),
    por_nicho: db.nichos.map((n) => ({ nicho: n.nome, em_aberto: ab.filter((l) => l.nicho === n.id).length,
      fechados: db.leads.filter((l) => l.nicho === n.id && l.etapa === "Fechado").length })),
    cacador_fila: (db.cacador?.achados || []).filter((a) => a.status === "fila").length,
  });
});

server.registerTool("buscar_leads", { description: "Lista leads do CRM. Filtra por texto (nome, empresa, cidade), nicho (clinicas, revendas, industria, mecanicas) e etapa.",
  inputSchema: { texto: z.string().optional(), nicho: z.string().optional(), etapa: z.string().optional() } }, async ({ texto, nicho: ni, etapa }) => {
  const { db } = await ler(); if (!pode(db, "ler")) return txt(BLOQ); const s = (texto || "").toLowerCase();
  return txt(db.leads.filter((l) => (!s || [l.nome, l.empresa, l.cidade].join(" ").toLowerCase().includes(s)) && (!ni || l.nicho === ni) && (!etapa || l.etapa === etapa))
    .slice(0, 60).map((l) => resumoLead(db, l)));
});

server.registerTool("ver_lead", { description: "Ficha completa de um lead (por id, nome ou empresa), com histórico, tarefas, reuniões e conversa.",
  inputSchema: { lead: z.string() } }, async ({ lead }) => {
  const { db } = await ler(); if (!pode(db, "ler")) return txt(BLOQ); const l = achaLead(db, lead); if (!l) return txt("Lead não encontrado.");
  return txt({ ...l, tarefas: db.tarefas.filter((t) => t.lead === l.id), reunioes: db.eventos.filter((e) => e.lead === l.id),
    conversa: db.conversas.find((c) => c.lead === l.id)?.msgs });
});

server.registerTool("criar_lead", { description: "Cria um lead no pipeline do nicho.",
  inputSchema: { nome: z.string(), empresa: z.string().optional(), nicho: z.enum(["clinicas", "revendas", "industria", "mecanicas", "outros", "revendas_pt"]), cidade: z.string().optional(),
    whats: z.string().optional(), instagram: z.string().optional(), origem: z.string().optional(), dor: z.string().optional(), valor: z.number().optional() } }, async (a) =>
  txt(await mudar((db, us) => { if (!pode(db, "criar_leads")) return BLOQ;
    const l = { id: uid(), nome: a.nome, empresa: a.empresa || "", nicho: a.nicho, cidade: a.cidade || "", whats: a.whats || "", insta: a.instagram || "",
      origem: a.origem || "Prospecção manual", canal: "WhatsApp oficial", dor: a.dor || "", valor: a.valor ?? db.config.valorPadrao,
      etapa: nicho(db, a.nicho).etapas[0], dono: us[0]?.id, criado: hoje(), mov: hoje(), hist: [{ d: hoje(), t: "Lead criado pelo Claude", por: "Claude" }] };
    db.leads.push(l); return { criado: resumoLead(db, l) };
  })));

server.registerTool("mover_etapa", { description: "Muda a etapa de um lead no pipeline (ex.: 'Reunião marcada', 'Proposta enviada', 'Fechado', 'Perdido').",
  inputSchema: { lead: z.string(), etapa: z.string(), motivo: z.string().optional() } }, async ({ lead, etapa, motivo }) =>
  txt(await mudar((db) => { if (!pode(db, "mover_etapas")) return BLOQ;
    const l = achaLead(db, lead); if (!l) return "Lead não encontrado.";
    const et = nicho(db, l.nicho).etapas; const alvo = et.find((e) => e.toLowerCase() === etapa.toLowerCase());
    if (!alvo) return "Etapa inválida. Etapas deste nicho: " + et.join(", ");
    l.hist.push({ d: hoje(), t: `Etapa: ${l.etapa} → ${alvo}${motivo ? " (" + motivo + ")" : ""}`, por: "Claude" });
    l.etapa = alvo; l.mov = hoje(); if (alvo === "Fechado") l.fechado = hoje(); if (alvo === "Perdido") l.motivo = motivo || "";
    return `${l.nome} agora está em ${alvo}.`;
  })));

server.registerTool("anotar", { description: "Registra uma anotação no histórico do lead e, se quiser, define o próximo passo.",
  inputSchema: { lead: z.string(), nota: z.string(), proximo_passo: z.string().optional(), data: z.string().optional().describe("AAAA-MM-DD") } }, async ({ lead, nota, proximo_passo, data }) =>
  txt(await mudar((db) => { if (!pode(db, "anotar")) return BLOQ;
    const l = achaLead(db, lead); if (!l) return "Lead não encontrado.";
    l.hist.push({ d: hoje(), t: nota, por: "Claude" }); if (proximo_passo) { l.proximo = proximo_passo; l.data = data || hoje(); }
    return "Anotado em " + l.nome + ".";
  })));

server.registerTool("criar_tarefa", { description: "Cria tarefa de vendas (para o Tony ou um vendedor).",
  inputSchema: { titulo: z.string(), data: z.string().describe("AAAA-MM-DD"), lead: z.string().optional(), tipo: z.string().optional(), hora: z.string().optional() } }, async (a) =>
  txt(await mudar((db, us) => { if (!pode(db, "tarefas")) return BLOQ;
    const l = a.lead ? achaLead(db, a.lead) : null;
    db.tarefas.push({ id: uid(), titulo: a.titulo, data: a.data, hora: a.hora || "", lead: l?.id || "", tipo: a.tipo || "WhatsApp", dono: l?.dono || us[0]?.id, feito: false });
    return "Tarefa criada para " + a.data + ".";
  })));

server.registerTool("concluir_tarefa", { description: "Marca uma tarefa como feita (pelo id que aparece no resumo_do_dia).",
  inputSchema: { id: z.string() } }, async ({ id }) =>
  txt(await mudar((db) => { if (!pode(db, "tarefas")) return BLOQ; const t = db.tarefas.find((x) => x.id === id); if (!t) return "Tarefa não encontrada."; t.feito = true; return "Feita: " + t.titulo; })));

server.registerTool("ver_agenda", { description: "Reuniões entre duas datas (AAAA-MM-DD) e horários livres de cada dia.",
  inputSchema: { de: z.string(), ate: z.string() } }, async ({ de, ate }) => {
  const { db } = await ler(); if (!pode(db, "ler")) return txt(BLOQ);
  return txt({ horario: `${db.config.inicio}–${db.config.fim}, reuniões de ${db.config.duracao} min`,
    reunioes: db.eventos.filter((e) => e.data >= de && e.data <= ate).sort((a, b) => (a.data + a.hora).localeCompare(b.data + b.hora)) });
});

server.registerTool("marcar_reuniao", { description: "Marca reunião na agenda do CRM e leva o lead para 'Reunião marcada'. Recusa se o horário já estiver ocupado.",
  inputSchema: { lead: z.string(), data: z.string(), hora: z.string(), tipo: z.string().optional(), local: z.string().optional(), resumo: z.string().optional() } }, async (a) =>
  txt(await mudar((db, us) => { if (!pode(db, "agenda")) return BLOQ;
    const l = achaLead(db, a.lead); if (!l) return "Lead não encontrado.";
    if (db.eventos.some((e) => e.data === a.data && e.hora === a.hora)) return "Horário ocupado. Escolhe outro.";
    db.eventos.push({ id: uid(), titulo: "Reunião · " + l.nome, data: a.data, hora: a.hora, dur: db.config.duracao, quem: "Tony", tipo: a.tipo || "Diagnóstico",
      lead: l.id, local: a.local || "Google Meet", dono: l.dono || us[0]?.id, resumo: a.resumo || "", criado: hoje() });
    const et = nicho(db, l.nicho).etapas; if (et.indexOf(l.etapa) < et.indexOf("Reunião marcada")) { l.etapa = "Reunião marcada"; l.mov = hoje(); }
    l.hist.push({ d: hoje(), t: `Reunião marcada para ${a.data} ${a.hora}`, por: "Claude" });
    return `Reunião com ${l.nome} em ${a.data} às ${a.hora}.`;
  })));

server.registerTool("adicionar_achado", { description: "Põe uma empresa encontrada na fila do Caçador de leads, para o Tony aprovar.",
  inputSchema: { empresa: z.string(), cidade: z.string(), nicho: z.enum(["clinicas", "revendas", "industria", "mecanicas", "outros", "revendas_pt"]), fonte: z.string(), sinal: z.string(), contato: z.string().optional() } }, async (a) =>
  txt(await mudar((db) => { if (!pode(db, "cacador")) return BLOQ;
    let nota = 30; if (/anunci/i.test(a.sinal)) nota += 25; if (/vendedor|atendente/i.test(a.sinal)) nota += 20; if (/demora/i.test(a.sinal)) nota += 20; if (a.contato) nota += 10;
    db.cacador.achados.push({ id: uid(), d: hoje(), status: "fila", empresa: a.empresa, cidade: a.cidade, nicho: a.nicho, fonte: a.fonte, sinal: a.sinal, whats: a.contato || "", nota: Math.min(100, nota) });
    return a.empresa + " entrou na fila do caçador.";
  })));

await server.connect(new StdioServerTransport());
console.error("vyse-crm: conector pronto");
