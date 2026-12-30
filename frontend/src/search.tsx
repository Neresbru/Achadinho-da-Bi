import React, { useEffect, useState } from "react";
import { date, summary, money } from "./ui";

function Reasons({ items }: any) {
  return (
    <>
      {items?.map((x: any, i: number) => (
        <small key={i}>
          {x.campo} · recebido{" "}
          {x.recebido == null ? "não informado" : String(x.recebido)} · esperado{" "}
          {String(x.esperado)}
        </small>
      ))}
    </>
  );
}
function Item({ x, s, mut }: any) {
  const [profile, select] = useState(""),
    [result, set] = useState<any>(null);
  const raw = x.raw || {};
  return (
    <section className="searchItem">
      <small>
        {x.marketplace} · {x.summary?.nome} · {date(x.time)} · pág. {x.page}
      </small>
      <strong>{x.nome || "Produto sem nome"}</strong>{" "}
      {raw.preco && money(raw.preco)}
      <p>
        {x.status} {raw.externo && " · " + raw.externo}
      </p>
      <Reasons items={x.reasons} />
      {raw.url && (
        <a href={raw.url} target="_blank" rel="noreferrer">
          Conferir na loja
        </a>
      )}
      {x.summary && (
        <details>
          <summary>Parâmetros e valores</summary>
          <small>Execução {x.summary.execution}</small>
          <pre>
            {JSON.stringify({ regra: x.summary.params, produto: raw }, null, 2)}
          </pre>
        </details>
      )}
      {mut && x.discarded && raw.externo && x.status !== "Produto inválido" && (
        <details>
          <summary>Encaminhar para análise</summary>
          <select
            value={profile}
            aria-label="Regra de reprocessamento"
            onChange={(e) => {
              select(e.target.value);
              set(null);
            }}
          >
            <option value="">Sem filtro adicional</option>
            {s.search_profiles.map((r: any) => (
              <option key={r.id} value={r.id}>
                {r.data.nome}
              </option>
            ))}
          </select>
          <small>
            O reprocessamento usa dados locais. Se elegível, a oferta volta para
            Pendentes, inclusive se já decidida.
          </small>
          <button
            onClick={async () => {
              if (confirm("Encaminhar para a fila de análise se elegível?"))
                set(await mut("recoverItem", { id: x.id, profile }));
            }}
          >
            {profile ? "Reprocessar com regra" : "Enviar para Pendentes"}
          </button>
          {result && (
            <>
              <p>
                {result.accepted
                  ? "Encaminhado para análise."
                  : "Fora dos critérios."}
              </p>
              <Reasons items={result.reasons} />
            </>
          )}
        </details>
      )}
    </section>
  );
}
function RuleResult({ r, call, s, mut }: any) {
  const [open, set] = useState(false);
  const level =
    r.level || (r.erros?.length ? "error" : r.matched ? "success" : "warning");
  return (
    <div className={"searchResult " + level}>
      <strong>
        {r.nome} · {date(r.time)}
      </strong>
      <p>{summary(r)}</p>
      <small>
        {r.attempts?.length
          ? r.attempts.reduce((a: number, x: any) => a + x.ms, 0) + " ms de API"
          : "Sem medição da API"}{" "}
        · {r.origem}
      </small>
      <button onClick={() => set(!open)}>
        {open ? "Fechar detalhes" : "Ver detalhes"}
      </button>
      {open && (
        <>
          <small>
            Execução {r.execution} · lote {r.run}
          </small>
          {r.attempts?.map((x: any, i: number) => (
            <small key={i}>
              {date(x.time)} · pág. {x.page} · tentativa {x.attempt} · HTTP{" "}
              {x.http ?? "—"} · provedor {x.provider ?? "—"} · {x.count} itens ·{" "}
              {x.ms} ms {x.error}
            </small>
          ))}
          <pre>{JSON.stringify(r.params, null, 2)}</pre>
          {r.items ? (
            r.items.map((x: any) => <Item key={x.id} x={x} />)
          ) : (
            <SearchHistory
              execution={r.execution}
              call={call}
              mut={mut}
              s={s}
            />
          )}
        </>
      )}
    </div>
  );
}
export function Report({ result, ...props }: any) {
  if (!result) return null;
  return (
    <div className="stack" role="status">
      <div className={"searchResult " + result.level}>
        <strong>
          {result.level === "error"
            ? "Falha na busca"
            : result.level === "warning"
              ? "Verifique o resultado"
              : "Busca concluída"}
        </strong>
        <p>{summary(result)}</p>
      </div>
      {result.rules.map((r: any) => (
        <RuleResult key={r.execution} r={r} {...props} />
      ))}
    </div>
  );
}
export function SearchHistory({
  execution,
  discarded = false,
  call,
  mut,
  s,
}: any) {
  const [page, setPage] = useState(1),
    [data, set] = useState<any>(null);
  useEffect(() => {
    let active = true;
    set(null);
    call("searchHistory", { execution, discarded, page })
      .then((r: any) => {
        if (active) set(r);
      })
      .catch(() => {
        if (active) set({ error: true });
      });
    return () => {
      active = false;
    };
  }, [execution, discarded, page]);
  if (!data) return <small>Consultando histórico…</small>;
  if (data.error)
    return <p className="warn">Não foi possível carregar o histórico.</p>;
  return (
    <div className="stack">
      <small>
        Detalhes individuais por {data.days} dia(s). Resumos preservados.
      </small>
      {!data.rows.length && <p>Nenhum registro disponível nesta página.</p>}
      {data.rows.map((x: any) =>
        execution || discarded ? (
          <Item x={x} key={x.id} s={s} mut={mut} />
        ) : (
          <RuleResult r={x} key={x.execution} s={s} call={call} mut={mut} />
        ),
      )}
      <div className="row">
        <button disabled={page === 1} onClick={() => setPage(page - 1)}>
          Anterior
        </button>
        Página {page}
        <button disabled={!data.more} onClick={() => setPage(page + 1)}>
          Próxima
        </button>
      </div>
    </div>
  );
}
