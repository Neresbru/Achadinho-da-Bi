import React, { useEffect, useState } from "react";
import { date, Fields, situation } from "./ui";
import { ProductSummary, SyncProduct } from "./catalog";

export function MarketingPreview({ p, text, full, image }: any) {
  const content =
    full || p.modeloMensagem.replace("{texto}", () => text.trim());
  return (
    <article className="adPreview">
      {image || p.imagem ? (
        <img
          src={image || p.imagem}
          alt="Foto da oferta"
          referrerPolicy="no-referrer"
        />
      ) : (
        <small>Inclua uma foto para aprovar.</small>
      )}
      {content.split("\n").map((line: string, i: number) => (
        <div key={i}>
          {/^https:\/\/\S+$/.test(line) ? (
            <a href={line} target="_blank" rel="noreferrer">
              {line}
            </a>
          ) : line.startsWith("~De ") || line.startsWith("De R$") ? (
            <del>{line.replaceAll("~", "")}</del>
          ) : line.startsWith("*Por ") || line.startsWith("💰 Por ") ? (
            <strong>{line.replaceAll("*", "")}</strong>
          ) : (
            line || <br />
          )}
        </div>
      ))}
    </article>
  );
}

export function usePhoto(src: string) {
  const [loaded, setFile] = useState<File>();
  useEffect(() => {
    setFile(undefined);
    if (!src) return;
    let active = true;
    fetch(src, {
      referrerPolicy: "no-referrer",
      credentials: src.startsWith("/") ? "same-origin" : "omit",
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.blob();
      })
      .then((b) => {
        if (
          active &&
          b.size < 10000000 &&
          /^image\/(png|jpeg|webp)$/.test(b.type)
        )
          setFile(
            new File([b], "oferta." + b.type.split("/")[1], { type: b.type }),
          );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [src]);
  return loaded;
}
export function PhotoDownload({ file, src }: any) {
  if (!src) return null;
  return file ? (
    <button
      onClick={() => {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(file);
        a.download = file.name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      }}
    >
      Baixar imagem
    </button>
  ) : (
    <a href={src} target="_blank" rel="noreferrer">
      Abrir foto para salvar
    </a>
  );
}

function Distribution({ p, call, mut, tell, s }: any) {
  const src = p.imagemAprovada || p.imagem,
    file = usePhoto(src),
    [campaign, choose] = useState(""),
    [ready, setReady] = useState(false);
  const payload = { id: p.id, version: p.pronto, revision: p.revision };
  const text = p.mensagem;
  useEffect(() => {
    if (!text || p.bloqueio || s.space === "demo") return;
    let active = true;
    const validate = () => {
      setReady(false);
      call("share", payload).then((msg: string) => {
        if (active && msg === text) setReady(true);
      });
    };
    validate();
    window.addEventListener("focus", validate);
    const poll = setInterval(() => {
      if (!document.hidden) validate();
    }, 60000);
    return () => {
      active = false;
      window.removeEventListener("focus", validate);
      clearInterval(poll);
    };
  }, [p.pronto, p.imagem, p.bloqueio]);
  const [clock, update] = useState(Date.now());
  useEffect(() => {
    const id = setInterval(() => update(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  if (s.space === "demo")
    return <small>Divulgação externa desabilitada na demonstração.</small>;
  if (
    p.bloqueio ||
    !text ||
    p.status !== "Aprovado" ||
    clock / 1000 >= p.expira
  )
    return (
      <p className="warn">
        {p.bloqueio || "Revalide a publicidade antes de divulgar."}
      </p>
    );
  const share = { files: file ? [file] : [], text };
  return (
    <>
      <div className="row">
        <button
          disabled={!ready}
          className="primary"
          onClick={async () => {
            await navigator.clipboard.writeText(text);
            await mut("copied", payload);
            tell("Publicidade copiada.");
          }}
        >
          Copiar publicidade
        </button>
        {file &&
        typeof navigator.share === "function" &&
        navigator.canShare?.(share) ? (
          <button
            disabled={!ready}
            onClick={async () => {
              try {
                await navigator.share(share);
                await mut("shared", payload);
                tell(
                  "Compartilhamento registrado. Confirme a divulgação somente após publicar.",
                );
              } catch (e: any) {
                if (e.name !== "AbortError")
                  tell(
                    "Compartilhamento indisponível. Copie a mensagem e salve a foto.",
                  );
              }
            }}
          >
            Compartilhar com imagem
          </button>
        ) : (
          <small>
            Se o aparelho ou a loja bloquear o envio conjunto, copie o texto e
            salve a foto.
          </small>
        )}
        <PhotoDownload file={file} src={src} />
      </div>
      {!!s.campaigns.length && (
        <select
          aria-label="Campanha"
          value={campaign}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="">Sem campanha</option>
          {s.campaigns
            .filter((x: any) => x.data.produtos?.includes(p.id))
            .map((x: any) => (
              <option key={x.id} value={x.id}>
                {x.data.nome}
              </option>
            ))}
        </select>
      )}
      <button
        disabled={!ready}
        onClick={() =>
          confirm("Confirma que divulgou esta versão?") &&
          mut("publish", { ...payload, campaign })
        }
      >
        Registrar divulgação
      </button>
    </>
  );
}

export function MarketingHistory(props: any) {
  const { s, mut, go, filter, id, pick } = props;
  const [tab, select] = useState(filter || "Todos"),
    [d, set] = useState<any>({});
  const ps = s.products.filter(
    (p: any) =>
      (tab === "Todos" ||
        (tab === "Divulgado" ? p.divulgado : p.marketing === tab)) &&
      ["nome", "marketplace", "categoria", "regra", "origem", "status"].every(
        (k) =>
          !d[k] ||
          String(p[k] || "")
            .toLowerCase()
            .includes(d[k].toLowerCase()),
      ) &&
      (!d.de || p.created >= Date.parse(d.de + "T00:00:00-03:00") / 1000) &&
      (!d.ate || p.created <= Date.parse(d.ate + "T23:59:59-03:00") / 1000),
  );
  return (
    <>
      <div className="tabs">
        {["Todos", "Pendente", "Aprovado", "Reprovado", "Divulgado"].map(
          (k) => (
            <button
              key={k}
              aria-pressed={k === tab}
              onClick={() => {
                select(k);
                pick("");
              }}
            >
              {k === "Todos" ? k : k + "s"}
            </button>
          ),
        )}
      </div>
      <details>
        <summary>Filtrar histórico</summary>
        <Fields
          schema={{
            nome: "Produto",
            marketplace: "Marketplace",
            categoria: "Categoria",
            origem: "Origem",
            regra: "Regra",
            status: [
              "Oferta",
              [
                "",
                "Pendente",
                "Em análise",
                "Aprovado",
                "Rejeitado",
                "Arquivado",
              ],
            ],
            de: ["Criado desde", "date"],
            ate: ["Criado até", "date"],
          }}
          d={d}
          set={set}
        />
      </details>
      <small>{ps.length} registros</small>
      {ps
        .sort((a: any, b: any) => Number(b.id === id) - Number(a.id === id))
        .map((p: any) => {
          const pubs = s.publications.filter((x: any) => x.product === p.id);
          const versions = s.marketing_contents.filter(
            (x: any) => x.product === p.id,
          );
          const base = { id: p.id, revision: p.revision, version: p.versao };
          const edit = () =>
            go(
              p.status === "Aprovado" ? "Criar Marketing" : "Novo Marketing",
              "",
              p.id,
            );
          return (
            <section key={p.id}>
              <ProductSummary p={p} />
              <small>
                Oferta ·{" "}
                {(
                  {
                    Aprovado: "Aprovada",
                    Rejeitado: "Reprovada",
                    Arquivado: "Arquivada",
                    "Em análise": "Acompanhando",
                  } as any
                )[p.status] || "Pendente"}{" "}
                · Marketing {p.marketing} ·{" "}
                {p.divulgado ? "Divulgado" : "Não divulgado"}
              </small>
              {p.marketing === "Reprovado" && (
                <p>{p.motivo || "Sem motivo informado"}</p>
              )}
              {p.marketing === "Pendente" ? (
                <div className="row">
                  <button onClick={edit}>Continuar marketing</button>
                  <button
                    onClick={() => {
                      const note = prompt("Motivo opcional");
                      if (note !== null) mut("rejectAd", { ...base, note });
                    }}
                  >
                    Reprovar
                  </button>
                </div>
              ) : (
                <>
                  {p.marketing === "Aprovado" && (
                    <>
                      <button onClick={() => pick(id === p.id ? "" : p.id)}>
                        {id === p.id
                          ? "Fechar publicidade"
                          : "Visualizar publicidade"}
                      </button>
                      {id === p.id && (
                        <>
                          <MarketingPreview
                            p={p}
                            image={p.imagemAprovada}
                            full={p.mensagem || versions[0]?.data.conteudo}
                            text=""
                          />
                          <Distribution key={p.pronto} {...props} p={p} />
                        </>
                      )}
                    </>
                  )}
                  <button
                    onClick={async () => {
                      await mut("reopenAd", base);
                      edit();
                    }}
                  >
                    {p.marketing === "Aprovado"
                      ? "Editar em nova versão"
                      : "Reavaliar"}
                  </button>
                </>
              )}
              <details>
                <summary>Detalhes e versões</summary>
                <p>
                  {p.regra || "Sem regra"} · {s.names[p.responsavel || p.actor]}{" "}
                  · {p.rascunho?.channel || "Sem canal"}
                </p>
                {[
                  ["Cadastro", p.created],
                  ["Sincronização", p.sync],
                  ["Geração", p.gerado],
                  ["Decisão", p.statusAt],
                  ["Divulgação", pubs[0]?.created],
                ].map(([k, v]) => (
                  <small key={k}>
                    {k} · {v ? date(v) : "—"}
                  </small>
                ))}
                <SyncProduct {...props} p={p} />
                {[
                  ...versions,
                  ...pubs,
                  ...s.marketing_versions.filter(
                    (x: any) => x.product === p.id,
                  ),
                ]
                  .sort((a, b) => b.created - a.created)
                  .map((x) => (
                    <details key={x.id}>
                      <summary>
                        {date(x.created)} ·{" "}
                        {x.data.estado ||
                          x.data.status ||
                          (x.data.text ? "Rascunho" : "Aprovado")}{" "}
                        · {s.names[x.actor]} · {x.data.canal || x.data.channel}
                      </summary>
                      {x.data.motivo}
                      {x.data.conteudo ? (
                        <MarketingPreview
                          p={{}}
                          full={x.data.conteudo}
                          image={x.data.imagem}
                        />
                      ) : (
                        <p>{x.data.text}</p>
                      )}
                    </details>
                  ))}
              </details>
            </section>
          );
        })}
    </>
  );
}
