// People and projects: the two things a line can be for.

import { asObject, text } from "./input.ts";
import type { Engine } from "./ports.ts";

type Kind = "people" | "projects";

async function add(engine: Engine, kind: Kind, input: unknown) {
  const name = text(asObject(input), "name");
  const row = { id: engine.ids.next(kind === "people" ? "per" : "prj"), name, created_at: engine.clock.now() };
  await engine.store.insert(kind, row);
  return { id: row.id, name: row.name };
}

async function list(engine: Engine, kind: Kind) {
  return (await engine.store.all(kind)).map((r) => ({ id: r.id, name: r.name }));
}

export const addPerson = (engine: Engine, input: unknown) => add(engine, "people", input);
export const listPeople = (engine: Engine) => list(engine, "people");
export const addProject = (engine: Engine, input: unknown) => add(engine, "projects", input);
export const listProjects = (engine: Engine) => list(engine, "projects");
