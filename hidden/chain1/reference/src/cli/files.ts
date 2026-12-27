// The commands that touch files. The core works on text and values; the files are read and written here.

import { readFile, writeFile } from "node:fs/promises";
import { makeBackup, restoreBackup } from "../core/backup.ts";
import { EngineError, invalid } from "../core/errors.ts";
import { asObject, text } from "../core/input.ts";
import type { Engine } from "../core/ports.ts";
import { readReceipt } from "../core/receipts.ts";

async function readText(file: string): Promise<string> {
  try {
    return await readFile(file, "utf8");
  } catch {
    throw new EngineError("not_found", `no file ${file}`);
  }
}

export async function receiptRead(engine: Engine, input: unknown) {
  const file = text(asObject(input), "file");
  return readReceipt(engine, input, await readText(file));
}

export async function backup(engine: Engine, input: unknown) {
  const file = text(asObject(input), "file");
  await writeFile(file, JSON.stringify(await makeBackup(engine)));
  return { file };
}

export async function restore(engine: Engine, input: unknown) {
  const content = await readText(text(asObject(input), "file"));
  let value: unknown;
  try {
    value = JSON.parse(content);
  } catch {
    throw invalid("that file is not a backup written by this engine");
  }
  return restoreBackup(engine, value);
}
