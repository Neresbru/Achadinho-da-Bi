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
      <summary>Imagem promocional</summary>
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
              <h3>{preview.marketplace}</h3>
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
            <ProductForm {...props} p={preview} marketing onDone={open} />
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
            if (result.id) open(result.id);
            else show(result);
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
          {["Todas", "Sem texto", "Rascunhos", "Prontas"].map((x) => (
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
                const link = await call("shortlink", {
                  id: p.id,
                  revision: p.revision,
                });
                set((current) =>
                  current.afiliado ? current : { ...current, afiliado: link },
                );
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
  const draft = p.rascunho,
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
    [campaign, camp] = useState(""),
    [verified, check] = useState(false),
    [reviewed, review] = useState(false);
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
      camp("");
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
  const history = s.publications.filter((x: any) => x.product === p.id);
  const blocked = p.bloqueio && p.bloqueio !== "Verifique o preço novamente";
  async function send(type: string) {
    if (!reviewed)
      throw Error("Revise o texto e confirme os dados antes de divulgar.");
    if (
      type === "publish" &&
      !confirm("Confirma que divulgou esta versão em " + channel + "?")
    )
      return;
    work(true);
    try {
      const result = await mut("prepare", { ...base, text, origin, verified });
      check(false);
      const payload = { ...base, version: result.version };
      const msg = result.message;
      if (type === "publish") {
        await mut("publish", { ...payload, campaign });
        review(false);
      } else if (type === "copy") {
        await navigator.clipboard.writeText(msg);
        await mut("copied", payload);
        tell("Marketing copiado. Nenhuma publicação registrada.");
      } else if (type === "native") await navigator.share({ text: msg });
      else if (type === "WhatsApp")
        window.open(
          "https://wa.me/?text=" + encodeURIComponent(msg),
          "_blank",
          "noopener,noreferrer",
        );
      else if (type === "Telegram")
        window.open(
          "https://t.me/share/url?url=" +
            encodeURIComponent(p.afiliado) +
            "&text=" +
            encodeURIComponent(msg.slice(0, -p.afiliado.length)),
          "_blank",
          "noopener,noreferrer",
        );
      else tell("Revisão salva na demonstração.");
    } finally {
      work(false);
    }
  }
  return (
    <>
      <section>
        <button className="back" onClick={back}>
          ← {manual ? "Outro link" : "Fila de aprovadas"}
        </button>
        <ProductSummary p={p} />
        {p.desatualizado && (
          <p className="warn">
            Produto alterado. Gere um novo texto e revise a imagem.
          </p>
        )}
        <details>
          <summary>Editar informações</summary>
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
            <small>
              Publicidade • Posso receber comissão pelo link de afiliado.
              <br />
              {p.afiliado || "Vincule um link para continuar."}
            </small>
            <Art
              {...props}
              mut={async (...args: any[]) => {
                review(false);
                return mut(...args);
              }}
            />
            {p.arte && (
              <img className="preview" alt="Arte salva" src={p.arte} />
            )}
            {blocked ? (
              <p className="warn">{p.bloqueio}. Confira os dados acima.</p>
            ) : (
              <>
                {p.bloqueio && (
                  <label>
                    <input
                      type="checkbox"
                      checked={verified}
                      onChange={(e) => check(e.target.checked)}
                    />
                    Conferi o preço de {money(p.preco)} e o estoque agora
                  </label>
                )}
                <label>
                  <input
                    type="checkbox"
                    checked={reviewed}
                    onChange={(e) => review(e.target.checked)}
                  />
                  Revisei o texto, o link e a imagem
                </label>
                <button
                  disabled={working || !reviewed || (!!p.bloqueio && !verified)}
                  className="primary"
                  onClick={() => send(demo ? "review" : "copy")}
                >
                  {demo ? "Validar demonstração" : "Copiar marketing"}
                </button>
              </>
            )}
            <details>
              <summary>Outras ações</summary>
              <div className="row">
                <button onClick={() => mut("draft", { ...base, text, origin })}>
                  Salvar rascunho
                </button>
                {!demo && p.arte && (
                  <a download="oferta.png" href={p.arte}>
                    Baixar imagem
                  </a>
                )}
                {!demo && !blocked && typeof navigator.share === "function" && (
                  <button disabled={working} onClick={() => send("native")}>
                    Compartilhar
                  </button>
                )}
                {!demo && !blocked && !channel.startsWith("Instagram") && (
                  <button disabled={working} onClick={() => send(channel)}>
                    Abrir {channel}
                  </button>
                )}
              </div>
              {!blocked && (
                <>
                  <label>
                    Campanha
                    <select
                      value={campaign}
                      onChange={(e) => camp(e.target.value)}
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
                  </label>
                  <button disabled={working} onClick={() => send("publish")}>
                    {demo
                      ? "Registrar divulgação de teste"
                      : "Marcar como divulgado"}
                  </button>
                </>
              )}
            </details>
          </>
        )}
      </section>
      <section>
        <details>
          <summary>
            Histórico de divulgação ({history.length}) e versões
          </summary>
          {history.map((x: any) => (
            <p key={x.id}>
              {date(x.created)} · {x.data.canal} · {s.names[x.actor]}
            </p>
          ))}
          {s.marketing_versions
            .filter((x: any) => x.product === p.id)
            .map((x: any) => (
              <article key={x.id}>
                <small>
                  {date(x.created)} · {x.data.channel} · {x.data.origin}{" "}
                  {x.data.revision !== p.revision ? "• Desatualizado" : ""}
                </small>
                <pre>{x.data.text}</pre>
              </article>
            ))}
          {s.marketing_assets
            .filter((x: any) => x.product === p.id)
            .map((x: any) => (
              <img className="preview" key={x.id} src={x.data.imagem} />
            ))}
        </details>
        <ProductHistory {...props} />
      </section>
    </>
  );
}
