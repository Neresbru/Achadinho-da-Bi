import React, { useState } from "react";
import {
  PackageOpen,
  ChevronRight,
  ArrowRight,
  Plus,
  Search,
  Star,
  Send,
  Clock3,
  BadgeCheck,
  Tags,
} from "lucide-react";
export const markets = ["Shopee", "Amazon", "Magalu"],
  channels = [
    "WhatsApp",
    "Telegram",
    "Instagram Feed",
    "Instagram Stories",
    "Instagram Reels",
  ],
  states = ["Pendente", "Em análise", "Aprovado", "Rejeitado", "Arquivado"];
export const money = (x: any) =>
  x == null
    ? "Indisponível"
    : Number(x).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const date = (n: number, time = true) =>
  new Date(n * 1000).toLocaleString("pt-BR", {
    timeZone: "America/Sao_Paulo",
    dateStyle: "short",
    timeStyle: time ? "short" : undefined,
  });
export const total = (p: any) =>
  Math.round(p.pontos.reduce((s: number, v: number) => s + (v || 0), 0));
export const stage = (p: any) =>
  p.bloqueio === "Oferta expirada"
    ? "Expirado"
    : p.status === "Arquivado"
      ? "Arquivado"
      : p.desatualizado
        ? "Desatualizado"
        : p.pronto && !p.bloqueio
          ? "Pronto para divulgação"
          : p.rascunho
            ? "Rascunho"
            : p.status === "Aprovado"
              ? "Aguardando marketing"
              : p.status;
export const labels = [
  "Desconto",
  "Avaliação",
  "Nº de avaliações",
  "Preço",
  "Disponibilidade",
  "Histórico",
];
export const columns =
  "marketplace;nome;preco;original;categoria;subcategoria;marca;descricao;externo;imagem;adicionais;url;afiliado;conta;nota;avaliacoes;vendas;disponibilidade;cupom;frete;observacoes;validade;verificacao";
