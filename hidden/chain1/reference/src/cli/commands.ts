// The command table: every command of the contract and the function that does it.

import { assignLine, splitLine } from "../core/assign.ts";
import { listDuplicates, resolveDuplicate } from "../core/duplicates.ts";
import { giftPerson, giftYear, markGift, unmarkGift } from "../core/gifts.ts";
import { asObject } from "../core/input.ts";
import { checkCurrency, decimalsOf } from "../core/money.ts";
import { noteLine } from "../core/notes.ts";
import { addPerson, addProject, listPeople, listProjects } from "../core/people.ts";
import type { Engine } from "../core/ports.ts";
import { addPurchase, getPurchase, listPurchases } from "../core/purchases.ts";
import { listReaders, listWaiting, retryWaiting } from "../core/receipts.ts";
import { addReturn } from "../core/returns.ts";
import { addRule, applyRules, listRules } from "../core/rules.ts";
import { countPurchases, searchPurchases } from "../core/search.ts";
import { statement } from "../core/statement.ts";
import { suggestRules } from "../core/suggest.ts";
import { totals } from "../core/totals.ts";
import { listUndone, redo, undo } from "../core/undo.ts";
import { backup, receiptRead, restore } from "./files.ts";

export type Command = (engine: Engine, input: unknown) => Promise<unknown>;

function currencyInfo(_engine: Engine, input: unknown) {
  const currency = checkCurrency(asObject(input).currency);
  return Promise.resolve({ currency, decimals: decimalsOf(currency) });
}

export const COMMANDS: Record<string, Command> = {
  "person-add": addPerson,
  "person-list": listPeople,
  "project-add": addProject,
  "project-list": listProjects,
  "purchase-add": addPurchase,
  "purchase-get": getPurchase,
  "purchase-list": listPurchases,
  "line-assign": assignLine,
  "totals": totals,
  "receipt-read": receiptRead,
  "line-split": splitLine,
  "return-add": addReturn,
  "duplicate-list": listDuplicates,
  "duplicate-resolve": resolveDuplicate,
  "purchase-search": searchPurchases,
  "purchase-count": countPurchases,
  "rule-add": addRule,
  "rule-list": listRules,
  "rule-apply": applyRules,
  "rule-suggest": suggestRules,
  "gift-mark": markGift,
  "gift-unmark": unmarkGift,
  "gift-year": giftYear,
  "gift-person": giftPerson,
  "undo": undo,
  "redo": redo,
  "undo-list": listUndone,
  "backup": backup,
  "restore": restore,
  "reader-list": listReaders,
  "receipt-waiting": listWaiting,
  "receipt-retry": retryWaiting,
  "currency-info": currencyInfo,
  "line-note": noteLine,
  "statement": statement,
};
