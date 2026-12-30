import { MarketingPreview, usePhoto, PhotoDownload } from "./history";
import { SyncProduct } from "./catalog";
import React, { useState, useRef, useEffect } from "react";
import { Fields, channels, date, money, fileData } from "./ui";
const formats: any = {
  "Instagram Feed": 1080,
  "Feed vertical": 1350,
  Stories: 1920,
  WhatsApp: 1080,
  Telegram: 1080,
};
function load(src: string): Promise<HTMLImageElement> {
  return new Promise((ok, no) => {
    const im = new Image();
    im.crossOrigin = "anonymous";
    im.onload = () => ok(im);
    im.onerror = () =>
      no(
        Error(
          "O site não liberou a imagem para edição. Envie a foto pelo computador ou celular.",
        ),
      );
    im.src = src;
  });
}
function Art({ p, mut, s }: any) {
  const [d, set] = useState<any>({
    formato: "Instagram Feed",
    fundo: "#5635cd",
    perfil: s.cfg.perfil || "Achadinho da Bi",
    chamada: "Confira a oferta",
    modelo: "Vitrine",
    posicao: "Centro",
    selo: true,
    original: true,
  });
  const ref = useRef<HTMLCanvasElement>(null),
    [error, fail] = useState(""),
    [ready, done] = useState(false);
  useEffect(() => {
    let valid = true;
    done(false);
    fail("");
    async function render() {
      const src = d.foto || p.imagem;
      if (!src) throw Error("Selecione uma foto autorizada para criar a arte.");
      const im = await load(src),
        logo = d.logo ? await load(d.logo) : null;
      if (!valid) return;
      const canvas = ref.current!,
        h = formats[d.formato];
      canvas.width = 1080;
      canvas.height = h;
      const c = canvas.getContext("2d")!,
        x = d.posicao === "Centro" ? 540 : 75;
      function text(
        t: string,
        y: number,
        size: number,
        color = "white",
        at = x,
      ) {
        c.fillStyle = color;
        c.font = "bold " + size + "px Arial";
        c.textAlign = at === 540 ? "center" : "left";
        c.fillText(t, at, y, 900);
      }
      c.fillStyle = d.fundo;
      c.fillRect(0, 0, 1080, h);
      const top = d.modelo === "Vitrine" ? 145 : 365;
      const height = h - 515;
      c.fillStyle = "white";
      c.beginPath();
      c.roundRect(60, top, 960, height, 46);
      c.fill();
      const ratio = Math.min(910 / im.width, (height - 30) / im.height);
      c.drawImage(
        im,
        540 - (im.width * ratio) / 2,
        top + (height - im.height * ratio) / 2,
        im.width * ratio,
        im.height * ratio,
      );
      if (logo) {
        const r = 86 / Math.max(logo.width, logo.height);
        c.drawImage(logo, 920, 28, logo.width * r, logo.height * r);
      }
      text(d.perfil, 91, 44);
      if (d.selo && p.desconto) {
        c.fillStyle = "#ffca66";
        c.fillRect(60, top + 24, 275, 88);
        text("−" + p.desconto + "% OFF", top + 85, 45, "#281945", 80);
      }
      const y = d.modelo === "Vitrine" ? h - 285 : 204;
      text(p.nome, y, 56);
      text(
        (d.original && p.original ? "De " + money(p.original) + " por " : "") +
          money(p.preco),
        y + 100,
        74,
      );
      text(d.chamada, h - 78, 44);
      text(
        s.space === "demo"
          ? "DEMONSTRAÇÃO • NÃO DIVULGAR"
          : "Publicidade • Link de afiliado",
        h - 28,
        24,
      );
      done(true);
    }
    render().catch((e) => {
      if (valid) fail(e.message);
    });
    return () => {
      valid = false;
    };
  }, [d, p.id]);
  function save(type: string) {
    const a = document.createElement("a");
    a.download = "oferta." + type;
    a.href = ref.current!.toDataURL("image/" + type, 0.94);
    a.click();
  }
  return (
    <details>
      <summary>Personalizar imagem</summary>
      <p>
        Nome, preço e desconto vêm do cadastro. Edite o produto para alterar
        esses dados.
      </p>
      <Fields
        schema={{
          formato: ["Formato", Object.keys(formats)],
          fundo: ["Cor de fundo", "color"],
          perfil: "Nome do perfil",
          chamada: "Chamada comercial",
          modelo: ["Modelo", ["Vitrine", "Preço no topo"]],
          posicao: ["Alinhamento", ["Centro", "Esquerda"]],
          original: ["Exibir preço original", "checkbox"],
          selo: ["Selo de desconto", "checkbox"],
        }}
        d={d}
        set={set}
      />
      {["foto", "logo"].map((k) => (
        <label key={k}>
          {k === "foto" ? "Foto do produto" : "Logotipo"}
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={async (e) =>
              set({ ...d, [k]: await fileData(e.target.files![0]) })
            }
          />
        </label>
      ))}
      <p className="warn">{error}</p>
      <canvas hidden={!ready} ref={ref} />
      {ready && (
        <div className="row">
          <button
            onClick={() =>
              mut("asset", {
                id: p.id,
                image: ref.current!.toDataURL(),
                revision: p.revision,
              })
            }
          >
            Salvar arte
          </button>
          {s.space === "real" &&
            ["png", "jpeg"].map((t) => (
              <button key={t} onClick={() => save(t)}>
                Baixar {t.toUpperCase()}
              </button>
            ))}
        </div>
      )}
    </details>
  );
}

