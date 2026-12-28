import { useEffect, useState } from "react";
import { addMonths, errorMessage, dayName, getAnalysis, getTrends, kr, monthName, monthShort } from "../api";
import type { Analysis as AnalysisData, Transaction, Trends } from "../api";
import { MonthStepper, Segmented, ShareBar, TREND_MONTHS, TrendBars, memberColor } from "./ui";

interface Props {
    householdId: number | null; // null: your own share of everything
    householdName?: string;
    month: string; // YYYY-MM
    onMonthChange: (month: string) => void;
    latestMonth: string | null; // the latest month anything counts toward
    transactions: Transaction[]; // only to know when spending changed
    categoriesVersion: number; // bumped when categories change
}

/** "+1 200,00 kr on Sep", "new this month", or nothing to compare. */
const change = (now: number, before: number, previousMonth: string) => {
    if (before === 0) return now > 0 ? "new this month" : "";
    if (now === 0) return `none, ${kr(before)} in ${monthShort(previousMonth)}`;
    const diff = now - before;
    if (diff === 0) return `same as ${monthShort(previousMonth)}`;
    return `${diff >= 0 ? "+" : "−"}${kr(Math.abs(diff))} on ${monthShort(previousMonth)}`;
};

/** "1 200,00 kr left", or how far over the budget. */
const againstBudget = (spent: number, target: number) =>
    spent > target ? `${kr(spent - target)} over budget` : `${kr(target - spent)} left`;

interface Part {
    id: number;
    name: string;
    color: string;
    value: number;
}

/** A bar of what was spent, cut into shared and each person's own, with the budget marked across it. Text beside it says the same. */
const BudgetBar = ({ spent, target, scale, parts }: { spent: number; target: number | null; scale: number; parts: Part[] }) => (
    <span className="budget-bar" aria-hidden="true">
        <span className="budget-fill" style={{ width: `${(Math.max(0, spent) / scale) * 100}%` }}>
            {parts.length === 0 ? (
                <span style={{ flexGrow: 1 }} />
            ) : (
                parts
                    .filter((p) => p.value > 0)
                    .map((p) => (
                        <span key={p.id} title={`${p.name}: ${kr(p.value)}`} style={{ flexGrow: p.value, background: p.color }} />
                    ))
            )}
        </span>
        {target !== null && (
            <span className="budget-mark" title={`Budget ${kr(target)}`} style={{ left: `${(target / scale) * 100}%` }} />
        )}
    </span>
);

/** Where a month's money went: per category against its budget, shared or whose, the purchases behind it,
 * one category over a year, and what each member carries. */
