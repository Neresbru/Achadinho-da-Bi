import React, { useState } from "react";
import {
  Fields,
  Empty,
  date,
  markets,
  channels,
  labels,
  csv,
  stage,
  finance,
  money,
  download,
} from "./ui";
export function Manage({ s, page, mut, go }: any) {
  const [d, set] = useState<any>({
    role: "Operador",
    channel: "WhatsApp",
    estado: "Estimada",
    status: "Ativa",
    produtos: [],
  });
  const [cfg, config] = useState<any>(s.cfg),
    [id, edit] = useState("");
  if (page === "Conta")
    return (
      <section>
        <h3>Alterar senha</h3>
        <Fields
          schema={{
            old: ["Senha atual", "password"],
            password: ["Nova senha (mínimo 10 caracteres)", "password"],
          }}
          d={d}
          set={set}
        />
        <button
          onClick={async () => {
            await mut("password", d);
            location.reload();
          }}
        >
          Alterar e encerrar sessões
        </button>
      </section>
    );
  if (page === "Usuários")
    return (
      <>
        <section>
          <h3>Equipe</h3>
          {s.users.map((x: any) => (
            <div className="pair" key={x.id}>
              {x.name} · {x.role}
              {x.id !== s.user.id && (
                <details>
                  <summary>Editar</summary>
                  <EditUser x={x} mut={mut} />
                </details>
              )}
              {x.id !== s.user.id && (
                <button
                  onClick={() =>
                    confirm("Alterar acesso?") && mut("toggle", { id: x.id })
                  }
                >
                  {x.active ? "Desativar" : "Reativar"}
                </button>
              )}
            </div>
          ))}
          <Fields
            schema={{
              name: "Usuário",
              password: ["Senha (mínimo 10 caracteres)", "password"],
              role: ["Perfil", ["Operador", "Administrador"]],
            }}
            d={d}
            set={set}
          />
          <button
            onClick={async () => {
              await mut("user", d);
              set({ role: "Operador" });
            }}
          >
            Criar usuário
          </button>
        </section>
      </>
    );
  if (page === "Configurações gerais")
    return (
      <section>
        <h3>Parâmetros</h3>
        <Fields
          schema={{
            horas: "Validade da verificação (horas)",
            limite: "Limite de usuários",
            queda: "Reavaliar após queda de preço (%)",
            perfil: "Perfil nas artes",
            channel: ["Canal padrão", channels],
          }}
          d={cfg}
          set={config}
        />
        <div className="fields">
          {labels.map((k, i) => (
            <label key={k}>
              {k}
              <input
                type="number"
                min="0"
                max="100"
                value={cfg.pesos[i]}
                onChange={(e) =>
                  config({
                    ...cfg,
                    pesos: cfg.pesos.map((v: number, j: number) =>
                      i === j ? +e.target.value : v,
                    ),
                  })
                }
              />
            </label>
          ))}
        </div>
        <button onClick={() => mut("config", { data: cfg })}>
          Salvar parâmetros
        </button>
      </section>
    );
  if (page === "Campanhas")
    return (
      <>
        <section>
          <h3>{id ? "Editar" : "Criar"} campanha</h3>
          <Fields
            schema={{
              nome: "Nome",
              descricao: "Descrição",
              channel: ["Canal", channels],
              inicio: ["Início", "date"],
              fim: ["Fim", "date"],
              categoria: "Categoria",
              status: ["Status", ["Ativa", "Planejada", "Encerrada"]],
              observacoes: "Observações",
            }}
            d={d}
            set={set}
          />
          <details>
            <summary>Vincular ofertas ({d.produtos.length})</summary>
            {s.products.map((p: any) => (
              <label key={p.id}>
                <input
                  type="checkbox"
                  checked={d.produtos.includes(p.id)}
                  onChange={() =>
                    set({
                      ...d,
                      produtos: d.produtos.includes(p.id)
                        ? d.produtos.filter((x: string) => x !== p.id)
                        : [...d.produtos, p.id],
                    })
                  }
                />
                {p.nome}
              </label>
            ))}
          </details>
          <button
            className="primary"
            onClick={async () => {
              await mut("campaign", { id, data: d });
              edit("");
              set({ produtos: [], channel: "WhatsApp", status: "Ativa" });
            }}
          >
            Salvar campanha
          </button>
        </section>
        {s.campaigns.map((x: any) => (
          <section key={x.id}>
            <h3>{x.data.nome}</h3>
            {x.data.status} · {x.data.channel} ·{" "}
            {
              s.publications.filter((r: any) => r.data.campanha_id === x.id)
                .length
            }{" "}
            publicações{" "}
            <button
              onClick={() => {
                set(x.data);
                edit(x.id);
                scrollTo(0, 0);
              }}
            >
              Editar
            </button>
          </section>
        ))}
      </>
    );
  if (page === "Comissões")
    return (
      <>
        <section>
          <h3>Registrar relatório de afiliado</h3>
          <Fields
            schema={{
              referencia: "Referência / campanha",
              marketplace: ["Marketplace", ["", ...markets]],
              cliques: "Cliques informados",
              vendas: "Vendas informadas",
              valor: "Comissão (R$)",
              estado: [
                "Situação",
                ["Estimada", "Pendente", "Confirmada", "Cancelada"],
              ],
            }}
            d={d}
            set={set}
          />
          <button
            onClick={async () => {
              await mut("finance", { data: d });
              set({ estado: "Estimada" });
            }}
          >
            Registrar
          </button>
          <details>
            <summary>Importar relatório CSV</summary>
            <button
              onClick={() =>
                download(
                  "comissoes.csv",
                  "referencia;marketplace;cliques;vendas;valor;estado\r\n",
                )
              }
            >
              Baixar modelo
            </button>
            <input
              type="file"
              accept=".csv"
              onChange={async (e) => {
                const csv = await e.target.files![0].text();
                if (confirm("Importar o relatório?"))
                  await mut("report", { csv });
              }}
            />
          </details>
        </section>
        {s.commissions.map((x: any) => (
          <section key={x.id}>
            {date(x.created)} · {x.data.referencia} · {x.data.estado} ·{" "}
            {money(x.data.valor)}
            <p>
              Cliques {x.data.cliques || "—"} · Vendas {x.data.vendas || "—"}
            </p>
          </section>
        ))}
      </>
    );
  return <Reports s={s} page={page} />;
}
function Reports({ s, page }: any) {
  const [d, set] = useState<any>({ tipo: "Publicações" });
  const type = d.tipo;
  const source =
    type === "Publicações"
      ? s.publications
      : type === "Comissões"
        ? s.commissions
        : type === "Preços"
          ? s.product_prices
          : type === "Campanhas"
            ? s.campaigns
            : s.products;
  const rows = source
    .map((x: any) => {
      const p = s.products.find((p: any) => p.id === (x.product || x.id));
      const v = x.data || {
        nome: x.nome,
        marketplace: x.marketplace,
        categoria: x.categoria,
        preco: x.preco,
        curadoria: x.status,
        status: stage(x),
        origem: x.origem,
      };
      return {
        data: date(x.created),
        usuario: s.names[x.actor] || s.names[p?.actor],
        produto: p?.nome,
        marketplace: p?.marketplace,
        categoria: p?.categoria,
        ...v,
        _time: x.created,
      };
    })
    .filter(
      (r: any) =>
        [
          "marketplace",
          "categoria",
          "campanha",
          "canal",
          "usuario",
          "status",
          "curadoria",
        ].every(
          (k) =>
            !d[k] ||
            String(r[k] || "")
              .toLowerCase()
              .includes(d[k].toLowerCase()),
        ) &&
        (!d.nome ||
          (r.nome || r.produto || "")
            .toLowerCase()
            .includes(d.nome.toLowerCase())) &&
        (!d.de || r._time >= Date.parse(d.de + "T00:00:00-03:00") / 1000) &&
        (!d.ate || r._time <= Date.parse(d.ate + "T23:59:59-03:00") / 1000),
    );
  return (
    <>
      <section>
        <details>
          <summary>
            {page === "Relatórios"
              ? "Relatório e filtros"
              : "Filtrar histórico"}
          </summary>
          <Fields
            schema={{
              ...(page === "Relatórios"
                ? {
                    tipo: [
                      "Relatório",
                      [
                        "Publicações",
                        "Produtos",
                        "Campanhas",
                        "Preços",
                        "Comissões",
                      ],
                    ],
                  }
                : {}),
              nome: "Produto",
              de: ["De", "date"],
              ate: ["Até", "date"],
              marketplace: ["Marketplace", ["", ...markets]],
              categoria: "Categoria",
              campanha: "Campanha",
              canal: ["Canal", ["", ...channels]],
              usuario: "Usuário",
              status: "Status",
              ...(type === "Produtos" ? { curadoria: "Curadoria" } : {}),
            }}
            d={d}
            set={set}
          />
        </details>{" "}
        <div className="row">
          <b>{rows.length} registros</b>
          {!!rows.length && s.space === "real" && (
            <button onClick={() => csv(rows)}>Exportar CSV</button>
          )}
        </div>
      </section>
      {!rows.length && <Empty />}
      {rows.map((r: any, i: number) => (
        <section key={i}>
          <h3>{r.nome || r.produto || r.referencia || type}</h3>
          <small>
            {r.data} · {r.usuario}
          </small>
          <small>
            {[r.marketplace, r.canal, r.status].filter(Boolean).join(" · ")}
          </small>
          <details>
            <summary>Ver detalhes</summary>
            {Object.entries(r)
              .filter(
                ([k, v]) =>
                  v != null &&
                  v !== "" &&
                  ![
                    "nome",
                    "produto",
                    "data",
                    "usuario",
                    "imagem",
                    "_time",
                    "produtos",
                    "versao",
                    "link_id",
                    "campanha_id",
                  ].includes(k),
              )
              .map(([k, v]) => (
                <pre key={k}>
                  {k} • {String(v)}
                </pre>
              ))}
            {r.imagem && <img className="preview" src={r.imagem} />}
          </details>
        </section>
      ))}
    </>
  );
}
function EditUser({ x, mut }: any) {
  const [d, set] = useState(x);
  return (
    <>
      <Fields
        schema={{
          name: "Usuário",
          role: ["Perfil", ["Administrador", "Operador"]],
        }}
        d={d}
        set={set}
      />
      <button onClick={() => mut("editUser", d)}>Salvar usuário</button>
    </>
  );
}
