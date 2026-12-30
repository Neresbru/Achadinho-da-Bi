import { Report, SearchHistory } from "./search";
import React, { useState } from "react";
import {
  Heart,
  LayoutGrid,
  List,
  SlidersHorizontal,
  Check,
  Plus,
  Search,
} from "lucide-react";
import {
  Fields,
  filters,
  fields,
  columns,
  download,
  Empty,
  Thumb,
  money,
  total,
  stage,
  labels,
  states,
  date,
  fileData,
} from "./ui";
export function Importer({ s, mut, call }: any) {
  const [csv, set] = useState(""),
    [rows, show] = useState<any[]>([]);
  return (
    <>
      <section>
        <h3>Importar ofertas</h3>
        <button onClick={() => download("modelo.csv", columns + "\r\n")}>
          Baixar modelo CSV
        </button>
        <p>
          Até 500 linhas em UTF-8. Valores em reais e datas no formato
          AAAA-MM-DDTHH:mm.
        </p>
        <input
          type="file"
          accept=".csv"
          onChange={async (e) => {
            show([]);
            set("");
            const csv = await e.target.files![0].text();
            const res = await call("csv", { csv });
            set(csv);
            show(res);
          }}
        />
        {rows.map((x) => (
          <p key={x.linha}>
            {x.linha} · {x.nome} — {x.status}
          </p>
        ))}
        {csv && (
          <button
            className="primary"
            onClick={async () => {
              show(await mut("csv", { csv, confirm: true }));
              set("");
            }}
          >
            Confirmar importação dos válidos
          </button>
        )}
      </section>
      <section>
        <h3>Importações anteriores</h3>
        {s.import_batches.map((x: any) => (
          <details key={x.id}>
            <summary>
              {date(x.created)} · {x.data.total} registros
            </summary>
            {x.data.linhas.map((r: any) => (
              <p key={r.linha}>
                {r.nome} · {r.status}
              </p>
            ))}
          </details>
        ))}
      </section>
    </>
  );
}

