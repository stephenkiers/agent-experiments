// The real clock and id source, passed into the engine by the command line.

import { randomBytes } from "node:crypto";
import type { Clock, IdSource } from "../core/ports.ts";

export const systemClock: Clock = { now: () => new Date().toISOString() };

export const randomIds: IdSource = { next: (kind) => `${kind}_${randomBytes(9).toString("hex")}` };
