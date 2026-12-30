import { MarketingHistory } from "./history";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  House,
  Tags,
  ClipboardCheck,
  CalendarClock,
  Megaphone,
  Menu,
  Moon,
  Sun,
  Send,
  History,
  ChartColumn,
  Settings,
  Plug,
  LogOut,
  UserRound,
  Upload,
  Plus,
  Flag,
  Wallet,
  ArrowLeft,
  ArrowRight,
  FlaskConical,
  ChevronRight,
  Eye,
  EyeOff,
} from "lucide-react";
import { Dashboard } from "./ui";
import { Offers } from "./catalog";
import { Task } from "./task";
import { Studio } from "./marketing";
import { SettingsArea, Rules, Integrations } from "./settings";
import "./style.css";
const nav: any = {
  Home: House,
  Ofertas: Tags,
  "Criar Marketing": Megaphone,
  "Novo Marketing": Plus,
  Mais: Menu,
  "Histórico de Marketing": Flag,
  Regras: ClipboardCheck,
  Tarefa: CalendarClock,
  Integrações: Plug,
  Administração: Settings,
};
const Brand = () => (
  <div className="brand">
    <img src="/icon.png" alt="" />
    Achadinho <span>da Bi</span>
  </div>
);
function Login({ mut, error }: any) {
  const [visible, show] = useState(false);
  return (
    <main className="login">
      <aside>
        <Brand />
        <div>
          <h1>
            Boas ofertas.
            <br />
            Grandes achados<span>.</span>
          </h1>
          <p>
            Da primeira pesquisa à divulgação, organize cada descoberta em um só
            lugar.
          </p>
        </div>
        <div className="visual">
          <div className="ticket">
            <Tags />
            <span>Oferta selecionada</span>
            <ClipboardCheck />
          </div>
          <div className="ticket">
            <Megaphone />
            <span>Marketing pronto</span>
            <Send />
          </div>
        </div>
      </aside>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          mut("login", Object.fromEntries(new FormData(e.currentTarget)));
        }}
      >
        <Brand />
        <small>ÁREA DE ACESSO</small>
        <h2>Boas-vindas!</h2>
        <p>Entre para gerenciar suas ofertas.</p>
        <label>
          Usuário
          <input
            name="name"
            placeholder="Seu usuário"
            autoComplete="username"
            required
          />
        </label>
        <label>
          Senha
          <div className="pass">
            <input
              name="password"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              placeholder="Digite sua senha"
              required
            />
            <button
              type="button"
              aria-label="Mostrar ou ocultar senha"
              onClick={() => show(!visible)}
            >
              {visible ? <EyeOff /> : <Eye />}
            </button>
          </div>
        </label>
        {error && (
          <p role="alert" className="warn">
            {error}
          </p>
        )}
        <button className="primary">
          Entrar <ArrowRight />
        </button>
        <details>
          <summary>Esqueci minha senha</summary>
          <p>
            Peça ao responsável pelo computador para redefinir a senha pelo
            comando local de recuperação descrito no README. Todas as sessões
            anteriores serão encerradas.
          </p>
        </details>
      </form>
    </main>
  );
}
function App() {
  const [s, store] = useState<any>(null),
    [page, view] = useState("Home"),
    [id, pick] = useState(""),
    [filter, setFilter] = useState(""),
    [busy, wait] = useState(false),
    [notice, tell] = useState(""),
    [error, fail] = useState(""),
    [mode, theme] = useState("auto");
  const space = s?.space || (location.search === "?demo" ? "demo" : "real");
  const themeKey = "theme-" + (s?.user.id || "guest");
  useEffect(
    () => theme(localStorage.getItem(themeKey) || localStorage.theme || "auto"),
    [themeKey],
  );
  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme: dark)");
    const change = () =>
      (document.documentElement.dataset.theme =
        mode === "auto" ? (media.matches ? "dark" : "light") : mode);
    change();
    media.addEventListener("change", change);
    return () => media.removeEventListener("change", change);
  }, [mode]);
  useEffect(() => {
    const handler = (e: PromiseRejectionEvent) => {
      e.preventDefault();
      fail(e.reason?.message || "Falha na operação.");
    };
    window.addEventListener("unhandledrejection", handler);
    call("state")
      .then(store)
      .catch((e: any) => {
        if (e.message !== "Entre para continuar.") fail(e.message);
      });
    return () => window.removeEventListener("unhandledrejection", handler);
  }, []);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => tell(""), notice.length > 85 ? 12000 : 2600);
      return () => clearTimeout(t);
    }
  }, [notice]);
  async function call(op: string, b: any = {}) {
    wait(true);
    fail("");
    try {
      const json = JSON.stringify({ space, ...b });
      const body = new Blob([json], { type: "application/json" });
      if (body.size > 8000000)
        throw Error("Arquivo muito grande. Reduza a imagem ou o lote.");
      let res: Response;
      if (body.size > 4000000) {
        const url = "/api/parts/" + op;
        const headers = {
          "Content-Type": "application/octet-stream",
          "X-Hub": "1",
        };
        res = await fetch(url, {
          method: "POST",
          headers,
          body: body.slice(0, 4000000),
        });
        if (res.ok) {
          const { part } = await res.json();
          res = await fetch(url, {
            method: "POST",
            headers: { ...headers, "X-Hub-Part": part },
            body: body.slice(4000000),
          });
        }
      } else {
        res = await fetch("/api/" + op, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Hub": "1" },
          body: json,
        });
      }
      if (res.status === 401) store(null);
      if (!res.ok)
        throw Error(
          (await res.json().catch(() => ({}))).detail ||
            "Falha na operação. Verifique o tamanho dos arquivos.",
        );
      return await res.json();
    } finally {
      wait(false);
    }
  }
  async function mut(op: string, b: any = {}) {
    const result = await call(op, b);
    if (op === "logout" || op === "password") {
      store(null);
      go("Home");
      return;
    }
    store(op === "state" ? result : await call("state"));
    if (
      ![
        "refresh",
        "execute",
        "recoverItem",
        "task",
        "login",
        "prepare",
        "copied",
        "shared",
        "state",
      ].includes(op)
    )
      tell(op === "publish" ? "Publicação registrada." : "Alterações salvas.");
    return result;
  }
  function go(next: string, filter = "", id = "") {
    view(next);
    setFilter(filter);
    pick(id);
    fail("");
    tell("");
    scrollTo(0, 0);
  }
  useEffect(() => {
    const desktop = matchMedia("(min-width:900px)");
    const reset = () => {
      if (desktop.matches && page === "Mais") go("Home");
    };
    desktop.addEventListener("change", reset);
    return () => desktop.removeEventListener("change", reset);
  }, [page]);
  const loading = busy && (
    <div role="status" className="loading">
      Carregando…
    </div>
  );
  if (!s)
    return (
      <>
        {loading}
        <Login mut={mut} error={error} />
      </>
    );
  const demo = space === "demo",
    admin = s.user.role === "Administrador";
  const link = (label: string) => {
    const Icon = nav[label];
    return (
      <button
        key={label}
        className={page === label ? "active" : ""}
        onClick={() => go(label)}
      >
        <Icon />
        {label}
      </button>
    );
  };

  const settings = (
    <>
      {link("Regras")}
      {link("Tarefa")}
      {admin && link("Integrações")}
      {link("Administração")}
    </>
  );
  const footer = (
    <>
      <label className="theme">
        <Sun />
        Tema
        <select
          value={mode}
          onChange={(e) => {
            theme(e.target.value);
            localStorage.setItem(themeKey, e.target.value);
          }}
        >
          <option value="auto">Automático</option>
          <option value="light">Claro</option>
          <option value="dark">Escuro</option>
        </select>
      </label>
      <button onClick={() => mut("logout")}>
        <LogOut />
        Sair
      </button>
    </>
  );
  const props = {
    s,
    mut,
    call,
    go,
    id,
    pick,
    filter,
    tell,
    admin,
    changeSpace: async () => {
      store(await call("state", { space: demo ? "real" : "demo" }));
      history.replaceState(null, "", demo ? "/" : "/?demo");
      go("Home");
    },
  };
  const items = Object.keys(nav);
  return (
    <>
      {loading}
      <aside className="sidebar">
        <Brand />
        {link("Home")}
        <small>OPERACIONAL</small>
        {items.slice(1, 4).map(link)}
        {link("Histórico de Marketing")}
        <small>PARAMETRIZAÇÕES</small>
        {settings}
        <div className="foot">{footer}</div>
      </aside>
      <main className="workspace">
        <header>
          <div>
            {demo ? (
              <small className="demoLabel">
                DEMONSTRAÇÃO • DADOS FICTÍCIOS
              </small>
            ) : (
              page !== "Novo Marketing" && <small>ACHADINHO DA BI</small>
            )}
            <h1>{page}</h1>
          </div>
        </header>
        <div key={space + page + filter} className="stack">
          {page === "Home" ? (
            <Dashboard {...props} />
          ) : page === "Ofertas" ? (
            <Offers {...props} />
          ) : page === "Mais" ? (
            <section className="menu">
              {link("Histórico de Marketing")}
              {settings}
              {footer}
            </section>
          ) : page === "Histórico de Marketing" ? (
            <MarketingHistory {...props} />
          ) : page === "Tarefa" ? (
            <Task {...props} />
          ) : page === "Regras" ? (
            <Rules {...props} />
          ) : page === "Integrações" && admin ? (
            <Integrations {...props} />
          ) : page === "Administração" ? (
            <SettingsArea {...props} />
          ) : (
            <Studio {...props} manual={page === "Novo Marketing"} />
          )}
        </div>
      </main>
      <nav>{items.slice(0, 5).map(link)}</nav>
      {(error || notice) && (
        <button
          className={"toast " + (error ? "bad" : "")}
          role="alert"
          onClick={() => {
            fail("");
            tell("");
          }}
        >
          {error || notice} ×
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
if ("serviceWorker" in navigator) {
  const controlled = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (!controlled || document.querySelector(".updateApp")) return;
    const notice = document.createElement("button");
    notice.className = "updateApp";
    notice.innerText = "Nova versão disponível • Recarregar";
    notice.onclick = () => location.reload();
    document.body.appendChild(notice);
  });
  navigator.serviceWorker
    .register("/sw.js", { updateViaCache: "none" })
    .then((reg) => {
      const check = () => reg.update().catch(() => {});
      window.addEventListener("focus", check);
      setInterval(check, 300000);
    })
    .catch(() => {});
}