export const fields: any = {
  marketplace: ["Marketplace", markets],
  nome: "Nome do produto",
  preco: "Preço promocional (R$)",
  original: "Preço original (R$)",
  desconto_informado: "Desconto (%) se não houver preço original",
  categoria: "Categoria",
  subcategoria: "Subcategoria",
  marca: "Marca",
  descricao: ["Descrição", "area"],
  externo: "Identificador externo",
  imagem: "Imagem principal • URL HTTPS",
  adicionais: ["Imagens adicionais • uma URL por linha", "area"],
  url: "URL original",
  afiliado: "Link de afiliado",
  conta: "Conta de afiliado (apelido)",
  nota: "Avaliação de 0 a 5",
  avaliacoes: "Nº de avaliações",
  vendas: "Quantidade de vendas",
  acumuladas: "Vendas acumuladas confirmadas (exatas)",
  vendas_publicas: "Vendas exibidas na loja (ex. 2 mil+)",
  disponibilidade: [
    "Disponibilidade",
    ["Não informada", "Disponível", "Indisponível"],
  ],
  cupom: "Cupom",
  frete: "Frete",
  observacoes: ["Observações", "area"],
  validade: ["Válida até", "datetime-local"],
  verificacao: ["Preço verificado em", "datetime-local"],
};
export const filters: any = {
  q: "Buscar por nome ou palavra-chave",
  marketplace: ["Marketplace", ["", ...markets]],
  categoria: "Categoria",
  subcategoria: "Subcategoria",
  excluir: "Excluir palavras",
  min: "Preço mínimo",
  max: "Preço máximo",
  nota: "Nota mínima",
  avaliacoes: "Mín. de avaliações",
  desconto: "Desconto mínimo (%)",
  disponivel: ["Só disponíveis", "checkbox"],
  cupom: ["Com cupom", "checkbox"],
  favorito: ["Favoritos", "checkbox"],
  status: ["Curadoria", ["", ...states]],
  ordem: [
    "Ordenar por",
    [
      "Mais recentes",
      "Maior score",
      "Menor preço",
      "Maior desconto",
      "Maior nota",
    ],
  ],
  limite: "Máx. de resultados",
};
export function Fields({ schema, d, set, locked = [] }: any) {
  return (
    <div className="fields">
      {Object.entries(schema).map(([k, v]: any) => {
        const [label, kind] = typeof v === "string" ? [v, "text"] : v;
        const props = {
          disabled: locked.includes(k),
          value: d[k] ?? "",
          onChange: (e: any) =>
            set({
              ...d,
              [k]: kind === "checkbox" ? e.target.checked : e.target.value,
            }),
        };
        return (
          <label key={k} className={kind === "area" ? "wide" : ""}>
            {label}
            {Array.isArray(kind) ? (
              <select {...props}>
                {kind.map((x: string) => (
                  <option key={x} value={x}>
                    {x || "Todos"}
                  </option>
                ))}
              </select>
            ) : kind === "area" ? (
              <textarea {...props} />
            ) : kind === "checkbox" ? (
              <input
                type="checkbox"
                checked={!!d[k]}
                onChange={props.onChange}
              />
            ) : (
              <input
                type={kind}
                autoComplete={kind === "password" ? "new-password" : "off"}
                {...props}
              />
            )}
          </label>
        );
      })}
    </div>
  );
}
export function download(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\uFEFF" + text], { type: "text/csv;charset=utf-8" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
export function csv(rows: any[]) {
  const keys = Object.keys(rows[0] || {});
  const cell = (v: any) =>
    '"' +
    String(v ?? "")
      .replace(/^[\s]*[=+@-]/, "'$&")
      .replaceAll('"', '""') +
    '"';
  download(
    "achadinho-da-bi.csv",
    [keys, ...rows.map((r) => keys.map((k) => r[k]))]
      .map((r) => r.map(cell).join(";"))
      .join("\r\n"),
  );
}
export function Empty({ children = "Nenhum registro encontrado." }: any) {
  return (
    <div className="empty">
      <PackageOpen />
      {children}
    </div>
  );
}
const demoIcons = [
  "🎧",
  "☕",
  "💄",
  "👜",
  "🧸",
  "🛠️",
  "🏃",
  "🖱️",
  "⌚",
  "🍳",
  "🧴",
  "👟",
  "🎨",
  "🔧",
  "🏋️",
  "⌨️",
  "🔊",
  "🍲",
  "🪞",
  "🎒",
  "🧩",
  "🪛",
  "⚽",
  "💻",
  "📷",
  "🫖",
  "💅",
  "🕶️",
  "🚂",
  "🧰",
  "🚴",
  "🖥️",
];
export function Thumb({ p }: any) {
  return p.imagem ? (
    <img
      className="thumb"
      referrerPolicy="no-referrer"
      src={p.imagem}
      alt={p.nome}
    />
  ) : (
    <div className={"thumb " + p.marketplace}>
      {p.origem === "Demonstração" && /^demo-\d+$/.test(p.externo) ? (
        <span aria-hidden="true" style={{ fontSize: "1.7em" }}>
          {demoIcons[Number(p.externo.slice(5))]}
        </span>
      ) : (
        <Tags size={32} />
      )}
    </div>
  );
}
export function Bars({ title, values }: any) {
  const counts: Record<string, number> = {};
  for (const k of values)
    counts[k || "Sem classificação"] =
      (counts[k || "Sem classificação"] || 0) + 1;
  return (
    <section>
      <h3>{title}</h3>
      {!values.length ? (
        <Empty />
      ) : (
        Object.entries(counts).map(([k, n]) => (
          <div className="bar" key={k}>
            <span>{k}</span>
            <i
              style={{
                width: (100 * n) / Math.max(...Object.values(counts)) + "%",
              }}
            />
            <b>{n}</b>
          </div>
        ))
      )}
    </section>
  );
}
export function situation(p: any) {
  if (p.status === "Aprovado") return "Aprovadas";
  if (["Rejeitado", "Arquivado"].includes(p.status)) return "Reprovadas";
  return p.favorito || p.status === "Em análise" ? "Acompanhando" : "Pendentes";
}
export const watching = (p: any) =>
  situation(p) === "Acompanhando" || (p.status === "Aprovado" && p.favorito);
export function pendingByRule(s: any, p: any) {
  return (
    situation(p) === "Pendentes" &&
    (!s.search_profiles.some((x: any) => x.data.ativo) || !!p.rules.length)
  );
}
export function summary(r: any) {
  return [
    r.externa || r.pages || r.returned
      ? "Shopee • " + (r.returned || 0) + " retornos da API"
      : "Sem sincronização externa",
    (r.matched ?? r.total ?? 0) + " correspondências",
    (r.incomplete || 0) + " para análise manual",
    ...(r.origem === "Teste"
      ? []
      : [(r.new || 0) + " novos", (r.existing || 0) + " existentes"]),
    (r.repeated || 0) + " repetidos entre regras",
    (r.discarded || 0) + " descartados",
    ...(r.errors || r.erros || []),
  ].join(" · ");
}
export function Dashboard({ s, go }: any) {
  const ps = s.products,
    history = "Histórico de Marketing";
  const metrics = [
    [
      "Novas ofertas hoje",
      ps.filter(
        (p: any) =>
          p.origem === "Automática" &&
          date(p.created, false) === date(Date.now() / 1000, false),
      ).length,
      "Ofertas",
      "Novas",
    ],
    [
      "Ofertas aguardando análise",
      ps.filter((p: any) => situation(p) === "Pendentes").length,
      "Ofertas",
      "Pendentes",
    ],
    ...["Pendente", "Aprovado", "Divulgado"].map((k) => [
      "Marketing " + k.toLowerCase(),
      ps.filter((p: any) =>
        k === "Divulgado" ? p.divulgado : p.marketing === k,
      ).length,
      history,
      k,
    ]),
  ];
  const last = Math.max(s.lastSync || 0, ...ps.map((p: any) => p.sync || 0));
  return (
    <>
      <div className="metricsV2">
        {metrics.map(([label, n, page, filter]) => (
          <button key={label} onClick={() => go(page, filter)}>
            <strong>{n}</strong>
            {label}
          </button>
        ))}
      </div>
      <section>
        <h3>Última sincronização</h3>
        {last ? date(last) : "Nenhuma consulta externa registrada"}
        {s.space === "real" &&
          ["Shopee", "Amazon", "Magalu", "OpenAI"].map((k) => (
            <div className="pair" key={k}>
              {k}
              <small>
                {["Amazon", "Magalu"].includes(k)
                  ? "Operação não suportada"
                  : s.providers[k]?.status || "Não configurada"}
              </small>
            </div>
          ))}
      </section>
    </>
  );
}
export function finance(s: any) {
  const ds = s.commissions?.map((x: any) => x.data) || [];
  const clicks = ds.filter(
    (x: any) => x.cliques !== undefined && x.cliques !== "",
  );
  const confirmed = ds.filter((x: any) => x.estado === "Confirmada");
  return {
    Cliques: clicks.length
      ? clicks.reduce((n: number, x: any) => n + Number(x.cliques), 0)
      : "Indisponível",
    "Comissões confirmadas": confirmed.length
      ? money(
          confirmed.reduce(
            (n: number, x: any) => n + Math.round(Number(x.valor) * 100),
            0,
          ) / 100,
        )
      : "Indisponível",
  };
}
export function fileData(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    if (!file || file.size > 5000000)
      return reject(Error("Selecione uma imagem de até 5 MB."));
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = () => reject(Error("Falha de leitura"));
    r.readAsDataURL(file);
  });
}
