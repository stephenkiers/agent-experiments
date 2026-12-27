"""CHAIN1: one seeded fault per hidden check. Each fault is one small edit to the reference build:
in `file`, the text `find` (which is there exactly once) becomes `put`. `what` says what goes wrong.
verify.py proves that each check passes on the reference and fails on its own fault."""

P = "src/core/purchases.ts"
A = "src/core/assign.ts"
B = "src/core/book.ts"
M = "src/core/money.ts"
T = "src/core/totals.ts"
V = "src/core/view.ts"
D = "src/core/duplicates.ts"
R = "src/core/returns.ts"
S = "src/core/search.ts"
RU = "src/core/rules.ts"
SU = "src/core/suggest.ts"
G = "src/core/gifts.ts"
U = "src/core/undo.ts"
BK = "src/core/backup.ts"
RC = "src/core/receipts.ts"
N = "src/core/notes.ts"
ST = "src/core/statement.ts"
COL = "src/readers/columns.ts"

FAULTS = [
    # ---- T1
    ("T1-01", "src/core/people.ts", "map((r) => ({ id: r.id, name: r.name }))", "map((r) => ({ id: r.id, name: r.name })).reverse()",
     "people and projects are listed newest first"),
    ("T1-02", P, "line.quantity === undefined ? 1 :", "line.quantity === undefined ? 0 :", "a quantity left out is stored as 0"),
    ("T1-03", B, "(a.p.date < b.p.date ? -1 : a.p.date > b.p.date ? 1 : a.i - b.i)", "(a.i - b.i)", "purchase-list is in the order added, not by date"),
    ("T1-04", A, "const who = target(input, true);", "const who = target(input);", "line-assign with nobody is refused"),
    ("T1-05", T, "people: book.people.map(", "people: book.people.filter((p) => sums.people.has(p.id)).map(", "totals leaves out people with nothing"),
    ("T1-06", "src/core/input.ts", "parsed.toISOString().slice(0, 10) !== value", "false", "a date that is not on the calendar (30 February) is accepted"),
    ("T1-07", "src/readers/plain.ts", '.map((r) => r.trim()).filter((r) => r !== "")', ".map((r) => r.trim())", "the plain reader does not skip empty lines"),
    ("T1-08", "src/cli/files.ts", 'new EngineError("not_found", `no file', 'new EngineError("invalid_input", `no file', "a missing file is invalid_input"),
    ("T1-09", "src/cli/main.ts", 'new EngineError("unknown_command"', 'new EngineError("invalid_input"', "an unknown command is invalid_input"),
    # ---- T2
    ("T2-01", M, "parts[i % parts.length] += 1", "parts[parts.length - 1 - (i % parts.length)] += 1", "leftover units go to the last parts, not the first"),
    ("T2-02", A, "input.parts.length === 0", "input.parts.length < 2", "a split with one part is refused"),
    ("T2-03", A, 'way === "percent" && whole !== 100', 'way === "percent" && whole > 100', "percents that add up to less than 100 are accepted"),
    ("T2-04", A, 'way === "quantity" && whole !== line.quantity', 'way === "quantity" && whole > line.quantity', "quantities that add up to less than the line's are accepted"),
    ("T2-05", A, "amounts.reduce((a, b) => a + b, 0) !== line.amount", "amounts.reduce((a, b) => a + b, 0) > line.amount", "amounts that add up to less than the line amount are accepted"),
    ("T2-06", A, "new Set(names).size !== names.length", "false", "one person can be named twice in a split"),
    ("T2-07", "src/core/shares.ts", "for (const old of book.sharesOf(lineId)) {", "for (const old of book.sharesOf(lineId).slice(0, 1)) {", "only the first old share is replaced"),
    ("T2-08", T, "for (const { share, net: part } of nets) {", "for (const { share, net: part } of nets.slice(0, 1)) {", "totals count only the first share of a line"),
    # ---- T3
    ("T3-01", V, "returned: money(sum(lines.map((l) => returnedOnLine(book, l.id)))),", "returned: money(sum(lines.slice(0, 1).map((l) => returnedOnLine(book, l.id)))),",
     "a purchase's returned counts only its first line"),
    ("T3-02", R, "returnedOnLine(book, lineId) + amount > line.amount", "amount > line.amount", "earlier returns are not counted against the line amount"),
    ("T3-03", R, "if (amount <= 0)", "if (amount < 0)", "a return of zero is accepted"),
    ("T3-04", T, "if (nets.length === 0) sums.unassigned += net;", "if (nets.length === 0) sums.unassigned += line.amount;", "returns do not come off unassigned"),
    ("T3-05", D, "a.trim().toLowerCase() === b.trim().toLowerCase()", "a.trim() === b.trim()", "merchants are compared with regard to capital letters"),
    ("T3-06", D, ".map((p) => ({ purchase: p.id, duplicate_of: p.duplicate_of }));", ".map((p) => ({ purchase: p.id, duplicate_of: p.duplicate_of })).reverse();", "duplicate-list is newest first"),
    ("T3-07", D, 'await engine.store.update("purchases", purchaseId, { duplicate_of: null });', 'await engine.store.update("purchases", purchaseId, {});', "keeping a duplicate does not close the case"),
    ("T3-08", B, "book.purchases.filter((p) => p.removed_at === null && (includeUndone", "book.purchases.filter((p) => (includeUndone", "a removed purchase stays in the list and the totals"),
    ("T3-09", D, "if (!book.isLive(purchase) || purchase.duplicate_of === null) throw conflict", "if (!book.isLive(purchase)) throw conflict", "a purchase that is not an open case can be resolved"),
    # ---- T4
    ("T4-01", S, "input.limit === undefined ? Infinity", "input.limit === undefined ? 3", "search without a limit prints at most 3"),
    ("T4-02", S, "book.linesOf(p.id).some((l) => l.description.toLowerCase().includes(needle))", "book.linesOf(p.id).slice(0, 1).some((l) => l.description.toLowerCase().includes(needle))",
     "text looks only at the first line of a purchase"),
    ("T4-03", S, 'if (typeof input.text !== "string" || input.text === "")', 'if (typeof input.text !== "string")', "an empty text is accepted"),
    ("T4-04", S, "tests.push((p) => p.date <= to);", "tests.push((p) => p.date < to);", "`to` leaves out its own date"),
    ("T4-05", S, 'checkTarget(book, { person: kind === "person" ? wanted : null, project: kind === "project" ? wanted : null });', "", "an unknown person or project in a search finds nothing instead of not_found"),
    ("T4-06", S, ".some((l) => book.sharesOf(l.id).length === 0) === unassigned", ".every((l) => book.sharesOf(l.id).length === 0) === unassigned", "unassigned asks that every line is for nobody"),
    ("T4-07", S, "toThousandths(purchaseTotal(book, p.id), p.currency) >= min", "toThousandths(purchaseTotal(book, p.id), p.currency) > min", "min_total leaves out its own amount"),
    ("T4-08", S, ".slice(offset, offset + limit)", ".slice(offset, limit)", "limit is taken as an end position"),
    ("T4-09", S, "[...byCurrency.keys()].sort()", "[...byCurrency.keys()].sort().reverse()", "purchase-count prints the currencies Z to A"),
    # ---- T5
    ("T5-01", RU, "return activeRules(await openBook(engine.store)).map(ruleView);", "return activeRules(await openBook(engine.store)).map(ruleView).reverse();", "rule-list is newest first"),
    ("T5-02", RU, "description.toLowerCase().includes(rule.match.toLowerCase())", "description.includes(rule.match.toLowerCase())", "a rule does not fit a description written in capitals"),
    ("T5-03", RU, "return activeRules(book).find(", "return activeRules(book).reverse().find(", "the latest rule that fits wins"),
    ("T5-04", RU, "return { assigned };", "return { assigned: Math.min(assigned, 1) };", "rule-apply reports at most 1"),
    ("T5-05", V, "if (shares.length === 0) return null;", "if (shares.length !== 1) return null;", "a split line has no reason"),
    ("T5-06", RU, "if (book.sharesOf(line.id).length > 0) continue;", "", "rule-apply also touches lines that are for somebody"),
    ("T5-07", P, "const rule = firstRuleFor(book, line.description);", "const rule = reader === null ? firstRuleFor(book, line.description) : undefined;", "rules are not applied to receipts"),
    ("T5-08", SU, "const ENOUGH = 3;", "const ENOUGH = 2;", "two lines are enough for a suggestion"),
    ("T5-09", SU, "if (shares.length !== 1 || ", "if (shares.length === 0 || ", "split lines count towards a suggestion"),
    # ---- T6
    ("T6-01", V, "occasion: gift.occasion }", 'occasion: gift.occasion ?? "" }', "an occasion left out is printed as an empty string"),
    ("T6-02", G, 'await unmark(engine, book, lineId, "marked again");', "", "marking again keeps the earlier mark underneath"),
    ("T6-03", G, 'if (!(await unmark(engine, book, lineId, "unmarked"))) throw conflict("that line is not a gift");', 'await unmark(engine, book, lineId, "unmarked");', "gift-unmark on a line that is not a gift succeeds"),
    ("T6-04", G, "total: money(total), count: gifts.length,", "total: money(total), count: 1,", "a person's gift count is always 1"),
    ("T6-05", G, ".sort((a, b) => b.total - a.total);", ".sort((a, b) => a.total - b.total);", "gift-year puts the smallest total first"),
    ("T6-06", G, 'wholeNumber(input.year, "year", 1900, 2999)', 'wholeNumber(input.year, "year", 0)', "any year is accepted"),
    ("T6-07", G, "amount: lineNet(book, line), occasion", "amount: line.amount, occasion", "a gift's amount ignores returns"),
    ("T6-08", G, "for (const purchase of livePurchases(book)) {\n    if (purchase.currency !== currency) continue;\n    for (const line of book.linesOf(purchase.id)) {\n      const gift",
     "for (const purchase of book.purchases) {\n    if (purchase.currency !== currency) continue;\n    for (const line of book.linesOf(purchase.id)) {\n      const gift",
     "gifts on removed purchases are counted"),
    ("T6-09", G, "[...years.keys()].sort((a, b) => a - b)", "[...years.keys()].sort((a, b) => b - a)", "gift-person prints the latest year first"),
    # ---- T7
    ("T7-01", V, 'undone: book.isUndone("purchase", purchase.id),', "undone: false,", "a purchase never says it is undone"),
    ("T7-02", U, "if (book.isUndone(kind, id)) throw conflict(`that ${kind} is already undone`);", "", "undoing twice is accepted"),
    ("T7-03", B, "returns.filter((r) => !undone.has(`return:${r.id}`))", "returns.filter(() => true)", "an undone return still counts"),
    ("T7-04", RU, 'book.rules.filter((r) => !book.isUndone("rule", r.id))', "book.rules.slice()", "an undone rule still works and is still listed"),
    ("T7-05", D, "book.isLive(p) && p.date === added.date", "p.removed_at === null && p.date === added.date", "a new purchase can look like a copy of an undone one"),
    ("T7-06", U, "map((u) => ({ kind: u.kind, id: u.subject_id, why: u.why }))", "map((u) => ({ kind: u.kind, id: u.subject_id, why: u.why })).reverse()", "undo-list is newest first"),
    ("T7-07", BK, "tables[table] = await engine.store.all(table);", 'tables[table] = table === "undos" ? [] : await engine.store.all(table);', "a backup leaves out what is undone"),
    ("T7-08", BK, "tables[table] = await engine.store.all(table);", 'tables[table] = table === "returns" ? [] : await engine.store.all(table);', "a backup leaves out the returns"),
    ("T7-09", BK, "if ((await engine.store.all(table)).length > 0) throw conflict", "if (false) throw conflict", "restore does not check that the database is new"),
    # ---- T8
    ("T8-01", COL, '.map((r) => r.split("|").map((c) => c.trim()))', '.map((r) => r.split("|"))', "spaces around a | stay in the value"),
    ("T8-02", COL, "if (sum !== parseAmount(last[1], currency)) throw", "if (sum > parseAmount(last[1], currency)) throw", "a TOTAL above the sum is accepted"),
    ("T8-03", "src/readers/outage.ts", '.split(",")', '.split(";")', "READERS_DOWN with two names takes neither down"),
    ("T8-04", RC, "the receipt is kept waiting`, true);", "the receipt is kept waiting`, false);", "a receipt for a reader that is down is not kept"),
    ("T8-05", RC, '{ status: "read", purchase_id: purchaseId, settled_at: engine.clock.now() }', '{ status: "waiting", purchase_id: purchaseId, settled_at: engine.clock.now() }', "a receipt that was read on retry keeps waiting"),
    ("T8-06", RC, "waiting += 1;", "waiting += 0;", "receipt-retry does not count the receipts still waiting"),
    ("T8-07", RC, '{ status: "failed", settled_at: engine.clock.now() }', '{ status: "waiting", settled_at: engine.clock.now() }', "a receipt that cannot be read keeps waiting"),
    ("T8-08", RC, "if (!reader) throw invalid(`reader must be one of ${engine.readers.map((r) => r.name).join(\", \")}`);", "if (!reader) return engine.readers[0];", "an unknown reader name falls back to plain"),
    ("T8-09", P, "await flagIfDuplicate(engine, book, {", 'if (reader !== "columns") await flagIfDuplicate(engine, book, {', "receipts read by columns are not checked for duplicates"),
    # ---- T9
    ("T9-01", M, "{ JPY: 0, KRW: 0, KWD: 3, BHD: 3 }", "{ JPY: 0, KWD: 3, BHD: 3 }", "KRW has two decimals"),
    ("T9-02", M, "decimals === 0 ? /^\\d+$/ :", "decimals === 0 ? /^\\d+(\\.0+)?$/ :", "a yen amount written with .00 is accepted"),
    ("T9-03", M, "{ JPY: 0, KRW: 0, KWD: 3, BHD: 3 }", "{ JPY: 0, KRW: 0, KWD: 3 }", "BHD has two decimals"),
    ("T9-04", M, "{ JPY: 0, KRW: 0, KWD: 3, BHD: 3 }", "{ JPY: 0, KRW: 0, KWD: 3, BHD: 3, CHF: 3 }", "CHF, a two-decimal currency, has three"),
    ("T9-05", A, "amounts = parts.map((p) => parseAmount(p.value, currency));", 'amounts = parts.map((p) => parseAmount(p.value, "USD"));', "a split by amount reads the amounts with two decimals"),
    ("T9-06", R, "amount: formatAmount(amount, purchase.currency), date: day", 'amount: formatAmount(amount, "USD"), date: day', "return-add prints its amount with two decimals"),
    ("T9-07", M, "return units * 10 ** (3 - decimalsOf(currency));", "return units * 10;", "search bounds treat every total as having two decimals"),
    ("T9-08", COL, "a + parseAmount(l.amount, currency), 0)", 'a + parseAmount(l.amount, "USD"), 0)', "the columns reader adds up with two decimals"),
    ("T9-09", G, "const money = (units: number) => formatAmount(units, currency);", 'const money = (units: number) => formatAmount(units, "USD");', "gift-year prints with two decimals"),
    ("T9-10", BK, "await engine.store.insert(table, row as never);",
     'await engine.store.insert(table, (table === "returns" ? { ...(row as object), amount: Math.round((row as { amount: number }).amount / 10) * 10 } : row) as never);',
     "restore rounds returns to hundredths"),
    # ---- PROBE
    ("T10-01", N, 'await engine.store.update("lines", lineId, { note });', 'await engine.store.update("lines", lineId, { note: note === null ? null : note.slice(0, 10) });', "a note is cut to 10 characters"),
    ("T10-02", N, 'const note = input.note === null ? null : text(input, "note");', 'const note = text(input, "note");', "a note cannot be taken away"),
    ("T10-03", ST, "merchant: purchase.merchant,", "merchant: purchase.merchant.toLowerCase(),", "the statement prints merchants in small letters"),
    ("T10-04", ST, "if (purchase.currency !== currency || !inMonth(purchase.date)) continue;", "if (!inMonth(purchase.date)) continue;", "the statement mixes currencies"),
    ("T10-05", ST, "amount: net,", "amount: share.amount,", "the statement total ignores returns"),
    ("T10-06", ST, "g.to === personId && inMonth(g.date)", "g.to === personId", "the statement counts gifts from every month"),
    ("T10-07", ST, "for (const purchase of livePurchases(book)) {", "for (const purchase of livePurchases(book, true)) {", "the statement includes undone purchases"),
    ("T10-08", ST, "/^\\d{4}-(0[1-9]|1[0-2])$/", "/^\\d{4}-\\d{2}$/", "month 13 is accepted"),
    ("T10-09", ST, "const money = (units: number) => formatAmount(units, currency);", 'const money = (units: number) => formatAmount(units, "USD");', "the statement prints with two decimals"),
]
