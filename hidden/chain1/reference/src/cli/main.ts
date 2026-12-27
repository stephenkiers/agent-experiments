// The command line: ./bin/engine <command> ['<json>']. Prints exactly one JSON value.
// It wires the outside things (Postgres, clock, ids, readers) into the engine and runs one command.

import { EngineError } from "../core/errors.ts";
import type { Engine } from "../core/ports.ts";
import { columnsReader } from "../readers/columns.ts";
import { namesIn, withOutage } from "../readers/outage.ts";
import { plainReader } from "../readers/plain.ts";
import { PostgresStorage } from "../storage/postgres.ts";
import { COMMANDS } from "./commands.ts";
import { randomIds, systemClock } from "./system.ts";

function parseInput(argument: string | undefined): unknown {
  if (argument === undefined) return {};
  try {
    return JSON.parse(argument);
  } catch {
    throw new EngineError("invalid_input", "the argument is not JSON");
  }
}

async function run(name: string | undefined, argument: string | undefined): Promise<unknown> {
  if (name !== "migrate" && (name === undefined || !Object.hasOwn(COMMANDS, name))) {
    throw new EngineError("unknown_command", `no command ${name ?? ""}`);
  }
  const input = parseInput(argument);
  const store = new PostgresStorage(process.env.DATABASE_URL ?? "");
  const down = namesIn(process.env.READERS_DOWN);
  const readers = [plainReader, columnsReader].map((r) => withOutage(r, () => down.has(r.name)));
  const engine: Engine = { store, clock: systemClock, ids: randomIds, readers };
  try {
    if (name === "migrate") {
      await store.prepare();
      return { ok: true };
    }
    await store.begin();
    try {
      const result = await COMMANDS[name!](engine, input);
      await store.commit();
      return result;
    } catch (error) {
      if (error instanceof EngineError && error.keepChanges) await store.commit();
      else await store.rollback();
      throw error;
    }
  } finally {
    await store.close();
  }
}

try {
  const result = await run(process.argv[2], process.argv[3]);
  process.stdout.write(JSON.stringify(result) + "\n");
} catch (error) {
  if (!(error instanceof EngineError)) throw error;
  process.stdout.write(JSON.stringify({ error: { code: error.code, message: error.message } }) + "\n");
  process.exitCode = 1;
}