const Analysis = ({ householdId, householdName, month, onMonthChange, latestMonth, transactions, categoriesVersion }: Props) => {
    const [data, setData] = useState<AnalysisData | null>(null);
    const [trends, setTrends] = useState<Trends | null>(null);
    const [chosen, setChosen] = useState<string | null>(null);
    const [whose, setWhose] = useState("all"); // which purchases are listed: "all", "shared" or a member's id
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        setError(null);
        Promise.all([getAnalysis(householdId, month), getTrends(householdId, addMonths(month, 1 - TREND_MONTHS), month)])
            .then(([a, t]) => {
                setData(a);
                setTrends(t);
            })
            .catch((e) => setError(errorMessage(e)));
    }, [householdId, month, transactions, categoriesVersion]);

    const previousMonth = addMonths(month, -1);
    const categories = data?.categories ?? [];
    const active = categories.filter((c) => c.spent_minor !== 0);
    // The category looked into: the one chosen, else this month's largest; "" means it was deselected.
    const category =
        chosen === ""
            ? null
            : chosen && categories.some((c) => c.category === chosen)
              ? chosen
              : ((active[0] ?? categories[0])?.category ?? null);
    const scale = Math.max(1, ...categories.map((c) => Math.max(c.spent_minor, c.target_minor ?? 0)));
    const spent = data?.spent_minor ?? 0;
    const target = data?.target_minor ?? 0;
    const members = data?.members ?? [];
    const selected = whose === "shared" || members.some((m) => String(m.user_id) === whose) ? whose : "all";
    // Shared first, then each person's own; `personal` picks a member's amount, and shared is what's left.
    const parts = (total: number, personal: (m: (typeof members)[number]) => number): Part[] =>
        members.length === 0
            ? []
            : [
                  {
                      id: 0,
                      name: "Shared",
                      color: "var(--muted)",
                      value: members.reduce((rest, m) => rest - personal(m), total),
                  },
                  ...members.map((m, i) => ({
                      id: m.user_id,
                      name: m.display_name,
                      color: memberColor(i),
                      value: personal(m),
                  })),
              ];
    const listed = (data?.transactions ?? []).filter(
        (t) =>
            (category === null || t.category === category) &&
            (selected === "all" ||
                (selected === "shared" ? t.allocation === "shared" : String(t.member_id) === selected)),
    );
    const forWhom = (t: Transaction) =>
        t.allocation === "shared" ? "Shared" : members.find((m) => m.user_id === t.member_id)?.display_name;
    const categoryTrend: Trends | null =
        trends && category
            ? { months: trends.months.map((m) => ({ ...m, spent_minor: m.by_category[category] ?? 0 })) }
            : trends;

    return (
        <div className="view">
            <div className="view-head">
                <div>
                    <h1 className="head">Analysis</h1>
                    <p>
                        {householdName
                            ? `Spending in ${householdName}: what was shared and what was each person's own.`
                            : "Your own share: your personal spending plus your part of each household's shared spending."}
                    </p>
                </div>
                <MonthStepper month={month} onChange={onMonthChange} />
            </div>

            {error && (
                <p role="alert" className="alert">
                    {error}
                </p>
            )}

            {data && (
                <section className="block rise">
                    <div className="block-head">
                        <h2>{monthName(month)} against budget</h2>
                        <span className="small muted">
                            {data.previous_spent_minor !== 0 && change(spent, data.previous_spent_minor, previousMonth)}
                        </span>
                    </div>
                    {active.length === 0 && (
                        <p className="muted">
                            Nothing counts toward {monthName(month)} yet.{" "}
                            {latestMonth && latestMonth !== month && (
                                <button className="link" onClick={() => onMonthChange(latestMonth)}>
                                    See {monthName(latestMonth)}
                                </button>
                            )}
                        </p>
                    )}
                    <div className="budget-total">
                        <p className="budget-line">
                            <span>
                                <strong>{kr(spent)}</strong> {target > 0 ? `of ${kr(target)} budgeted` : "spent, no budget set"}
                            </span>
                            {target > 0 && <strong>{againstBudget(spent, target)}</strong>}
                        </p>
                        <BudgetBar
                            spent={spent}
                            target={target > 0 ? target : null}
                            scale={Math.max(1, spent, target)}
                            parts={parts(spent, (m) => m.personal_minor)}
                        />
                        {members.length > 0 && (
                            <ul className="legend" aria-label="Shared and personal">
                                {parts(spent, (m) => m.personal_minor).map((p) => (
                                    <li key={p.id}>
                                        <span className="swatch" style={{ background: p.color }} />
                                        {p.name} {kr(p.value)}
                                        {spent > 0 && p.value > 0 && ` (${Math.round((p.value / spent) * 100)}%)`}
                                    </li>
                                ))}
                            </ul>
                        )}
                    </div>
                    <p className="small muted">The black line marks the budget. Choose a category to look into it, and again to deselect it.</p>
                    <ul className="cat-bars" aria-label="Spending per category">
                        {categories.map((c) => (
                            <li key={c.category}>
                                <button
                                    type="button"
                                    className="cat-row"
                                    aria-pressed={c.category === category}
                                    onClick={() => setChosen(c.category === category ? "" : c.category)}
                                >
                                    <span className="cat-name">{c.category}</span>
                                    <span className="cat-amount">
                                        {kr(c.spent_minor)}
                                        {c.target_minor !== null && <span className="muted"> of {kr(c.target_minor)}</span>}
                                    </span>
                                    <BudgetBar
                                        spent={c.spent_minor}
                                        target={c.target_minor}
                                        scale={scale}
                                        parts={parts(c.spent_minor, (m) => m.personal_by_category[c.category] ?? 0)}
                                    />
                                    <span className="cat-meta">
                                        <strong>
                                            {c.target_minor === null ? "No budget" : againstBudget(c.spent_minor, c.target_minor)}
                                        </strong>
                                        {parts(c.spent_minor, (m) => m.personal_by_category[c.category] ?? 0)
                                            .filter((p) => p.value !== 0)
                                            .map((p) => ` · ${p.name} ${kr(p.value)}`)}
                                        {change(c.spent_minor, c.previous_minor, previousMonth) &&
                                            ` · ${change(c.spent_minor, c.previous_minor, previousMonth)}`}
                                    </span>
                                </button>
                            </li>
                        ))}
                    </ul>
                </section>
            )}

            {data && (
                <section className="block rise" style={{ ["--i" as string]: 1 }}>
                    <div className="block-head">
                        <h2>
                            {category ?? "All purchases"} in {monthName(month)}
                        </h2>
                        <span className="small muted">
                            {listed.length} {listed.length === 1 ? "purchase" : "purchases"},{" "}
                            {kr(listed.reduce((sum, t) => sum + t.amount_minor, 0))}
                        </span>
                    </div>
                    {members.length > 0 && (
                        <Segmented
                            label="Show purchases"
                            value={selected}
                            onChange={setWhose}
                            options={[
                                { value: "all", label: "All" },
                                { value: "shared", label: "Shared" },
                                ...members.map((m) => ({ value: String(m.user_id), label: m.display_name })),
                            ]}
                        />
                    )}
                    {listed.length === 0 ? (
                        <p className="muted">No purchases here.</p>
                    ) : (
                        <div className="table-wrap">
                            <table className="table table-stack table-purchases">
                                <thead>
                                    <tr>
                                        <th>Date</th>
                                        <th>Description</th>
                                        {category === null && <th>Category</th>}
                                        {members.length > 0 && <th>For</th>}
                                        <th className="num">Amount</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {listed.map((t) => (
                                        <tr key={t.id}>
                                            <td data-label="Date">{dayName(t.booked_on)}</td>
                                            <td className="cell-desc" data-label="Description">{t.description}</td>
                                            {category === null && <td className="cell-category" data-label="Category">{t.category}</td>}
                                            {members.length > 0 && <td className="cell-who" data-label="For">{forWhom(t)}</td>}
                                            <td className="num" data-label="Amount">
                                                {kr(t.amount_minor)}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                    {!householdName && (
                        <p className="small muted">Shared purchases show their full amount; the totals above count your part.</p>
                    )}
                </section>
            )}

            {categoryTrend && (
                <section className="block rise" style={{ ["--i" as string]: 1 }}>
                    <div className="block-head">
                        <h2>{category ?? "All spending"} over twelve months</h2>
                        <span className="small muted">Choose a category above, or a month below</span>
                    </div>
                    <TrendBars trends={categoryTrend} month={month} onSelect={onMonthChange} />
                </section>
            )}

            {members.length > 0 && active.length > 0 && (
                <section className="block rise" style={{ ["--i" as string]: 2 }}>
                    <div className="block-head">
                        <h2>Who carries what</h2>
                        <span className="small muted">Each one's own purchases plus their part of the shared</span>
                    </div>
                    <ShareBar
                        className="member-share grow-x"
                        parts={members.map((m, i) => ({
                            value: m.amount_minor,
                            color: memberColor(i),
                            label: m.display_name,
                            title: `${m.display_name}: ${kr(m.amount_minor)}`,
                        }))}
                    />
                    <div className="table-wrap">
                        <table className="table table-stack">
                            <thead>
                                <tr>
                                    <th>Category</th>
                                    {members.map((m, i) => (
                                        <th key={m.user_id} className="num">
                                            <span className="swatch" style={{ background: memberColor(i) }} />
                                            {m.display_name}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {categories
                                    .filter((c) => members.some((m) => m.by_category[c.category]))
                                    .map((c) => (
                                        <tr key={c.category}>
                                            <td style={{ fontWeight: 600 }}>{c.category}</td>
                                            {members.map((m) => (
                                                <td key={m.user_id} className="num" data-label={m.display_name}>
                                                    {kr(m.by_category[c.category] ?? 0)}
                                                </td>
                                            ))}
                                        </tr>
                                    ))}
                                <tr>
                                    <td style={{ fontWeight: 600 }}>Total</td>
                                    {members.map((m) => (
                                        <td key={m.user_id} className="num" data-label={m.display_name} style={{ fontWeight: 600 }}>
                                            {kr(m.amount_minor)}
                                        </td>
                                    ))}
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </section>
            )}
        </div>
    );
};

export default Analysis;