import { ProductForm, ProductSummary, ProductHistory } from "./catalog";
import { Empty, stage } from "./ui";
import { MessageCircle, Camera, Send } from "lucide-react";

export function Studio(props: any) {
  const { manual, s, id, pick, filter, call, mut } = props;
  const [auto, startAuto] = useState(false);
  const [url, set] = useState(""),
    [preview, show] = useState<any>(null),
    [q, search] = useState(""),
    [mode, choose] = useState(filter || "Todas");
  const p = s.products.find((x: any) => x.id === id);
  const open = (pid: string) => {
    pick(pid);
    show(null);
    scrollTo(0, 0);
  };
  const back = () => {
    pick("");
    show(null);
    set("");
    scrollTo(0, 0);
  };
  if (p && p.status === "Aprovado")
    return (
      <MarketingEditor
        key={p.id + ":" + p.revision}
        auto={auto}
        started={() => startAuto(false)}
        {...props}
        p={p}
        back={back}
      />
    );
  if (manual) {
    if (preview || p)
      return (
        <section>
          <button className="back" onClick={back}>
            ← Outro link
          </button>
          {p ? (
            <ProductSummary p={p} />
          ) : (
            <>
              {preview.nome && preview.preco ? (
                <ProductSummary
                  compact
                  p={{ ...preview, desconto: preview.desconto_informado }}
                />
              ) : (
                <h3>{preview.marketplace}</h3>
              )}
              <p>
                {preview.notice || "Consulta automática indisponível."} Complete
                os dados da oferta.
              </p>
            </>
          )}
          {p ? (
            <>
              <button
                className="primary"
                onClick={async () =>
                  open(await mut("manual", { id: p.id, revision: p.revision }))
                }
              >
                Confirmar informações
              </button>
              <details>
                <summary>Corrigir informações</summary>
                <ProductForm {...props} p={p} marketing onDone={open} />
              </details>
            </>
          ) : (
            <ProductForm
              {...props}
              p={preview}
              marketing
              onDone={(id: string) => {
                startAuto(true);
                open(id);
              }}
            />
          )}
        </section>
      );
    return (
      <section>
        <label>
          Link do produto
          <input
            type="url"
            placeholder="https://…"
            value={url}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <button
          className="primary"
          onClick={async () => {
            const result = await call("lookup", { url });
            if (result.id) {
              const saved = s.products.find((x: any) => x.id === result.id);
              if (
                saved?.marketplace === "Shopee" &&
                saved.externo &&
                s.space === "real" &&
                s.providers.Shopee
              ) {
                try {
                  await mut("syncProduct", { id: result.id });
                } catch (e: any) {
                  props.tell(e.message);
                }
              }
              open(result.id);
            } else show(result);
          }}
        >
          Buscar produto
        </button>
      </section>
    );
  }
  const queue = s.products.filter(
    (x: any) =>
      x.status === "Aprovado" &&
      x.marketing === "Pendente" &&
      x.nome.toLowerCase().includes(q.toLowerCase()) &&
      (mode === "Todas" ||
        (mode === "Sem texto" && !x.rascunho) ||
        (mode === "Prontas" && stage(x) === "Pronto para divulgação") ||
        (mode === "Rascunhos" && x.rascunho && !x.pronto)),
  );
  return (
    <section>
      <p>Escolha uma oferta aprovada para preparar a divulgação.</p>
      <div className="row">
        <input
          type="search"
          placeholder="Buscar na fila"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Etapa"
          value={mode}
          onChange={(e) => choose(e.target.value)}
        >
          {["Todas", "Sem texto", "Rascunhos"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </div>
      {!queue.length && <Empty>Nenhuma oferta nesta etapa.</Empty>}
      {queue.map((x: any) => (
        <button key={x.id} className="line" onClick={() => open(x.id)}>
          <ProductSummary p={x} />
          <em>{stage(x)}</em>
        </button>
      ))}
    </section>
  );
}
function AffiliateLinkManager({ s, p, mut, call, tell }: any) {
  const [d, set] = useState({
    afiliado: p.afiliado,
    conta: p.conta || s.providers[p.marketplace]?.account || "",
  });
  return (
    <details open={!p.confirmado}>
      <summary>
        Link de afiliado ·{" "}
        {p.confirmado ? "Confirmado" : p.afiliado ? "Conferir" : "Vincular"}
      </summary>
      <Fields
        schema={{ afiliado: "Link de afiliado", conta: "Apelido da conta" }}
        d={d}
        set={set}
      />
      <small>
        Confira se o link pertence à sua conta antes de confirmar. A confirmação
        manual não garante comissão.
      </small>
      <div className="row">
        {p.marketplace === "Shopee" &&
          !p.afiliado &&
          !d.afiliado &&
          s.space === "real" &&
          s.providers.Shopee?.status === "Conectada" && (
            <button
              onClick={async () => {
                await mut("shortlink", {
                  id: p.id,
                  revision: p.revision,
                  attach: true,
                });
              }}
            >
              Gerar link Shopee
            </button>
          )}
        {(!p.confirmado ||
          d.afiliado !== p.afiliado ||
          d.conta !== p.conta) && (
          <button
            onClick={() =>
              mut("link", { ...d, id: p.id, revision: p.revision })
            }
          >
            Confirmar link
          </button>
        )}
        {p.confirmado && s.space === "real" && d.afiliado === p.afiliado && (
          <button
            onClick={async () => {
              await navigator.clipboard.writeText(
                await call("copylink", { id: p.id }),
              );
              tell("Link copiado.");
            }}
          >
            Copiar link
          </button>
        )}
      </div>
    </details>
  );
}
function SocialNetworkSelector({ channel, select }: any) {
  return (
    <div className="tabs socials">
      {[
        ["WhatsApp", MessageCircle, "#138452"],
        ["Instagram", Camera, "#ca347e"],
        ["Telegram", Send, "#167fc6"],
      ].map(([label, Icon, color]: any) => (
        <button
          key={label}
          aria-pressed={channel.startsWith(label)}
          onClick={() =>
            select(label === "Instagram" ? "Instagram Feed" : label)
          }
        >
          <Icon color={color} />
          {label}
        </button>
      ))}
    </div>
  );
}
function MarketingEditor(props: any) {
  const { s, p, call, mut, tell, back, manual } = props;
  const draft = p.rascunho?.revision === p.revision ? p.rascunho : null,
    demo = s.space === "demo",
    ai = s.providers.OpenAI?.status === "Ativa" && !demo;
  const [channel, setChannel] = useState(
    draft?.channel || s.preferences.channel || s.cfg.channel || "WhatsApp",
  );
  const [options, show] = useState<string[]>(draft ? [draft.text] : []),
    [index, tab] = useState(0),
    [origin, source] = useState(draft?.origin || "Manual");
  const [tone, setTone] = useState("Achadinhos"),
    [local, force] = useState(false),
    [ack, setAck] = useState(false),
    [art, setArt] = useState(!!draft?.useArt && !!p.arte),
    [feedback, report] = useState(""),
    [fallback, alternate] = useState(false);
  const src = art ? p.arte : p.imagem;
  const file = usePhoto(demo ? "" : src);
  const review = (_: boolean) => {
    report("");
    alternate(false);
  };
  const [working, work] = useState(false);
  const text = options[index] || "";
  const base = {
    id: p.id,
    revision: p.revision,
    channel,
    asset: p.arte || null,
  };
  const select = (v: string) => {
    if (channel !== v) {
      setChannel(v);
      show([]);
      tab(0);
      review(false);
    }
  };
  async function generate() {
    work(true);
    try {
      const result = await call("generate", {
        ...base,
        tone,
        ai: ai && !local,
        withSource: true,
      });
      show(result.options);
      source(result.origin);
      if (ai && !local && result.origin !== "OpenAI")
        tell(
          "A IA não retornou três opções válidas. Usamos os modelos locais.",
        );
      tab(0);
      review(false);
    } finally {
      work(false);
    }
  }

  useEffect(() => {
    if (
      !demo &&
      p.marketplace === "Shopee" &&
      !p.afiliado &&
      p.externo &&
      s.providers.Shopee?.status === "Conectada"
    ) {
      mut("shortlink", { id: p.id, revision: p.revision, attach: true }).catch(
        (error: any) => {
          tell(error.message);
          if (props.auto) {
            props.started();
            void generate();
          }
        },
      );
      return;
    }
    if (props.auto) {
      props.started();
      void generate();
    }
  }, []);
  const unknown = p.disponibilidade === "Não informada";
  const pending = [
    p.bloqueio === "Oferta expirada" && p.bloqueio,
    p.disponibilidade === "Indisponível" && "Produto indisponível.",
    !p.confirmado && "Confira o link de afiliado acima.",
    !p.imagem && !demo && "Inclua a foto em Editar informações.",
    !text.trim() && "Escolha uma mensagem.",
  ]
    .filter(Boolean)
    .join(" ");
  async function deliver(mode: string) {
    if (working) return;
    work(true);
    report("");
    alternate(false);
    try {
      const result = await call("prepare", {
        ...base,
        text,
        origin,
        previous: p.versao,
        reviewed: true,
        verified: true,
        acknowledge: ack,
        useArt: art,
      });
      const payload = { id: p.id, version: result.version };
      if (demo) {
        await mut("state");
        report("Demonstração aprovada. Envio externo bloqueado.");
        return;
      }
      const message = result.message;
      if (mode === "share") {
        const data = { files: file ? [file] : [], text: message };
        try {
          if (!file || !navigator.canShare?.(data) || !navigator.share)
            throw Error();
          await navigator.share(data);
        } catch (e: any) {
          alternate(true);
          report(
            e.name === "AbortError"
              ? "Publicidade aprovada. Compartilhamento cancelado."
              : "Publicidade aprovada. Copie o texto e salve a imagem ou tente compartilhar novamente.",
          );
          await mut("state");
          return;
        }
        await mut("shared", payload);
        report(
          "Compartilhamento registrado. Confirme a divulgação no histórico após publicar.",
        );
      } else {
        try {
          await navigator.clipboard.writeText(message);
        } catch {
          alternate(true);
          report("Publicidade aprovada. Toque em Copiar texto para concluir.");
          await mut("state");
          return;
        }
        await mut("copied", payload);
        report("Publicidade aprovada e copiada.");
      }
    } catch (e: any) {
      report(e.message || "Não foi possível concluir a ação.");
    } finally {
      work(false);
    }
  }
  async function retry(share = false) {
    if (Date.now() / 1000 >= p.expira || p.bloqueio) {
      report("A oferta precisa ser revalidada.");
      alternate(false);
      return;
    }
    const data = { text: p.mensagem, files: file ? [file] : [] };
    if (share) await navigator.share(data);
    else await navigator.clipboard.writeText(p.mensagem);
    await mut(share ? "shared" : "copied", { id: p.id, version: p.pronto });
    alternate(false);
    report(share ? "Compartilhamento registrado." : "Publicidade copiada.");
  }
  return (
    <>
      <section>
        <button className="back" onClick={back}>
          ← {manual ? "Outro link" : "Fila de aprovadas"}
        </button>
        <ProductSummary compact p={p} />
        {!p.original && (
          <ProductForm
            {...props}
            quick
            marketing
            onDone={() => review(false)}
          />
        )}
        <details>
          <summary>Editar informações</summary>
          <SyncProduct {...props} />
          {p.url && s.space === "real" && (
            <a href={p.url} target="_blank" rel="noreferrer">
              Conferir preço original e estoque na loja
            </a>
          )}
          {p.desatualizado && (
            <p className="warn">
              Produto alterado. Gere um novo texto e revise a imagem.
            </p>
          )}
          <ProductForm {...props} marketing onDone={() => review(false)} />
        </details>
        <AffiliateLinkManager {...props} />
      </section>
      <section>
        <h3>Onde vai divulgar?</h3>
        <SocialNetworkSelector channel={channel} select={select} />
        <details>
          <summary>Personalizar texto</summary>
          {channel.startsWith("Instagram") && (
            <label>
              Formato
              <select value={channel} onChange={(e) => select(e.target.value)}>
                {channels
                  .filter((x) => x.startsWith("Instagram"))
                  .map((x) => (
                    <option key={x}>{x}</option>
                  ))}
              </select>
            </label>
          )}
          <label>
            Tom
            <select value={tone} onChange={(e) => setTone(e.target.value)}>
              {[
                "Achadinhos",
                "Comercial",
                "Descontraído",
                "Objetivo",
                "Persuasivo",
                "Elegante",
                "Urgente",
              ].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          {ai && (
            <label>
              <input
                type="checkbox"
                checked={local}
                onChange={(e) => force(e.target.checked)}
              />
              Usar modelo local
            </label>
          )}
        </details>
        <button
          disabled={working}
          className={options.length ? "" : "primary"}
          onClick={generate}
        >
          Gerar marketing
        </button>
        {options.length > 0 && (
          <>
            {options.length === 3 && (
              <div className="tabs">
                {options.map((_, i) => (
                  <button
                    aria-pressed={index === i}
                    key={i}
                    onClick={() => {
                      tab(i);
                      review(false);
                    }}
                  >
                    Opção {i + 1}
                  </button>
                ))}
              </div>
            )}
            <MarketingPreview p={p} text={text} image={src} />
            <details>
              <summary>Editar texto • {origin}</summary>{" "}
              <label>
                Texto • {origin}
                <textarea
                  rows={8}
                  value={text}
                  onChange={(e) => {
                    show(
                      options.map((x, i) => (index === i ? e.target.value : x)),
                    );
                    review(false);
                  }}
                />
              </label>
            </details>
            <Art
              {...props}
              mut={async (...args: any[]) => {
                review(false);
                return mut(...args);
              }}
            />
            {p.arte && (
              <label>
                <input
                  type="checkbox"
                  checked={art}
                  onChange={(e) => {
                    setArt(e.target.checked);
                    review(false);
                  }}
                />
                Usar arte salva em vez da foto original
              </label>
            )}
            <details>
              <summary>Outras ações</summary>
              <div className="row">
                <button onClick={() => mut("draft", { ...base, text, origin })}>
                  Salvar rascunho
                </button>
                <button
                  className="reject"
                  onClick={async () => {
                    const note = prompt("Motivo opcional");
                    if (note !== null) {
                      await mut("rejectAd", {
                        ...base,
                        text,
                        version: p.versao,
                        note,
                      });
                      props.go("Histórico de Marketing", "Reprovado", p.id);
                    }
                  }}
                >
                  Reprovar marketing
                </button>
              </div>
            </details>
            <div className="delivery">
              {unknown && (
                <label>
                  <input
                    type="checkbox"
                    checked={ack}
                    onChange={(e) => setAck(e.target.checked)}
                  />
                  Estou ciente de que o estoque não foi informado.
                </label>
              )}
              {pending && <small className="warn">{pending}</small>}
              {feedback && <small role="status">{feedback}</small>}
              {fallback && p.pronto && !p.bloqueio && (
                <>
                  <div className="row">
                    <button onClick={() => retry()}>Copiar texto</button>
                    <PhotoDownload file={file} src={src} />
                    {file &&
                      navigator.canShare?.({
                        files: [file],
                        text: p.mensagem,
                      }) && (
                        <button onClick={() => retry(true)}>
                          Compartilhar agora
                        </button>
                      )}
                  </div>
                  <textarea
                    readOnly
                    value={p.mensagem}
                    onFocus={(e) => e.target.select()}
                  />
                </>
              )}
              <small>
                Ao aprovar, você confirma o preço e revisa a mensagem.
              </small>
              <div>
                <button
                  className="primary"
                  disabled={working || !!pending || (unknown && !ack)}
                  onClick={() => deliver("copy")}
                >
                  {demo
                    ? "Aprovar demonstração"
                    : "Aprovar e copiar publicidade"}
                </button>
                {!demo && (
                  <button
                    disabled={working || !!pending || (unknown && !ack)}
                    onClick={() => deliver("share")}
                  >
                    Aprovar e compartilhar
                  </button>
                )}
              </div>
            </div>
          </>
        )}
      </section>
    </>
  );
}
