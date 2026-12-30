import React, { useEffect, useState } from "react";
import { CalendarClock } from "lucide-react";
import { date } from "./ui";

function nextMinute(daily = false) {
  const fmt = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "America/Sao_Paulo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const value = fmt.format(new Date(Date.now() + 60000)).replace(" ", "T");
  if (!daily) return value;
  return (
    fmt
      .format(new Date(Date.now() + (value.slice(11) > "07:00" ? 86400000 : 0)))
      .slice(0, 10) + "T07:00"
  );
}
export function Task({ s, mut, tell }: any) {
  const [current, setCurrent] = useState(s.task || {});
  const [value, setValue] = useState(String(current.value ?? 1));
  const [unit, setUnit] = useState(
    current.unit || (s.externalScheduler ? "Dia" : "Hora"),
  );
  const [start, setStart] = useState(
    current.start || nextMinute(s.externalScheduler),
  );
  const [active, setActive] = useState(current.active ?? true);
  const [saving, setSaving] = useState(false);
  const [offline, warn] = useState(false);
  const count = s.search_profiles.filter((x: any) => x.data.ativo).length;
  useEffect(() => {
    if (saving) return;
    const ctrl = new AbortController();
    async function refresh() {
      try {
        const res = await fetch("/api/task?space=" + s.space, {
          signal: ctrl.signal,
          cache: "no-store",
        });
        if (!res.ok) throw Error();
        const task = await res.json();
        if (!ctrl.signal.aborted) {
          setCurrent(task);
          warn(false);
        }
      } catch {
        if (!ctrl.signal.aborted) warn(true);
      }
    }
    refresh();
    const timer = setInterval(refresh, 10000);
    return () => {
      clearInterval(timer);
      ctrl.abort();
    };
  }, [s.space, saving]);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await mut("task", {
        value: Number(value),
        unit,
        start,
        active,
      });
      setCurrent(res);
      tell(active ? "Programação salva." : "Tarefa pausada.");
    } finally {
      setSaving(false);
    }
  }
  const delayed =
    current.active && current.next && Date.now() / 1000 > current.next;
  const last = current.last;
  const interval =
    Number(value) === 1
      ? "A cada " + unit.toLowerCase()
      : "A cada " + value + " " + unit.toLowerCase() + "s";
  return (
    <section className="schedule">
      <div className="pair">
        <h3>
          <CalendarClock /> Busca de ofertas
        </h3>
        <em>
          {!current.start
            ? "Não configurada"
            : current.active
              ? delayed
                ? "Em atraso"
                : s.externalScheduler
                  ? "Programada"
                  : "Ativa"
              : "Pausada"}
        </em>
      </div>
      <p>
        {count
          ? "A busca aplica " +
            count +
            (count === 1 ? " regra ativa." : " regras ativas.")
          : "Ative uma regra para buscar ofertas."}{" "}
        {s.space === "demo"
          ? "Demonstração sem acesso externo."
          : "Busca pela API de afiliados da Shopee."}
      </p>
      {delayed && (
        <p className="searchResult warning">
          Execução vencida. Confira o acionador e o horário programado. O cron
          diário pode ocorrer até 07h59.
        </p>
      )}
      <form onSubmit={save} className="taskForm">
        <div className="row">
          <label>
            Valor
            <input
              type="number"
              inputMode="numeric"
              min="1"
              max="999999"
              step="1"
              required
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
          </label>
          <label>
            Tipo
            <select value={unit} onChange={(e) => setUnit(e.target.value)}>
              {["Minuto", "Hora", "Dia"].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Data de início
          <input
            type="datetime-local"
            required
            min="1970-01-01T00:00"
            max="9998-12-31T23:59"
            value={start}
            onChange={(e) => setStart(e.target.value)}
          />
        </label>
        <small>
          {Number(value) > 0 ? interval + " · " : ""}Horário de Brasília
        </small>
        <label>
          <input
            type="checkbox"
            checked={active}
            onChange={(e) => setActive(e.target.checked)}
          />{" "}
          Tarefa ativa
        </label>
        {s.externalScheduler && (
          <p className="searchResult warning">
            O cron padrão da Vercel Hobby chama uma vez por dia, entre 07h e
            07h59 de Brasília. Horários diferentes e frequências menores
            dependem de outro acionador. Só tarefas vencidas executam.
          </p>
        )}
        <button disabled={saving} className="primary">
          Salvar tarefa
        </button>
      </form>
      {offline && (
        <p className="warn">
          Não foi possível atualizar a situação. Confira a conexão.
        </p>
      )}
      {s.externalScheduler && (
        <p>
          {!s.triggerSecret
            ? "CRON_SECRET ausente ou insuficiente"
            : current.trigger
              ? "Último acionamento registrado em " +
                date(current.trigger) +
                " • confira a recorrência externa"
              : "Acionador externo ainda não confirmado"}
        </p>
      )}
      {current.next != null && (
        <div className="pair">
          Próxima busca<b>{date(current.next)}</b>
        </div>
      )}
      <small>
        Última execução bem-sucedida ·{" "}
        {current.lastSuccess
          ? date(current.lastSuccess)
          : "Ainda não registrada"}
      </small>
      {last && (
        <div
          className={
            "searchResult " + (last.level || (last.error ? "error" : "warning"))
          }
        >
          Última tentativa · {date(last.time)}
          <small>
            {last.seconds ?? "—"} s · {last.returned ?? "—"} retornos ·{" "}
            {last.new || 0} importadas
          </small>
          <small>
            {last.error ||
              last.total +
                (last.total === 1
                  ? " oferta encontrada"
                  : " ofertas encontradas")}
          </small>
        </div>
      )}
      <small>
        {s.externalScheduler
          ? "Na nuvem, a busca depende do agendador externo. A execução ocorre na primeira chamada após o horário programado."
          : "Deixe o servidor ligado. O navegador pode ficar fechado. Se o início já passou, uma nova programação executa a primeira busca em até cinco segundos."}
      </small>
    </section>
  );
}