import { situation, pendingByRule, watching } from "./ui";
export function ProductForm({ p, mut, marketing, onDone, quick }: any) {
  const [d, set] = useState<any>(
    Object.fromEntries(
      Object.keys(fields).map((k) => [
        k,
        p?.[k] ?? (Array.isArray(fields[k]?.[1]) ? fields[k][1][0] : ""),
      ]),
    ),
  );
  const [correct, allow] = useState(false);
  const locked = p?.receipt
    ? Object.keys(p).filter((k) => p[k] != null && p[k] !== "")
    : p?.sync
      ? ["url", "externo", ...(correct ? [] : p.apiFields || [])]
      : [];
  const primary = quick
    ? ["original"]
    : marketing
      ? ["marketplace", "nome", "preco", "original"]
      : [
          "marketplace",
          "nome",
          "preco",
          "original",
          "desconto_informado",
          "disponibilidade",
          "validade",
        ];
  const schema = (keys: string[]) =>
    Object.fromEntries(keys.map((k) => [k, fields[k]]));
  const save = async () => {
    const data = { ...d };
    const id = await mut(marketing ? "manual" : "save", {
      id: p?.id,
      data,
      receipt: p?.receipt,
      revision: p?.revision,
    });
    onDone(id);
  };
  return (
    <div className="stack">
      {p?.sync && (
        <label>
          <input
            type="checkbox"
            checked={correct}
            onChange={(e) => allow(e.target.checked)}
          />
          Corrigir campos da API e preservar as correções em futuras consultas
        </label>
      )}
      <Fields
        locked={locked}
        schema={schema(
          primary.filter(
            (k) =>
              (!p?.marketplace || k !== "marketplace") && !locked.includes(k),
          ),
        )}
        d={d}
        set={set}
      />
      {!quick && (
        <details>
          <summary>
            {marketing ? "Editar informações" : "Foto e informações adicionais"}
          </summary>
          <label>
            Enviar imagem
            <input
              type="file"
              disabled={locked.includes("imagem")}
              accept="image/png,image/jpeg,image/webp"
              onChange={async (e) =>
                set({ ...d, imagem: await fileData(e.target.files![0]) })
              }
            />
          </label>
          {d.imagem && <Thumb p={d} />}
          <Fields
            locked={locked}
            schema={schema(
              Object.keys(fields).filter(
                (k) =>
                  !primary.includes(k) &&
                  !(marketing && ["afiliado", "conta"].includes(k)) &&
                  !(k === "imagem" && d.imagem?.startsWith("data:")),
              ),
            )}
            d={d}
            set={set}
          />
        </details>
      )}
      {!quick && p?.id && (
        <small>Alterar o cadastro exige revisar o texto e a arte.</small>
      )}
      {(!quick || d.original) && (
        <button className="primary" onClick={save}>
          {quick
            ? "Atualizar preço anterior"
            : marketing
              ? p?.id
                ? "Salvar informações"
                : "Gerar marketing"
              : "Salvar oferta"}
        </button>
      )}
    </div>
  );
}
export function ProductSummary({ p, compact }: any) {
  return (
    <div className="summary">
      <Thumb p={p} />
      <div>
        <small>
          {p.marketplace}
          {!compact && p.categoria && " · " + p.categoria}
        </small>
        <h3>{p.nome}</h3>
        <div className="row">
          <strong>{money(p.preco)}</strong>
          {p.original && <del>{money(p.original)}</del>}
          {!!p.desconto && <em>−{p.desconto}%</em>}
        </div>
        <small>
          {!compact && p.nota != null && "★ " + p.nota + " · "}
          {p.vendas_api != null &&
            "API " + p.vendas_api + " vendas (período não confirmado) · "}
          {p.acumuladas != null && p.acumuladas + " acumuladas · "}
          {p.vendas_publicas && "Loja " + p.vendas_publicas + " · "}
          {p.vendas != null && "Cadastro " + p.vendas + " vendas · "}
          {!compact && p.disponibilidade}
        </small>
        {!compact && (
          <small>
            {p.origem} {p.sync && " · Shopee " + date(p.sync)}
            {p.manualAt && " · Manual " + date(p.manualAt)}
          </small>
        )}
      </div>
    </div>
  );
}
export function ProductHistory({ p, s }: any) {
  const prices = s.product_prices
    .filter((x: any) => x.product === p.id)
    .reverse();
  return (
    <details>
      <summary>Preço, decisões e links</summary>
      {prices.map((x: any) => (
        <p key={x.id}>
          <small>
            {date(x.created)} · {x.data.origem} ·{" "}
            {x.data.alterações?.join(", ")}
          </small>
          <progress
            value={x.data.preco}
            max={Math.max(...prices.map((y: any) => +y.data.preco))}
          />{" "}
          {money(x.data.preco)}
        </p>
      ))}
      {[...s.product_approvals, ...s.affiliate_links]
        .filter((x: any) => x.product === p.id)
        .map((x: any) => (
          <p key={x.id}>
            {date(x.created)} · {s.names[x.actor]} ·{" "}
            {x.data.estado || x.data.status} {x.data.observacao || x.data.url}
          </p>
        ))}
    </details>
  );
}
export function Offers(props: any) {
  const { s, filter, mut, go, tell } = props;
  const [result, report] = useState<any>(null);
  const [tab, choose] = useState(filter || "Pendentes"),
    [f, set] = useState<any>({}),
    [id, pick] = useState(""),
    [limit, more] = useState(12),
    [batch, select] = useState<string[]>([]),
    [compact, list] = useState(false);
  const rules = s.search_profiles.filter((x: any) => x.data.ativo);
  const all = s.products.filter((p: any) =>
    tab === "Novas"
      ? p.origem === "Automática" &&
        date(p.created, false) === date(Date.now() / 1000, false)
      : tab === "Hoje"
        ? date(p.created, false) === date(Date.now() / 1000, false)
        : tab === "Acompanhando"
          ? watching(p)
          : tab === "Todas" || situation(p) === tab,
  );
  const subset = all.filter(
    (p: any) =>
      tab !== "Pendentes" ||
      f.todas ||
      p.recoveredAt ||
      ["Automática", "Recuperada"].includes(p.origem) ||
      pendingByRule(s, p),
  );
  const contains = (x: string, y: string) =>
    !y || (x || "").toLowerCase().includes(y.toLowerCase());
  const num = (n: any) => Number(String(n).replace(",", "."));
  const ps = subset
    .filter(
      (p: any) =>
        contains([p.nome, p.descricao, p.marca].join(" "), f.q) &&
        contains(p.categoria, f.categoria) &&
        (!f.marketplace || p.marketplace === f.marketplace) &&
        (!f.regra || p.rules.includes(f.regra)) &&
        (!f.min || +p.preco >= num(f.min)) &&
        (!f.max || +p.preco <= num(f.max)) &&
        ["nota", "desconto"].every(
          (k) => !f[k] || (p[k] != null && +p[k] >= num(f[k])),
        ) &&
        (!f.cupom || p.cupom) &&
        (!f.disponivel || p.disponibilidade === "Disponível"),
    )
    .sort((a: any, b: any) =>
      f.ordem === "Maior score"
        ? total(b) - total(a)
        : f.ordem === "Menor preço"
          ? a.preco - b.preco
          : f.ordem === "Maior desconto"
            ? b.desconto - a.desconto
            : f.ordem === "Maior nota"
              ? b.nota - a.nota
              : b.updated - a.updated,
    );
  const p = s.products.find((x: any) => x.id === id);
  const decide = async (ids: string[], status: string, note = "") => {
    await mut("decide", { ids, status, note });
    pick("");
    select([]);
    tell(
      status === "Aprovado"
        ? "Oferta enviada para Criar Marketing."
        : status === "Rejeitado"
          ? "Oferta reprovada."
          : "Oferta recuperada.",
    );
  };
  function actions(x: any) {
    const st = situation(x);
    return st === "Aprovadas" ? (
      <button
        className="primary"
        onClick={() => go("Criar Marketing", "", x.id)}
      >
        Criar marketing
      </button>
    ) : (
      <div className="actions">
        <button className="primary" onClick={() => decide([x.id], "Aprovado")}>
          Aprovar
        </button>
        {st !== "Reprovadas" && (
          <button
            className="reject"
            onClick={() => decide([x.id], "Rejeitado")}
          >
            Reprovar
          </button>
        )}
        {st === "Pendentes" ? (
          <button
            onClick={async () => {
              await mut("watch", { id: x.id });
              pick("");
              tell("Oferta em acompanhamento.");
            }}
          >
            Acompanhar
          </button>
        ) : (
          <button onClick={() => decide([x.id], "Pendente")}>
            Voltar à fila
          </button>
        )}
      </div>
    );
  }
  const tabs = (
    <div className="tabs">
      {[
        "Pendentes",
        "Acompanhando",
        "Aprovadas",
        "Reprovadas",
        "Descartadas",
        "Histórico de buscas",
      ].map((k) => (
        <button
          key={k}
          aria-pressed={tab === k}
          onClick={() => {
            choose(k);
            report(null);
            select([]);
            more(12);
          }}
        >
          {k}
        </button>
      ))}
    </div>
  );
  if (tab === "Descartadas" || tab === "Histórico de buscas")
    return (
      <section>
        {tabs}{" "}
        <SearchHistory {...props} key={tab} discarded={tab === "Descartadas"} />
      </section>
    );
  if (p)
    return (
      <section>
        <button className="back" onClick={() => pick("")}>
          ← Ofertas
        </button>
        <ProductSummary p={p} />
        <SyncProduct {...props} p={p} />
        {actions(p)}
        <p>{p.descricao}</p>
        {p.url && s.space === "real" && (
          <a href={p.url} target="_blank" rel="noreferrer">
            Ver na loja
          </a>
        )}
        <details>
          <summary>Editar oferta</summary>
          <ProductForm {...props} p={p} onDone={() => pick("")} />
        </details>
        <details>
          <summary>Outras decisões</summary>
          {p.status === "Aprovado" && (
            <button onClick={() => mut("favorite", { id: p.id })}>
              {p.favorito ? "Parar acompanhamento" : "Acompanhar"}
            </button>
          )}
          {["Rejeitado", "Arquivado", "Pendente"]
            .filter(
              (k) =>
                p.status !== k && (k !== "Pendente" || p.status === "Aprovado"),
            )
            .map((k) => (
              <button
                key={k}
                onClick={() => {
                  const note = prompt("Observação (opcional)");
                  if (note !== null) decide([p.id], k, note);
                }}
              >
                {k === "Rejeitado"
                  ? "Reprovar com motivo"
                  : k === "Arquivado"
                    ? "Arquivar"
                    : "Retornar à fila"}
              </button>
            ))}
        </details>
        <details>
          <summary>
            Score {total(p)} / 100 {p.pontos.includes(null) && " • parcial"}
          </summary>
          {labels.map((k, i) => (
            <p key={k}>
              {k} · {p.pontos[i] ?? "Sem dados"} / {s.cfg.pesos[i]}
            </p>
          ))}
        </details>
        <ProductHistory p={p} s={s} />
      </section>
    );
  return (
    <>
      <section>
        <div className="row">
          <input
            type="search"
            placeholder="Buscar ofertas"
            aria-label="Buscar ofertas"
            value={f.q || ""}
            onChange={(e) => {
              set({ ...f, q: e.target.value });
              select([]);
            }}
          />
          <button
            onClick={async () => {
              report(null);
              report(await mut("refresh", { summary: true }));
            }}
          >
            Buscar agora
          </button>
        </div>
        {tabs} <Report {...props} result={result} />{" "}
        <details>
          <summary>Filtros e opções</summary>
          <label>
            Situação
            <select
              value={tab}
              onChange={(e) => {
                choose(e.target.value);
                select([]);
              }}
            >
              {[
                "Pendentes",
                "Acompanhando",
                "Reprovadas",
                "Aprovadas",
                "Hoje",
                "Todas",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <Fields
            schema={{
              marketplace: filters.marketplace,
              categoria: "Categoria",
              regra: ["Regra", ["", ...rules.map((x: any) => x.data.nome)]],
              min: "Preço mínimo",
              max: "Preço máximo",
              nota: "Avaliação mínima",
              desconto: "Desconto mínimo (%)",
              ordem: filters.ordem,
              cupom: filters.cupom,
              disponivel: filters.disponivel,
              todas: ["Incluir ofertas fora das regras", "checkbox"],
              lote: ["Selecionar e comparar", "checkbox"],
            }}
            d={f}
            set={(v: any) => {
              set(v);
              select([]);
            }}
          />
          <div className="row">
            <button
              onClick={() => {
                set({});
                select([]);
              }}
            >
              Limpar filtros
            </button>
            <button onClick={() => list(!compact)}>
              {compact ? "Cartões" : "Lista"}
            </button>
          </div>
          <details>
            <summary>Cadastrar sem link</summary>
            <ProductForm {...props} onDone={() => go("Ofertas", "Todas")} />
          </details>
          <details>
            <summary>Importar CSV</summary>
            <Importer {...props} />
          </details>
        </details>
        <small>
          {ps.length} ofertas · {tab}
          {subset.length < all.length &&
            " · " + (all.length - subset.length) + " fora das regras ativas"}
        </small>
      </section>
      {batch.length > 0 && (
        <section>
          {ps
            .filter((x: any) => batch.includes(x.id))
            .map((x: any) => (
              <div key={x.id}>
                {x.nome} · {money(x.preco)} · {total(x)} pts
              </div>
            ))}
          <div className="row">
            <button onClick={() => decide(batch, "Aprovado")}>
              Aprovar seleção
            </button>
            <button onClick={() => decide(batch, "Rejeitado")}>
              Reprovar seleção
            </button>
          </div>
        </section>
      )}
      <div className={compact ? "stack" : "offerGrid"}>
        {ps.slice(0, limit).map((x: any) => (
          <section key={x.id} className="offer">
            {f.lote && (
              <label>
                <input
                  type="checkbox"
                  checked={batch.includes(x.id)}
                  onChange={() =>
                    select(
                      batch.includes(x.id)
                        ? batch.filter((k) => k !== x.id)
                        : [...batch, x.id],
                    )
                  }
                />
                Selecionar
              </label>
            )}
            <button
              className="plain"
              onClick={() => {
                pick(x.id);
                scrollTo(0, 0);
              }}
            >
              <ProductSummary p={x} />
            </button>
            {!!x.rules.length && <small>Regras · {x.rules.join(" • ")}</small>}
            {x.mudanca && <em>{x.mudanca}</em>}
            {actions(x)}
          </section>
        ))}
      </div>
      {!ps.length && (
        <Empty>
          Nenhuma oferta nesta seleção. Confira os filtros ou as regras.
        </Empty>
      )}
      {ps.length > limit && (
        <button onClick={() => more(limit + 12)}>Ver mais</button>
      )}
    </>
  );
}

export function SyncProduct({ p, s, mut, tell }: any) {
  if (s.space !== "real" || p.marketplace !== "Shopee") return null;
  return (
    <>
      <button
        onClick={async () => tell(await mut("syncProduct", { id: p.id }))}
      >
        Atualizar dados do produto
      </button>
      {p.precoPendente && (
        <p className="warn">
          Preço original anterior de {money(p.precoPendente)} aguardando
          reconfirmação.
        </p>
      )}
      {p.sync && (
        <details>
          <summary>Fontes e conferência</summary>
          {p.apiSnapshot && (
            <details>
              <summary>Dados da API sem credenciais</summary>
              <pre style={{ whiteSpace: "pre-wrap" }}>
                {JSON.stringify(p.apiSnapshot, null, 2)}
              </pre>
            </details>
          )}
          {Object.entries(p.dates || {}).map(([key, v]: any) => (
            <small key={key}>
              {key} · conferência manual em {date(v)}
            </small>
          ))}
          <p>
            {p.fonte} · {date(p.sync)} · preço mínimo {money(p.apiPrice)} ·
            desconto {p.apiDiscount != null ? p.apiDiscount + "%" : "ausente"} ·
            vendas {p.vendas_api ?? "ausentes"}
          </p>
          <p>
            Preço original, estoque, avaliações em quantidade e acumulado exigem
            conferência manual. O período das vendas da API não foi confirmado.
          </p>
          {p.correcoes?.length > 0 && (
            <small>Correções preservadas • {p.correcoes.join(", ")}</small>
          )}
        </details>
      )}
    </>
  );
}
