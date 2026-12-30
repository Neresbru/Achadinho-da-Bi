import { Report } from "./search";
import { summary } from "./ui";
import React, { useState } from "react";
import { Fields, markets, filters, channels, date, money, Empty } from "./ui";
import { Manage } from "./manage";
import { Plus, ShoppingBag, ShoppingCart, Store, Sparkles } from "lucide-react";

export function Rules({ s, mut, call }: any) {
  const [result, report] = useState<any>(null);
  const [edit, setEdit] = useState<any>(null);
  const [d, set] = useState<any>({});
  function start(r: any, duplicate = false) {
    report(null);
    const v = r.data || {};
    set({
      ...v,
      modo: v.modo || "Ampla",
      limite: v.limite || 30,
      metrica: v.metrica || "API",
      nome: (v.nome || "") + (duplicate ? " (cópia)" : ""),
      markets: v.markets || (v.marketplace ? [v.marketplace] : []),
      ativo: v.ativo ?? true,
    });
    setEdit(duplicate ? {} : r);
    scrollTo(0, 0);
  }
  if (edit)
    return (
      <section>
        <button
          className="back"
          onClick={() => {
            report(null);
            setEdit(null);
          }}
        >
          ← Regras
        </button>
        <Fields
          schema={{
            nome: "Nome da regra",
            categoria: "Categoria",
            categoryId: "ID oficial da categoria Shopee",
            limite: filters.limite,
            metrica: [
              "Métrica de vendas Shopee",
              ["API", "Acumuladas", "Cadastro"],
            ],
            q: "Palavra-chave",
            modo: ["Modalidade", ["Ampla", "Inteligente", "Exata"]],
            min: "Preço mínimo",
            max: "Preço máximo",
            minSales: "Vendas mínimas",
            maxSales: "Vendas máximas",
            nota: "Avaliação mínima",
            desconto: "Desconto mínimo (%)",

            ativo: ["Regra ativa", "checkbox"],
          }}
          d={d}
          set={(next: any) => {
            report(null);
            set(next);
          }}
        />
        <fieldset>
          <legend>Marketplaces • vazio inclui todos</legend>
          {markets.map((k) => (
            <label key={k}>
              <input
                type="checkbox"
                checked={d.markets.includes(k)}
                onChange={() => {
                  report(null);
                  set({
                    ...d,
                    markets: d.markets.includes(k)
                      ? d.markets.filter((x: string) => x !== k)
                      : [...d.markets, k],
                  });
                }}
              />
              {k}
            </label>
          ))}
        </fieldset>
        <details>
          <summary>Outros critérios</summary>
          <Fields
            schema={{
              excluir: filters.excluir,
              avaliacoes: filters.avaliacoes,
              disponivel: filters.disponivel,
              cupom: filters.cupom,
              ordem: filters.ordem,
              subcategoria: "Subcategoria",
            }}
            d={d}
            set={(next: any) => {
              report(null);
              set(next);
            }}
          />
        </details>
        <small>
          Ampla aceita a relevância da Shopee. Inteligente compara variações das
          palavras. Exata exige a expressão normalizada. Shopee recebe
          palavra-chave, ID de categoria e paginação. Associe o nome comercial
          ao ID oficial nesta regra. Demais filtros são locais. Vendas da API
          têm período desconhecido. Valores aproximados ficam fora dos filtros.
        </small>
        <button
          onClick={async () => {
            report(null);
            report(await call("testRule", { data: d }));
          }}
        >
          Testar regra
        </button>
        <Report result={result} call={call} s={s} />
        <button
          className="primary"
          onClick={async () => {
            report(null);
            await mut("profile", { id: edit.id, data: d });
            setEdit(null);
          }}
        >
          Salvar regra
        </button>
      </section>
    );
  return (
    <>
      <button className="primary newRule" onClick={() => start({})}>
        <Plus />
        Nova regra
      </button>
      <Report result={result} call={call} mut={mut} s={s} />
      {!s.search_profiles.length && (
        <Empty>Crie uma regra para filtrar as ofertas pendentes.</Empty>
      )}
      {s.search_profiles.map((r: any) => {
        const v = r.data,
          ms = v.markets || (v.marketplace ? [v.marketplace] : []);
        return (
          <section key={r.id}>
            <div className="pair">
              <h3>{v.nome}</h3>
              <em>{v.ativo ? "Ativa" : "Inativa"}</em>
            </div>
            <div>
              {v.categoria || "Todas as categorias"} ·{" "}
              {ms.join(", ") || "Todos os marketplaces"}
              <small>
                {v.min
                  ? "A partir de " + money(String(v.min).replace(",", "."))
                  : ""}{" "}
                {v.max
                  ? "Até " + money(String(v.max).replace(",", "."))
                  : !v.min
                    ? "Sem limite de preço"
                    : ""}
              </small>
            </div>
            <small>
              {r.last
                ? date(r.last.created) +
                  " · " +
                  (r.last.data.total ?? "—") +
                  " ofertas"
                : "Ainda não executada"}
            </small>
            {!!(r.missing || r.last?.data.faltantes)?.length && (
              <small className="warn">
                Catálogo local com dados ausentes •{" "}
                {(r.missing || r.last.data.faltantes).join(", ")}
              </small>
            )}
            <details>
              <summary>Gerenciar regra</summary>
              {r.last && (
                <>
                  <p>{summary(r.last.data)}</p>
                  {Object.entries(r.last.data.motivos || {}).map(
                    ([reason, n]: any) => (
                      <small key={reason}>
                        {reason} · {n}
                      </small>
                    ),
                  )}
                </>
              )}
              <div className="row">
                <button onClick={() => start(r)}>Editar</button>
                <button
                  onClick={() =>
                    mut("profile", {
                      id: r.id,
                      data: { ...v, ativo: !v.ativo },
                    })
                  }
                >
                  {v.ativo ? "Desativar" : "Ativar"}
                </button>
                <button onClick={() => start(r, true)}>Duplicar</button>
                <button
                  onClick={async () => {
                    report(null);
                    report(await mut("execute", { id: r.id, summary: true }));
                    scrollTo(0, 0);
                  }}
                >
                  Executar agora
                </button>
                <button
                  className="reject"
                  onClick={() =>
                    confirm("Excluir esta regra? As ofertas serão mantidas.") &&
                    mut("profile", { id: r.id, data: v, remove: true })
                  }
                >
                  Excluir
                </button>
              </div>
            </details>
          </section>
        );
      })}
    </>
  );
}
function IntegrationCard({ s, mut, name, Icon, tell }: any) {
  const v = s.providers[name] || {},
    ai = name === "OpenAI",
    cfg = s.integrations[name] || {};
  const [d, set] = useState<any>({
    model: cfg.model || "",
    account: cfg.account || "",
    appId: "",
    secret: "",
  });
  async function action(action: string) {
    if (action === "Remover" && !confirm("Remover esta configuração?")) return;
    const result = await mut("integration", {
      name,
      action,
      ...(action === "Salvar" ? d : {}),
    });
    set(action === "Remover" ? {} : { ...d, appId: "", secret: "" });
    tell(result);
  }
  return (
    <section>
      <details className="connector">
        <summary>
          <Icon /> {name}
          <small>
            {s.space === "demo"
              ? "Demonstração"
              : !ai && name !== "Shopee"
                ? "Operação não suportada"
                : name === "Shopee" && cfg.format !== "shopee1"
                  ? "Não configurada"
                  : v.status || "Não configurada"}
            {v.lastSync && " · " + date(v.lastSync)}
          </small>
        </summary>
        {s.space === "demo" ? (
          <p>Configurações disponíveis no ambiente real.</p>
        ) : (
          <>
            {!ai && (
              <p>
                {name === "Shopee"
                  ? "Use as credenciais da Open API de Afiliados Brasil. Salve e teste a conexão. Para manter as credenciais salvas, deixe os dois campos vazios."
                  : "Consulta automática não suportada. Cole o link fornecido pelo programa e preencha os dados manualmente."}
              </p>
            )}
            <Fields
              schema={
                ai
                  ? { model: "Modelo", secret: ["Chave da API", "password"] }
                  : {
                      account: "Apelido da conta de afiliado",
                      ...(name === "Shopee"
                        ? {
                            appId: ["App ID", "password"],
                            secret: ["Secret da API", "password"],
                          }
                        : {}),
                    }
              }
              d={d}
              set={set}
            />
            <div className="row">
              <button className="primary" onClick={() => action("Salvar")}>
                Salvar
              </button>
              {(ai || name === "Shopee") && (
                <button
                  disabled={!!(d.appId || d.secret)}
                  onClick={() => action("Testar")}
                >
                  Testar conexão
                </button>
              )}
              {ai && v.status && (
                <button
                  onClick={() =>
                    action(v.status === "Ativa" ? "Desativar" : "Ativar")
                  }
                >
                  {v.status === "Ativa" ? "Desativar" : "Ativar"}
                </button>
              )}
              {v.status && (
                <button className="reject" onClick={() => action("Remover")}>
                  Remover
                </button>
              )}
            </div>
          </>
        )}
      </details>
    </section>
  );
}
export function Integrations(props: any) {
  return (
    <div className="split">
      {[...markets, "OpenAI"].map((name, i) => (
        <IntegrationCard
          key={name}
          name={name}
          Icon={[ShoppingBag, ShoppingCart, Store, Sparkles][i]}
          {...props}
        />
      ))}
    </div>
  );
}
function Logs({ s }: any) {
  const [d, set] = useState<any>({});
  const types: any = {
    audit_logs: "Atividades",
    search_executions: "Regras",
    synchronization_jobs: "Atualizações",
    integration_logs: "Integrações",
  };
  const actions: any = {
    generate: "Geração de marketing",
    prepare: "Revisão",
    task: "Configuração de tarefa",
    copied: "Cópia",
    draft: "Rascunho",
    publish: "Divulgação",
    decide: "Decisão",
    link: "Link de afiliado",
    watch: "Acompanhamento",
    save: "Cadastro",
    manual: "Confirmação manual",
    asset: "Arte",
    login: "Entrada",
    config: "Configurações",
    integration: "Integração",
    profile: "Regra",
    refresh: "Atualização",
    lookup: "Busca por link",
    execute: "Execução de regra",
  };
  const rows = Object.keys(types)
    .flatMap((k) =>
      s[k].map((r: any) => {
        const a = r.data,
          t = a.ação;
        return {
          ...r,
          type: t === "generate" ? "Marketing" : types[k],
          result: a.resultado || "Registrado",
          title: [
            a.nome || a.origem,
            actions[t] || t || a.acao,
            a.total != null ? a.total + " ofertas" : "",
          ]
            .filter(Boolean)
            .join(" · "),
        };
      }),
    )
    .filter(
      (x) =>
        (!d.type || x.type === d.type) &&
        (!d.result ||
          x.result.toLowerCase().includes(d.result.toLowerCase())) &&
        (!d.de || x.created >= Date.parse(d.de + "T00:00:00-03:00") / 1000) &&
        (!d.ate || x.created <= Date.parse(d.ate + "T23:59:59-03:00") / 1000),
    )
    .sort((a, b) => b.created - a.created);
  return (
    <section>
      <details>
        <summary>Filtrar atividades</summary>
        <Fields
          schema={{
            de: ["De", "date"],
            ate: ["Até", "date"],
            type: ["Tipo", ["", ...Object.values(types), "Marketing"]],
            result: "Situação",
          }}
          d={d}
          set={set}
        />
      </details>
      {!rows.length && <Empty />}
      {rows.map((x) => (
        <div key={x.id}>
          {x.title || x.type} · {x.result}
          <small>
            {date(x.created)} · {s.names[x.actor]} · {x.type}
          </small>
        </div>
      ))}
    </section>
  );
}
export function SettingsArea(props: any) {
  const { s, filter, admin, mut, changeSpace } = props;
  const [tab, select] = useState(filter || "Minha conta"),
    [d, set] = useState(s.preferences);
  const demo = s.space === "demo";
  const options = [
    "Minha conta",

    "Campanhas",
    ...(admin
      ? ["Usuários", "Logs", "Configurações gerais", "Relatórios", "Comissões"]
      : []),
  ];
  return (
    <>
      <label>
        Seção
        <select value={tab} onChange={(e) => select(e.target.value)}>
          {options.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      {tab === "Minha conta" ? (
        <>
          <section>
            <h3>
              {s.user.name} · {s.user.role}
            </h3>
            <Fields
              schema={{
                nome: "Nome",
                email: ["E-mail", "email"],
                channel: ["Canal preferido", ["", ...channels]],
              }}
              d={d}
              set={set}
            />
            <button
              className="primary"
              onClick={() => mut("preferences", { data: d })}
            >
              Salvar preferências
            </button>
            <details>
              <summary>Segurança</summary>
              <Manage {...props} page="Conta" />
            </details>
          </section>
          <section>
            <h3>Ambiente {demo ? "de demonstração" : "real"}</h3>
            <button onClick={changeSpace}>
              {demo ? "Voltar ao real" : "Abrir demonstração"}
            </button>
            {admin &&
              demo &&
              (s.products.length ? (
                <button
                  onClick={() =>
                    confirm("Limpar apenas os dados fictícios?") && mut("clear")
                  }
                >
                  Limpar demonstração
                </button>
              ) : (
                <button onClick={() => mut("demo")}>
                  Carregar 32 produtos
                </button>
              ))}
          </section>
        </>
      ) : tab === "Logs" ? (
        <Logs {...props} />
      ) : (
        <Manage key={tab} {...props} page={tab} />
      )}
    </>
  );
}
